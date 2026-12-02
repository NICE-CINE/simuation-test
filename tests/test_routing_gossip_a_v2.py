from __future__ import annotations
import random
import sys
from dataclasses import asdict
from pathlib import Path
from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.routing.gossip_a import GossipARouting
from festival_ble_sim.routing.gossip_a_v2 import GossipAV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402

# Every v2 idea at its v1 value: the run must be gossip_a's, exactly.
V1_KWARGS = {}


def _report(algo):
    # 80 phones on 100 m x 100 m (~20 in range each, more than the 6 link
    # slots), small buffers (evictions) and replies, so every hook the v2
    # overrides is exercised.
    config = SimulationConfig(
        duration_s=300.0, num_festivaliers=80, random_seed=11, node_buffer_capacity=10,
        area=AreaConfig(width_m=100.0, height_m=100.0),
        traffic=TrafficConfig(messages_per_hour_range=(8.0, 16.0), reply_probability=0.5, payload_size_range_bytes=(20, 512)),
        ble=BleConfig(connection_setup_s=7.0),
    )
    return asdict(run_simulation(config, routing_algorithm=algo))


def test_all_ideas_off_reproduces_gossip_a():
    v1 = _report(GossipARouting(seed=11))
    assert v1["buffer_eviction_count"] > 0
    assert _report(GossipAV2Routing(seed=11, **V1_KWARGS)) == v1


def test_registered_and_seeded_like_gossip_a():
    algo = build_routing("gossip_a_v2", 3)
    assert isinstance(algo, GossipAV2Routing)
    assert algo._rng.random() == random.Random(3).random()


def test_sweep_routing_passes_the_run_seed():
    algo = sweep_routing.build_variant("gossip_a_v2", "c=5.0", seed=3)
    assert algo._c == 5.0
    assert algo._rng.random() == random.Random(3).random()
