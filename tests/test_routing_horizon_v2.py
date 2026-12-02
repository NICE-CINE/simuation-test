import sys
from pathlib import Path

import pytest

from festival_ble_sim.config import AreaConfig, BleConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.routing.horizon import HorizonRouting
from festival_ble_sim.routing.horizon_v2 import HorizonV2Routing
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.simulation import run_simulation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sweep_routing  # noqa: E402
from test_routing_horizon import _Node, _line, _msg, _settle, _tick  # noqa: E402

ALL_OFF = {"announce_load_share": None, "fair_truncation": False, "useful_links_only": False}
ALL_ON = {"announce_load_share": 0.1, "fair_truncation": True, "useful_links_only": True}


def _small_config():
    return SimulationConfig(
        duration_s=600.0, num_festivaliers=60, random_seed=3,
        area=AreaConfig(width_m=80.0, height_m=80.0),
        traffic=TrafficConfig(messages_per_hour_range=(20.0, 40.0)),
        ble=BleConfig(body_loss_db=0.8, carry_loss_bins=((0.5, 0.0), (0.5, 5.0))),
    )


def test_registry_and_sweep_build_horizon_v2():
    assert isinstance(build_routing("horizon_v2", 1), HorizonV2Routing)
    assert isinstance(sweep_routing.build_variant("horizon_v2", "", seed=1), HorizonV2Routing)


def test_v2_with_every_idea_off_replays_horizon_exactly():
    v1, v2 = HorizonRouting(), HorizonV2Routing(**ALL_OFF)
    r1 = run_simulation(_small_config(), routing_algorithm=v1)
    r2 = run_simulation(_small_config(), routing_algorithm=v2)
    assert v1.stats["pull"] > 0 and v1.stats["announces_sent"] > 0
    assert r1 == r2 and v1.stats == v2.stats


def _star(algo, leaves=10):
    # Hub 1 linked to leaves 2..leaves+1, which only hear the hub.
    nodes = {i: _Node(i, x=float(i)) for i in range(1, leaves + 2)}
    links = {1: [nodes[i] for i in range(2, leaves + 2)]}
    links.update({i: [nodes[1]] for i in range(2, leaves + 2)})
    algo.on_simulation_start(nodes)
    return nodes, links


@pytest.mark.parametrize("share", [0.0, -0.1])
def test_load_share_must_be_positive(share):
    with pytest.raises(ValueError):
        HorizonV2Routing(**{**ALL_OFF, "announce_load_share": share})


def test_load_share_stretches_crowded_announcers_and_bills_the_period_header():
    algo = HorizonV2Routing(**{**ALL_OFF, "announce_load_share": 0.1})
    algo.on_ble_config(BleConfig(transfer_rate_bytes_per_s=1000.0))
    nodes, links = _star(algo)
    _settle(algo, links, until=60)
    sent = [(t, _tick(algo, float(t), links)) for t in range(60, 120)]
    hub = [(t, sizes[1]) for t, sizes in sent if 1 in sizes]
    # 11 entries of 9 bytes + the 2-byte period, heard by 10 leaves: 10 x 101 / (0.1 x 1000) s.
    assert algo._periods[1] == pytest.approx(10.1) and algo._periods[2] == 5.0
    assert {size for _, size in hub} == {11 * 9 + 2}
    assert all(b - a >= 10 for (a, _), (b, _) in zip(hub, hub[1:]))


def test_load_share_period_is_capped():
    algo = HorizonV2Routing(**{**ALL_OFF, "announce_load_share": 0.01})
    algo.on_ble_config(BleConfig(transfer_rate_bytes_per_s=1000.0))
    nodes, links = _star(algo)
    _settle(algo, links, until=60)
    # 10 x 101 / (0.01 x 1000) = 101 s uncapped.
    assert algo._periods[1] == 30.0


