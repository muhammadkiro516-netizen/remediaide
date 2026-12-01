"""D-37 lookup: a question is never its own neighbour and neighbours come only from other GroupKFold folds."""

import importlib.util

import numpy as np
import pytest

pytest.importorskip("torch")
from remediaide_ml.paths import ML_ROOT  # noqa: E402

_s = importlib.util.spec_from_file_location("e12", ML_ROOT / "scripts" / "e12_coldstart.py")
E = importlib.util.module_from_spec(_s)
_s.loader.exec_module(E)


def test_neighbours_come_from_other_folds_only():
    rng = np.random.default_rng(0)
    n_q = 120
    qkc = np.r_[0, rng.integers(1, 8, n_q)]
    qkc[5] = 0  # question without subject
    emb = rng.normal(size=(n_q + 1, 16))
    m = E.build_maps(qkc, emb)
    for i in range(1, n_q + 1):
        if qkc[i] == 0:
            assert m["q_C"][i] == 0 and m["kc_C"][i] == 0
            continue
        assert m["kc_C"][i] == qkc[i]
        j = m["q_C"][i]
        if j:
            assert j != i and m["fold"][j] != m["fold"][i] and qkc[j] == qkc[i]
        assert m["kc_W"][i] != qkc[i] and m["kc_W"][i] > 0
        if m["q_W"][i]:
            assert m["fold"][m["q_W"][i]] != m["fold"][i] and qkc[m["q_W"][i]] == m["kc_W"][i]


def test_variant_inputs():
    m = {"q_C": np.array([0, 7, 8]), "kc_C": np.array([0, 2, 3]), "q_W": np.array([0, 9, 9]), "kc_W": np.array([0, 4, 4])}
    arr = {k: np.array([[1, 2, 0]]) for k in E.KEYS}
    assert E.inputs(arr, "S", m)["q"].tolist() == [[0, 0, 0]]
    assert E.inputs(arr, "C", m)["q"].tolist() == [[7, 8, 0]]
    assert E.inputs(arr, "C-kc", m)["kc"].tolist() == [[2, 3, 0]] and E.inputs(arr, "C-kc", m)["q"].tolist() == [[0, 0, 0]]
    assert E.inputs(arr, "E", m)["q"].tolist() == [[1, 2, 0]]
