"""D-35: analyse the teacher judgement study. Rules locked in docs/cac/DECISIONS.md (D-35) before any answer came in.

  python scripts/guru_study_analyze.py --responses <Google Form CSV export>

Reads data/processed/guru_study/key.csv (from guru_study_build.py). For every teacher and pooled:
  agreement (share of identical labels) and Cohen's kappa between the teacher and (a) the v1 rule (B0), (b) RemediAide
  (CO-KT, calibration-student temperature), (c) the future-quadrant label (reference only);
  answers "Perlu saya lihat lebih lanjut" (X) are excluded from (a)-(c) and reported separately, together with how many
  of them the model also deferred.
  Inter-teacher agreement = mean pairwise Cohen's kappa (needs >= 2 teachers).
  CI: bootstrap over cases x teachers (1000x) for agreement(model) - agreement(B0).
Outputs (aggregate only, no Eedi rows -> safe to commit): reports/tables/E10_guru_study.csv, E10_guru_study.json,
reports/figures/E10_guru_study.png. Label: "studi awal guru, D-35, data CV (bukan test)".
"""

from __future__ import annotations

import argparse
import json
import re
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from remediaide_ml.paths import FIGURES, PROCESSED, TABLES
from remediaide_ml.seed import GLOBAL_SEED

LABEL = "studi awal guru, D-35, data CV (bukan test)"
CODE = {"Paham": "P", "Tebakan beruntung": "L", "Miskonsepsi": "M", "Tidak paham": "T", "Perlu saya lihat": "X"}
CLASSES = list("PLMT")


def to_code(v) -> str:
    if not isinstance(v, str):
        return ""
    for k, c in CODE.items():
        if v.strip().startswith(k):
            return c
    return ""


def kappa(a, b) -> float:
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0:
        return float("nan")
    po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in CLASSES)
    return float("nan") if pe >= 1 else (po - pe) / (1 - pe)


def long_table(responses: Path, key: pd.DataFrame) -> pd.DataFrame:
    r = pd.read_csv(responses)
    cols = {c: m.group(1) for c in r.columns if (m := re.match(r"^\s*Kasus (\d{2})\b", str(c)))}
    if len(cols) != len(key):
        raise SystemExit(f"{len(cols)} kolom kasus di CSV, {len(key)} di key.csv: cek ekspor Form")
    r = r.reset_index(names="guru")
    long = r.melt(id_vars=["guru"], value_vars=list(cols), var_name="col", value_name="jawaban")
    long["case_id"] = long.col.map(cols)
    long["guru_label"] = long.jawaban.map(to_code)
    long = long[long.guru_label != ""].merge(key, on="case_id", how="left", validate="many_to_one")
    return long


def summarise(long: pd.DataFrame) -> dict:
    d = long[long.guru_label != "X"]
    out = {
        "n_guru": int(long.guru.nunique()), "n_kasus": int(long.case_id.nunique()), "n_jawaban": int(len(long)),
        "porsi_perlu_dilihat": float(np.mean(long.guru_label == "X")),
        "perlu_dilihat_juga_ditunda_model": float(long[long.guru_label == "X"].model_defer.mean())
        if (long.guru_label == "X").any() else float("nan"),
        "ditunda_model_di_kasus_lain": float(long[long.guru_label != "X"].model_defer.mean()),
    }
    for ref in ("b0", "model", "future"):
        out[f"setuju_{ref}"] = float(np.mean(d.guru_label == d[ref]))
        out[f"kappa_{ref}"] = kappa(d.guru_label, d[ref])
    # model on the cases it did NOT defer (what the teacher would not have to check)
    nd = d[~d.model_defer.astype(bool)]
    out["setuju_model_tanpa_kasus_ditunda"] = float(np.mean(nd.guru_label == nd.model)) if len(nd) else float("nan")
    out["setuju_b0_kasus_yang_sama"] = float(np.mean(nd.guru_label == nd.b0)) if len(nd) else float("nan")
    wide = long.pivot_table(index="case_id", columns="guru", values="guru_label", aggfunc="first")
    pk = []
    for g1, g2 in combinations(wide.columns, 2):
        m = wide[g1].isin(CLASSES) & wide[g2].isin(CLASSES)
        if m.sum() >= 5:
            pk.append(kappa(wide.loc[m, g1], wide.loc[m, g2]))
    out["kappa_antar_guru"] = float(np.mean(pk)) if pk else float("nan")
    return out


def bootstrap(long: pd.DataFrame, n_boot: int) -> tuple[float, float]:
    d = long[long.guru_label != "X"]
    cases, gurus = d.case_id.unique(), d.guru.unique()
    rng = np.random.default_rng(GLOBAL_SEED + 35)
    diffs = []
    for _ in range(n_boot):
        cs = rng.choice(cases, len(cases))
        gs = rng.choice(gurus, len(gurus))
        b = pd.concat([d[(d.case_id == c)] for c in cs])
        b = pd.concat([b[b.guru == g] for g in gs])
        if len(b):
            diffs.append(np.mean(b.guru_label == b.model) - np.mean(b.guru_label == b.b0))
    return float(np.quantile(diffs, .025)), float(np.quantile(diffs, .975))


def plot(s: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
    names = ["Aturan CRI v1", "RemediAide 2.0"]
    vals = [s["setuju_b0"] * 100, s["setuju_model"] * 100]
    bars = ax.bar(names, vals, color=["#9AA8C2", "#1F5FE0"], width=0.55)
    for b, v in zip(bars, vals, strict=True):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%", ha="center", fontsize=16, fontweight="bold")
    ax.set_ylim(0, 100)
    ax.set_ylabel("keputusan sama dengan guru (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"Seberapa sering keputusan sama dengan penilaian guru ({s['n_guru']} guru × {s['n_kasus']} kasus)", fontsize=11)
    fig.text(0.01, 0.01, LABEL, fontsize=8, color="#6B7690")
    fig.tight_layout()
    fig.savefig(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--responses", type=Path, required=True)
    ap.add_argument("--key", type=Path, default=PROCESSED / "guru_study" / "key.csv")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--tables", type=Path, default=TABLES)
    ap.add_argument("--figures", type=Path, default=FIGURES)
    a = ap.parse_args()
    key = pd.read_csv(a.key, dtype={"case_id": str}).fillna({"b0": "", "future": ""})
    long = long_table(a.responses, key)
    s = summarise(long)
    s["ci_selisih_setuju_model_minus_b0"] = bootstrap(long, a.n_boot)
    s["label"] = LABEL
    per_guru = []
    for g, d in long.groupby("guru"):
        dd = d[d.guru_label != "X"]
        per_guru.append({"guru": int(g), "n": len(dd), "setuju_b0": float(np.mean(dd.guru_label == dd.b0)),
                         "setuju_model": float(np.mean(dd.guru_label == dd.model)), "kappa_b0": kappa(dd.guru_label, dd.b0),
                         "kappa_model": kappa(dd.guru_label, dd.model), "porsi_perlu_dilihat": float(np.mean(d.guru_label == "X")),
                         "label": LABEL})
    a.tables.mkdir(parents=True, exist_ok=True)
    a.figures.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(per_guru).to_csv(a.tables / "E10_guru_study.csv", index=False)
    (a.tables / "E10_guru_study.json").write_text(json.dumps(s, indent=1, ensure_ascii=False))
    plot(s, a.figures / "E10_guru_study.png")
    print(json.dumps(s, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
