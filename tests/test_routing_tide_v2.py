from __future__ import annotations
import random
import sys
from pathlib import Path
from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.tide import TideRouting
from festival_ble_sim.routing.tide_v2 import TideV2Routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402

V1 = dict(
    reinjection_schedule_s=(180.0, 360.0, 1200.0), max_syncs_per_minute=5, passive_dst_links_only=False,
    dial_link_cap=None,
)
V2_VALUES = dict(
    reinjection_schedule_s=(60.0, 120.0, 600.0), max_syncs_per_minute=None, passive_dst_links_only=True,
    dial_link_cap=3,
)


def _node(node_id, x=0.0):
    return BaseNode(node_id=node_id, position=Position(x, 0.0), radio_range_m=20.0, buffer_capacity=50, battery_mah=100.0)


def _msg(msg_id=1, src_id=1, dst_id=99):
    return Message(msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=7200.0)


def test_v2_with_every_idea_off_reproduces_v1():
    config = SimulationConfig(num_festivaliers=60, duration_s=600.0, area=AreaConfig(width_m=150.0, height_m=150.0))
    v1 = run_simulation(config, routing_algorithm=TideRouting(seed=3))
    v2 = run_simulation(config, routing_algorithm=TideV2Routing(seed=3, **V1))
    assert v1.messages_delivered > 0
    assert repr(v2) == repr(v1)
    # Each idea alone must change this run, or the check above proves nothing for it.
    for key, value in V2_VALUES.items():
        alone = run_simulation(config, routing_algorithm=TideV2Routing(seed=3, **dict(V1, **{key: value})))
        assert repr(alone) != repr(v1), key


def test_registry_and_sweep_tool_build_tide_v2_with_the_run_seed():
    assert isinstance(build_routing("tide_v2", 3), TideV2Routing)
    algo = sweep_routing.build_variant("tide_v2", "max_syncs_per_minute=5", seed=3)
    assert isinstance(algo, TideV2Routing) and algo._max_syncs == 5
    assert algo._rng.random() == random.Random(3).random()


def test_v2_reinjects_from_60_s():
    a, b = _node(1), _node(2)
    algo = TideV2Routing(seed=0, election=False)
    algo.on_simulation_start({1: a, 2: b})
    algo.on_tick(1.0, {1: [b], 2: [a]})
    msg = _msg()
    msg.routing_state.update(tokens=0, l0=8, reinjections=0)
    a.store_message(msg)
    algo.decide(msg, a, b, now=70.0)
    assert msg.routing_state["reinjections"] == 1 and msg.routing_state["tokens"] == 4


def test_v2_has_no_sync_budget_and_v1_keeps_its_own():
    assert TideV2Routing()._max_syncs is None
    assert TideRouting()._max_syncs == 5
    assert TideRouting()._reinjection_schedule[0][0] == 180.0


def test_passive_holder_only_dials_its_destinations():
    s, near, d = _node(1, x=0.0), _node(2, x=1.0), _node(99, x=10.0)
    algo = TideV2Routing(seed=0)
    algo.on_simulation_start({n.id: n for n in (s, near, d)})
    algo.on_tick(700.0, {1: [near, d], 2: [s], 99: [s]})
    msg = _msg()
    msg.routing_state.update(tokens=0, l0=4, reinjections=3)
    s.store_message(msg)
    assert algo.select_links(s, [near, d], 6) == [d]
    assert algo.select_links(s, [near], 6) == []
    msg.routing_state["tokens"] = 1
    assert algo.select_links(s, [near], 6) == [near]
    off = TideV2Routing(seed=0, passive_dst_links_only=False)
    msg.routing_state["tokens"] = 0
    assert off.select_links(s, [near], 6) == [near]


def test_source_copy_due_for_reinjection_is_not_passive():
    s, near = _node(1), _node(2, x=1.0)
    algo = TideV2Routing(seed=0)
    algo.on_simulation_start({1: s, 2: near})
    msg = _msg()
    msg.routing_state.update(tokens=0, l0=4, reinjections=0)
    s.store_message(msg)
    algo.on_tick(50.0, {1: [near], 2: [s]})
    assert algo.select_links(s, [near], 6) == []
    algo.on_tick(65.0, {1: [near], 2: [s]})
    assert algo.select_links(s, [near], 6) == [near]


def test_dial_link_cap_spares_destinations_and_counts_held_links():
    s, d = _node(1), _node(99, x=50.0)
    others = [_node(i, x=float(i)) for i in (2, 3, 4, 5)]
    msg = _msg()
    msg.routing_state.update(tokens=4, l0=4, reinjections=0)
    s.store_message(msg)
    candidates = others + [d]
    algo = TideV2Routing(seed=0, passive_dst_links_only=False, dial_link_cap=2)
    algo.on_ble_config(BleConfig(max_concurrent_links=6))
    # max_links is the free slots: 6 = none held, 5 = one held, 4 = two held.
    assert algo.select_links(s, candidates, 6) == [d, others[0], others[1]]
    assert algo.select_links(s, candidates, 5) == [d, others[0]]
    assert algo.select_links(s, candidates, 4) == [d]
    off = TideV2Routing(seed=0, passive_dst_links_only=False, dial_link_cap=None)
    off.on_ble_config(BleConfig(max_concurrent_links=6))
    assert off.select_links(s, candidates, 4) == [d, others[0], others[1], others[2]]
