from festival_ble_sim.config import AreaConfig, EnergyConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.energy import EnergyModel
from festival_ble_sim.metrics import MetricsCollector
from festival_ble_sim.models import Message, Position
from festival_ble_sim.network import process_node_contacts
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.spray_and_wait import SprayAndWaitRouting
from festival_ble_sim.routing.spray_wait_v2 import SprayAndWaitV2Routing
from festival_ble_sim.simulation import run_simulation
from festival_ble_sim.spatial import SpatialGrid

# Every idea switched off: must be spray_wait exactly.
V1_KWARGS = {"useful_links_only": False, "delivery_acks": False}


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
