"""D-29: Python reference outputs for the TypeScript edge pipeline (parity tests in src/lib/ml/__tests__/edge.parity.test.ts).

  python scripts/edge_ts_fixture.py
Synthetic class session (no real student data): 8 students x the 15 pilot items (docs/cac/pilot/instrument_map_id.json,
Indonesian text), deterministic random answers/CRI/timing; Indonesian reasons on the 5 key items sampled from MAP-ID
fold-0 rows of the same MAP question (MIT). Computed with the real Python code paths:
  inputs   : diagnose._frame -> add_history_features -> bundle._session_frame -> cokt.build_sequences (q = kc = 0)
  L1       : CO-KT PyTorch ensemble (bundle.CoktL1, calibrated)  +  ONNX int8 seed-mean probs (onnxruntime)
  L2       : bilingual TF-IDF (dequantised int8, models/l2_tfidf_bi_v1.json.gz) on the Indonesian template
  L3       : naive_bayes_fusion + LAC set + doubt defer with l3_conformal_v1.json
The fixture holds only inputs and outputs (no weights).
Output: ../src/lib/ml/__tests__/fixtures/edge_parity.json
"""

from __future__ import annotations

import base64
import gzip
import json

import numpy as np
import pandas as pd

from remediaide_ml.bundle import CoktL1, _session_frame
from remediaide_ml.diagnose import _frame
from remediaide_ml.features.history import add_history_features
from remediaide_ml.l1.cokt import build_sequences
from remediaide_ml.l3.fusion import naive_bayes_fusion
from remediaide_ml.paths import INTERIM, ML_ROOT, MODELS, PROCESSED

QUAD_STATUS = ["PAHAM_KONSEP", "LUCKY_GUESS", "MISKONSEPSI", "TIDAK_PAHAM"]
OUT = ML_ROOT.parent / "src/lib/ml/__tests__/fixtures/edge_parity.json"


def l2_predict(art, W, texts, qids, correct):
    import sklearn  # noqa: F401  (only for parity of the vectorizer below)
    from sklearn.feature_extraction.text import TfidfVectorizer

    def vec(block, analyzer, ngram):
        v = TfidfVectorizer(analyzer=analyzer, ngram_range=tuple(ngram), sublinear_tf=True, lowercase=True)
        v.vocabulary_ = {t: i for i, t in enumerate(block["terms"])}
        v.idf_ = np.array(block["idf"])
        return v
    vw, vc = vec(art["word"], "word", art["word"]["ngram"]), vec(art["char"], "char_wb", art["char"]["ngram"])
    import scipy.sparse as sp
    X = sp.hstack([vw.transform(texts), vc.transform(texts)]).tocsr()
    L = np.asarray(X @ (W * np.array(art["scale"])[:, None]).T) + np.array(art["bias"])
    classes = np.array(art["classes"])
    out = []
    for i in range(len(texts)):
        allowed = art["candidates"].get(f"{qids[i]}|{'True' if correct[i] else 'False'}")
        ok = np.array([c in allowed for c in classes]) if allowed else np.ones(len(classes), bool)
        z = np.where(ok, L[i] / art["temperature"], -np.inf)
        p = np.exp(z - z.max())
        p /= p.sum()
        cat = np.array([c.split(":")[0].split("_", 1)[1] for c in classes])
        cat3 = [float(p[cat == c].sum()) for c in ("Correct", "Misconception", "Neither")]
        top = int(np.argsort(-p, kind="stable")[0])
        out.append({"cat3": cat3, "top_class": classes[top], "prob": float(p[top])})
    return out


