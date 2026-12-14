from __future__ import annotations
import random
import sys
from dataclasses import asdict
from pathlib import Path
import pytest
from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.gossip_a_v2 import GossipAV2EcoRouting, GossipAV2Routing
from festival_ble_sim.routing.gossip_a_v3 import GossipAV3EcoRouting, GossipAV3Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402

OFF = {"link_band": None, "young_factor": 1.0, "old_factor": 1.0}
BAND_ONLY = {**OFF, "link_band": (0.4, 0.4)}
AGE_ONLY = {**OFF, "young_factor": 4.0, "old_factor": 0.5}


def _report(algo):
    config = SimulationConfig(
        duration_s=300.0, num_festivaliers=80, random_seed=11, node_buffer_capacity=10,
        area=AreaConfig(width_m=100.0, height_m=100.0),
        traffic=TrafficConfig(messages_per_hour_range=(8.0, 16.0), reply_probability=0.5, payload_size_range_bytes=(20, 512)),
        ble=BleConfig(connection_setup_s=7.0),
    )
    return asdict(run_simulation(config, routing_algorithm=algo))


def _node(node_id, x=0.0):
    return BaseNode(
        node_id=node_id, position=Position(x, 0.0), radio_range_m=50.0, buffer_capacity=50, battery_mah=100.0,
    )


def _msg(msg_id=1, src_id=1, dst_id=99, hops=0, creation_time=0.0):
    return Message(
        msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=creation_time, ttl_s=1000.0, hops=hops,
    )


@pytest.mark.parametrize("v2,v3", [(GossipAV2Routing, GossipAV3Routing), (GossipAV2EcoRouting, GossipAV3EcoRouting)])
def test_all_ideas_off_reproduces_v2(v2, v3):
    assert _report(v3(seed=11, **OFF)) == _report(v2(seed=11))


@pytest.mark.parametrize("cls", [GossipAV3Routing, GossipAV3EcoRouting])
@pytest.mark.parametrize("kwargs", [BAND_ONLY, AGE_ONLY])
def test_each_idea_alone_changes_the_run(cls, kwargs):
    base = GossipAV3EcoRouting if cls is GossipAV3EcoRouting else GossipAV3Routing
    assert _report(cls(seed=11, **kwargs)) != _report(base(seed=11, **OFF))


def test_defaults_and_registry():
    v3, eco = GossipAV3Routing(), GossipAV3EcoRouting()
    assert (v3._link_band, v3._reserved_dst_slots, v3._link_choice) == ((0.4, 0.4), 1, "nearest")
    assert (eco._link_band, eco._reserved_dst_slots, eco._link_choice) == ((0.3, 0.3), 3, "least_recent")
    for a in (v3, eco):
        assert (a._young_age_s, a._young_factor, a._old_age_s, a._old_factor) == (90.0, 4.0, 300.0, 0.5)
    for name, cls in (("gossip_a_v3", GossipAV3Routing), ("gossip_a_v3_eco", GossipAV3EcoRouting)):
        algo = build_routing(name, 3)
        assert isinstance(algo, cls)
        assert algo._rng.random() == random.Random(3).random()
        assert sweep_routing.build_variant(name, "c=5.0", seed=3)._c == 5.0


def test_invalid_parameters():
    with pytest.raises(ValueError):
        GossipAV3Routing(young_factor=-1.0)
    with pytest.raises(ValueError):
        GossipAV3Routing(young_age_s=400.0)


def test_invalid_band():
    for band in ((0.7, 0.4), (0.0, 0.5), (-0.1, 0.5)):
        with pytest.raises(ValueError):
            GossipAV3Routing(link_band=band)


def test_select_links_without_ble_config_falls_back_to_v2_rank():
    a = _node(1)
    a.store_message(_msg())
    GossipAV3Routing(link_band=(0.4, 0.4), reserved_dst_slots=1).select_links(a, [_node(2, x=1.0)], 2)


def test_band_off_creates_no_band_rng():
    assert GossipAV3Routing(**OFF)._band_rng is None
    assert GossipAV3Routing(seed=5)._band_rng is not None


def _band_algo(**kwargs):
    algo = GossipAV3Routing(**{**OFF, "link_band": (0.4, 0.4), "reserved_dst_slots": 1, **kwargs})
    algo.on_ble_config(BleConfig(shadowing_std_db=0.0) if "shadowing_std_db" in BleConfig.__dataclass_fields__ else BleConfig())
    return algo


def test_band_prefers_long_links_but_destinations_first():
    algo = _band_algo()
    a, dst = _node(1), _node(99, x=1.0)
    a.store_message(_msg())
    nearest = _node(2, x=1.0)
    farther = _node(3, x=12.0)
    chosen = algo.select_links(a, [nearest, farther, dst], 2)
    assert chosen[0] is dst
    assert farther in chosen and nearest not in chosen
    assert [n.id for n in algo.select_links(a, [nearest, farther], 2)] == [3]


def test_band_keeps_the_reserved_slots():
    algo = _band_algo(reserved_dst_slots=3)
    a = _node(1)
    a.store_message(_msg())
    assert algo.select_links(a, [_node(2, x=12.0), _node(3, x=1.0)], 3) == []


def test_eco_band_replaces_distance_as_tiebreak():
    algo = GossipAV3EcoRouting(**{**OFF, "link_band": (0.4, 0.4)})
    algo.on_ble_config(BleConfig())
    algo.on_tick(0.0, {})
    a = _node(1)
    a.store_message(_msg())
    near, far = _node(2, x=1.0), _node(3, x=12.0)
    assert algo.select_links(a, [near, far], 4) == [far]


def _p(algo, hops, creation_time, now):
    return algo.forward_probability(_msg(hops=hops, creation_time=creation_time), _node(1), now)


def test_age_tilts_gossip_probability():
    algo = GossipAV3Routing(**AGE_ONLY, p_min=0.05, c=0.1)
    v2 = GossipAV2Routing(p_min=0.05, c=0.1)
    algo._k_sup = v2._k_sup = 10**6
    base = _p(v2, 3, 0.0, 100.0)
    assert 0.0 < base < 0.5
    assert _p(algo, 3, 100.0, 150.0) == min(1.0, 4.0 * base)
    assert _p(algo, 3, 0.0, 200.0) == base
    assert _p(algo, 3, 0.0, 400.0) == 0.5 * base
    assert _p(algo, 0, 0.0, 400.0) == 1.0
    assert _p(algo, algo._h_max, 100.0, 150.0) == 0.0
