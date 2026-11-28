"""D-29 / C1: export the production CO-KT ensemble (5 seeds, D-18) to ONNX and check parity with PyTorch.

  python scripts/export_cokt_onnx.py [--n-windows 2000] [--out models/l1_cokt_onnx_v1]
Graph: inputs q, kc, corr, opt, cri, gap (int64 [B, T]) and pad (bool [B, T], True = padding; explicit, as in
bundle.py) -> quad_probs float32 [B, T, 4] = mean over seeds of softmax(head_quad(h)). T is dynamic (<= 200).
Temperature (l1_temperature) is NOT in the graph; the TypeScript L3 applies it (same as CoktL1 + TemperatureProb).
Parity (locked in D-29) on n windows of CV calibration users (calibration_groups; never test):
  fp32: max |dp| <= 1e-4; int8 (dynamic, only if fp32 passes): max |dp| <= 1e-2 and argmax agreement >= 99.5%;
  misgrouping on labelled positions (after temperature) changes <= 0.002.
Two input variants: "eedi" (real question/KC ids) and "serving" (q = kc = 0, as the web app sends unknown items).
Output: <out>/cokt5_fp32.onnx (+ cokt5_int8.onnx if attempted), reports/tables/onnx_parity_cokt.csv.
The ONNX files are Eedi-derived weights (CC BY-NC-ND): never committed (models/ is git-ignored).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from remediaide_ml.data.splits import calibration_groups
from remediaide_ml.l1.cokt import CoktConfig, _model, build_sequences
from remediaide_ml.paths import MODELS, PROCESSED, TABLES
from remediaide_ml.seed import GLOBAL_SEED

KEYS = ("q", "kc", "corr", "opt", "cri", "gap")


class QuadEnsemble(nn.Module):
    def __init__(self, nets):
        super().__init__()
        self.nets = nn.ModuleList(nets)

    @staticmethod
    def _attn(mha, x, blocked):
        """nn.MultiheadAttention (eval) written out with shape-free reshapes so T and B stay dynamic in ONNX."""
        H = mha.num_heads
        D = x.shape[-1]
        Dh = mha.embed_dim // H
        qkv = torch.nn.functional.linear(x, mha.in_proj_weight, mha.in_proj_bias)
        q, k, v = qkv[..., :mha.embed_dim], qkv[..., mha.embed_dim:2 * mha.embed_dim], qkv[..., 2 * mha.embed_dim:]
        q, k, v = (t.unflatten(-1, (H, Dh)).transpose(1, 2) for t in (q, k, v))      # [B, H, T, Dh]
        s = (q * (Dh ** -0.5)) @ k.transpose(-1, -2)                                   # [B, H, T, T]
        s = s.masked_fill(blocked, float("-inf"))
        o = (torch.softmax(s, -1) @ v).transpose(1, 2).flatten(-2)                     # [B, T, D]
        del D
        return mha.out_proj(o)

    @classmethod
    def _quad(cls, net, q, kc, corr, opt, cri, gap, pad):
        T = q.shape[1]
        pos = torch.arange(T, device=q.device)
        x = (net.e_q(q) + net.e_kc(kc) + net.e_corr(corr) + net.e_cri(cri) + net.e_gap(gap) + net.e_pos(pos)[None]
             + net.e_opt(opt))
        causal = torch.triu(torch.ones(T, T, dtype=torch.bool, device=q.device), 1)
        blocked = causal[None, None] | pad[:, None, None, :]
        for layer in net.enc.layers:  # norm_first=True, activation relu, dropout off (eval)
            assert layer.norm_first
            x = x + cls._attn(layer.self_attn, layer.norm1(x), blocked)
            x = x + layer.linear2(torch.relu(layer.linear1(layer.norm2(x))))
        assert net.enc.norm is None
        return torch.softmax(net.head_quad(x), -1)

    def forward(self, q, kc, corr, opt, cri, gap, pad):
        return torch.stack([self._quad(n, q, kc, corr, opt, cri, gap, pad) for n in self.nets]).mean(0)


def load_nets(models_dir: Path):
    nets, cfg, qv, kv = [], None, None, None
    for p in sorted((models_dir / "l1_cokt_v1").glob("cokt_final_seed*.pt")):
        ck = torch.load(p, map_location="cpu", weights_only=False)
        cfg = CoktConfig(**ck["cfg"])
        assert not cfg.no_conf and not cfg.no_option
        net = _model(len(ck["q_vocab"]), len(ck["kc_vocab"]), cfg)
        net.load_state_dict(ck["state_dict"])
        nets.append(net.eval())
        qv, kv = ck["q_vocab"], ck["kc_vocab"]
    return nets, cfg, qv, kv


def torch_forward(nets, b):
    """Reference: the original CoKT.forward (quad head), averaged over seeds, explicit pad (bundle.py)."""
    with torch.no_grad():
        return torch.stack([torch.softmax(n(b)[2], -1) for n in nets]).mean(0).numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-windows", type=int, default=2000)
    ap.add_argument("--out", type=Path, default=MODELS / "l1_cokt_onnx_v1")
    ap.add_argument("--bs", type=int, default=50)
    a = ap.parse_args()
    torch.manual_seed(GLOBAL_SEED)
    torch.backends.mha.set_fastpath_enabled(False)  # fused encoder kernel has no ONNX symbolic; same math
    nets, cfg, qv, kv = load_nets(MODELS)
    T_cal = json.loads((MODELS / "l3_conformal_v1.json").read_text())["l1_temperature"]
    ens = QuadEnsemble(nets).eval()

    # ---- export
    a.out.mkdir(parents=True, exist_ok=True)
    fp32 = a.out / "cokt5_fp32.onnx"
    B, T = 2, 7
    dummy = tuple(torch.randint(0, 2, (B, T)) for _ in KEYS) + (torch.zeros(B, T, dtype=torch.bool),)
    dyn = {k: {0: "batch", 1: "seq"} for k in (*KEYS, "pad")} | {"quad_probs": {0: "batch", 1: "seq"}}
    with torch.no_grad():
        torch.onnx.export(ens, dummy, str(fp32), input_names=[*KEYS, "pad"], output_names=["quad_probs"],
                          dynamic_axes=dyn, opset_version=17, dynamo=False)
    print("exported", fp32, fp32.stat().st_size / 1e6, "MB", flush=True)

    # ---- parity data: CV calibration users only
    cols = ["UserId", "QuestionId", "AnswerId", "kc", "seq_pos", "AnswerValue", "IsCorrect", "cri", "has_conf",
            "hours_since_prev", "fut_quadrant"]
    df = pd.read_parquet(PROCESSED / "eedi_features_b.parquet", columns=cols)
    sp = pd.read_parquet(PROCESSED / "eedi_splits.parquet")
    print("split columns", list(sp.columns), flush=True)
    test_col = "is_test" if "is_test" in sp.columns else None
    if test_col:
        cv_users = sp.loc[~sp[test_col].astype(bool), "UserId"].unique()
    else:
        cv_users = sp.loc[sp["fold"] >= 0, "UserId"].unique()
    cal_users = cv_users[calibration_groups(cv_users)]
    df = df[df.UserId.isin(cal_users)]
    seq = build_sequences(df, qv, kv, max_len=cfg.max_len)
    rng = np.random.default_rng(GLOBAL_SEED)
    idx = np.sort(rng.choice(len(seq["len"]), size=min(a.n_windows, len(seq["len"])), replace=False))
    print("calibration users", len(cal_users), "windows", len(seq["len"]), "used", len(idx), flush=True)

    import onnxruntime as ort

    def run_all(sess, variant):
        P_t, P_o, Y = [], [], []
        for i in range(0, len(idx), a.bs):
            j = idx[i:i + a.bs]
            L = int(seq["len"][j].max())
            arr = {k: seq[k][j, :L].copy() for k in KEYS}
            if variant == "serving":
                arr["q"][:] = 0
                arr["kc"][:] = 0
            pad = np.arange(L)[None, :] >= seq["len"][j][:, None]
            b = {k: torch.as_tensor(v) for k, v in arr.items()} | {"pad": torch.as_tensor(pad)}
            pt = torch_forward(nets, b)
            po = sess.run(["quad_probs"], {**arr, "pad": pad})[0]
            valid = ~pad
            P_t.append(pt[valid])
            P_o.append(po[valid])
            Y.append(seq["quad"][j, :L][valid])
        return np.concatenate(P_t), np.concatenate(P_o), np.concatenate(Y)

    def temp(P):
        Z = np.log(np.clip(P, 1e-12, 1)) / T_cal
        Z = np.exp(Z - Z.max(1, keepdims=True))
        return Z / Z.sum(1, keepdims=True)

    def row(name, variant, Pt, Po, Y, size_mb, sec):
        lab = Y >= 0
        mg_t = float((temp(Pt[lab]).argmax(1) != Y[lab]).mean())
        mg_o = float((temp(Po[lab]).argmax(1) != Y[lab]).mean())
        return {"model": name, "input": variant, "n_windows": len(idx), "n_positions": len(Y),
                "n_labelled": int(lab.sum()), "max_abs_dp": float(np.abs(Pt - Po).max()),
                "mean_abs_dp": float(np.abs(Pt - Po).mean()), "argmax_agree": float((Pt.argmax(1) == Po.argmax(1)).mean()),
                "misgroup_torch": mg_t, "misgroup_onnx": mg_o, "delta_misgroup": mg_o - mg_t, "size_mb": size_mb,
                "sec": round(sec, 1)}

    rows = []
    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    s32 = ort.InferenceSession(str(fp32), so, providers=["CPUExecutionProvider"])
    ok32 = True
    for variant in ("eedi", "serving"):
        t0 = time.time()
        Pt, Po, Y = run_all(s32, variant)
        r = row("fp32", variant, Pt, Po, Y, fp32.stat().st_size / 1e6, time.time() - t0)
        r["lolos"] = bool(r["max_abs_dp"] <= 1e-4 and abs(r["delta_misgroup"]) <= 0.002)
        ok32 &= r["lolos"]
        rows.append(r)
        print(r, flush=True)
    if ok32:
        from onnxruntime.quantization import QuantType, quantize_dynamic

        i8 = a.out / "cokt5_int8.onnx"
        quantize_dynamic(str(fp32), str(i8), weight_type=QuantType.QInt8)
        s8 = ort.InferenceSession(str(i8), so, providers=["CPUExecutionProvider"])
        for variant in ("eedi", "serving"):
            t0 = time.time()
            Pt, Po, Y = run_all(s8, variant)
            r = row("int8", variant, Pt, Po, Y, i8.stat().st_size / 1e6, time.time() - t0)
            r["lolos"] = bool(r["max_abs_dp"] <= 1e-2 and r["argmax_agree"] >= 0.995 and abs(r["delta_misgroup"]) <= 0.002)
            rows.append(r)
            print(r, flush=True)
    out = pd.DataFrame(rows)
    out["label"] = "D-29 paritas; siswa kalibrasi CV, bukan test"
    TABLES.mkdir(parents=True, exist_ok=True)
    out.to_csv(TABLES / "onnx_parity_cokt.csv", index=False)
    print(out.to_string(), flush=True)


if __name__ == "__main__":
    main()