def main():
    rng = np.random.default_rng(20261118)
    inst = json.loads((ML_ROOT.parent / "docs/cac/pilot/instrument_map_id.json").read_text())["items"]
    key = {31774, 32829, 31777, 76870, 33472}
    m = pd.read_parquet(INTERIM / "map.parquet").merge(pd.read_parquet(PROCESSED / "map_id.parquet"), on="row_id")
    sp_ = pd.read_parquet(PROCESSED / "map_splits.parquet")
    m = m.merge(sp_[["row_id", "fold_random"]], on="row_id")
    m = m[m.fold_random == 0]
    items, responses = [], []
    for it in inst:
        items.append({"question_id": f"q{it['order']:02d}", "kc_id": f"q{it['order']:02d}",
                      "correct_option": next(o["key"] for o in it["options"] if o["is_correct"]),
                      "map_question_id": it["map_question_id"], "question_text": it["stem_id"]})
    t0 = pd.Timestamp("2026-11-28T03:00:00Z")
    for s in range(8):
        t = t0 + pd.Timedelta(minutes=int(rng.integers(0, 5)))
        for it, item in zip(inst, items, strict=True):
            opt = it["options"][int(rng.integers(0, len(it["options"])))]
            expl = ""
            if it["map_question_id"] in key:
                pool = m[(m.QuestionId == it["map_question_id"]) & (m.is_correct_answer == bool(opt["is_correct"]))]
                if len(pool):
                    expl = str(pool.StudentExplanation_id.iloc[int(rng.integers(0, len(pool)))])
            t = t + pd.Timedelta(seconds=int(rng.integers(5, 400)))
            responses.append({"student_key": f"s{s:02d}{'abcdef'[s % 6]}", "question_id": item["question_id"],
                              "chosen_option": opt["key"], "chosen_option_text": opt["text_id"],
                              "is_correct": bool(opt["is_correct"]), "cri": int(rng.integers(0, 6)),
                              "response_time_ms": int(rng.integers(2000, 90000)), "tau_min_ms": 6000,
                              "explanation": expl, "answered_at": t.isoformat().replace("+00:00", "Z")})
    payload = {"session_id": "fixture", "items": items, "responses": responses}

    # ---- L1 inputs + PyTorch reference (production class, calibrated)
    df = _frame(payload)
    f = add_history_features(df)
    d = _session_frame(f)
    d["QuestionId"] = pd.to_numeric(d["QuestionId"], errors="coerce")
    l1 = CoktL1(MODELS)
    seq = build_sequences(d, l1.qv, l1.kv, max_len=l1.cfg.max_len)
    p1 = l1.predict_quadrant(f)  # calibrated (TemperatureProb)
    # ONNX int8 seed-mean (uncalibrated), the exact model the web runs
    import onnxruntime as ort
    sess = ort.InferenceSession(str(MODELS / "l1_cokt_onnx_v1" / "cokt5_int8.onnx"), providers=["CPUExecutionProvider"])
    onnx_raw = {}
    for w in range(len(seq["len"])):
        n = int(seq["len"][w])
        feeds = {k: seq[k][w:w + 1, :n] for k in ("q", "kc", "corr", "opt", "cri", "gap")}
        feeds["pad"] = np.zeros((1, n), bool)
        pr = sess.run(["quad_probs"], feeds)[0][0]
        for j in range(n):
            onnx_raw[int(seq["aid"][w, j])] = pr[j].tolist()
    torch_raw = {}
    # uncalibrated torch probs for the TS temperature check: invert nothing, recompute via predict_quadrant pieces
    import torch

    from remediaide_ml.l1.cokt import predict
    seq["pad"] = np.arange(l1.cfg.max_len)[None, :] >= seq["len"][:, None]
    P = []
    for net in l1.nets:
        pr = predict(net, seq, np.arange(len(seq["len"])), l1.cfg, torch.device("cpu")).dropna(subset=["pq_P"])
        P.append(pr.groupby("AnswerId")[["pq_P", "pq_L", "pq_M", "pq_T"]].first())
    Pm = sum(P) / len(P)
    for aid, row in Pm.iterrows():
        torch_raw[int(aid)] = row.to_numpy(float).tolist()

    # ---- L2 (bilingual, dequantised) on the Indonesian template
    art = json.loads(gzip.decompress((MODELS / "l2_tfidf_bi_v1.json.gz").read_bytes()))
    W = np.frombuffer(base64.b64decode(art["W_int8_b64"]), dtype=np.int8).reshape(len(art["classes"]), -1).astype(float)
    use = (f["explanation"].str.len() > 0).to_numpy()
    ok = np.where(f["IsCorrect"].astype(bool), "benar", "salah")
    texts = ("Soal: " + f["question_text"] + " [SEP] Jawaban: " + f["chosen_option_text"] + " (" + ok + ") [SEP] Alasan: "
             + f["explanation"]).to_numpy()
    l2 = l2_predict(art, W, list(texts[use]), list(f["map_question_id"].astype(int).astype(str)[use]),
                    list(f["IsCorrect"].astype(bool)[use]))
    p2 = np.full((len(f), 3), np.nan)
    p2[use] = np.array([o["cat3"] for o in l2])

    # ---- L3 (python) on the calibrated torch p1
    conf = json.loads((MODELS / "l3_conformal_v1.json").read_text())
    fused = naive_bayes_fusion(p1, p2, conf["mastery_prior"])
    pred_set = fused >= 1 - conf["l1_lac_qhat"]
    pred_set[np.arange(len(f)), fused.argmax(1)] = True
    defer = (1 - fused.max(1)) >= conf["l1_doubt_threshold"]

    rows = []
    l2_iter = iter(l2)
    for i in range(len(f)):
        aid = int(f.AnswerId.iloc[i])
        o = next(l2_iter) if use[i] else None
        rows.append({"answer_index": aid, "student_key": f.UserId.iloc[i], "question_id": f.QuestionId.iloc[i],
                     "p1_torch_raw": torch_raw[aid], "p1_onnx_int8_raw": onnx_raw[aid], "p1_calibrated": p1[i].tolist(),
                     "l2": o, "fused": fused[i].tolist(),
                     "prediction_set": [QUAD_STATUS[j] for j in range(4) if pred_set[i, j]],
                     "quadrant": QUAD_STATUS[int(fused[i].argmax())], "defer": bool(defer[i])})
    inputs = []
    for w in range(len(seq["len"])):
        n = int(seq["len"][w])
        inputs.append({"student_key": str(seq["user"][w]), **{k: seq[k][w, :n].tolist() for k in ("corr", "opt", "cri", "gap")}})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": "ml/scripts/edge_ts_fixture.py (D-29)", "payload": payload, "inputs": inputs,
                               "rows": rows}, ensure_ascii=False, indent=0))
    print("wrote", OUT, len(rows), "rows,", int(use.sum()), "with reasons; defer", int(defer.sum()))


if __name__ == "__main__":
    main()
