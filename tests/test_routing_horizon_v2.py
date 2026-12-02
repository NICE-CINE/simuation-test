import sys
from pathlib import Path

from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.routing.horizon import HorizonRouting
from festival_ble_sim.routing.horizon_v2 import HorizonV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402

ALL_OFF = {}


def _small_config():
    return SimulationConfig(
        duration_s=600.0, num_festivaliers=60, random_seed=3,
        area=AreaConfig(width_m=80.0, height_m=80.0),
        traffic=TrafficConfig(messages_per_hour_range=(20.0, 40.0)),
        ble=BleConfig(body_loss_db=0.8, carry_loss_bins=((0.5, 0.0), (0.5, 5.0))),
    )


def test_registry_and_sweep_build_horizon_v2():
    assert isinstance(build_routing("horizon_v2", 1), HorizonV2Routing)
    assert isinstance(sweep_routing.build_variant("horizon_v2", "", seed=1), HorizonV2Routing)


def test_v2_with_every_idea_off_replays_horizon_exactly():
    v1, v2 = HorizonRouting(), HorizonV2Routing(**ALL_OFF)
    r1 = run_simulation(_small_config(), routing_algorithm=v1)
    r2 = run_simulation(_small_config(), routing_algorithm=v2)
    assert v1.stats["pull"] > 0 and v1.stats["announces_sent"] > 0
    assert r1 == r2 and v1.stats == v2.stats
