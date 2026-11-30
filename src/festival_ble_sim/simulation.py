from __future__ import annotations
import itertools
import math
import random
from typing import Callable, Dict, List, Optional
import simpy
from .beacons import place_beacons
from .config import SimulationConfig
from .energy import EnergyModel
from .metrics import MetricsCollector, SimulationReport
from .models import Position
from .mobility.base import MobilityModel
from .mobility.random_waypoint import RandomWaypointMobility
from .network import network_engine
from .nodes import BaseNode, BeaconNode, MobileNode
from .radio import crowd_range_m, max_range_m
from .routing.base import RoutingAlgorithm
from .routing.epidemic import EpidemicRouting
from .social import add_outside_friends, assign_friend_groups, draw_adopters
from .spatial import SpatialGrid
from .traffic import lost_process, reply_process, traffic_process
from .viz.history import SimulationHistory


def draw_charge_fraction(bins, weights: List[float], rng: random.Random) -> float:
    _, lo, hi = rng.choices(bins, weights=weights)[0]
    return rng.uniform(lo, hi)


def _after(env, delay_s: float, process):
    # Starts `process` (a generator) delay_s into the run: the warm-up.
    if delay_s > 0:
        yield env.timeout(delay_s)
    yield from process


def _mobile_process(env, node: MobileNode, config: SimulationConfig, grid: SpatialGrid):
    mesh_mah_per_tick = config.energy.background_current_ma * config.mobility.tick_interval_s / 3600.0
    phone_mah_per_tick = config.energy.phone_current_ma * config.mobility.tick_interval_s / 3600.0
    while True:
        yield env.timeout(config.mobility.tick_interval_s)
        if not node.on_site:
            continue
        if node.is_active and env.now > config.warmup_s:
            node.consume_energy(mesh_mah_per_tick, background=True)
            node.consume_energy(phone_mah_per_tick, mesh=False)
        old_x, old_y = node.position.x, node.position.y
        node.move(config.mobility.tick_interval_s, config.area)
        grid.update(node, old_x, old_y)


def _churn_process(env, node: MobileNode, arrival_time_s: float, departure_time_s: float):
    # is_active follows has_app: someone without the app arrives and leaves
    # like anyone else, but never joins the network.
    if arrival_time_s > 0:
        node.is_active = node.on_site = False
        yield env.timeout(arrival_time_s)
        node.on_site = True
        node.is_active = node.has_app
    remaining_s = departure_time_s - max(arrival_time_s, 0.0)
    if remaining_s > 0:
        yield env.timeout(remaining_s)
        node.is_active = node.on_site = False


def _history_recorder(env, history: SimulationHistory, mobile_nodes: Dict[int, MobileNode], tick_interval_s: float):
    # A dedicated process rather than hooking _mobile_process, so one
    # snapshot captures every node's post-move position for a given tick
    # instead of N per-node partial writes. Registered after every
    # _mobile_process below so SimPy's same-time event ordering guarantees
    # this fires after that tick's moves, not before.
    tick = 0
    while True:
        yield env.timeout(tick_interval_s)
        if tick % history.snapshot_every_ticks == 0:
            snapshot = {node_id: (node.position.x, node.position.y) for node_id, node in mobile_nodes.items() if node.is_active}
            history.position_snapshots.append((env.now, snapshot))
        tick += 1


def _progress_reporter(env, callback: Callable[[float], None], interval_s: float):
    while True:
        yield env.timeout(interval_s)
        callback(env.now)