@pytest.mark.parametrize("share, kept", [(None, False), (0.1, True)])
def test_retention_follows_the_senders_own_period(share, kept):
    algo = HorizonV2Routing(**{**ALL_OFF, "announce_load_share": share})
    algo.on_ble_config(BleConfig(transfer_rate_bytes_per_s=1000.0))
    nodes, links = _star(algo)
    hub_announces, t = [], 0
    while len(hub_announces) < 5:
        if 1 in _tick(algo, float(t), links):
            hub_announces.append(t)
        t += 1
    last = hub_announces[-1]
    # Leaf 2 stops hearing the hub: its route to leaf 3 lives 3 x 10.1 s with
    # the share, entry_ttl_s = 15 s without.
    _settle(algo, links, start=last + 1, until=last + 26, lost={(1, 2)})
    assert (3 in algo._dist[2]) is kept
    _settle(algo, links, start=last + 26, until=last + 41, lost={(1, 2)})
    assert 3 not in algo._dist[2]


def _two_hubs(algo, leaves=10):
    # Hubs 1 and 2 both linked to leaves 3..leaves+2.
    nodes = {i: _Node(i, x=float(i)) for i in range(1, leaves + 3)}
    leaf_ids = range(3, leaves + 3)
    links = {h: [nodes[i] for i in leaf_ids] for h in (1, 2)}
    links.update({i: [nodes[1], nodes[2]] for i in leaf_ids})
    algo.on_simulation_start(nodes)
    return nodes, links


@pytest.mark.parametrize("fair", [False, True])
def test_truncation_keeps_hop_order_and_fair_mode_spreads_the_cut(fair):
    algo = HorizonV2Routing(**{**ALL_OFF, "fair_truncation": fair}, announce_entry_bytes=9, max_announce_bytes=45)
    nodes, links = _two_hubs(algo)
    _settle(algo, links)
    for h in (1, 2):
        assert algo._vectors[h][h] == (0, h)
        assert all(hops == 1 for dst, (hops, _) in algo._vectors[h].items() if dst != h)
    kept = (set(algo._vectors[1]) | set(algo._vectors[2])) - {1, 2}
    # By id, both hubs keep leaves 3-6; hashed per announcer, they keep different ones.
    assert (len(kept) > 4) is fair


def _ids(nodes):
    return [n.id for n in nodes]


@pytest.mark.parametrize("hops, tokens, expected", [
    (0, 4, [6, 2]),  # a copy that can still spray: anyone may take a replica
    (0, 1, []),      # last token: only its destination or a pull next hop
    (3, 4, []),      # inside the hop reserve (8 - horizon_hops): no more spray
])
def test_useful_links_only_drops_links_a_waiting_holder_cannot_use(hops, tokens, expected):
    algo = HorizonV2Routing(**{**ALL_OFF, "useful_links_only": True})
    nodes, links = _line(algo)
    nodes[1].buffer[1] = _msg(hops=hops, tokens=tokens)
    assert _ids(algo.select_links(nodes[1], [nodes[6], nodes[2]], 2)) == expected
    v1 = HorizonV2Routing(**ALL_OFF)
    v1.on_simulation_start(nodes)
    assert _ids(v1.select_links(nodes[1], [nodes[6], nodes[2]], 2)) == [6, 2]


def test_useful_links_only_still_dials_destinations_and_pull_next_hops():
    algo = HorizonV2Routing(**{**ALL_OFF, "useful_links_only": True})
    nodes, links = _line(algo)
    nodes[1].buffer[1] = _msg(tokens=1)
    assert _ids(algo.select_links(nodes[1], [nodes[6], nodes[5]], 2)) == [5]
    _settle(algo, links)
    assert _ids(algo.select_links(nodes[1], [nodes[6], nodes[2]], 2)) == [2]


def test_every_idea_on_runs_and_opens_fewer_connections():
    off = run_simulation(_small_config(), routing_algorithm=HorizonV2Routing(**ALL_OFF))
    on = run_simulation(_small_config(), routing_algorithm=HorizonV2Routing(**ALL_ON))
    assert on.messages_created == off.messages_created
    assert on.total_connection_energy_consumed_mah < off.total_connection_energy_consumed_mah


def test_sweep_parses_every_v2_argument():
    algo = sweep_routing.build_variant(
        "horizon_v2", "announce_load_share=0.1;fair_truncation=True;useful_links_only=True", seed=1,
    )
    assert (algo._load_share, algo._fair, algo._useful_links_only) == (0.1, True, True)
