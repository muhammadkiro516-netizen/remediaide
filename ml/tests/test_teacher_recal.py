"""D-36 rule (teacher corrections -> L3 parameters) on toy data; no Eedi data needed."""

import importlib.util

import numpy as np
import pandas as pd

from remediaide_ml.paths import ML_ROOT

_s = importlib.util.spec_from_file_location("recal", ML_ROOT / "scripts" / "teacher_correction_recal.py")
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)


def toy(n, teacher_fn, seed=0):
    rng = np.random.default_rng(seed)
    P = rng.dirichlet([2, 1, 2, 1.5], n)
    t = teacher_fn(P, rng)
    return pd.DataFrame({"teacher": "g", "teacher_label": [R.QUAD[i] for i in t],
                         "model_label": [R.QUAD[i] for i in P.argmax(1)], "model_conf": P.max(1),
                         "deferred": False, **{f"p_{q}": P[:, i] for i, q in enumerate(R.QUAD)}})


def test_label_codes():
    assert [R.code(x) for x in ("MISKONSEPSI", "Paham", "tebakan beruntung", "T", "Perlu saya lihat", None)] == \
        ["M", "P", "L", "T", "", ""]


def test_small_n_is_descriptive_only():
    c = toy(29, lambda P, r: P.argmax(1))
    r = R.derive(c, 0.5)
    assert r["diubah"] is False and r["w_baru"] == 1.0 and r["tau_baru"] == 0.5


def test_teachers_who_prefer_misconception_raise_w_with_shrinkage():
    # teachers say M whenever p_M is close to the max -> w_hat > 1, then shrunk toward 1 by N/(N+60)
    c = toy(300, lambda P, r: np.where(P[:, 2] >= 0.8 * P.max(1), 2, P.argmax(1)))
    r = R.derive(c, 0.5)
    assert r["diubah"] and r["w_hat"] > 1.0
    lam = 300 / 360
    assert abs(r["w_baru"] - round((1 + lam * (r["w_hat"] - 1)) * 20) / 20) < 1e-9
    assert 1.0 < r["w_baru"] <= r["w_hat"]


def test_perfect_agreement_keeps_w_and_moves_tau_only_by_rule():
    c = toy(100, lambda P, r: P.argmax(1))
    r = R.derive(c, 0.5)
    assert r["w_baru"] == 1.0  # ties -> smallest w
    assert min(R.TAU_GRID) <= r["tau_hat"] <= max(R.TAU_GRID)
    assert abs(r["tau_baru"] - (0.5 + 100 / 160 * (r["tau_hat"] - 0.5))) < 1e-9


def test_without_class_probabilities_w_is_not_estimated():
    c = toy(80, lambda P, r: P.argmax(1)).drop(columns=[f"p_{q}" for q in R.QUAD])
    r = R.derive(c, 0.5)
    assert r["punya_peluang_per_kelas"] is False and r["w_baru"] == 1.0