def run_simulation(
    config: SimulationConfig,
    routing_algorithm: Optional[RoutingAlgorithm] = None,
    mobility_factory: Optional[Callable[[random.Random], MobilityModel]] = None,
    history: Optional[SimulationHistory] = None,
    progress_callback: Optional[Callable[[float], None]] = None,
    progress_interval_s: float = 10.0,
) -> SimulationReport:
    rng = random.Random(config.random_seed)
    routing_algorithm = routing_algorithm if routing_algorithm is not None else EpidemicRouting()
    if mobility_factory is None:
        mobility_factory = lambda node_rng: RandomWaypointMobility(config.mobility, rng=node_rng)
    energy_model = EnergyModel(config.energy)
    metrics = MetricsCollector(measure_until=config.warmup_s + config.duration_s)
    env = simpy.Environment()

    phone_range_m = max_range_m(config.ble.phone_radio)
    beacon_range_m = max_range_m(config.ble.beacon_radio)
    # Sized to the phone range, not max(phone, beacon): phones vastly
    # outnumber beacons in any realistic scenario, and SpatialGrid.get_nearby's
    # cost is driven by (candidates per cell) x (cells swept). Sizing cells to
    # the rarer, usually-larger beacon range would inflate candidates-per-cell
    # for every phone-originated query (the vast majority) just so beacon
    # queries (few, and cheaply covered by a larger cell_radius instead) stay
    # single-cell-radius too.
    # With body loss a phone's range shrinks with the crowd around it, down
    # to a few metres: smaller cells keep a dense-zone query from sweeping
    # the whole open-air range.
    cell_size_m = phone_range_m / 3.0 if config.ble.body_loss_db > 0.0 else phone_range_m
    grid = SpatialGrid(config.area.width_m, config.area.height_m, cell_size_m=cell_size_m)

    nodes: Dict[int, BaseNode] = {}
    id_counter = itertools.count(1)

    for position in place_beacons(config.area, config.beacons):
        node_id = next(id_counter)
        beacon = BeaconNode(
            node_id=node_id,
            position=position,
            radio_range_m=beacon_range_m,
            buffer_capacity=config.node_buffer_capacity,
            unlimited_power=config.beacons.unlimited_power,
            battery_mah=config.energy.battery_capacity_mah,
        )
        nodes[node_id] = beacon
        grid.insert(beacon)
        if history is not None:
            history.beacon_positions[node_id] = (position.x, position.y)

    mobile_nodes: Dict[int, MobileNode] = {}
    msg_id_counter = itertools.count(1)
    # Seeded apart from rng (str seeds are deterministic), so enabling
    # followups never shifts any existing draw.
    followup_rng = (
        random.Random(f"{config.random_seed}-followup") if config.traffic.followup_probability > 0 else None
    )
    charge_bins = config.energy.initial_charge_bins
    charge_weights = [share for share, _, _ in charge_bins]
    # Seeded apart too; with the default single (1.0, 1.0, 1.0) bin every
    # draw is exactly 1.0.
    charge_rng = random.Random(f"{config.random_seed}-charge")
    # Seeded apart and drawn only when a bin has a loss, like the options above.
    carry_bins = config.ble.carry_loss_bins
    carry_rng = random.Random(f"{config.random_seed}-carry") if any(loss > 0.0 for _, loss in carry_bins) else None
    # Who has the app is only known once friend groups are drawn: with
    # partial adoption the traffic processes wait here until then.
    partial_adoption = config.adoption_fraction < 1.0
    waiting_traffic = []
    for _ in range(config.num_festivaliers):
        node_id = next(id_counter)
        node_rng = random.Random(rng.randrange(1 << 30))
        mobility = mobility_factory(node_rng)
        mobile = MobileNode(
            node_id=node_id,
            mobility=mobility,
            radio_range_m=phone_range_m,
            buffer_capacity=config.node_buffer_capacity,
            battery_mah=config.energy.battery_capacity_mah,
            area=config.area,
            charge_fraction=draw_charge_fraction(charge_bins, charge_weights, charge_rng),
        )
        nodes[node_id] = mobile
        if carry_rng is not None:
            mobile.carry_loss_db = carry_rng.choices([loss for _, loss in carry_bins], [share for share, _ in carry_bins])[0]
            # The engine's crowd update (body loss on) recomputes it every tick.
            mobile.radio_range_m = crowd_range_m(config.ble.phone_radio, 0.0, 0.0, 1.0, mobile.carry_loss_db)
        mobile_nodes[node_id] = mobile
        grid.insert(mobile)
        mobility.set_clock(lambda: env.now)
        env.process(_mobile_process(env, mobile, config, grid))

        if config.churn.enabled:
            # Times count from the end of the warm-up.
            arrival_time_s = config.warmup_s + rng.uniform(*config.churn.arrival_window_s)
            departure_time_s = arrival_time_s + rng.uniform(*config.churn.session_duration_range_s)
            if arrival_time_s > 0 or departure_time_s < config.total_s:
                env.process(_churn_process(env, mobile, arrival_time_s, departure_time_s))

        traffic_rng = random.Random(rng.randrange(1 << 30))
        traffic = _after(env, config.warmup_s, traffic_process(
            env, mobile, mobile_nodes, config.traffic, metrics, msg_id_counter, traffic_rng, followup_rng
        ))
        if partial_adoption:
            waiting_traffic.append((mobile, traffic))
        else:
            env.process(traffic)

    groups = assign_friend_groups(list(mobile_nodes), config.social, random.Random(rng.randrange(1 << 30)))
    friends = add_outside_friends(groups, config.social, random.Random(f"{config.random_seed}-outside-friends"))
    if partial_adoption:
        # Seeded apart and drawn only below 1, like the other options.
        with_app = draw_adopters(
            list(mobile_nodes), groups, config.adoption_fraction, random.Random(f"{config.random_seed}-adoption")
        )
        for mobile, traffic in waiting_traffic:
            if mobile.id in with_app:
                env.process(traffic)
            else:
                mobile.has_app = mobile.is_active = False
    gps_rng = random.Random(rng.randrange(1 << 30))
    for node_id, mobile in mobile_nodes.items():
        if node_id in groups:
            members = [mobile_nodes[i] for i in sorted(groups[node_id] | {node_id})]
            start = mobile.mobility.join_group(mobile, members)
            if start is not None:
                old_x, old_y = mobile.position.x, mobile.position.y
                mobile.position = Position(min(max(start.x, 0.0), config.area.width_m),
                                           min(max(start.y, 0.0), config.area.height_m))
                grid.update(mobile, old_x, old_y)
    if config.traffic.lost_messages_per_hour > 0:
        lost_rng = random.Random(f"{config.random_seed}-lost")
        for node_id, mobile in mobile_nodes.items():
            if node_id in groups and mobile.has_app and hasattr(mobile.mobility, "lost_peers"):
                env.process(_after(env, config.warmup_s, lost_process(
                    env, mobile, mobile_nodes, config.traffic, metrics, msg_id_counter, lost_rng
                )))
    for node_id, mobile in mobile_nodes.items():
        # The friend graph is the app's: nobody is friends with a non-user.
        if mobile.has_app:
            mobile.friends = {f for f in friends.get(node_id, ()) if mobile_nodes[f].has_app}
        mobile.gps_noise_std_m = config.gps.noise_std_m
        mobile.gps_rng = gps_rng
        mobile.gps_fix_failure_probability = config.gps.fix_failure_probability

    if history is not None:
        env.process(_after(env, config.warmup_s, _history_recorder(
            env, history, mobile_nodes, config.mobility.tick_interval_s
        )))

    routing_algorithm.on_simulation_start(nodes)
    routing_algorithm.on_energy_model(energy_model)
    routing_algorithm.on_ble_config(config.ble)
    network_rng = random.Random(rng.randrange(1 << 30))
    on_delivery = None
    if config.traffic.reply_probability > 0:
        # Drawn only when replies are on, so runs without them stay identical.
        reply_rng = random.Random(network_rng.randrange(1 << 30))

        def on_delivery(message, receiver, now):
            if receiver.id not in mobile_nodes or reply_rng.random() >= config.traffic.reply_probability:
                return
            env.process(reply_process(
                env, mobile_nodes[receiver.id], message.src_id, reply_rng.uniform(*config.traffic.reply_delay_range_s),
                mobile_nodes, config.traffic, metrics, msg_id_counter, reply_rng,
            ))
    env.process(_after(env, config.warmup_s, network_engine(
        env, nodes, grid, routing_algorithm, energy_model, metrics,
        config.ble.contact_check_interval_s,
        ble_config=config.ble,
        beacon_config=config.beacons,
        rng=network_rng,
        event_log=history.events if history is not None else None,
        on_delivery=on_delivery,
    )))

    if progress_callback is not None:
        env.process(_progress_reporter(env, progress_callback, progress_interval_s))

    end_s = config.total_s
    env.run(until=end_s)
    if progress_callback is not None:
        progress_callback(end_s)

    phones = [n for n in nodes.values() if n.battery_capacity_mah != math.inf and n.has_app]
    energy_samples = [n.energy_consumed_mah for n in phones]
    dead_count = sum(1 for n in nodes.values() if n.battery_depleted)
    buffer_evictions = sum(n.buffer_evictions for n in nodes.values())
    return metrics.build_report(
        energy_samples, dead_count, buffer_evictions, [n.mesh_energy_consumed_mah for n in phones],
        [n.mesh_energy_consumed_mah - n.background_energy_consumed_mah for n in phones],
        [n.connection_energy_consumed_mah for n in phones],
    )
