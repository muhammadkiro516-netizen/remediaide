"""D-30 and D-31: post-seal analyses on OOF CV only (test is NOT reopened). Rules locked in docs/cac/DECISIONS.md.

  python scripts/postseal_d30_d31.py [--n-boot 1000]
D-30a  misgrouping of B0 (v1 rule) vs CO-KT per group (ability quartile as e6_e8.py, PremiumPupil, Gender), the
       difference, and the difference-in-differences between the weakest and the strongest group (user-cluster bootstrap).
D-30b  LAC conformal: global vs Mondrian per ability quartile (hindsight quartile = analysis) and Mondrian per
       running-accuracy quartile (online, deployable). Calibrate on calibration users, evaluate on the other CV users.
D-31   proxy validity: among each student's wrong answers in the next <= 3 attempts of the same KC, the share that pick the
       question's most popular distractor (popularity from calibration users), for rows predicted Miskonsepsi vs Tidak
       paham (CO-KT argmax; B0 as reference; true future label as a ceiling reference).
Outputs (label "pasca-segel, CV"): reports/tables/E6_fairness_vs_b0_cv.csv, E5_mondrian_cv.csv, E5_mondrian_cv.json,
         D31_proxy_validity_cv.csv, reports/figures/E6_vs_b0.png
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from remediaide_ml.data.splits import calibration_groups
from remediaide_ml.l1.common import quad_labels
from remediaide_ml.l3.calibration import TemperatureProb
from remediaide_ml.l3.conformal import _qhat
from remediaide_ml.l3.selective import doubt_max_prob, threshold_for_rate
from remediaide_ml.paths import FIGURES, ML_ROOT, PROCESSED, TABLES
from remediaide_ml.seed import GLOBAL_SEED

LABEL30 = "pasca-segel, CV (D-30)"
LABEL31 = "pasca-segel, CV (D-31)"
ALPHA = 0.10
PQ = ["p4_P", "p4_L", "p4_M", "p4_T"]


def load():
    o = pd.read_parquet(ML_ROOT / "runs/20261118-2202_cokt_kaggle/oof_b_ens5.parquet")
    meta = pd.read_parquet(PROCESSED / "eedi_features_b.parquet",
                           columns=["AnswerId", "Gender", "PremiumPupil", "IsCorrect", "quadrant_b0", "acc_prev"])
    o = o.merge(meta, on="AnswerId", how="left", validate="one_to_one")
    cal = calibration_groups(o.UserId.to_numpy())
    acc_u = o.groupby("UserId").IsCorrect.mean()
    o["ability_q"] = o.UserId.map(pd.qcut(acc_u, 4, labels=["Q1 rendah", "Q2", "Q3", "Q4 tinggi"])).astype(str)
    P = o[PQ].to_numpy(float, copy=True)
    P /= P.sum(1, keepdims=True)
    lab = (o.y4 >= 0).to_numpy()
    temp = TemperatureProb().fit(P[cal & lab], o.y4.to_numpy()[cal & lab])
    Pc = temp.predict(P)
    o["pred4"] = Pc.argmax(1)
    o["b0"] = quad_labels(o.quadrant_b0)
    return o, Pc, cal, lab


def boot_weights(n_users, n_boot):
    rng = np.random.default_rng(GLOBAL_SEED)
    return rng.multinomial(n_users, np.full(n_users, 1 / n_users), size=n_boot).astype(float)


def ci(a):
    return float(np.quantile(a, .025)), float(np.quantile(a, .975))


# ------------------------------------------------------------------ D-30a
def fairness_vs_b0(o, cal, lab, n_boot):
    ev = o[~cal & lab & o.e1_row.to_numpy()].copy()
    ev["e_b0"] = (ev.b0 != ev.y4).astype(float)
    ev["e_ml"] = (ev.pred4 != ev.y4).astype(float)
    g = ev.groupby("UserId").agg(n=("y4", "size"), e_b0=("e_b0", "sum"), e_ml=("e_ml", "sum"), ability_q=("ability_q", "first"),
                                 PremiumPupil=("PremiumPupil", "first"), Gender=("Gender", "first"))
    W = boot_weights(len(g), n_boot)
    n, eb, em = g.n.to_numpy(), g.e_b0.to_numpy(), g.e_ml.to_numpy()
    groups = [("ability_q", v, f"kuartil {v.split()[0][1]}") for v in ["Q1 rendah", "Q2", "Q3", "Q4 tinggi"]]
    groups += [("PremiumPupil", 1.0, "pupil premium"), ("PremiumPupil", 0.0, "bukan pupil premium"),
               ("Gender", 1, "perempuan"), ("Gender", 2, "laki-laki")]
    rows, boots = [], {}
    for col, val, name in groups:
        m = (g[col] == val).fillna(False).to_numpy(dtype=bool)
        b0 = eb[m].sum() / n[m].sum()
        ml = em[m].sum() / n[m].sum()
        bb = (W[:, m] @ eb[m]) / (W[:, m] @ n[m])
        bm = (W[:, m] @ em[m]) / (W[:, m] @ n[m])
        boots[name] = bm - bb
        lo, hi = ci(bm - bb)
        rows.append({"atribut": col, "kelompok": name, "salah_kelompok_b0": b0, "salah_kelompok_cokt": ml, "selisih_cokt_minus_b0": ml - b0,
                     "ci_lo": lo, "ci_hi": hi, "penurunan_relatif": (b0 - ml) / b0, "n_siswa": int(m.sum()), "n_baris": int(n[m].sum()),
                     "label": LABEL30})
    for a, b, what in (("kuartil 1", "kuartil 4", "kuartil 1 vs 4"), ("pupil premium", "bukan pupil premium", "pupil premium vs bukan"),
                       ("perempuan", "laki-laki", "perempuan vs laki-laki")):
        ra = next(r for r in rows if r["kelompok"] == a)
        rb = next(r for r in rows if r["kelompok"] == b)
        dd = ra["selisih_cokt_minus_b0"] - rb["selisih_cokt_minus_b0"]
        lo, hi = ci(boots[a] - boots[b])
        rows.append({"atribut": "selisih-dari-selisih", "kelompok": what, "salah_kelompok_b0": ra["salah_kelompok_b0"] - rb["salah_kelompok_b0"],
                     "salah_kelompok_cokt": ra["salah_kelompok_cokt"] - rb["salah_kelompok_cokt"], "selisih_cokt_minus_b0": dd,
                     "ci_lo": lo, "ci_hi": hi, "penurunan_relatif": np.nan, "n_siswa": ra["n_siswa"] + rb["n_siswa"],
                     "n_baris": ra["n_baris"] + rb["n_baris"],
                     "label": LABEL30 + "; negatif = ML menurunkan salah kelompok kelompok pertama lebih banyak (kesenjangan menyempit)"})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "E6_fairness_vs_b0_cv.csv", index=False)
    print(out.round(4).to_string(), flush=True)
    return out


def plot(out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = out[out.atribut != "selisih-dari-selisih"].reset_index(drop=True)
    x = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.bar(x - 0.2, d.salah_kelompok_b0 * 100, 0.4, color="#b0b7c3", label="Aturan v1")
    ax.bar(x + 0.2, d.salah_kelompok_cokt * 100, 0.4, color="#2f6fde", label="RemediAide 2.0 (CO-KT)")
    for i, r in d.iterrows():
        ax.text(i + 0.2, r.salah_kelompok_cokt * 100 + 1, f"{r.selisih_cokt_minus_b0 * 100:+.1f}", ha="center", fontsize=7, color="#1d3f7a")
    ax.set_xticks(x, d.kelompok, rotation=20, ha="right", fontsize=8)
    ax.set_ylabel("Salah kelompok (%)")
    ax.set_title("Salah kelompok per kelompok siswa: aturan v1 vs ML (OOF CV, pasca-segel)", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "E6_vs_b0.png", dpi=200)


# ------------------------------------------------------------------ D-30b
def mondrian(o, Pc, cal, lab):
    e1 = o.e1_row.to_numpy()
    y = o.y4.to_numpy()
    crow = cal & lab & e1
    erow = ~cal & lab & e1
    qhat_g = _qhat(1 - Pc[crow, y[crow]], ALPHA)
    thr = threshold_for_rate(doubt_max_prob(Pc[crow]), 0.20)
    defer = doubt_max_prob(Pc) >= thr
    # online grouping: quartile of the student's running accuracy (past only); edges from calibration rows
    accp = o.acc_prev.to_numpy(float)
    fill = np.nanmedian(accp[crow])
    accp = np.where(np.isnan(accp), fill, accp)
    edges = np.quantile(accp[crow], [0.25, 0.5, 0.75])
    online = np.digitize(accp, edges)  # 0..3
    hind = o.ability_q.map({"Q1 rendah": 0, "Q2": 1, "Q3": 2, "Q4 tinggi": 3}).to_numpy()

    def qhats(group):
        return {k: _qhat(1 - Pc[crow & (group == k), y[crow & (group == k)]], ALPHA) for k in range(4)}
    variants = {"global": None, "mondrian_kuartil_kemampuan (analisis)": hind, "mondrian_akurasi_berjalan (bisa dipakai produk)": online}
    rows, js = [], {"alpha": ALPHA, "qhat_global": qhat_g, "defer_threshold_20pct": thr, "online_edges_acc_prev": edges.tolist()}
    for name, grp in variants.items():
        if grp is None:
            q = np.full(len(o), qhat_g)
        else:
            qh = qhats(grp)
            js[f"qhat_{name}"] = qh
            q = np.array([qh[k] for k in grp])
        S = Pc >= (1 - q)[:, None]
        S[np.arange(len(S)), Pc.argmax(1)] = True
        cover = S[np.arange(len(S)), np.clip(y, 0, 3)]
        for k, qn in enumerate(["kuartil 1", "kuartil 2", "kuartil 3", "kuartil 4", "semua"]):
            m = erow & ((hind == k) if k < 4 else True)
            rows.append({"varian": name, "kelompok": qn, "cakupan": float(cover[m].mean()), "ukuran_himpunan": float(S[m].sum(1).mean()),
                         "porsi_himpunan_lebih_dari_1": float((S[m].sum(1) > 1).mean()), "tingkat_defer_20pct": float(defer[m].mean()),
                         "n_baris": int(m.sum()), "label": LABEL30})
    out = pd.DataFrame(rows)
    glob = out[out.varian == "global"].set_index("kelompok")
    for name in list(variants)[1:]:
        v = out[out.varian == name].set_index("kelompok")
        js[f"aturan_D30_{name}"] = {
            "cakupan_min_kuartil": float(v.loc[["kuartil 1", "kuartil 2", "kuartil 3", "kuartil 4"], "cakupan"].min()),
            "kenaikan_ukuran_himpunan": float(v.loc["semua", "ukuran_himpunan"] - glob.loc["semua", "ukuran_himpunan"])}
        r = js[f"aturan_D30_{name}"]
        r["lolos"] = bool(r["cakupan_min_kuartil"] >= 0.90 and r["kenaikan_ukuran_himpunan"] <= 0.3)
    out.to_csv(TABLES / "E5_mondrian_cv.csv", index=False)
    (TABLES / "E5_mondrian_cv.json").write_text(json.dumps(js, indent=2, default=float))
    print(out.round(4).to_string(), "\n", json.dumps(js, indent=1, default=float), flush=True)


# ------------------------------------------------------------------ D-31
def proxy_validity(o, cal, lab, n_boot):
    f = pd.read_parquet(PROCESSED / "eedi_features_b.parquet",
                        columns=["AnswerId", "UserId", "kc", "seq_pos", "QuestionId", "AnswerValue", "IsCorrect"])
    f = f.sort_values(["UserId", "kc", "seq_pos"], kind="mergesort").reset_index(drop=True)
    cal_users = set(o.UserId[cal].unique())
    wrong_cal = f[f.UserId.isin(cal_users) & (f.IsCorrect == 0)]
    popular = wrong_cal.groupby("QuestionId").AnswerValue.agg(lambda s: s.value_counts().idxmax())
    grp = f.groupby(["UserId", "kc"], sort=False)
    n_wrong = np.zeros(len(f))
    n_pop = np.zeros(len(f))
    for k in (1, 2, 3):
        isc = grp.IsCorrect.shift(-k)
        av = grp.AnswerValue.shift(-k)
        qid = grp.QuestionId.shift(-k)
        pop = qid.map(popular)
        w = (isc == 0) & pop.notna()
        n_wrong += w.to_numpy()
        n_pop += (w & (av == pop)).to_numpy()
    f["n_wrong_fut"], f["n_pop_fut"] = n_wrong, n_pop
    ev = o[~cal & lab & o.e1_row.to_numpy()][["AnswerId", "UserId", "pred4", "b0", "y4"]].merge(
        f[["AnswerId", "n_wrong_fut", "n_pop_fut"]], on="AnswerId", validate="one_to_one")
    ev = ev[ev.n_wrong_fut > 0]
    users = np.sort(ev.UserId.unique())
    uidx = np.searchsorted(users, ev.UserId.to_numpy())
    W = boot_weights(len(users), n_boot)
    rows, boots = [], {}
    for src, col in (("CO-KT (prediksi)", "pred4"), ("B0 aturan v1 (prediksi)", "b0"), ("label masa depan (acuan)", "y4")):
        for k, qn in ((2, "Miskonsepsi"), (3, "Tidak paham")):
            m = (ev[col] == k).to_numpy()
            pu = np.bincount(uidx[m], weights=ev.n_pop_fut.to_numpy()[m], minlength=len(users))
            wu = np.bincount(uidx[m], weights=ev.n_wrong_fut.to_numpy()[m], minlength=len(users))
            share = pu.sum() / wu.sum()
            b = (W @ pu) / (W @ wu)
            boots[(src, qn)] = b
            lo, hi = ci(b)
            rows.append({"sumber": src, "kelompok": qn, "porsi_distraktor_terpopuler": share, "ci_lo": lo, "ci_hi": hi,
                         "n_jawaban_salah_berikutnya": int(wu.sum()), "n_baris": int(m.sum()), "acak": 1 / 3, "label": LABEL31})
        lo, hi = ci(boots[(src, "Miskonsepsi")] - boots[(src, "Tidak paham")])
        rows.append({"sumber": src, "kelompok": "selisih Miskonsepsi - Tidak paham",
                     "porsi_distraktor_terpopuler": rows[-2]["porsi_distraktor_terpopuler"] - rows[-1]["porsi_distraktor_terpopuler"],
                     "ci_lo": lo, "ci_hi": hi, "n_jawaban_salah_berikutnya": np.nan, "n_baris": np.nan, "acak": np.nan, "label": LABEL31})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "D31_proxy_validity_cv.csv", index=False)
    print(out.round(4).to_string(), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args()
    o, Pc, cal, lab = load()
    out = fairness_vs_b0(o, cal, lab, a.n_boot)
    plot(out)
    mondrian(o, Pc, cal, lab)
    proxy_validity(o, cal, lab, a.n_boot)


if __name__ == "__main__":
    main()
