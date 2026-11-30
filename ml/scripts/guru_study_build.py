"""D-35: build the teacher judgement study (40 cases + Google Form). Test is NOT used.

  python scripts/guru_study_build.py            # writes data/processed/guru_study/ (gitignored, never committed)

Cases come from CV *calibration* students only (`calibration_groups`, the same 20% used to calibrate L3), rows with a
future-quadrant label, a current confidence, and >= MIN_HIST earlier answers in the same KC. One case per student.
  - 30 stratified by the CO-KT (OOF ens5, temperature from calibration students) predicted quadrant: P 8, L 6, M 8, T 8
  - 10 "correct and confident now, but >= 2 confident-wrong answers earlier in the same KC" (chosen by history only)
Teachers see: KC name, the last MAX_HIST answers in that KC (correct/wrong, confidence 0-5, option, time gap) and the
current answer. They never see the v1 rule, the model, or the future label.

Outputs (local only; Eedi-derived, CC BY-NC-ND -> never pushed):
  data/processed/guru_study/cases.json     what teachers see
  data/processed/guru_study/key.csv        case_id -> AnswerId, UserId, b0, model, model_defer, future (y4)
  data/processed/guru_study/build_form.gs  Google Apps Script that creates the Form (paste into script.google.com)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from remediaide_ml.data.splits import calibration_groups
from remediaide_ml.l1.common import quad_labels
from remediaide_ml.l3.calibration import TemperatureProb
from remediaide_ml.l3.selective import doubt_max_prob, threshold_for_rate
from remediaide_ml.paths import ML_ROOT, PROCESSED
from remediaide_ml.seed import GLOBAL_SEED

QUAD = "PLMT"
STRATA = {"P": 8, "L": 6, "M": 8, "T": 8}
N_SPECIAL = 10
MIN_HIST, MAX_HIST = 6, 10
DEFER_RATE = 0.20
PQ = ["p4_P", "p4_L", "p4_M", "p4_T"]
OOF = ML_ROOT / "runs/20261118-2202_cokt_kaggle/oof_b_ens5.parquet"
FEAT_COLS = ["AnswerId", "QuestionId", "kc", "DateAnswered", "seq_pos", "AnswerValue", "CorrectAnswer", "IsCorrect",
             "has_conf", "cri", "quadrant_b0"]
CHOICES = [
    ("P", "Paham — tidak perlu remedial untuk konsep ini"),
    ("L", "Tebakan beruntung — benar, tapi belum benar-benar paham"),
    ("M", "Miskonsepsi — yakin dengan pemahaman yang keliru"),
    ("T", "Tidak paham — belum menguasai dan menyadarinya"),
    ("X", "Perlu saya lihat lebih lanjut — belum bisa memutuskan"),
]
LETTER = {1: "A", 2: "B", 3: "C", 4: "D"}
CRI_PCT = {0: "0%", 1: "25%", 3: "50%", 4: "75%", 5: "100%"}  # Eedi Confidence {0,25,50,75,100} -> CRI (D-03)


def load(oof_path: Path, feat_path: Path):
    o = pd.read_parquet(oof_path)
    f = pd.read_parquet(feat_path, columns=FEAT_COLS)
    o = o.merge(f, on="AnswerId", how="left", validate="one_to_one")
    cal = calibration_groups(o.UserId.to_numpy())
    lab = (o.y4 >= 0).to_numpy()
    P = o[PQ].to_numpy(float, copy=True)
    P /= P.sum(1, keepdims=True)
    temp = TemperatureProb().fit(P[cal & lab], o.y4.to_numpy()[cal & lab])
    Pc = temp.predict(P)
    doubt = doubt_max_prob(Pc)
    thr = threshold_for_rate(doubt[cal & lab], DEFER_RATE)
    o["model"] = [QUAD[i] for i in Pc.argmax(1)]
    o["model_defer"] = doubt >= thr
    o["b0"] = [QUAD[i] if i >= 0 else "" for i in quad_labels(o.quadrant_b0)]
    o["future"] = [QUAD[i] if i >= 0 else "" for i in o.y4.astype(int)]
    return o, cal, lab, f


def history_index(f: pd.DataFrame) -> pd.DataFrame:
    """All answers sorted per (UserId, kc) by time, with the position inside that KC."""
    h = f.sort_values(["UserId", "kc", "DateAnswered", "seq_pos"]).reset_index(drop=True)
    h["pos_kc"] = h.groupby(["UserId", "kc"]).cumcount()
    return h


def kc_names() -> dict[int, str]:
    try:
        from remediaide_ml.data.eedi import load_raw

        s = load_raw()["subject"]
        return dict(zip(s.SubjectId.astype(int), s.Name.astype(str), strict=True))
    except Exception:  # raw metadata missing -> numeric id
        return {}


def gap_text(prev, cur) -> str:
    if pd.isna(prev):
        return "jawaban pertama"
    s = (pd.Timestamp(cur) - pd.Timestamp(prev)).total_seconds()
    if s < 120:
        return f"{int(round(s))} detik setelah sebelumnya"
    if s < 2 * 3600:
        return f"{int(round(s / 60))} menit setelah sebelumnya"
    if s < 2 * 86400:
        return f"{int(round(s / 3600))} jam setelah sebelumnya"
    return f"{int(round(s / 86400))} hari setelah sebelumnya"


def line(r, prev_date) -> str:
    benar = "Benar" if int(r.IsCorrect) == 1 else "Salah"
    yakin = f"keyakinan {CRI_PCT.get(int(r.cri), '?')}" if bool(r.has_conf) and not pd.isna(r.cri) else "keyakinan tidak diisi"
    pilih = LETTER.get(int(r.AnswerValue), "?") if not pd.isna(r.AnswerValue) else "?"
    kunci = LETTER.get(int(r.CorrectAnswer), "?") if not pd.isna(r.CorrectAnswer) else "?"
    return f"{benar} · {yakin} · memilih {pilih} (kunci {kunci}) · {gap_text(prev_date, r.DateAnswered)}"


def case_text(h_user_kc: pd.DataFrame, pos: int, kc_name: str) -> str:
    past_all = h_user_kc[h_user_kc.pos_kc < pos]
    past = past_all.tail(MAX_HIST)
    cur = h_user_kc[h_user_kc.pos_kc == pos].iloc[0]
    dates = list(past_all.DateAnswered)
    offset = len(past_all) - len(past)
    out = [f"Konsep: {kc_name}", f"{len(past)} jawaban terakhir siswa ini di konsep yang sama (lama ke baru):"]
    for i, (_, r) in enumerate(past.iterrows()):
        k = offset + i
        out.append(f"{i + 1}. {line(r, dates[k - 1] if k > 0 else np.nan)}")
    prev = dates[-1] if dates else np.nan
    out.append("")
    out.append(f"JAWABAN YANG DINILAI: {line(cur, prev)}")
    return "\n".join(out)


def pick(o, cal, lab, h, rng):
    keyed = h.set_index("AnswerId")[["pos_kc"]]
    o = o.join(keyed, on="AnswerId")
    cand = o[cal & lab & o.has_conf.fillna(False).to_numpy(bool) & (o.pos_kc >= MIN_HIST)].copy()
    used, rows = set(), []

    # special: correct + confident now, >= 2 confident-wrong earlier in the KC (history only, not the model)
    hh = h.copy()
    hh["cw"] = ((hh.IsCorrect == 0) & hh.has_conf.fillna(False) & (hh.cri >= 3)).astype(int)
    hh["cw_before"] = hh.groupby(["UserId", "kc"]).cw.cumsum() - hh.cw
    cand = cand.join(hh.set_index("AnswerId")[["cw_before"]], on="AnswerId")
    sp = cand[(cand.IsCorrect == 1) & (cand.cri >= 3) & (cand.cw_before >= 2)]
    for idx in rng.permutation(sp.index.to_numpy()):
        r = sp.loc[idx]
        if r.UserId in used:
            continue
        used.add(r.UserId)
        rows.append((r, "khusus"))
        if sum(1 for _, t in rows if t == "khusus") == N_SPECIAL:
            break
    for q, n in STRATA.items():
        pool = cand[cand.model == q]
        k = 0
        for idx in rng.permutation(pool.index.to_numpy()):
            r = pool.loc[idx]
            if r.UserId in used:
                continue
            used.add(r.UserId)
            rows.append((r, f"strata_{q}"))
            k += 1
            if k == n:
                break
    return rows


def form_script(cases: list[dict]) -> str:
    data = json.dumps([{"id": c["case_id"], "text": c["text"]} for c in cases], ensure_ascii=False)
    choices = json.dumps([t for _, t in CHOICES], ensure_ascii=False)
    return f"""// D-35 RemediAide: studi penilaian guru. Tempel di script.google.com, lalu Run > buatForm.
