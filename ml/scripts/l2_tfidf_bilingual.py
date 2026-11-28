"""D-29b: light bilingual Layer 2 for the edge path — TF-IDF (word 1-2 + char_wb 3-5) + multinomial LR trained on MAP
English rows + their Indonesian machine translations (MAP-ID), int8-quantised weights.

  python scripts/l2_tfidf_bilingual.py [--jobs 4] [--skip-pq]
Protocol (locked in D-29b before running):
* dev  = fold_random 0 (same validation rows as E4): grid C in {3, 10} x char max_features in {30k, 60k}; pick the
         config with the highest mean MAP@3 over EN and ID input.
* eval = fold_random 1-4 (never used for selection): bilingual vs English-only TF-IDF with the chosen config,
         paired row bootstrap (1000x) of the difference, EN and ID input.
* category3 leave-questions-out (fold_question, 5 folds) for the chosen config, EN and ID input.
* production = refit on all rows; temperature fitted on the dev (fold 0) predictions of the chosen config.
All metrics use the int8-dequantised weights (what the TypeScript port runs).
Outputs: reports/tables/L2_tfidf_bilingual_cv.csv, L2_tfidf_bilingual_grid_dev.csv, L2_tfidf_bilingual_pq_cv.csv,
         models/l2_tfidf_bi_v1.json.gz (+ parity fixture models/l2_tfidf_bi_parity.json).
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import time

import numpy as np
import pandas as pd
import scipy.sparse as sp
from joblib import Parallel, delayed
from scipy.optimize import minimize_scalar
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from remediaide_ml.data.map import build_candidates
from remediaide_ml.eval import metrics as M
from remediaide_ml.l2.tfidf import build_text, candidate_mask
from remediaide_ml.paths import INTERIM, MODELS, PROCESSED, TABLES
from remediaide_ml.seed import GLOBAL_SEED

CAT3 = ["Correct", "Misconception", "Neither"]
ID_COLS = ("QuestionText_id", "MC_Answer_id", "StudentExplanation_id")
LABEL = "pasca-segel, CV (D-29b)"
WORD_MAX = 20_000
GRID = [(3.0, 30_000), (3.0, 60_000), (10.0, 30_000), (10.0, 60_000)]


class EdgeTfidf:
    def __init__(self, C: float, char_max: int):
        self.word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, lowercase=True,
                                    max_features=WORD_MAX, dtype=np.float64)
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True,
                                    lowercase=True, max_features=char_max, dtype=np.float64)
        self.clf = LogisticRegression(C=C, max_iter=2000, random_state=GLOBAL_SEED)
        self.C, self.char_max = C, char_max

    def x(self, text, fit=False):
        if fit:
            return sp.hstack([self.word.fit_transform(text), self.char.fit_transform(text)]).tocsr()
        return sp.hstack([self.word.transform(text), self.char.transform(text)]).tocsr()

    def fit(self, text, y):
        self.clf.fit(self.x(text, True), np.asarray(y))
        self.classes_ = self.clf.classes_
        W = self.clf.coef_                                    # (K, F)
        self.scale = np.abs(W).max(1) / 127.0
        self.scale[self.scale == 0] = 1.0
        self.Wq = np.clip(np.round(W / self.scale[:, None]), -127, 127).astype(np.int8)
        self.b = self.clf.intercept_.astype(np.float64)
        return self

    def logits(self, text):
        X = self.x(text)
        return np.asarray(X @ (self.Wq.astype(np.float64) * self.scale[:, None]).T) + self.b


def softmax_masked(L, mask, T=1.0):
    L = np.where(mask, L / T, -np.inf)
    P = np.exp(L - L.max(1, keepdims=True))
    return P / P.sum(1, keepdims=True)


def texts(df, lang):
    return build_text(df, "en") if lang == "en" else build_text(df, "id", cols=ID_COLS)


def train_text(df, bilingual):
    t = texts(df, "en")
    y = df.target.to_numpy()
    if bilingual:
        t = pd.concat([t, texts(df, "id")], ignore_index=True)
        y = np.concatenate([y, y])
    return t.reset_index(drop=True), y


def rr_rows(model, va, cands):
    out = {}
    mask = candidate_mask(va, model.classes_, cands)
    for lang in ("en", "id"):
        P = softmax_masked(model.logits(texts(va, lang)), mask)
        top3 = M.topk_from_proba(P, model.classes_, 3)
        out[lang] = np.array([M.map_at_k([t], [p]) for t, p in zip(va.target, top3, strict=True)])
    return out


def fit_eval(m, fold_col, k, C, cmax, bilingual):
    tr, va = m[m[fold_col] != k], m[m[fold_col] == k].reset_index(drop=True)
    t0 = time.time()
    mod = EdgeTfidf(C, cmax).fit(*train_text(tr, bilingual))
    res = {"fold": k, "C": C, "char_max": cmax, "bilingual": bilingual, "sec": round(time.time() - t0)}
    if fold_col == "fold_random":
        res["rr"] = rr_rows(mod, va, build_candidates(tr))
        res["row_id"] = va.row_id.to_numpy()
    else:  # leave-questions-out: candidates unknown for unseen questions -> all classes, category3 from summed probs
        cat = np.array([c.split(":")[0].split("_", 1)[1] for c in mod.classes_])
        res["f1"] = {}
        for lang in ("en", "id"):
            P = softmax_masked(mod.logits(texts(va, lang)), np.ones((len(va), len(cat)), bool))
            pred = np.array(CAT3)[np.column_stack([P[:, cat == c].sum(1) for c in CAT3]).argmax(1)]
            res["f1"][lang] = M.macro_f1(va.category3, pred, labels=CAT3)
    return res, mod


def boot_diff(a, b, n=1000, seed=GLOBAL_SEED):
    rng = np.random.default_rng(seed)
    d = [a[i].mean() - b[i].mean() for i in (rng.integers(0, len(a), len(a)) for _ in range(n))]
    return float(np.quantile(d, .025)), float(np.quantile(d, .975))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--skip-pq", action="store_true")
    ap.add_argument("--export-only", action="store_true",
                    help="skip the CV parts; config from L2_tfidf_bilingual_grid_dev.csv; refit dev model for T + production")
    a = ap.parse_args()
    m = pd.read_parquet(INTERIM / "map.parquet")
    m = m.merge(pd.read_parquet(PROCESSED / "map_splits.parquet")[["row_id", "fold_random", "fold_question"]], on="row_id")
    m = m.merge(pd.read_parquet(PROCESSED / "map_id.parquet")[["row_id", *ID_COLS]], on="row_id")
    for c in ID_COLS:
        m[c] = m[c].fillna("").astype(str)

    if a.export_only:
        grid = pd.read_csv(TABLES / "L2_tfidf_bilingual_grid_dev.csv")
        C, cmax = GRID[int(grid.map3_mean.idxmax())]
        (_, dev_model), prod = Parallel(n_jobs=2)([delayed(fit_eval)(m, "fold_random", 0, C, cmax, True),
                                                   delayed(lambda: EdgeTfidf(C, cmax).fit(*train_text(m, True)))()])
        return export(m, C, cmax, dev_model, prod)

    # ---- dev grid on fold 0
    print("dev grid", flush=True)
    dev = Parallel(n_jobs=a.jobs)(delayed(fit_eval)(m, "fold_random", 0, C, cm, True) for C, cm in GRID)
    grid = pd.DataFrame([{"C": r["C"], "char_max": r["char_max"], "map3_en": r["rr"]["en"].mean(),
                          "map3_id": r["rr"]["id"].mean(), "sec": r["sec"]} for r, _ in dev])
    grid["map3_mean"] = (grid.map3_en + grid.map3_id) / 2
    grid["label"] = LABEL + "; dev fold 0, dipakai memilih"
    TABLES.mkdir(parents=True, exist_ok=True)
    grid.to_csv(TABLES / "L2_tfidf_bilingual_grid_dev.csv", index=False)
    best = int(grid.map3_mean.idxmax())
    C, cmax = GRID[best]
    dev_model = dev[best][1]
    print(grid.to_string(), "\nchosen", C, cmax, flush=True)

    # ---- English-only reference on fold 0 (same config), comparable with E4
    en0, _ = fit_eval(m, "fold_random", 0, C, cmax, False)

    # ---- clean eval folds 1-4, bilingual vs EN-only
    jobs = [(k, bi) for k in (1, 2, 3, 4) for bi in (True, False)]
    ev = Parallel(n_jobs=a.jobs)(delayed(fit_eval)(m, "fold_random", k, C, cmax, bi) for k, bi in jobs)
    rr = {(bi, lang): np.concatenate([r["rr"][lang] for r, _ in ev if r["bilingual"] == bi])
          for bi in (True, False) for lang in ("en", "id")}
    rows = []
    for lang in ("en", "id"):
        lo, hi = boot_diff(rr[(True, lang)], rr[(False, lang)])
        rows.append({"bagian": "eval fold 1-4 (bersih)", "input": lang.upper(), "metric": "MAP@3",
                     "bilingual": rr[(True, lang)].mean(), "en_only": rr[(False, lang)].mean(),
                     "selisih_bi_minus_en": rr[(True, lang)].mean() - rr[(False, lang)].mean(), "ci_lo": lo, "ci_hi": hi,
                     "n": len(rr[(True, lang)])})
        b0, e0 = dev[best][0]["rr"][lang], en0["rr"][lang]
        lo, hi = boot_diff(b0, e0)
        rows.append({"bagian": "dev fold 0 (dipakai memilih; sebanding E4)", "input": lang.upper(), "metric": "MAP@3",
                     "bilingual": b0.mean(), "en_only": e0.mean(), "selisih_bi_minus_en": b0.mean() - e0.mean(),
                     "ci_lo": lo, "ci_hi": hi, "n": len(b0)})
    cv = pd.DataFrame(rows)
    cv["C"], cv["char_max"], cv["word_max"], cv["label"] = C, cmax, WORD_MAX, LABEL
    cv.to_csv(TABLES / "L2_tfidf_bilingual_cv.csv", index=False)
    print(cv.to_string(), flush=True)

    # ---- per-question category3
    if not a.skip_pq:
        pq = Parallel(n_jobs=a.jobs)(delayed(fit_eval)(m, "fold_question", k, C, cmax, bi)
                                     for k in sorted(m.fold_question.unique()) for bi in (True, False))
        rows = []
        for bi in (True, False):
            for lang in ("en", "id"):
                f = [r["f1"][lang] for r, _ in pq if r["bilingual"] == bi]
                rows.append({"model": "bilingual" if bi else "en_only", "input": lang.upper(),
                             "macro_f1_cat3_mean_folds": float(np.mean(f)), "min_fold": float(np.min(f)),
                             "max_fold": float(np.max(f)), "n_folds": len(f), "label": LABEL + "; fold_question"})
        pd.DataFrame(rows).to_csv(TABLES / "L2_tfidf_bilingual_pq_cv.csv", index=False)
        print(pd.DataFrame(rows).to_string(), flush=True)

    prod = EdgeTfidf(C, cmax).fit(*train_text(m, True))
    export(m, C, cmax, dev_model, prod)


def export(m, C, cmax, dev_model, prod):
    # ---- temperature on dev predictions of the chosen dev model (EN + ID rows); rows whose true label is not a candidate
    #      of the training fold are left out (their NLL is infinite for every T)
    tr0, va0 = m[m.fold_random != 0], m[m.fold_random == 0].reset_index(drop=True)
    mask0 = candidate_mask(va0, dev_model.classes_, build_candidates(tr0))
    yidx = np.searchsorted(dev_model.classes_, va0.target.to_numpy())
    keep = mask0[np.arange(len(va0)), yidx]
    print("temperature rows", int(keep.sum()), "of", len(keep), flush=True)
    yidx = yidx[keep]
    Ls = [np.where(mask0, dev_model.logits(texts(va0, lang)), -np.inf)[keep] for lang in ("en", "id")]

    def nll(T):
        tot = 0.0
        for L in Ls:
            Z = L / T
            Z = Z - Z.max(1, keepdims=True)
            lp = Z - np.log(np.exp(Z).sum(1, keepdims=True))
            tot -= lp[np.arange(len(lp)), yidx].mean()
        return tot
    T = float(minimize_scalar(nll, bounds=(0.05, 10), method="bounded").x)
    print("temperature", T, flush=True)
    assert 0.06 < T < 9.9, "temperature hit the search bound"

    # ---- production model on all rows + export
    cands = build_candidates(m)

    def vocab(v):
        terms = [None] * len(v.vocabulary_)
        for t, i in v.vocabulary_.items():
            terms[i] = t
        return {"terms": terms, "idf": np.round(v.idf_, 6).tolist()}
    art = {"format": "rmd2-l2-tfidf-bi/1", "label": LABEL, "classes": prod.classes_.tolist(),
           "word": vocab(prod.word) | {"ngram": [1, 2], "token_pattern": r"(?u)\b\w\w+\b"},
           "char": vocab(prod.char) | {"ngram": [3, 5], "analyzer": "char_wb"},
           "n_features": int(prod.Wq.shape[1]), "W_int8_b64": base64.b64encode(prod.Wq.tobytes()).decode(),
           "scale": prod.scale.tolist(), "bias": prod.b.tolist(), "temperature": T, "candidates": cands,
           "config": {"C": C, "char_max": cmax, "word_max": WORD_MAX}, "hidden_misconception": "disabled (D-29b)"}
    raw = json.dumps(art, separators=(",", ":")).encode()
    MODELS.mkdir(parents=True, exist_ok=True)
    (MODELS / "l2_tfidf_bi_v1.json.gz").write_bytes(gzip.compress(raw, 9, mtime=0))
    print("export MB raw", len(raw) / 1e6, "gz", (MODELS / "l2_tfidf_bi_v1.json.gz").stat().st_size / 1e6, flush=True)

    # ---- parity fixture: 250 EN + 250 ID sentences from fold 0
    rng = np.random.default_rng(GLOBAL_SEED)
    s = va0.iloc[rng.choice(len(va0), 250, replace=False)].reset_index(drop=True)
    fx = []
    for lang in ("en", "id"):
        t = texts(s, lang)
        P = softmax_masked(prod.logits(t), candidate_mask(s, prod.classes_, cands), T)
        for i in range(len(s)):
            o = np.argsort(-P[i], kind="stable")[:3]
            fx.append({"text": t.iloc[i], "question_id": str(s.QuestionId.iloc[i]), "prefix": s.prefix.iloc[i],
                       "top3": prod.classes_[o].tolist(), "p_top3": np.round(P[i, o], 6).tolist()})
    (MODELS / "l2_tfidf_bi_parity.json").write_text(json.dumps(fx, ensure_ascii=False))
    print("done", flush=True)


if __name__ == "__main__":
    main()
