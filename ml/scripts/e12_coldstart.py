"""D-37: cold-start for teacher-made questions via subject (kc) + neighbour question. Rules locked in DECISIONS (D-37).

  python scripts/e12_coldstart.py [--n-boot 1000] [--bs 50]

Production CO-KT ensemble (5 seeds) on ALL windows of CV calibration users (calibration_groups; not used to train the
model; test untouched), production temperature. GroupKFold(5) over QuestionId: the lookup for questions in fold f
(subject -> medoid question of that subject, by e_q embedding concatenated over seeds) is built only from questions in
the other folds. Every position (history and target) is treated as a new question, as in the web app.
Variants: S (q = kc = 0, web today), E (Eedi ids), C (true kc + neighbour q, primary), C-kc (true kc, q = 0),
C-salah (wrong subject by a seeded cyclic permutation + its neighbour q; harm check).
Metrics: misgrouping (primary), macro-F1, recall Misconception; paired user-cluster bootstrap 1000x.
Outputs: reports/tables/E12_coldstart.{csv,json}, reports/figures/E12_coldstart.png (label "pasca-segel, CV"),
models/coldstart_v1/lookup.json (Eedi-derived indices; models/ is git-ignored).
"""

from __future__ import annotations

import argparse
import importlib.util
import json

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import GroupKFold

from remediaide_ml.data.splits import calibration_groups
from remediaide_ml.l1.cokt import build_sequences
from remediaide_ml.paths import FIGURES, ML_ROOT, MODELS, PROCESSED, TABLES
from remediaide_ml.seed import GLOBAL_SEED

LABEL = "pasca-segel, CV (siswa kalibrasi; test tidak dibuka)"
VARIANTS = ["S", "C-salah", "C-kc", "C", "E"]
NAMES = {"S": "Web sekarang (soal tak dikenal)", "C-salah": "Subjek salah + tetangga (uji bahaya)",
         "C-kc": "Subjek benar saja", "C": "Subjek benar + soal tetangga (D-37)", "E": "ID soal Eedi (acuan atas)"}
KEYS = ("q", "kc", "corr", "opt", "cri", "gap")

_s = importlib.util.spec_from_file_location("onnx_exp", ML_ROOT / "scripts" / "export_cokt_onnx.py")
X = importlib.util.module_from_spec(_s)
_s.loader.exec_module(X)


def medoid(emb: np.ndarray, cand: np.ndarray) -> int:
    if len(cand) == 0:
        return 0
    E = emb[cand]
    m = E.mean(0)
    return int(cand[np.argmax(E @ m / (np.linalg.norm(m) + 1e-12))])


def build_maps(qkc: np.ndarray, emb: np.ndarray, n_folds: int = 5) -> dict[str, np.ndarray]:
    """qkc[i] = kc index of question index i (0 = none). Returns per-question replacement arrays for q and kc."""
    n = len(qkc)
    qs = np.arange(1, n)
    fold = np.zeros(n, int)
    for f, (_, te) in enumerate(GroupKFold(n_splits=n_folds).split(qs, groups=qs)):
        fold[qs[te]] = f
    kcs = np.unique(qkc[qkc > 0])
    rng = np.random.default_rng(GLOBAL_SEED + 37)
    perm = rng.permutation(kcs)
    wrong = {int(perm[i]): int(perm[(i + 1) % len(perm)]) for i in range(len(perm))}
    look = {(f, int(k)): medoid(emb, qs[(fold[qs] != f) & (qkc[qs] == k)]) for f in range(n_folds) for k in kcs}
    m = {k: np.zeros(n, np.int64) for k in ("q_C", "kc_C", "q_W", "kc_W")}
    for i in qs:
        k = int(qkc[i])
        if k == 0:
            continue
        m["kc_C"][i], m["q_C"][i] = k, look[(fold[i], k)]
        m["kc_W"][i] = wrong[k]
        m["q_W"][i] = look[(fold[i], wrong[k])]
    m["fold"] = fold
    m["look_full"] = {int(k): medoid(emb, qs[qkc[qs] == k]) for k in kcs}
    return m


def inputs(arr: dict, v: str, m: dict) -> dict:
    a = {k: arr[k].copy() for k in KEYS}
    q = arr["q"]
    if v == "S":
        a["q"][:] = 0
        a["kc"][:] = 0
    elif v == "C":
        a["q"], a["kc"] = m["q_C"][q], m["kc_C"][q]
    elif v == "C-kc":
        a["q"][:] = 0
        a["kc"] = m["kc_C"][q]
    elif v == "C-salah":
        a["q"], a["kc"] = m["q_W"][q], m["kc_W"][q]
    return a


