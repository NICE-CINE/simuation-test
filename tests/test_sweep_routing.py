import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402
from festival_ble_sim.routing.spray_and_wait import SprayAndWaitRouting  # noqa: E402
from festival_ble_sim.routing.tide import TideRouting  # noqa: E402


def test_parse_variant_reads_python_values():
    assert sweep_routing.parse_variant("k_min=4; delta=0.2;x=None;t=(90, 180, 600)") == {
        "k_min": 4, "delta": 0.2, "x": None, "t": (90, 180, 600),
    }
    assert sweep_routing.parse_variant("") == {}


def test_build_variant_passes_kwargs_and_seed():
    algo = sweep_routing.build_variant("spray_wait", "initial_copies=16", seed=3)
    assert isinstance(algo, SprayAndWaitRouting) and algo._initial_copies == 16
    tide = sweep_routing.build_variant("tide", "max_syncs_per_minute=None", seed=3)
    assert isinstance(tide, TideRouting) and tide._max_syncs is None


def test_build_variant_rejects_unknown_kwarg():
    with pytest.raises(ValueError):
        sweep_routing.build_variant("dasfv", "nope=1", seed=0)


def test_main_runs_each_variant_and_archives(tmp_path):
    sweep_routing.main([
        "--algorithm", "dasfv", "--variant", "", "--variant", "k_min=4", "--seeds", "1",
        "--duration", "60", "--cooldown", "0", "--warmup", "0", "--num-festivaliers", "20",
        "--workers", "1", "--archive-dir", str(tmp_path),
    ])
    [csv_path] = tmp_path.glob("*_sweep_dasfv.csv")
    rows = list(csv.DictReader(open(csv_path)))
    assert [r["variant"] for r in rows] == ["defaults", "k_min=4"]
    params = json.loads(csv_path.with_suffix(".json").read_text())
    assert params["cli"]["algorithm"] == "dasfv"
