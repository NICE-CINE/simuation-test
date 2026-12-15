from __future__ import annotations
from dataclasses import replace
import pytest
from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.tide_v2 import TideV2Routing
from festival_ble_sim.routing.tide_v3 import TideV3Routing
from festival_ble_sim.simulation import run_simulation

OFF = dict(spray_band=None, far_dst_factor=1.0)


def _node(node_id, x=0.0):
    return BaseNode(node_id=node_id, position=Position(x, 0.0), radio_range_m=20.0, buffer_capacity=50, battery_mah=100.0)


def _msg(msg_id=1, src_id=1, dst_id=99):
    return Message(msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=7200.0)


def _config():
    return SimulationConfig(num_festivaliers=80, duration_s=600.0, area=AreaConfig(width_m=150.0, height_m=150.0))


def test_v3_with_every_idea_off_reproduces_v2():
    config = _config()
    v2 = run_simulation(config, routing_algorithm=TideV2Routing(seed=3))
    v3 = run_simulation(config, routing_algorithm=TideV3Routing(seed=3, **OFF))
    assert v2.messages_delivered > 0
    assert repr(v3) == repr(v2)
    for key in OFF:
        value = dict(spray_band=(0.3, 0.45), far_dst_factor=1.5)[key]
        alone = run_simulation(config, routing_algorithm=TideV3Routing(seed=3, **dict(OFF, **{key: value})))
        assert repr(alone) != repr(v2), key


def test_registry_builds_v3_with_the_run_seed():
    algo = build_routing("tide_v3", 3)
    assert isinstance(algo, TideV3Routing) and algo._spray_band == (0.3, 0.45) and algo._far_dst_factor == 1.5
    assert algo._rng.random() == TideV2Routing(seed=3)._rng.random()
    assert TideV3Routing()._max_syncs == 5


def _spray_setup(tokens, **kwargs):
    s, near, mid, d = _node(1), _node(2, x=1.0), _node(3, x=10.0), _node(99, x=15.0)
    algo = TideV3Routing(seed=0, **kwargs)
    algo.on_simulation_start({n.id: n for n in (s, near, mid, d)})
    algo.on_ble_config(BleConfig())
    algo.on_tick(10.0, {1: [near, mid], 2: [s], 3: [s], 99: []})
    msg = _msg()
    msg.routing_state.update(tokens=tokens, l0=4, reinjections=0)
    s.store_message(msg)
    return algo, s, near, mid, d


def test_spray_holder_prefers_far_neighbors_but_destinations_stay_first():
    algo, s, near, mid, d = _spray_setup(4, spray_band=(0.4, 0.4), far_dst_factor=1.0)
    algo._ble = replace(algo._ble, phone_radio=replace(algo._ble.phone_radio, shadowing_std_db=0.0))
    k = algo._engine_max_links
    assert algo.select_links(s, [near, mid], k)[0] is mid
    d.position = Position(2.0, 0.0)
    assert algo.select_links(s, [near, mid, d], k)[0] is d


def test_focus_holder_and_off_band_keep_the_nearest_first():
    algo, s, near, mid, _ = _spray_setup(1, spray_band=(0.4, 0.4), far_dst_factor=1.0)
    k = algo._engine_max_links
    assert algo.select_links(s, [mid, near], k)[0] is near
    off, s, near, mid, _ = _spray_setup(4, **OFF)
    assert off.select_links(s, [mid, near], k)[0] is near
    assert off._band_rng is None


def test_dial_link_cap_still_applies_to_band_ranking():
    algo, s, near, mid, _ = _spray_setup(4, spray_band=(0.4, 0.4), far_dst_factor=1.0)
    algo._engine_max_links = 6
    assert len(algo.select_links(s, [near, mid], 6 - 3)) == 0


def test_far_destination_gets_a_bigger_initial_budget():
    s, c, d = _node(1), _node(2, x=1.0), _node(99, x=5.0)

    def l0(met_at, factor=1.5):
        algo = TideV3Routing(seed=0, spray_band=None, far_dst_factor=factor, l_max=16, rho_ref=10.0)
        algo.on_simulation_start({1: s, 2: c, 99: d})
        algo.on_tick(1.0, {1: [c], 2: [s], 99: []} if met_at is None else {1: [c, d], 2: [s], 99: [s]})
        algo._density[1] = 40.0
        msg = _msg()
        s.buffer.clear()
        s.store_message(msg)
        algo.decide(msg, s, c, now=100.0)
        return msg.routing_state["l0"]

    base = l0(1.0, factor=1.0)
    assert l0(None) == min(16, round(base * 1.5)) > base
    assert l0(1.0) == base


def test_invalid_band():
    for band in ((0.7, 0.4), (0.0, 0.5), (-0.1, 0.5)):
        with pytest.raises(ValueError):
            TideV3Routing(spray_band=band)
