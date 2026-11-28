"""D-33: per-row quality score for MAP-ID (back-translation consistency).

  python scripts/map_id_backtranslation.py [--device mps] [--limit N]
StudentExplanation_id -> English with Helsinki-NLP/opus-mt-id-en (greedy, max 256 tokens); qa_backtranslation_score =
cosine of intfloat/multilingual-e5-base embeddings ("query: " prefix, mean pooling, L2 norm) between the original English
explanation and the back-translation. low_quality = score below the 10th percentile of all rows (no QA labels used).
Validation on the 100 manual QA samples (translation_qa.csv): AUC for tingkat = major vs rest, Spearman vs tingkat
(ok 0, minor 1, major 2), precision/recall of low_quality for major.
Outputs: data/processed/map_id_backtranslation.parquet (git-ignored), reports/tables/E1_map_id_backtranslation_qa.json
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
import torch
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from transformers import AutoModel, AutoTokenizer, MarianMTModel, MarianTokenizer

from remediaide_ml.paths import INTERIM, PROCESSED, TABLES


def translate(texts, device, bs=48):
    name = "Helsinki-NLP/opus-mt-id-en"
    tok = MarianTokenizer.from_pretrained(name)
    model = MarianMTModel.from_pretrained(name).to(device).eval()
    order = np.argsort([len(t) for t in texts])
    out = [None] * len(texts)
    t0 = time.time()
    with torch.no_grad():
        for i in range(0, len(texts), bs):
            idx = order[i:i + bs]
            enc = tok([texts[j] for j in idx], return_tensors="pt", padding=True, truncation=True, max_length=256).to(device)
            gen = model.generate(**enc, num_beams=1, do_sample=False, max_new_tokens=256)
            for j, s in zip(idx, tok.batch_decode(gen, skip_special_tokens=True), strict=True):
                out[j] = s
            if (i // bs) % 50 == 0:
                print(f"translate {i}/{len(texts)} {time.time() - t0:.0f}s", flush=True)
    return out


def embed(texts, device, bs=64):
    name = "intfloat/multilingual-e5-base"
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModel.from_pretrained(name).to(device).eval()
    vecs = []
    with torch.no_grad():
        for i in range(0, len(texts), bs):
            enc = tok(["query: " + t for t in texts[i:i + bs]], return_tensors="pt", padding=True, truncation=True,
                      max_length=256).to(device)
            h = model(**enc).last_hidden_state
            m = enc["attention_mask"].unsqueeze(-1).float()
            v = (h * m).sum(1) / m.sum(1)
            vecs.append(torch.nn.functional.normalize(v, dim=-1).cpu().numpy())
    return np.concatenate(vecs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="mps" if torch.backends.mps.is_available() else "cpu")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    m = pd.read_parquet(INTERIM / "map.parquet")[["row_id", "StudentExplanation"]].merge(
        pd.read_parquet(PROCESSED / "map_id.parquet")[["row_id", "StudentExplanation_id"]], on="row_id")
    if a.limit:
        m = m.head(a.limit)
    en = m.StudentExplanation.fillna("").astype(str).tolist()
    back = translate(m.StudentExplanation_id.fillna("").astype(str).tolist(), a.device)
    e1, e2 = embed(en, a.device), embed(back, a.device)
    m["StudentExplanation_backtranslated_en"] = back
    m["qa_backtranslation_score"] = (e1 * e2).sum(1).round(4)
    thr = float(np.quantile(m.qa_backtranslation_score, 0.10))
    m["low_quality"] = m.qa_backtranslation_score < thr
    m[["row_id", "StudentExplanation_backtranslated_en", "qa_backtranslation_score", "low_quality"]].to_parquet(
        PROCESSED / "map_id_backtranslation.parquet", index=False)
    qa = pd.read_csv(TABLES / "translation_qa.csv").merge(m[["row_id", "qa_backtranslation_score", "low_quality"]], on="row_id")
    major = (qa.tingkat == "major").to_numpy()
    lvl = qa.tingkat.map({"ok": 0, "minor": 1, "major": 2}).to_numpy()
    lq = qa.low_quality.to_numpy()
    rho, pval = spearmanr(qa.qa_backtranslation_score, lvl)
    res = {"label": "D-33; 100 sampel QA manual", "n_rows": int(len(m)), "n_qa": int(len(qa)), "threshold_p10": thr,
           "share_low_quality_all": float(m.low_quality.mean()),
           "auc_score_vs_major": float(roc_auc_score(major, -qa.qa_backtranslation_score)),
           "spearman_score_vs_tingkat": float(rho), "spearman_p": float(pval),
           "low_quality_precision_major": float(major[lq].mean()) if lq.any() else None,
           "low_quality_recall_major": float(lq[major].mean()), "n_low_quality_in_qa": int(lq.sum()),
           "mean_score_by_tingkat": qa.groupby("tingkat").qa_backtranslation_score.mean().round(4).to_dict()}
    TABLES.mkdir(parents=True, exist_ok=True)
    (TABLES / "E1_map_id_backtranslation_qa.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2), flush=True)


if __name__ == "__main__":
    main()
