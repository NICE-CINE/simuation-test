import dataclasses

import pytest

from festival_ble_sim.config import AreaConfig, BleConfig, EnergyConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.base import RoutingDecision
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.spray_wait_v2 import SprayAndWaitV2Routing
from festival_ble_sim.routing.spray_wait_v3 import SprayAndWaitV3Routing
from festival_ble_sim.simulation import run_simulation

# Every idea switched off: must be spray_wait_v2 exactly.
V2_KWARGS = {"spray_band": None, "needed_dials_spare": None, "skip_friends": False, "mover_first_s": 0.0}


def _v3(**kwargs):
    return SprayAndWaitV3Routing(**{**V2_KWARGS, **kwargs})


def _config():
    return SimulationConfig(
        duration_s=400.0, num_festivaliers=60, random_seed=3, area=AreaConfig(width_m=60.0, height_m=60.0),
        traffic=TrafficConfig(messages_per_hour_range=(60.0, 120.0), payload_size_range_bytes=(20, 100)),
        energy=EnergyConfig(background_current_ma=36.0, phone_current_ma=0.0),
    )


def _node(node_id, x=0.0):
    return BaseNode(node_id=node_id, position=Position(x, 0.0), radio_range_m=50.0, buffer_capacity=10, battery_mah=100.0)


def _msg(msg_id=1, src_id=1, dst_id=99, copies_left=None):
    message = Message(msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=1800.0)
    if copies_left is not None:
        message.routing_state["copies_left"] = copies_left
    return message


def _ids(nodes):
    return [n.id for n in nodes]


def test_all_ideas_off_is_v2():
    v2 = run_simulation(_config(), routing_algorithm=SprayAndWaitV2Routing())
    assert v2.messages_delivered > 0
    assert run_simulation(_config(), routing_algorithm=_v3()) == v2


def test_registry_names_seed_and_copies():
    algo = build_routing("spray_wait_v3", 1, 16)
    assert isinstance(algo, SprayAndWaitV3Routing) and algo._initial_copies == 16
    assert algo._spray_band == (0.3, 0.3) and algo._needed_dials_spare == 1
    assert algo._skip_friends and algo._mover_first_s == 0.0


def test_each_idea_alone_changes_the_report():
    v2 = run_simulation(_config(), routing_algorithm=SprayAndWaitV2Routing())
    for kwargs in (
        {"spray_band": (0.3, 0.3)}, {"needed_dials_spare": 1}, {"skip_friends": True}, {"mover_first_s": 30.0},
    ):
        assert run_simulation(_config(), routing_algorithm=_v3(**kwargs)) != v2, kwargs


def test_band_ranks_spraying_holders_only():
    ble = BleConfig()
    ble = dataclasses.replace(ble, phone_radio=dataclasses.replace(ble.phone_radio, shadowing_std_db=0.0))
    sender, near, mid, dst = _node(1), _node(2, 2.0), _node(3, 9.0), _node(99, 20.0)
    algo = _v3(spray_band=(0.3, 0.3))
    algo.on_ble_config(ble)
    sender.store_message(_msg(copies_left=4))
    assert _ids(algo.select_links(sender, [near, mid, dst], 6)) == [99, 3, 2]
    sender.buffer.clear()
    sender.store_message(_msg(copies_left=1))
    assert _ids(algo.select_links(sender, [near, mid, dst], 6)) == [99]


def test_needed_dials_caps_non_destination_links_but_never_destinations():
    ble = BleConfig()
    sender = _node(1)
    others = [_node(i, float(i)) for i in range(2, 8)]
    dst = _node(99, 30.0)
    algo = _v3(needed_dials_spare=1)
    algo.on_ble_config(ble)
    sender.store_message(_msg(copies_left=4))
    # ceil(log2 4) = 2 needed + 1 spare
    assert _ids(algo.select_links(sender, others + [dst], 6)) == [99, 2, 3, 4]
    # two links already held: 6 - 4 offered
    assert _ids(algo.select_links(sender, others + [dst], 4)) == [99, 2]
    assert _ids(algo.select_links(sender, others + [dst], 2)) == [99]


def test_needed_dials_skips_neighbors_known_to_hold_the_copy():
    ble = BleConfig()
    sender, a, b = _node(1), _node(2, 1.0), _node(3, 2.0)
    algo = _v3(needed_dials_spare=1)
    algo.on_ble_config(ble)
    message = _msg(copies_left=4)
    sender.store_message(message)
    algo.on_forward(message, sender, a, message)
    assert _ids(algo.select_links(sender, [a, b], 6)) == [3]
    sender.store_message(_msg(msg_id=2, copies_left=2))
    assert _ids(algo.select_links(sender, [a, b], 6)) == [2, 3]


def test_needed_dials_off_does_not_remember():
    algo = _v3()
    message = _msg(copies_left=4)
    algo.on_forward(message, _node(1), _node(2), _msg(copies_left=1))
    assert algo._gave == {}


def test_skip_friends_in_decide_and_links_except_destination():
    sender, friend, other, dst = _node(1), _node(2, 1.0), _node(3, 2.0), _node(99, 3.0)
    sender.friends = {2, 99}
    message = _msg(copies_left=4)
    sender.store_message(message)
    algo = _v3(skip_friends=True)
    assert algo.decide(message, sender, friend, 0.0) is RoutingDecision.IGNORE
    assert algo.decide(message, sender, other, 0.0) is RoutingDecision.FORWARD
    assert _ids(algo.select_links(sender, [friend, other, dst], 6)) == [99, 3]
    assert _v3().decide(message, sender, friend, 0.0) is RoutingDecision.FORWARD


def test_mover_first_gives_tokens_only_to_movers_during_the_window():
    sender, still, mover = _node(1), _node(2, 1.0), _node(3, 2.0)
    algo = _v3(mover_first_s=30.0)
    algo.on_simulation_start({1: sender, 2: still, 3: mover})
    algo.on_tick(0.0, {})
    mover.position = Position(10.0, 0.0)
    algo.on_tick(10.0, {})
    message = _msg(copies_left=4)
    sender.store_message(message)
    assert algo.decide(message, sender, still, 20.0) is RoutingDecision.IGNORE
    assert algo.decide(message, sender, mover, 20.0) is RoutingDecision.FORWARD
    assert algo.decide(message, sender, still, 30.0) is RoutingDecision.FORWARD
    copy = _msg(copies_left=2)
    algo.on_forward(message, sender, mover, copy)
    assert copy.routing_state["spray_since"] == 10.0


def test_mover_first_bills_one_byte_only_when_on():
    a, b = _node(1), _node(2)
    assert _v3(mover_first_s=30.0).connection_table_bytes(a, b) == 1
    assert _v3().connection_table_bytes(a, b) == 0


def test_gave_memory_is_purged_once_the_copy_left_the_buffer():
    algo = _v3(needed_dials_spare=1)
    a, b = _node(1), _node(2, 1.0)
    algo.on_simulation_start({1: a, 2: b})
    message = _msg(copies_left=4)
    a.store_message(message)
    algo.on_forward(message, a, b, dataclasses.replace(message, routing_state={"copies_left": 2}))
    assert set(algo._gave) == {(1, 1), (2, 1)}
    algo.on_tick(60.0, {})
    assert set(algo._gave) == {(1, 1)}


def test_invalid_band():
    for band in ((0.7, 0.4), (0.0, 0.5), (-0.1, 0.5)):
        with pytest.raises(ValueError):
            _v3(spray_band=band)