def cm_stats(cm: np.ndarray) -> dict:
    """cm[..., true, pred] -> misgroup, macro-F1, recall M (class 2)."""
    tot = cm.sum((-1, -2))
    diag = np.einsum("...ii->...i", cm)
    rec_den, pre_den = cm.sum(-1), cm.sum(-2)
    rec = np.divide(diag, rec_den, out=np.zeros_like(diag, dtype=float), where=rec_den > 0)
    pre = np.divide(diag, pre_den, out=np.zeros_like(diag, dtype=float), where=pre_den > 0)
    f1 = np.divide(2 * rec * pre, rec + pre, out=np.zeros_like(rec), where=(rec + pre) > 0)
    return {"salah_kelompok": 1 - diag.sum(-1) / tot, "macro_f1": f1.mean(-1), "recall_M": rec[..., 2]}


def figure(res: dict, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vs = VARIANTS[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=200)
    y = np.arange(len(vs))
    vals = [res["varian"][v]["salah_kelompok"] for v in vs]
    lo = [res["varian"][v]["ci"][0] for v in vs]
    hi = [res["varian"][v]["ci"][1] for v in vs]
    cols = ["#1F5FE0" if v == "C" else "#9AA8C2" for v in vs]
    ax.barh(y, vals, color=cols, height=0.6)
    ax.errorbar(vals, y, xerr=[np.subtract(vals, lo), np.subtract(hi, vals)], fmt="none", ecolor="#1B2333", lw=1, capsize=3)
    for yi, v, h in zip(y, vals, hi, strict=True):
        ax.text(h + 0.004, yi, f"{v:.3f}".replace(".", ","), va="center", fontsize=10, color="#1B2333")
    ax.set_yticks(y, [NAMES[v] for v in vs], fontsize=9)
    ax.set_xlabel("salah kelompok (makin kecil makin baik), CI 95%")
    ax.set_xlim(0, max(hi) * 1.15)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"Soal baru: menebak subjek dan soal tetangga (D-37) — {'berhasil' if res['berhasil'] else 'gagal ambang'}",
                 fontsize=11)
    fig.text(0.01, 0.01, LABEL, fontsize=8, color="#6B7690")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--bs", type=int, default=50)
    a = ap.parse_args()
    torch.manual_seed(GLOBAL_SEED)
    nets, cfg, qv, kv = X.load_nets(MODELS)
    T_cal = json.loads((MODELS / "l3_conformal_v1.json").read_text())["l1_temperature"]

    cols = ["UserId", "QuestionId", "AnswerId", "kc", "seq_pos", "AnswerValue", "IsCorrect", "cri", "has_conf",
            "hours_since_prev", "fut_quadrant"]
    df = pd.read_parquet(PROCESSED / "eedi_features_b.parquet", columns=cols)
    sp = pd.read_parquet(PROCESSED / "eedi_splits.parquet")
    cv_users = (sp.loc[~sp["is_test"].astype(bool), "UserId"] if "is_test" in sp.columns
                else sp.loc[sp["fold"] >= 0, "UserId"]).unique()
    cal_users = cv_users[calibration_groups(cv_users)]

    # question index -> kc index (metadata); embeddings concatenated over seeds (row-normalised per seed)
    qk = df[["QuestionId", "kc"]].drop_duplicates("QuestionId")
    qkc = np.zeros(len(qv) + 1, np.int64)
    for qid, k in zip(qk.QuestionId, qk.kc.astype(float), strict=True):
        if qid in qv and k in kv:
            qkc[qv[qid]] = kv[k]
    emb = np.concatenate([(lambda W: W / (np.linalg.norm(W, axis=1, keepdims=True) + 1e-12))(
        n.e_q.weight.detach().numpy()) for n in nets], 1)
    m = build_maps(qkc, emb)

    d = df[df.UserId.isin(cal_users)]
    seq = build_sequences(d, qv, kv, max_len=cfg.max_len)
    users = pd.factorize(seq["user"])[0]
    nU = users.max() + 1
    print("calibration users", nU, "windows", len(seq["len"]), flush=True)

    def temp(P):
        Z = np.log(np.clip(P, 1e-12, 1)) / T_cal
        Z = np.exp(Z - Z.max(-1, keepdims=True))
        return Z / Z.sum(-1, keepdims=True)

    cm = np.zeros((len(VARIANTS), nU, 4, 4), np.int64)
    for i in range(0, len(seq["len"]), a.bs):
        j = np.arange(i, min(i + a.bs, len(seq["len"])))
        L = int(seq["len"][j].max())
        arr = {k: seq[k][j, :L] for k in KEYS}
        pad = np.arange(L)[None, :] >= seq["len"][j][:, None]
        Y = seq["quad"][j, :L]
        lab = (~pad) & (Y >= 0)
        uu = np.broadcast_to(users[j][:, None], Y.shape)[lab]
        for vi, v in enumerate(VARIANTS):
            b = {k: torch.as_tensor(x) for k, x in inputs(arr, v, m).items()} | {"pad": torch.as_tensor(pad)}
            pred = temp(X.torch_forward(nets, b)).argmax(-1)[lab]
            np.add.at(cm[vi], (uu, Y[lab], pred), 1)
        print("windows", j[-1] + 1, flush=True)

    pt = {v: {k: float(x) for k, x in cm_stats(cm[vi].sum(0)).items()} for vi, v in enumerate(VARIANTS)}
    rng = np.random.default_rng(GLOBAL_SEED + 37)
    W = rng.multinomial(nU, np.full(nU, 1 / nU), size=a.n_boot).astype(float)
    bs = cm_stats(np.einsum("bu,vuij->bvij", W, cm.astype(float)))  # [B, V]
    iv = {v: i for i, v in enumerate(VARIANTS)}

    def ci(x):
        return [float(np.quantile(x, .025)), float(np.quantile(x, .975))]

    res = {"label": LABEL, "n_siswa": int(nU), "n_jendela": int(len(seq["len"])),
           "n_posisi_berlabel": int(cm[0].sum()), "n_soal": int(len(qv)), "n_subjek": int(len(np.unique(qkc[qkc > 0]))),
           "subjek_tanpa_tetangga_di_lipatan_lain": int(sum(1 for i in range(1, len(qkc)) if qkc[i] and m["q_C"][i] == 0)),
           "varian": {}, "selisih_vs_S": {}}
    for v in VARIANTS:
        res["varian"][v] = {**pt[v], "nama": NAMES[v], "ci": ci(bs["salah_kelompok"][:, iv[v]])}
    for v in VARIANTS[1:]:
        res["selisih_vs_S"][v] = {met: {"selisih": pt[v][met] - pt["S"][met],
                                        "ci": ci(bs[met][:, iv[v]] - bs[met][:, iv["S"]])}
                                  for met in ("salah_kelompok", "macro_f1", "recall_M")}
    dC = res["selisih_vs_S"]["C"]["salah_kelompok"]
    dW = res["selisih_vs_S"]["C-salah"]["salah_kelompok"]
    res["syarat_1_manfaat"] = bool(dC["selisih"] <= -0.010 and dC["ci"][1] < 0)
    res["syarat_2_bahaya"] = bool(dW["ci"][1] <= 0.010)
    res["berhasil"] = res["syarat_1_manfaat"] and res["syarat_2_bahaya"]

    rows = []
    for v in VARIANTS:
        r = {"varian": v, "nama": NAMES[v], **pt[v], "salah_kelompok_ci_lo": res["varian"][v]["ci"][0],
             "salah_kelompok_ci_hi": res["varian"][v]["ci"][1], "label": LABEL}
        if v != "S":
            for met in ("salah_kelompok", "macro_f1", "recall_M"):
                s = res["selisih_vs_S"][v][met]
                r[f"d_{met}"], r[f"d_{met}_ci_lo"], r[f"d_{met}_ci_hi"] = s["selisih"], *s["ci"]
        rows.append(r)
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(TABLES / "E12_coldstart.csv", index=False)
    (TABLES / "E12_coldstart.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    figure(res, FIGURES / "E12_coldstart.png")
    out = MODELS / "coldstart_v1"
    out.mkdir(parents=True, exist_ok=True)
    kv_inv = {i: k for k, i in kv.items()}
    qv_inv = {i: q for q, i in qv.items()}
    (out / "lookup.json").write_text(json.dumps(
        {"source": "D-37", "subjects": {str(int(kv_inv[k])): {"kc": int(k), "q": int(qi), "question_id": int(qv_inv[qi])}
                                        for k, qi in m["look_full"].items() if qi}}, indent=1))
    print(json.dumps({k: res[k] for k in ("syarat_1_manfaat", "syarat_2_bahaya", "berhasil")}, indent=1))


if __name__ == "__main__":
    main()
