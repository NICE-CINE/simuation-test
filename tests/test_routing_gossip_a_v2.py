from __future__ import annotations
import random
import sys
from dataclasses import asdict
from pathlib import Path
import pytest
from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.models import Message, Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.base import RoutingAlgorithm
from festival_ble_sim.routing.gossip_a import GossipARouting
from festival_ble_sim.routing.gossip_a_v2 import GossipAV2EcoRouting, GossipAV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402

# Every v2 idea at its v1 value: the run must be gossip_a's, exactly.
V1_KWARGS = {"reserved_dst_slots": 0, "link_choice": "nearest"}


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
    for cls in (GossipAV2Routing, GossipAV2EcoRouting):
        assert _report(cls(seed=11, **V1_KWARGS)) == v1


def test_defaults_of_the_two_versions():
    v2, eco = GossipAV2Routing(), GossipAV2EcoRouting()
    assert (v2._reserved_dst_slots, v2._link_choice) == (1, "nearest")
    assert (eco._reserved_dst_slots, eco._link_choice) == (3, "least_recent")


@pytest.mark.parametrize("name,cls", [("gossip_a_v2", GossipAV2Routing), ("gossip_a_v2_eco", GossipAV2EcoRouting)])
def test_registered_and_seeded_like_gossip_a(name, cls):
    algo = build_routing(name, 3)
    assert isinstance(algo, cls)
    assert algo._rng.random() == random.Random(3).random()


@pytest.mark.parametrize("name", ["gossip_a_v2", "gossip_a_v2_eco"])
def test_sweep_routing_passes_the_run_seed(name):
    algo = sweep_routing.build_variant(name, "c=5.0", seed=3)
    assert algo._c == 5.0
    assert algo._rng.random() == random.Random(3).random()


def _node(node_id, x=0.0, buffer_capacity=50):
    return BaseNode(
        node_id=node_id, position=Position(x, 0.0), radio_range_m=50.0,
        buffer_capacity=buffer_capacity, battery_mah=100.0,
    )


def _msg(msg_id=1, src_id=1, dst_id=99, hops=0):
    return Message(
        msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=1000.0, hops=hops,
    )


def test_reserved_slots_are_kept_for_destinations():
    # max_links is the sender's free slots: with r reserved, non-destination
    # links stop once it holds max_concurrent_links - r.
    a, dst = _node(1), _node(99, x=9.0)
    peers = [_node(i, x=float(i)) for i in (2, 3, 4, 5)]
    a.store_message(_msg())
    one = GossipAV2Routing(**{**V1_KWARGS, "reserved_dst_slots": 1})
    assert one.select_links(a, peers, 3) == peers[:2]
    assert one.select_links(a, peers + [dst], 3) == [dst] + peers[:2]
    assert one.select_links(a, peers, 1) == []
    three = GossipAV2Routing(**{**V1_KWARGS, "reserved_dst_slots": 3})
    assert three.select_links(a, peers, 6) == peers[:3]
    assert three.select_links(a, peers, 3) == []
    assert three.select_links(a, peers + [dst], 3) == [dst]
    with pytest.raises(ValueError):
        GossipAV2Routing(reserved_dst_slots=-1)


def test_no_reserve_without_a_link_cap():
    a = _node(1)
    peers = [_node(i, x=float(i)) for i in (2, 3, 4, 5)]
    a.store_message(_msg())
    algo = GossipAV2EcoRouting()
    algo.on_ble_config(BleConfig(max_concurrent_links=None))
    assert set(algo.select_links(a, peers, len(peers))) == set(peers)


def test_a_relay_reserves_no_slot_for_a_relayed_copy():
    # A relay only sees GOSSIP-A's anonymous tag: no reserved slot for the
    # destination of a copy it did not create, which only goes first among
    # the capped links, as in v1.
    algo = GossipAV2Routing(**{**V1_KWARGS, "reserved_dst_slots": 3})
    a, dst = _node(1), _node(99, x=9.0)
    peers = [_node(i, x=float(i)) for i in (2, 3, 4, 5)]
    a.store_message(_msg(src_id=5, hops=1))
    assert algo.select_links(a, peers + [dst], 3) == []
    assert algo.select_links(a, peers + [dst], 6) == [dst] + peers[:2]


