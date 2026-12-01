from festival_ble_sim.config import AreaConfig, EnergyConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.energy import EnergyModel
from festival_ble_sim.metrics import MetricsCollector
from festival_ble_sim.models import Message, Position
from festival_ble_sim.network import process_node_contacts
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.base import RoutingDecision
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.spray_and_wait import SprayAndWaitRouting
from festival_ble_sim.routing.spray_wait_v2 import SprayAndWaitV2Routing
from festival_ble_sim.simulation import run_simulation
from festival_ble_sim.spatial import SpatialGrid

# Every idea switched off: must be spray_wait exactly.
V1_KWARGS = {"useful_links_only": False, "delivery_acks": False, "focus_min_gain_s": None}


def _v2(**kwargs):
    return SprayAndWaitV2Routing(**{**V1_KWARGS, **kwargs})


def _config():
    return SimulationConfig(
        duration_s=300.0, num_festivaliers=40, random_seed=3, area=AreaConfig(width_m=60.0, height_m=60.0),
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


def _grid(*nodes):
    grid = SpatialGrid(100.0, 100.0, cell_size_m=50.0)
    for node in nodes:
        grid.insert(node)
    return grid


def _contacts(algo, sender, grid, now=1.0):
    process_node_contacts(
        now=now, sender=sender, grid=grid, routing_algorithm=algo,
        energy_model=EnergyModel(EnergyConfig()), metrics=MetricsCollector(),
    )


def test_all_ideas_off_is_v1():
    v1 = run_simulation(_config(), routing_algorithm=SprayAndWaitRouting())
    assert v1.messages_delivered > 0
    assert run_simulation(_config(), routing_algorithm=_v2()) == v1


def test_registry_passes_the_spray_initial_copies():
    assert isinstance(build_routing("spray_wait_v2", 1), SprayAndWaitV2Routing)
    assert build_routing("spray_wait_v2", 1)._initial_copies == 8
    assert build_routing("spray_wait_v2", 1, 16)._initial_copies == 16


def test_useful_links_only_dials_only_destinations_once_every_copy_waits():
    sender, near, dst = _node(1), _node(2, 1.0), _node(99, 20.0)
    sender.store_message(_msg(copies_left=1))
    algo = _v2(useful_links_only=True)
    assert algo.select_links(sender, [near, dst], 6) == [dst]
    assert algo.select_links(sender, [near], 6) == []
    assert _v2().select_links(sender, [near], 6) == [near]


def test_useful_links_only_keeps_the_base_order_while_spraying():
    sender, near, far = _node(1), _node(2, 1.0), _node(3, 20.0)
    sender.store_message(_msg(copies_left=1))
    sender.store_message(_msg(msg_id=2, copies_left=4))
    assert _v2(useful_links_only=True).select_links(sender, [far, near], 6) == [near, far]


def test_useful_links_only_counts_a_fresh_source_message_as_spraying():
    sender, near = _node(1), _node(2, 1.0)
    sender.store_message(_msg())
    assert _v2(useful_links_only=True).select_links(sender, [near], 6) == [near]


def test_useful_links_only_with_an_empty_buffer_dials_nobody():
    assert _v2(useful_links_only=True).select_links(_node(1), [_node(2, 1.0)], 6) == []


def test_delivery_acks_purge_the_delivering_holders_copy():
    for acks in (True, False):
        sender, dst = _node(1), _node(99, 5.0)
        sender.store_message(_msg(copies_left=1))
        algo = _v2(delivery_acks=acks)
        assert algo.uses_delivery_acks is acks
        _contacts(algo, sender, _grid(sender, dst))
        assert dst.has_message(1)
        assert (1 in sender.buffer) is not acks
        assert (1 in sender.acked) is acks


def test_focus_forwards_the_last_copy_to_a_contact_that_met_the_destination_later():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 40.0)
    msg = _msg(copies_left=1)
    holder.store_message(msg)
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(30.0, {1: [dst], 99: [holder]})
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.FORWARD
    assert _v2().decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE

    close = _v2(focus_min_gain_s=60.0)
    close.on_tick(50.0, {1: [dst], 99: [holder]})
    close.on_tick(100.0, {2: [dst], 99: [contact]})
    assert close.decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE

    contact.store_message(_msg(copies_left=1))
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE


def test_focus_forward_without_on_forward_keeps_the_holders_copy():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 40.0)
    msg = _msg(copies_left=1)
    holder.store_message(msg)
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    # FORWARD is only an intention: a copy the engine drops gets no on_forward.
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.FORWARD
    assert holder.buffer[1] is msg and msg.routing_state["copies_left"] == 1
    assert not contact.has_message(1)


def test_focus_moves_the_copy_only_once_it_arrived():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 90.0)
    holder.store_message(_msg(copies_left=1))
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    _contacts(algo, holder, _grid(holder, contact), now=101.0)
    assert 1 not in holder.buffer
    assert contact.buffer[1].routing_state["copies_left"] == 1


def test_spraying_copies_still_split_with_focus_on():
    holder, contact = _node(1), _node(2, 5.0)
    holder.store_message(_msg(copies_left=8))
    _contacts(_v2(focus_min_gain_s=60.0), holder, _grid(holder, contact))
    assert holder.buffer[1].routing_state["copies_left"] == 4
    assert contact.buffer[1].routing_state["copies_left"] == 4


def test_focus_bills_the_encounter_table_per_connection():
    node, peer = _node(1), _node(2)
    for msg_id, dst_id in ((1, 7), (2, 7), (3, 8)):
        peer.store_message(_msg(msg_id=msg_id, dst_id=dst_id))
    assert _v2(focus_min_gain_s=60.0).connection_table_bytes(node, peer) == 16
    assert _v2().connection_table_bytes(node, peer) == 0


def test_candidate_defaults_enable_every_idea():
    algo = SprayAndWaitV2Routing()
    assert algo._useful_links_only and algo.uses_delivery_acks and algo._focus_min_gain == 60.0


def test_v2_defaults_change_the_run():
    v1 = run_simulation(_config(), routing_algorithm=SprayAndWaitRouting())
    assert run_simulation(_config(), routing_algorithm=SprayAndWaitV2Routing()) != v1
