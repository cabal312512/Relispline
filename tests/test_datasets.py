import numpy as np
import pytest

from benchmarks.datasets import cases_for, epsilon_for, load_config, make_dataset


@pytest.mark.parametrize("family", load_config()["families"])
def test_dataset_is_reproducible_and_well_formed(family):
    first = make_dataset(family, 64, 1103)
    second = make_dataset(family, 64, 1103)
    for key in ("x", "a", "b"):
        assert np.array_equal(first[key], second[key])
        assert np.isfinite(first[key]).all()
        assert first[key].shape == (64,)
    assert np.all(np.diff(first["x"]) > 0)
    assert epsilon_for(first, 0.02) > 0


def test_family_relation_features():
    separated = make_dataset("separated", 200, 1103)
    assert np.all(separated["a"] < separated["b"])
    touching = make_dataset("touching", 200, 1103)
    delta = touching["a"] - touching["b"]
    assert np.all(delta <= 0) and np.count_nonzero(delta == 0) == 7
    overlap = make_dataset("overlap", 200, 1103)
    equal = overlap["a"] == overlap["b"]
    assert np.any(equal[:-1] & equal[1:])
    tiny = make_dataset("tiny_gap", 200, 1103)
    gap = tiny["a"] - tiny["b"]
    assert np.all(gap != 0) and np.any(gap > 0) and np.any(gap < 0)
    irregular = make_dataset("irregular", 200, 1103)
    assert np.max(np.diff(irregular["x"])) / np.min(np.diff(irregular["x"])) > 100


def test_fixed_protocol_has_80_pilot_and_20_exact_cases():
    cfg = load_config()
    assert len(cases_for("pilot")) == 80
    assert len(cases_for("pilot", "development")) == 48
    assert len(cases_for("pilot", "heldout")) == 32
    assert len(cases_for("exact")) == 20
    assert len(cases_for("smoke")) == 8
    assert set(cfg["development_seeds"]).isdisjoint(cfg["heldout_seeds"])
    assert cfg["process_timeout_seconds"] == 60
    assert cfg["profiles"]["pilot"]["cumulative_timeout_seconds"] == 600


def test_constants_and_bad_generation_requests():
    data = {"a": np.ones(3), "b": np.ones(3)}
    assert epsilon_for(data, 0.1) == 0
    with pytest.raises(ValueError):
        make_dataset("missing", 20, 1)
    with pytest.raises(ValueError):
        make_dataset("separated", 1, 1)
    with pytest.raises(ValueError):
        epsilon_for(data, -1)