// Dibuat oleh ml/scripts/guru_study_build.py. Jangan dibagikan di luar studi (data turunan Eedi, CC BY-NC-ND).
const KASUS = {data};
const PILIHAN = {choices};

function buatForm() {{
  const form = FormApp.create('Studi Penilaian Guru — RemediAide (15 menit)');
  form.setDescription(
    'Terima kasih sudah membantu. Anda akan melihat 40 kasus siswa (data publik Eedi dari Inggris, anonim, ' +
    'bukan siswa Indonesia). Setiap kasus berisi riwayat jawaban siswa di satu konsep matematika: benar/salah, ' +
    'tingkat keyakinan 0-100% yang diisi siswa, opsi yang dipilih, dan jeda waktu. Nama konsep ditulis dalam bahasa ' +
    'Inggris sesuai dataset. Pilih kelompok yang menurut Anda paling tepat untuk siswa itu SETELAH jawaban yang ' +
    'dinilai. Tidak ada jawaban benar atau salah; kami ingin tahu penilaian guru.');
  form.setCollectEmail(false);
  form.setProgressBar(true);
  form.addMultipleChoiceItem().setTitle('Pengalaman mengajar matematika')
      .setChoiceValues(['Belum mengajar (mahasiswa/calon guru)', '< 3 tahun', '3-10 tahun', '> 10 tahun']).setRequired(true);
  form.addMultipleChoiceItem().setTitle('Jenjang yang paling sering Anda ajar')
      .setChoiceValues(['SD', 'SMP', 'SMA/SMK', 'Perguruan tinggi', 'Lainnya']).setRequired(true);
  form.addTextItem().setTitle('Kode peserta (opsional, misalnya inisial). Nama lengkap tidak diperlukan.');
  form.addPageBreakItem().setTitle('Kasus siswa');
  KASUS.forEach(function (k) {{
    form.addMultipleChoiceItem().setTitle('Kasus ' + k.id).setHelpText(k.text)
        .setChoiceValues(PILIHAN).setRequired(true);
  }});
  form.addPageBreakItem().setTitle('Setelah mencoba aplikasi (opsional, 3 menit)')
      .setHelpText('Buka https://remediaide.vercel.app lalu "Coba sebagai juri", atau lewati bagian ini.');
  const skala = ['1', '2', '3', '4', '5'];
  ['Panel "Perlu dicek guru" membantu saya memilih siswa yang perlu saya lihat sendiri.',
   'Penjelasan per siswa mudah saya pahami.',
   'Saya mau mencoba RemediAide di kelas saya.'].forEach(function (t) {{
    form.addScaleItem().setTitle(t).setBounds(1, 5).setLabels('Sangat tidak setuju', 'Sangat setuju');
  }});
  form.addParagraphTextItem().setTitle('Komentar atau saran (opsional)');
  form.addMultipleChoiceItem().setTitle('Bolehkah komentar Anda dikutip (tanpa nama) dalam presentasi lomba?')
      .setChoiceValues(['Boleh', 'Tidak']).setRequired(true);
  Logger.log('Link isi: ' + form.getPublishedUrl());
  Logger.log('Link edit: ' + form.getEditUrl());
}}
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--oof", type=Path, default=OOF)
    ap.add_argument("--features", type=Path, default=PROCESSED / "eedi_features_b.parquet")
    ap.add_argument("--out", type=Path, default=PROCESSED / "guru_study")
    a = ap.parse_args()
    rng = np.random.default_rng(GLOBAL_SEED + 35)
    o, cal, lab, f = load(a.oof, a.features)
    f = f.merge(o[["AnswerId", "UserId"]], on="AnswerId", how="left")
    h = history_index(f)
    names = kc_names()
    chosen = pick(o, cal, lab, h, rng)
    order = rng.permutation(len(chosen))
    cases, key = [], []
    groups = {k: g for k, g in h.groupby(["UserId", "kc"])}
    for n, i in enumerate(order, 1):
        r, src = chosen[i]
        cid = f"{n:02d}"
        g = groups[(r.UserId, r.kc)]
        text = case_text(g, int(r.pos_kc), names.get(int(r.kc), f"KC {int(r.kc)}"))
        cases.append({"case_id": cid, "text": text})
        key.append({"case_id": cid, "sumber": src, "AnswerId": int(r.AnswerId), "UserId": int(r.UserId), "kc": int(r.kc),
                    "b0": r.b0, "model": r.model, "model_defer": bool(r.model_defer), "future": r.future})
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1))
    pd.DataFrame(key).to_csv(a.out / "key.csv", index=False)
    (a.out / "build_form.gs").write_text(form_script(cases))
    k = pd.DataFrame(key)
    print(f"{len(cases)} kasus -> {a.out}")
    print(k.sumber.value_counts().to_string())
    print("prediksi model:", k.model.value_counts().to_dict(), "| aturan v1:", k.b0.value_counts().to_dict())


if __name__ == "__main__":
    main()