def test_v2_select_links_keeps_the_base_order():
    # One destination among the neighbors and one reserved slot: the v2 path
    # must give RoutingAlgorithm.select_links' first max_links, in order.
    algo = GossipAV2Routing(**{**V1_KWARGS, "reserved_dst_slots": 1})
    a = _node(1)
    a.store_message(_msg(dst_id=99))
    neighbors = [_node(i, x=float(10 - i)) for i in range(2, 8)] + [_node(99, x=30.0)]
    for max_links in (1, 3, 7):
        assert algo.select_links(a, neighbors, max_links) == RoutingAlgorithm.select_links(algo, a, neighbors, max_links)


def test_v2_defaults_change_the_run():
    assert _report(GossipAV2Routing(seed=11)) != _report(GossipARouting(seed=11))


def test_reserved_slots_alone_change_the_run():
    v2 = GossipAV2Routing(seed=11, **{**V1_KWARGS, "reserved_dst_slots": 3})
    assert _report(v2) != _report(GossipARouting(seed=11))


def test_rejects_invalid_link_parameters():
    with pytest.raises(ValueError):
        GossipAV2Routing(link_choice="random")
    with pytest.raises(ValueError):
        GossipAV2Routing(link_memory_s=0.0)


def test_least_recent_links_go_to_peers_not_linked_lately():
    algo = GossipAV2Routing(**{**V1_KWARGS, "link_choice": "least_recent", "link_memory_s": 60.0})
    a, near, far, dst = _node(1), _node(2, x=1.0), _node(3, x=10.0), _node(99, x=20.0)
    a.store_message(_msg())
    algo.on_tick(0.0, {})
    assert algo.select_links(a, [near, far], 1) == [near]
    algo.on_tick(10.0, {})
    assert algo.select_links(a, [near, far], 1) == [far]
    assert algo.select_links(a, [near, far, dst], 1) == [dst]
    algo.on_tick(100.0, {})
    # Pruned: every link was opened at least link_memory_s ago.
    assert all(not peers for peers in algo._linked.values())
    assert algo.select_links(a, [near, far], 1) == [near]


def test_a_link_is_remembered_at_both_ends():
    algo = GossipAV2Routing(**{**V1_KWARGS, "link_choice": "least_recent"})
    a, b, c = _node(1), _node(2, x=1.0), _node(3, x=2.0)
    a.store_message(_msg())
    b.store_message(_msg(msg_id=2, src_id=2))
    algo.on_tick(0.0, {})
    assert algo.select_links(a, [b], 1) == [b]
    algo.on_tick(10.0, {})
    assert algo.select_links(b, [a, c], 1) == [c]


def test_least_recent_without_history_keeps_the_base_order():
    # Nothing linked yet: least_recent ranks like RoutingAlgorithm.select_links
    # (destinations, then nearest). A fresh instance each time, since
    # select_links records the links it picks.
    a = _node(1)
    a.store_message(_msg(dst_id=99))
    neighbors = [_node(i, x=float(10 - i)) for i in range(2, 8)] + [_node(99, x=30.0)]
    for max_links in (1, 3, 7):
        algo = GossipAV2Routing(**{**V1_KWARGS, "link_choice": "least_recent"})
        algo.on_tick(0.0, {})
        assert algo.select_links(a, neighbors, max_links) == RoutingAlgorithm.select_links(algo, a, neighbors, max_links)


def test_least_recent_alone_changes_the_run():
    v2 = GossipAV2Routing(seed=11, **{**V1_KWARGS, "link_choice": "least_recent"})
    assert _report(v2) != _report(GossipARouting(seed=11))
