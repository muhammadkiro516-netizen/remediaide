"""D-36: teacher corrections as feedback for Layer 3 (defer threshold + Misconception class weight). Test is NOT used.

Rules are locked in docs/cac/DECISIONS.md (D-36) before any result was computed.

  # corrections exported from the web table teacher_corrections (or any CSV in that format)
  python scripts/teacher_correction_recal.py --corrections koreksi.csv
  # D-35 teacher study: key.csv + Google Form export (class probabilities joined from the CV OOF via AnswerId)
  python scripts/teacher_correction_recal.py --d35-responses jawaban_guru.csv [--d35-key data/processed/guru_study/key.csv]
  # code test on synthetic corrections (output to runs/<ts>_e11_synthetic, labelled SINTETIS, never to reports/)
  python scripts/teacher_correction_recal.py --synthetic 120

Corrections CSV columns: id, teacher_id, student_id, kc_id, model_label, teacher_label, model_conf, deferred, note,
created_at; optional p_P, p_L, p_M, p_T (class probabilities; without them w_M is not estimated). Labels may be codes
(P/L/M/T), app enums (PAHAM_KONSEP, LUCKY_GUESS, MISKONSEPSI, TIDAK_PAHAM) or Indonesian names.
Rule (D-36): N < 30 -> descriptive only, parameters unchanged. Otherwise lambda = N/(N+60); w' = 1 + lambda(w_hat - 1)
(w_hat maximises teacher agreement with argmax(p*w) on w in {1.0..2.0}); tau' = tau0 + lambda(tau_hat - tau0) (tau_hat
maximises P(doubt>=tau | disagree) - P(doubt>=tau | agree) on tau in {0.30..0.70}).
Evaluation (pasca-segel, CV): OOF CV CO-KT ens5, temperature + tau0 (defer 20%) fitted on calibration students, scored on
the CV evaluation students against the future quadrant: misgroup, Misconception recall, defer rate, misgroup on kept
cases; production (tau0, w=1) vs (tau', w'), paired student-cluster bootstrap 1000x.
Outputs (real data): reports/tables/E11_teacher_recal.{csv,json}, reports/figures/E11_teacher_recal.png.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from remediaide_ml.data.splits import calibration_groups
from remediaide_ml.l3.calibration import TemperatureProb
from remediaide_ml.l3.selective import doubt_max_prob, threshold_for_rate
from remediaide_ml.paths import FIGURES, ML_ROOT, PROCESSED, TABLES, run_dir
from remediaide_ml.seed import GLOBAL_SEED, set_seed

LABEL = "pasca-segel, CV (D-36)"
QUAD = list("PLMT")
PQ = ["p4_P", "p4_L", "p4_M", "p4_T"]
OOF = ML_ROOT / "runs/20261118-2202_cokt_kaggle/oof_b_ens5.parquet"
N_MIN, K_SHRINK = 30, 60
W_GRID = np.round(np.arange(1.0, 2.0001, 0.1), 1)
TAU_GRID = np.round(np.arange(0.30, 0.7001, 0.05), 2)
DEFER_RATE = 0.20
NAMES = {"P": "P", "L": "L", "M": "M", "T": "T", "PAHAM_KONSEP": "P", "LUCKY_GUESS": "L", "MISKONSEPSI": "M",
         "TIDAK_PAHAM": "T", "PAHAM": "P", "TEBAKAN BERUNTUNG": "L", "TIDAK PAHAM": "T"}


def code(v) -> str:
    if not isinstance(v, str):
        return ""
    s = v.strip().upper()
    if s in NAMES:
        return NAMES[s]
    for k, c in (("PAHAM", "P"), ("TEBAKAN", "L"), ("MISKONSEPSI", "M"), ("TIDAK", "T")):
        if s.startswith(k):
            return c
    return ""


# ------------------------------------------------------------------ CV frame (OOF, calibration split)
def cv_frame() -> dict:
    o = pd.read_parquet(OOF)
    o = o[o.e1_row & (o.y4 >= 0)].reset_index(drop=True)
    users = o.UserId.to_numpy()
    cal = calibration_groups(users)
    P = o[PQ].to_numpy(float, copy=True)
    P /= P.sum(1, keepdims=True)
    y = o.y4.to_numpy()
    t = TemperatureProb().fit(P[cal], y[cal])
    Pc = t.predict(P)
    tau0 = threshold_for_rate(doubt_max_prob(Pc)[cal], DEFER_RATE)
    return {"o": o, "P": Pc, "y": y, "users": users, "cal": cal, "tau0": float(tau0), "temperature": float(t.T)}


# ------------------------------------------------------------------ correction sources
def from_csv(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path)
    out = pd.DataFrame({"teacher": d.get("teacher_id", pd.Series(["?"] * len(d))).astype(str),
                        "teacher_label": d.teacher_label.map(code), "model_label": d.model_label.map(code),
                        "model_conf": pd.to_numeric(d.get("model_conf"), errors="coerce"),
                        "deferred": d.get("deferred", pd.Series([False] * len(d))).astype(str).str.lower().isin(["true", "1"])})
    if all(c in d for c in ("p_P", "p_L", "p_M", "p_T")):
        for q in QUAD:
            out[f"p_{q}"] = pd.to_numeric(d[f"p_{q}"], errors="coerce")
    return out


def from_d35(responses: Path, key_path: Path, cv: dict) -> pd.DataFrame:
    spec = importlib.util.spec_from_file_location("gsa", ML_ROOT / "scripts" / "guru_study_analyze.py")
    gsa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gsa)
    key = pd.read_csv(key_path, dtype={"case_id": str}).fillna({"b0": "", "future": ""})
    long = gsa.long_table(responses, key)
    probs = pd.DataFrame(cv["P"], columns=[f"p_{q}" for q in QUAD])
    probs["AnswerId"] = cv["o"].AnswerId.to_numpy()
    long = long.merge(probs, on="AnswerId", how="left", validate="many_to_one")
    return pd.DataFrame({"teacher": long.guru.astype(str), "teacher_label": long.guru_label, "model_label": long.model,
                         "model_conf": long[[f"p_{q}" for q in QUAD]].max(1), "deferred": long.model_defer.astype(bool),
                         **{f"p_{q}": long[f"p_{q}"] for q in QUAD}})


def synthetic(n: int, cv: dict, seed: int = GLOBAL_SEED + 36) -> pd.DataFrame:
    """Fake corrections on calibration rows: the 'teacher' gives the future label 70% of the time, else the model label."""
    rng = np.random.default_rng(seed)
    idx = rng.choice(np.where(cv["cal"])[0], size=n, replace=False)
    P, y = cv["P"][idx], cv["y"][idx]
    model = P.argmax(1)
    teacher = np.where(rng.random(n) < 0.7, y, model)
    return pd.DataFrame({"teacher": rng.choice(["guru_A", "guru_B", "guru_C"], n),
                         "teacher_label": [QUAD[i] for i in teacher], "model_label": [QUAD[i] for i in model],
                         "model_conf": P.max(1), "deferred": doubt_max_prob(P) >= cv["tau0"],
                         **{f"p_{q}": P[:, i] for i, q in enumerate(QUAD)}})


# ------------------------------------------------------------------ rule (D-36)
def describe(c: pd.DataFrame) -> dict:
    agree = c.teacher_label == c.model_label
    by_label = {q: {"n": int((c.model_label == q).sum()),
                    "setuju": float(agree[c.model_label == q].mean()) if (c.model_label == q).any() else None} for q in QUAD}
    by_def = {str(k): {"n": int((c.deferred == k).sum()), "setuju": float(agree[c.deferred == k].mean())}
              for k in (True, False) if (c.deferred == k).any()}
    return {"n_koreksi": int(len(c)), "n_guru": int(c.teacher.nunique()), "persen_setuju": float(agree.mean()) if len(c) else None,
            "per_label_model": by_label, "per_status_tunda": by_def,
            "label_guru": c.teacher_label.value_counts().to_dict()}


def derive(c: pd.DataFrame, tau0: float) -> dict:
    has_p = all(f"p_{q}" in c for q in QUAD) and c[[f"p_{q}" for q in QUAD]].notna().all(1).all()
    n = int(len(c)) if has_p else int(c.model_conf.notna().sum())
    res = {"N": n, "tau0": tau0, "w0": 1.0, "punya_peluang_per_kelas": bool(has_p)}
    if n < N_MIN:
        return res | {"diubah": False, "alasan": f"N = {n} < {N_MIN}: hanya laporan deskriptif (D-36)",
                      "tau_baru": tau0, "w_baru": 1.0}
    lam = n / (n + K_SHRINK)
    t = c.teacher_label.map(QUAD.index).to_numpy()
    if has_p:
        P = c[[f"p_{q}" for q in QUAD]].to_numpy(float)
        scores = {float(w): float(np.mean((P * np.array([1, 1, w, 1])).argmax(1) == t)) for w in W_GRID}
        w_hat = min(w for w in scores if scores[w] == max(scores.values()))
        w_new = round((1 + lam * (w_hat - 1)) * 20) / 20
        model = (P * np.array([1, 1, w_new, 1])).argmax(1)
        doubt = 1 - P.max(1)
    else:
        scores, w_hat, w_new = {}, 1.0, 1.0
        model = c.model_label.map(QUAD.index).to_numpy()
        doubt = 1 - c.model_conf.to_numpy(float)
    dis = model != t
    j = {}
    for tau in TAU_GRID:
        hi = doubt >= tau
        j[float(tau)] = float((hi[dis].mean() if dis.any() else 0.0) - (hi[~dis].mean() if (~dis).any() else 0.0))
    best = max(j.values())
    tau_hat = min((tau for tau in j if j[tau] == best), key=lambda x: abs(x - tau0))
    tau_new = tau0 + lam * (tau_hat - tau0)
    return res | {"diubah": True, "lambda": lam, "w_hat": w_hat, "w_baru": w_new, "setuju_per_w": scores,
                  "tau_hat": tau_hat, "tau_baru": float(tau_new), "J_per_tau": j}


# ------------------------------------------------------------------ evaluation on CV evaluation students
def per_user(cv: dict, tau: float, w: float) -> pd.DataFrame:
    ev = ~cv["cal"]
    P, y, u = cv["P"][ev], cv["y"][ev], cv["users"][ev]
    pred = (P * np.array([1, 1, w, 1])).argmax(1)
    deferred = doubt_max_prob(P) >= tau
    err = pred != y
    d = pd.DataFrame({"u": u, "n": 1, "err": err, "m": y == 2, "m_hit": (y == 2) & (pred == 2), "def": deferred,
                      "kept": ~deferred, "kept_err": err & ~deferred})
    return d.groupby("u").sum()


def metrics(s) -> dict:
    return {"salah_kelompok": s["err"] / s["n"], "recall_miskonsepsi": s["m_hit"] / s["m"], "tingkat_tunda": s["def"] / s["n"],
            "salah_kelompok_tidak_ditunda": s["kept_err"] / s["kept"]}


def evaluate(cv: dict, tau_new: float, w_new: float, n_boot: int = 1000) -> pd.DataFrame:
    a, b = per_user(cv, cv["tau0"], 1.0), per_user(cv, tau_new, w_new)
    rng = np.random.default_rng(GLOBAL_SEED)
    W = rng.multinomial(len(a), np.full(len(a), 1 / len(a)), size=n_boot).astype(float)
    ma, mb = metrics(a.sum()), metrics(b.sum())
    ba = {k: v for k, v in metrics({c: W @ a[c].to_numpy() for c in a}).items()}
    bb = {k: v for k, v in metrics({c: W @ b[c].to_numpy() for c in b}).items()}
    rows = []
    for k in ma:
        d = bb[k] - ba[k]
        rows.append({"metrik": k, "produksi": ma[k], "rekalibrasi": mb[k], "selisih": mb[k] - ma[k],
                     "ci_lo": float(np.quantile(d, .025)), "ci_hi": float(np.quantile(d, .975)),
                     "produksi_ci_lo": float(np.quantile(ba[k], .025)), "produksi_ci_hi": float(np.quantile(ba[k], .975)),
                     "rekalibrasi_ci_lo": float(np.quantile(bb[k], .025)), "rekalibrasi_ci_hi": float(np.quantile(bb[k], .975)),
                     "n_siswa_evaluasi": int(len(a)), "n_baris": int(a.n.sum()), "label": LABEL})
    return pd.DataFrame(rows)


def verdict(ev: pd.DataFrame) -> dict:
    r = ev.set_index("metrik")
    rec_ok = r.loc["recall_miskonsepsi", "ci_lo"] > 0 and r.loc["salah_kelompok", "ci_hi"] <= 0.01
    mis_ok = r.loc["salah_kelompok", "ci_hi"] < 0
    defer_ok = r.loc["tingkat_tunda", "selisih"] <= 0.05
    return {"berhasil": bool((rec_ok or mis_ok) and defer_ok), "syarat_recall": bool(rec_ok), "syarat_salah_kelompok": bool(mis_ok),
            "syarat_tunda": bool(defer_ok)}


def figure(ev: pd.DataFrame, title: str, path: Path) -> None:
    show = [("salah_kelompok", "Salah kelompok"), ("recall_miskonsepsi", "Recall Miskonsepsi"), ("tingkat_tunda", "Tingkat tunda")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    r = ev.set_index("metrik")
    for ax, (k, name) in zip(axes, show, strict=True):
        vals = [r.loc[k, "produksi"], r.loc[k, "rekalibrasi"]]
        lo = [r.loc[k, "produksi_ci_lo"], r.loc[k, "rekalibrasi_ci_lo"]]
        hi = [r.loc[k, "produksi_ci_hi"], r.loc[k, "rekalibrasi_ci_hi"]]
        ax.bar([0, 1], vals, color=["#9E9E9E", "#1565C0"], width=0.6)
        ax.errorbar([0, 1], vals, yerr=[np.subtract(vals, lo), np.subtract(hi, vals)], fmt="none", color="black", capsize=4)
        for x, v in zip([0, 1], vals, strict=True):
            ax.text(x, v + 0.01, f"{v:.3f}".replace(".", ","), ha="center", fontsize=9)
        ax.set_xticks([0, 1], ["Parameter produksi", "Setelah koreksi guru"], fontsize=9)
        ax.set_title(name, fontsize=10)
        ax.set_ylim(0, max(0.8, max(hi) + 0.08))
    fig.suptitle(title, fontsize=11)
    fig.text(0.01, 0.01, f"{LABEL}; CI 95% bootstrap klaster siswa berpasangan; siswa evaluasi CV (bukan test)", fontsize=7)
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--corrections", type=Path)
    g.add_argument("--d35-responses", type=Path)
    g.add_argument("--synthetic", type=int, metavar="N")
    ap.add_argument("--d35-key", type=Path, default=PROCESSED / "guru_study" / "key.csv")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--out", type=Path, help="write tables+figure here instead of reports/ (dry run)")
    a = ap.parse_args()
    set_seed()
    cv = cv_frame()
    if a.synthetic:
        c, src = synthetic(a.synthetic, cv), f"SINTETIS ({a.synthetic} koreksi buatan dari siswa kalibrasi)"
        out_t = out_f = run_dir("e11_synthetic")
        out_t.mkdir(parents=True, exist_ok=True)
        (out_t / "SINTETIS.txt").write_text("SINTETIS — uji kode saja, BUKAN hasil. Jangan dikutip.\n")
    else:
        c = from_csv(a.corrections) if a.corrections else from_d35(a.d35_responses, a.d35_key, cv)
        src = f"koreksi guru: {a.corrections or a.d35_responses.name}"
        out_t, out_f = (a.out, a.out) if a.out else (TABLES, FIGURES)
        out_t.mkdir(parents=True, exist_ok=True)
    c = c[c.teacher_label.isin(QUAD) & c.model_label.isin(QUAD)].reset_index(drop=True)
    desc = describe(c)
    rule = derive(c, cv["tau0"])
    res = {"label": LABEL, "sumber": src, "temperature_kalibrasi": cv["temperature"], "deskriptif": desc, "aturan": rule}
    if rule["diubah"]:
        ev = evaluate(cv, rule["tau_baru"], rule["w_baru"], a.n_boot)
        res["evaluasi_cv"] = ev.to_dict(orient="records")
        res["keputusan"] = verdict(ev)
        ev.to_csv(out_t / "E11_teacher_recal.csv", index=False)
        figure(ev, f"Rekalibrasi L3 dari koreksi guru (N = {rule['N']}, w_M {rule['w_baru']:.2f}, τ {rule['tau_baru']:.3f})",
               out_f / "E11_teacher_recal.png")
    else:
        res["keputusan"] = {"berhasil": False, "alasan": rule["alasan"]}
        pd.DataFrame([{"metrik": "persen_setuju_guru_model", "nilai": desc["persen_setuju"], "n": desc["n_koreksi"],
                       "label": LABEL}]).to_csv(out_t / "E11_teacher_recal.csv", index=False)
    (out_t / "E11_teacher_recal.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=float))
    print(json.dumps({k: res[k] for k in ("sumber", "aturan", "keputusan")}, indent=1, ensure_ascii=False, default=float)[:2500])
    print(f"-> {out_t}")


if __name__ == "__main__":
    main()
