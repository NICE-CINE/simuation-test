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
from test_routing_horizon import _line, _msg, _settle  # noqa: E402

ALL_OFF = {"useful_links_only": False}
ALL_ON = {"useful_links_only": True}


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


def _ids(nodes):
    return [n.id for n in nodes]


@pytest.mark.parametrize("hops, tokens, expected", [
    (0, 4, [6, 2]),  # a copy that can still spray: anyone may take a replica
    (0, 1, []),      # last token: dialed blind, only its destination or a pull next hop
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


def test_useful_links_only_does_not_dial_a_neighbor_that_met_the_destination():
    algo = HorizonV2Routing(**{**ALL_OFF, "useful_links_only": True})
    nodes, links = _line(algo)
    nodes[1].buffer[1] = _msg(tokens=1)
    algo.on_tick(100.0, {6: [nodes[5]], 1: [nodes[6], nodes[2]]})
    assert algo.decide(nodes[1].buffer[1], nodes[1], nodes[6], 100.0).name == "FORWARD"
    assert _ids(algo.select_links(nodes[1], [nodes[6], nodes[2]], 2)) == []


def test_useful_links_only_leaves_beacons_alone():
    algo = HorizonV2Routing(**{**ALL_OFF, "useful_links_only": True})
    nodes, links = _line(algo)
    nodes[1].is_beacon = True
    nodes[1].buffer[1] = _msg(tokens=1)
    assert _ids(algo.select_links(nodes[1], [nodes[6], nodes[2]], 2)) == [6, 2]


def test_every_idea_on_runs():
    off = run_simulation(_small_config(), routing_algorithm=HorizonV2Routing(**ALL_OFF))
    on = run_simulation(_small_config(), routing_algorithm=HorizonV2Routing(**ALL_ON))
    assert on.messages_created == off.messages_created
    assert on.messages_delivered > 0
    assert on.total_connection_energy_consumed_mah < off.total_connection_energy_consumed_mah


def test_sweep_parses_every_v2_argument():
    algo = sweep_routing.build_variant("horizon_v2", "useful_links_only=False", seed=1)
    assert algo._useful_links_only is False
    assert sweep_routing.build_variant("horizon_v2", "", seed=1)._useful_links_only is True
