from __future__ import annotations
from dataclasses import asdict, replace
from festival_ble_sim.config import AreaConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.dasfv import DasfVRouting
from festival_ble_sim.routing.dasfv_v2 import DasfVV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

# Every v2 rule at its v1 value: DasfVV2Routing(**V1_KWARGS) must be dasfv.
V1_KWARGS = {}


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
