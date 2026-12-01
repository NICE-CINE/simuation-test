from __future__ import annotations
from dataclasses import asdict, replace
from festival_ble_sim.config import AreaConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.base import RoutingDecision
from festival_ble_sim.routing.dasfv import DasfVRouting
from festival_ble_sim.routing.dasfv_v2 import DasfVV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

# Every v2 rule at its v1 value: DasfVV2Routing(**V1_KWARGS) must be dasfv.
V1_KWARGS = {"hold_when_destination_seen": False, "reinjection_schedule_s": None, "k_min": 2}


def _node(node_id):
    return BaseNode(
        node_id=node_id, position=Position(0.0, 0.0), radio_range_m=20.0, buffer_capacity=50, battery_mah=100.0
    )


def _msg(msg_id=1, src_id=1, dst_id=99, ttl_s=1800.0):
    return Message(msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=ttl_s)


def _forward(algo, msg, holder, contact):
    forwarded = replace(msg, hops=msg.hops + 1, routing_state=dict(msg.routing_state))
    algo.on_forward(msg, holder, contact, forwarded)
    return forwarded


def test_registry_builds_dasfv_v2():
    assert isinstance(build_routing("dasfv_v2", seed=0), DasfVV2Routing)


def test_v2_with_every_rule_off_is_dasfv():
    config = SimulationConfig(
        duration_s=600.0, num_festivaliers=60, random_seed=3,
        area=AreaConfig(width_m=120.0, height_m=120.0),
        traffic=TrafficConfig(messages_per_hour_range=(4.0, 8.0), reply_probability=0.5),
    )
    v1 = run_simulation(config, routing_algorithm=DasfVRouting())
    assert v1.messages_delivered > 0
    assert asdict(run_simulation(config, routing_algorithm=DasfVV2Routing(**V1_KWARGS))) == asdict(v1)
    assert asdict(run_simulation(config, routing_algorithm=DasfVV2Routing())) != asdict(v1)


def test_holder_that_hears_the_destination_keeps_its_copy():
    holder, contact, dst = _node(1), _node(2), _node(99)
    for tokens in (1, 8):
        msg = _msg(src_id=5)
        msg.routing_state["tokens"] = tokens
        holder.buffer.clear()
        holder.store_message(msg)
        for hold, expected in ((True, RoutingDecision.IGNORE), (False, RoutingDecision.FORWARD)):
            algo = DasfVV2Routing(hold_when_destination_seen=hold)
            algo.on_tick(0.0, {1: [contact, dst], 2: [holder, dst], 99: [holder, contact]})
            assert algo.decide(msg, holder, contact, now=1.0) is expected


def test_hold_ends_once_the_destination_is_out_of_earshot():
    algo = DasfVV2Routing()
    holder, contact, dst = _node(1), _node(2), _node(99)
    msg = _msg(src_id=5)
    msg.routing_state["tokens"] = 1
    holder.store_message(msg)
    algo.on_tick(0.0, {1: [dst], 99: [holder]})
    algo.on_tick(9.0, {1: [contact], 2: [holder, dst], 99: [contact]})
    assert algo.decide(msg, holder, contact, now=9.0) is RoutingDecision.FORWARD


def test_source_keeps_an_empty_copy_when_its_last_token_moves_on():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0,))
    src, contact, other, dst = _node(1), _node(2), _node(3), _node(99)
    msg = _msg()
    msg.routing_state["tokens"] = 1
    src.store_message(msg)
    algo.on_tick(0.0, {2: [dst], 99: [contact]})
    assert algo.decide(msg, src, contact, now=1.0) is RoutingDecision.FORWARD
    forwarded = _forward(algo, msg, src, contact)
    assert src.buffer[msg.msg_id].routing_state["tokens"] == 0
    assert forwarded.routing_state["tokens"] == 1
    assert algo.decide(msg, src, other, now=2.0) is RoutingDecision.IGNORE


def test_unacked_source_reinjects_a_fresh_budget_on_schedule():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0, 600.0), k_min=2, l_max=8)
    src, contact = _node(1), _node(2)
    msg = _msg()
    src.store_message(msg)
    algo.decide(msg, src, contact, now=1.0)
    msg.routing_state["tokens"] = 0
    assert algo.decide(msg, src, contact, now=100.0) is RoutingDecision.IGNORE
    assert algo.decide(msg, src, contact, now=200.0) is RoutingDecision.FORWARD
    assert msg.routing_state["tokens"] == 8


def test_relays_never_reinject():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0,))
    relay, contact = _node(5), _node(2)
    msg = _msg()
    msg.routing_state["tokens"] = 1
    msg.routing_state["reinjections"] = 0
    relay.store_message(msg)
    assert algo.decide(msg, relay, contact, now=1000.0) is RoutingDecision.IGNORE
    assert msg.routing_state["tokens"] == 1


def test_overdue_reinjections_add_up():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0, 600.0), k_min=2, l_max=5)
    src, contact = _node(1), _node(2)
    msg = _msg()
    src.store_message(msg)
    algo.decide(msg, src, contact, now=1.0)
    algo.on_tick(700.0, {src.id: [_node(1000 + i) for i in range(400)]})
    msg.routing_state["tokens"] = 0
    algo.decide(msg, src, contact, now=700.0)
    assert msg.routing_state["tokens"] == 4


def test_reinjection_is_capped_at_l_max():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0,), k_min=2, l_max=5)
    src, contact = _node(1), _node(2)
    msg = _msg()
    src.store_message(msg)
    algo.decide(msg, src, contact, now=1.0)
    msg.routing_state["tokens"] = 3
    algo.decide(msg, src, contact, now=200.0)
    assert msg.routing_state["tokens"] == 5


def test_an_acked_source_drops_its_empty_copy():
    algo = DasfVV2Routing(hold_when_destination_seen=False, reinjection_schedule_s=(180.0,))
    src, contact, dst = _node(1), _node(2), _node(99)
    msg = _msg()
    msg.routing_state["tokens"] = 1
    src.store_message(msg)
    algo.on_tick(0.0, {2: [dst], 99: [contact]})
    assert algo.decide(msg, src, contact, now=1.0) is RoutingDecision.FORWARD
    _forward(algo, msg, src, contact)
    assert src.buffer[msg.msg_id].routing_state["tokens"] == 0
    src.learn_ack(msg.msg_id, 1800.0)
    assert msg.msg_id not in src.buffer and msg.msg_id not in src.outbox


def test_v2_floors_the_crowd_budget_at_four_copies():
    holder = _node(1)
    for algo, expected in ((DasfVRouting(), 2), (DasfVV2Routing(), 4)):
        algo.on_tick(0.0, {holder.id: [_node(1000 + i) for i in range(400)]})
        msg = _msg(src_id=5)
        algo.decide(msg, holder, _node(2), now=0.0)
        assert msg.routing_state["tokens"] == expected
