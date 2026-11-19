from __future__ import annotations
import math
import random
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from .config import BeaconConfig, BleConfig
from .energy import EnergyModel
from .metrics import MetricsCollector
from .models import Message
from .nodes import BaseNode, BeaconNode
from .radio import crowd_loss_db, crowd_range_m, link_margin_db
from .routing.base import RoutingAlgorithm, RoutingDecision
from .spatial import SpatialGrid


def _purge_expired_messages(node: BaseNode, now: float) -> None:
    expired_ids = [mid for mid, m in node.buffer.items() if m.is_expired(now)]
    for mid in expired_ids:
        del node.buffer[mid]
    for table in (node.acked, node.outbox, node.delivered_ids):
        for mid in [mid for mid, expiry in table.items() if expiry < now]:
            del table[mid]


class _Connection:
    __slots__ = ("ready_at", "last_used", "advertised", "acks_sent", "tables_sent")

    def __init__(self, ready_at: float) -> None:
        self.ready_at = ready_at
        self.last_used = ready_at
        # Per side: message ids already listed in its summary vector, and
        # acks already sent, so each tick only sends what's new.
        self.advertised: Dict[int, Set[int]] = {}
        self.acks_sent: Dict[int, Set[int]] = {}
        self.tables_sent = False


def _compute_neighbors(
    nodes: Dict[int, BaseNode], grid: SpatialGrid, pair_reach: Optional[Callable[[BaseNode, BaseNode], float]] = None,
) -> Dict[int, List[BaseNode]]:
    # One grid query per active node per tick, shared by on_tick, the channel
    # load (ChannelState.next_tick) and the connections — computing this twice
    # per node per tick (as an earlier version of this file did) roughly
    # doubled SpatialGrid query cost network-wide.
    neighbors: Dict[int, List[BaseNode]] = {}
    for node_id, node in nodes.items():
        if not node.is_active:
            continue
        neighbors[node_id] = _active_nearby(node, grid, pair_reach)
    return neighbors


def _active_nearby(
    node: BaseNode, grid: SpatialGrid, pair_reach: Optional[Callable[[BaseNode, BaseNode], float]] = None,
) -> List[BaseNode]:
    # The grid still holds dead, departed and not-yet-arrived nodes: without
    # this filter they would take link slots, inflate the channel load and show
    # up as encounters in every algorithm's on_tick. Range is mutual: every
    # BLE packet is acknowledged by the other side, so a beacon can't reach a
    # phone that can't answer it.
    r = node.radio_range_m
    if pair_reach is not None:
        return [
            n for n in grid.get_nearby(node, r)
            if n.is_active and node.position.distance_squared_to(n.position) <= pair_reach(node, n) ** 2
        ]
    return [
        n for n in grid.get_nearby(node, r)
        if n.is_active and (n.radio_range_m >= r or node.position.distance_squared_to(n.position) <= n.radio_range_m ** 2)
    ]


def _pair_reach(ble_config: BleConfig) -> Callable[[BaseNode, BaseNode], float]:
    # With carry losses a link's range depends on both ends (their losses
    # add up), which the per-node mutual check can't express: two phones in
    # bags would connect where their mean margin is below zero. Beacons
    # carry nothing, so a link with one keeps the mutual range.
    cache: Dict[Tuple[float, float], float] = {}

    def reach(a: BaseNode, b: BaseNode) -> float:
        if a.is_beacon or b.is_beacon:
            return min(a.radio_range_m, b.radio_range_m)
        key = (max(a.crowd_density, b.crowd_density), a.carry_loss_db + b.carry_loss_db)
        r = cache.get(key)
        if r is None:
            r = cache[key] = crowd_range_m(
                ble_config.phone_radio, key[0], ble_config.body_loss_db, ble_config.body_width_m, key[1]
            )
        return r

    return reach


def _link_radio(ble_config: BleConfig, a: BaseNode, b: BaseNode):
    # A link is only as good as its weaker direction.
    weaker = a if a.radio_range_m <= b.radio_range_m else b
    return ble_config.beacon_radio if weaker.is_beacon else ble_config.phone_radio


def _update_connections(
    now: float,
    order: List[Any],
    neighbors_by_node: Dict[int, List[BaseNode]],
    snapshot: Dict[int, List[Message]],
    routing_algorithm: RoutingAlgorithm,
    ble_config: BleConfig,
    connections: Dict[Tuple[int, int], _Connection],
    energy_model: Optional[EnergyModel] = None,
    idle_closed: Optional[Dict[Tuple[int, int], Tuple[float, int, int]]] = None,
    pair_reach: Optional[Callable[[BaseNode, BaseNode], float]] = None,
) -> Dict[int, List[BaseNode]]:
    # connections: (low id, high id) -> _Connection, kept across
    # ticks. A pair must stay in range connection_setup_s before it can carry
    # anything (discovery + connection), keeps its slot on both ends while
    # in range, and is closed after connection_idle_timeout_s without data.
    # Only nodes with something to send open new ones, via select_links.
    # idle_closed (kept across ticks too): pairs closed for idleness, with
    # when and each end's buffer_additions then; such a pair is not redialed
    # within reconnect_backoff_s by an end that has stored nothing since.
    # Returns each node's usable (ready) links.
    nodes_by_id = dict(order)
    backoff = ble_config.reconnect_backoff_s if idle_closed is not None else 0.0
    for key in list(connections):
        a, b = nodes_by_id[key[0]], nodes_by_id[key[1]]
        conn = connections[key]
        reach = pair_reach(a, b) if pair_reach is not None else min(a.radio_range_m, b.radio_range_m)
        if not a.is_active or not b.is_active or a.position.distance_squared_to(b.position) > reach * reach:
            del connections[key]
        elif conn.ready_at <= now and now - conn.last_used >= ble_config.connection_idle_timeout_s:
            del connections[key]
            if backoff > 0.0:
                idle_closed[key] = (now, a.buffer_additions, b.buffer_additions)
    partners: Dict[int, List[int]] = {}
    for a_id, b_id in connections:
        partners.setdefault(a_id, []).append(b_id)
        partners.setdefault(b_id, []).append(a_id)
    max_links = ble_config.max_concurrent_links
    for node_id, node in order:
        if not snapshot.get(node_id) or node_id not in neighbors_by_node:
            continue
        taken = partners.setdefault(node_id, [])
        free = len(neighbors_by_node[node_id]) if max_links is None else max_links - len(taken)
        if free <= 0:
            continue
        candidates = [
            n for n in neighbors_by_node[node_id]
            if n.id not in taken and (max_links is None or len(partners.get(n.id, ())) < max_links)
        ]
        if backoff > 0.0 and idle_closed:
            candidates = [n for n in candidates if not _nothing_new(node, n, now, backoff, idle_closed)]
        for contact in routing_algorithm.select_links(node, candidates, free)[:free]:
            connections[(min(node_id, contact.id), max(node_id, contact.id))] = _Connection(
                now + ble_config.connection_setup_s
            )
            if energy_model is not None:
                node.consume_energy(energy_model.connection_setup_cost(), connection=True)
                contact.consume_energy(energy_model.connection_setup_cost(), connection=True)
            taken.append(contact.id)
            partners.setdefault(contact.id, []).append(node_id)
    links: Dict[int, List[BaseNode]] = {}
    for (a_id, b_id), conn in connections.items():
        if conn.ready_at <= now:
            links.setdefault(a_id, []).append(nodes_by_id[b_id])
            links.setdefault(b_id, []).append(nodes_by_id[a_id])
    return links


def _nothing_new(
    node: BaseNode, peer: BaseNode, now: float, backoff: float,
    idle_closed: Dict[Tuple[int, int], Tuple[float, int, int]],
) -> bool:
    key = (node.id, peer.id) if node.id < peer.id else (peer.id, node.id)
    closed = idle_closed.get(key)
    if closed is None:
        return False
    if now - closed[0] >= backoff:
        del idle_closed[key]
        return False
    return node.buffer_additions == (closed[1] if node.id < peer.id else closed[2])


_DENSITY_STEP = 0.02


def _update_crowd(
    nodes: Dict[int, BaseNode], grid: SpatialGrid, ble_config: BleConfig, ranges: Dict[Tuple[int, float], float],
) -> None:
    # People per m2 around each phone, counted in cells that tile the site,
    # and the range that density and its own carry loss leave it (ranges:
    # cache per density step and carry loss).
    # Beacons stand above the crowd: they keep their range and a density of
    # 0, so a phone-beacon link sees the phone's crowd.
    cols = max(1, round(grid.width_m / ble_config.crowd_density_cell_m))
    rows = max(1, round(grid.height_m / ble_config.crowd_density_cell_m))
    cell_w, cell_h = grid.width_m / cols, grid.height_m / rows
    counts: Dict[Tuple[int, int], int] = {}
    cells: Dict[int, Tuple[int, int]] = {}
    for node_id, node in nodes.items():
        if node.is_beacon or not node.on_site:
            continue
        cell = (
            min(max(int(node.position.x // cell_w), 0), cols - 1),
            min(max(int(node.position.y // cell_h), 0), rows - 1),
        )
        counts[cell] = counts.get(cell, 0) + 1
        cells[node_id] = cell
    cell_area = cell_w * cell_h
    for node_id, cell in cells.items():
        node = nodes[node_id]
        step = round(counts[cell] / cell_area / _DENSITY_STEP)
        key = (step, node.carry_loss_db)
        reach = ranges.get(key)
        if reach is None:
            reach = ranges[key] = crowd_range_m(
                ble_config.phone_radio, step * _DENSITY_STEP, ble_config.body_loss_db, ble_config.body_width_m,
                node.carry_loss_db,
            )
        node.crowd_density = step * _DENSITY_STEP
        node.radio_range_m = reach


@dataclass
class ChannelState:
    # duty_*: the share of its airtime budget each node transmitted last
    # tick; heard_*: the summed duty of each node's neighbors, the load it
    # hears. One tick of lag keeps it causal, and only what was actually put
    # on the air counts, not what sits in a buffer. sent_*: bytes each node
    # transmits this tick, next tick's duty. Data (connections) and control
    # (connectionless broadcasts) live on different channels.
    duty_data: Dict[int, float] = field(default_factory=dict)
    duty_control: Dict[int, float] = field(default_factory=dict)
    heard_data: Dict[int, float] = field(default_factory=dict)
    heard_control: Dict[int, float] = field(default_factory=dict)
    sent_data: Dict[int, float] = field(default_factory=dict)
    sent_control: Dict[int, float] = field(default_factory=dict)

    def next_tick(self, neighbors_by_node: Dict[int, List[BaseNode]], budget: float) -> "ChannelState":
        duty_data = {k: v / budget for k, v in self.sent_data.items()}
        duty_control = {k: v / budget for k, v in self.sent_control.items()}
        return ChannelState(
            duty_data, duty_control, _heard(duty_data, neighbors_by_node), _heard(duty_control, neighbors_by_node)
        )


def _heard(duty: Dict[int, float], neighbors_by_node: Dict[int, List[BaseNode]]) -> Dict[int, float]:
    # Neighbor lists are mutual, so a transmitter's neighbors are exactly
    # the nodes that hear it: summing from the (few) transmitters' side.
    heard: Dict[int, float] = {}
    for node_id, d in duty.items():
        for n in neighbors_by_node.get(node_id, ()):
            heard[n.id] = heard.get(n.id, 0.0) + d
    return heard


def _weak_signal_loss_probability(margin_db: float, ble_config: BleConfig) -> float:
    # Fades from 0 loss at/above the cutoff margin to weak_signal_max_probability
    # right at the receiver sensitivity floor (0 dB margin): a link near the
    # edge of range drops more packets than one deep inside it, on top of
    # (not instead of) congestion-driven loss.
    cutoff = ble_config.signal_margin_cutoff_db
    if margin_db >= cutoff:
        return 0.0
    if margin_db <= 0.0:
        return ble_config.weak_signal_max_probability
    return ble_config.weak_signal_max_probability * (1.0 - margin_db / cutoff)


class _Fades(dict):
    # The tick's fades (pair -> dB), plus what network_engine keeps across
    # ticks when BleConfig.shadowing_coherence_s > 0: memory maps a pair to
    # its last fade and when it was drawn.
    def __init__(self, now: float = 0.0, coherence_s: float = 0.0, memory: Optional[Dict] = None) -> None:
        super().__init__()
        self.now = now
        self.coherence_s = coherence_s
        self.memory = memory


def _pair_fade_db(a: BaseNode, b: BaseNode, radio, rng: Optional[random.Random], fades: Dict[Tuple[int, int], float]) -> float:
    # One fade per unordered pair per tick: the channel is reciprocal, and
    # the data and the summaries of a link can't see different fades. With
    # a memory (_Fades) the draw is the innovation of a Gauss-Markov
    # process: same variance, same number of rng draws, correlated in time.
    key = (min(a.id, b.id), max(a.id, b.id))
    fade = fades.get(key)
    if fade is None:
        fade = rng.gauss(0.0, radio.shadowing_std_db) if rng is not None and radio.shadowing_std_db > 0.0 else 0.0
        memory = getattr(fades, "memory", None)
        if memory is not None:
            previous = memory.get(key)
            if previous is not None:
                rho = math.exp(-(fades.now - previous[1]) / fades.coherence_s)
                fade = rho * previous[0] + math.sqrt(1.0 - rho * rho) * fade
            memory[key] = (fade, fades.now)
        fades[key] = fade
    return fade


def _link_failure_probability(
    sender: BaseNode,
    contact: BaseNode,
    ble_config: BleConfig,
    rng: Optional[random.Random],
    heard: Optional[Dict[int, float]],
    duty: Optional[Dict[int, float]],
    channels: int,
    fades: Optional[Dict[Tuple[int, int], float]] = None,
) -> float:
    # Shadowing (see radio.RadioParams.shadowing_std_db) makes the margin a
    # stochastic per-tick sample: an unlucky fade can push the received
    # power below the sensitivity floor even inside the range used to
    # shortlist neighbors, a true outage nothing gets through. With `fades`
    # (network_engine passes a fresh dict each tick) the sample is shared
    # by the pair; without, every call draws its own.
    radio = _link_radio(ble_config, sender, contact)
    distance_m = sender.position.distance_to(contact.position)
    if fades is None:
        margin_db = link_margin_db(distance_m, radio, rng)
    else:
        margin_db = link_margin_db(distance_m, radio) + _pair_fade_db(sender, contact, radio, rng, fades)
    if ble_config.body_loss_db > 0.0:
        # The denser end decides, as it does for the range (_update_crowd).
        margin_db -= crowd_loss_db(
            distance_m, max(sender.crowd_density, contact.crowd_density),
            ble_config.body_loss_db, ble_config.body_width_m,
        )
    margin_db -= sender.carry_loss_db + contact.carry_loss_db
    if margin_db < 0.0:
        return 1.0
    # Frequency hopping: a neighbor transmitting a share u of the time lands
    # on this packet's channel with probability ~u / channels, so the packet
    # survives the whole load L the receiver hears (minus the sender's own)
    # with probability exp(-L / channels). No cap: a packed crowd saturates.
    other_load = 0.0
    if heard is not None and duty is not None:
        other_load = max(0.0, heard.get(contact.id, 0.0) - duty.get(sender.id, 0.0))
    collision = 1.0 - math.exp(-other_load / channels)
    weak_signal = _weak_signal_loss_probability(margin_db, ble_config)
    return 1.0 - (1.0 - ble_config.packet_loss_base_probability) * (1.0 - weak_signal) * (1.0 - collision)


def _radio_budget_bytes(ble_config: BleConfig) -> float:
    return ble_config.transfer_rate_bytes_per_s * ble_config.contact_check_interval_s


def _send_control_broadcast(
    sender: BaseNode,
    size: int,
    neighbors: List[BaseNode],
    energy_model: EnergyModel,
    metrics: MetricsCollector,
    ble_config: BleConfig,
    rng: Optional[random.Random],
    channel: Optional[ChannelState],
    airtime_left: Dict[int, float],
    received: Dict[int, List[int]],
    now: float = 0.0,
    fades: Optional[Dict[Tuple[int, int], float]] = None,
) -> bool:
    # One connectionless broadcast to every active node in range: no link
    # slot, no acknowledgment and so no retransmission, each reception is
    # lost or not. Otherwise the same rules as data, so control-heavy
    # algorithms get no free ride: the shared airtime budget, the load on
    # the advertising channels, and tx/rx energy.
    if not sender.is_active:
        return False
    budget = _radio_budget_bytes(ble_config)
    left = airtime_left.get(sender.id, budget)
    if size > left:
        return False
    airtime_left[sender.id] = left - size
    sender.consume_energy(energy_model.cost_of_tx(size))
    metrics.record_overhead_bytes("control", size, now)
    if channel is not None:
        channel.sent_control[sender.id] = channel.sent_control.get(sender.id, 0.0) + size
    for contact in neighbors:
        # Neighbors are listed at tick start; a battery may have died since.
        if not contact.is_active:
            continue
        contact_left = airtime_left.get(contact.id, budget)
        if size > contact_left:
            continue
        airtime_left[contact.id] = contact_left - size
        failure = _link_failure_probability(
            sender, contact, ble_config, rng,
            channel.heard_control if channel is not None else None,
            channel.duty_control if channel is not None else None,
            ble_config.advertising_channels, fades,
        )
        if failure >= 1.0 or (rng is not None and failure > 0.0 and rng.random() < failure):
            metrics.record_packet_loss()
            continue
        contact.consume_energy(energy_model.cost_of_rx(size))
        received.setdefault(contact.id, []).append(sender.id)
    return True


def _exchange_metadata(
    a: BaseNode,
    b: BaseNode,
    conn: _Connection,
    routing_algorithm: RoutingAlgorithm,
    energy_model: EnergyModel,
    ble_config: BleConfig,
    rng: Optional[random.Random],
    channel: Optional[ChannelState],
    airtime_left: Dict[int, float],
    metrics: Optional[MetricsCollector] = None,
    now: float = 0.0,
    fades: Optional[Dict[Tuple[int, int], float]] = None,
) -> None:
    # What decide() and has_message() read about the peer has to cross the
    # link first, every tick, before any data: each side's summary vector
    # (only ids it hasn't listed yet on this connection), the acks the peer
    # asks for (ids it advertises that this side knows were delivered), and
    # once per connection the algorithm's tables. Billed like data on the
    # same link; if it doesn't fit this tick nothing is exchanged and it is
    # retried next tick.
    acks = routing_algorithm.uses_delivery_acks
    sides = []
    total = 0.0
    for x, y in ((a, b), (b, a)):
        ids = x.buffer.keys() | x.delivered_ids
        if acks:
            ids |= x.outbox.keys()
        new_ids = ids - conn.advertised.get(x.id, set())
        acks_out: List[int] = []
        if acks and x.acked:
            sent = conn.acks_sent.get(x.id, set())
            asked = y.buffer.keys() | y.outbox.keys()
            acks_out = [mid for mid in asked if mid in x.acked and mid not in sent]
        parts = {
            "summary": ble_config.summary_id_bytes * len(new_ids),
            "ack": routing_algorithm.ack_size_bytes * len(acks_out),
            "table": 0 if conn.tables_sent else routing_algorithm.connection_table_bytes(x, y),
        }
        size = sum(parts.values())
        sides.append((x, y, new_ids, acks_out, size, parts))
        total += size
    if total == 0:
        conn.tables_sent = True
        return
    failure = _link_failure_probability(
        a, b, ble_config, rng,
        channel.heard_data if channel is not None else None,
        channel.duty_data if channel is not None else None,
        ble_config.data_channels, fades,
    )
    if failure >= 1.0:
        return
    attempts = 1.0 / (1.0 - failure)
    budget = _radio_budget_bytes(ble_config)
    a_left, b_left = airtime_left.get(a.id, budget), airtime_left.get(b.id, budget)
    if total * attempts > min(a_left, b_left):
        return
    airtime_left[a.id] = a_left - total * attempts
    airtime_left[b.id] = b_left - total * attempts
    conn.tables_sent = True
    for x, y, new_ids, acks_out, size, parts in sides:
        if size == 0:
            continue
        if metrics is not None:
            for kind, nbytes in parts.items():
                metrics.record_overhead_bytes(kind, nbytes * attempts, now)
        x.consume_energy(energy_model.cost_of_tx(size) * attempts)
        y.consume_energy(energy_model.cost_of_rx(size) * attempts)
        if channel is not None:
            channel.sent_data[x.id] = channel.sent_data.get(x.id, 0.0) + size * attempts
        conn.advertised.setdefault(x.id, set()).update(new_ids)
        conn.acks_sent.setdefault(x.id, set()).update(acks_out)
        for mid in acks_out:
            y.learn_ack(mid, x.acked[mid])


def process_node_contacts(
    now: float,
    sender: BaseNode,
    grid: SpatialGrid,
    routing_algorithm: RoutingAlgorithm,
    energy_model: EnergyModel,
    metrics: MetricsCollector,
    messages: Optional[List[Message]] = None,
    ble_config: Optional[BleConfig] = None,
    rng: Optional[random.Random] = None,
    channel: Optional[ChannelState] = None,
    event_log: Optional[List[Dict[str, Any]]] = None,
    neighbors: Optional[List[BaseNode]] = None,
    on_delivery: Optional[Callable[[Message, BaseNode, float], None]] = None,
    airtime_left: Optional[Dict[int, float]] = None,
    fades: Optional[Dict[Tuple[int, int], float]] = None,
) -> List[int]:
    # Returns the contacts the sender put anything on the air towards:
    # network_engine reads it as connection activity.
    _purge_expired_messages(sender, now)

    if not sender.buffer or not sender.is_active:
        return []

    # Process only what sender held at tick start (or what the caller
    # passes explicitly). A message received from another node earlier
    # in this same tick must wait until next tick to be relayed further
    # — otherwise propagation speed depends on node iteration order.
    if messages is None:
        messages = list(sender.buffer.values())

    # neighbors, when given, are the links network_engine already assigned
    # (see _update_connections); otherwise this sender picks its own.
    if neighbors is None:
        neighbors = _active_nearby(sender, grid)
        if (
            ble_config is not None and ble_config.max_concurrent_links is not None
            and not routing_algorithm.advertising_bearer
        ):
            neighbors = routing_algorithm.select_links(sender, neighbors, ble_config.max_concurrent_links)

    # Per radio, not per link: one node's sends and receives this tick all
    # share its airtime. network_engine passes one dict for the whole tick so
    # a receiver busy with one sender has less left for the others.
    radio_budget_bytes = None
    if ble_config is not None:
        radio_budget_bytes = _radio_budget_bytes(ble_config)
    if airtime_left is None:
        airtime_left = {}

    if ble_config is not None and routing_algorithm.advertising_bearer:
        return _broadcast_messages(
            now, sender, neighbors, messages, routing_algorithm, energy_model, metrics, ble_config, rng, channel,
            event_log, on_delivery, airtime_left, fades,
        )

    sent_to: List[int] = []
    for contact in neighbors:
        if not contact.is_active:
            continue

        # A connection acknowledges every packet and resends the lost ones,
        # so loss costs airtime and energy (1 / (1 - p) attempts on average)
        # instead of dropping the message; only an outage carries nothing.
        attempts = 1.0
        if ble_config is not None:
            failure = _link_failure_probability(
                sender, contact, ble_config, rng,
                channel.heard_data if channel is not None else None,
                channel.duty_data if channel is not None else None,
                ble_config.data_channels, fades,
            )
            if failure >= 1.0:
                continue
            attempts = 1.0 / (1.0 - failure)

        for message in messages:
            if not sender.is_active:
                return sent_to
            if message.msg_id not in sender.buffer:
                continue
            if not contact.is_active:
                break

            is_delivery = _wanted(message, sender, contact, routing_algorithm, now)
            if is_delivery is None:
                continue

            # Budget only applies once something is actually sent: a message
            # the routing would ignore (or the contact already has) costs
            # neither airtime nor energy.
            airtime = message.size_bytes * attempts
            if radio_budget_bytes is not None:
                sender_left = airtime_left.get(sender.id, radio_budget_bytes)
                contact_left = airtime_left.get(contact.id, radio_budget_bytes)
                if airtime > min(sender_left, contact_left):
                    # Doesn't fit either radio's airtime left this tick; stays queued, retried next tick.
                    continue
                airtime_left[sender.id] = sender_left - airtime
                airtime_left[contact.id] = contact_left - airtime

            if not sent_to or sent_to[-1] != contact.id:
                sent_to.append(contact.id)
            if channel is not None:
                channel.sent_data[sender.id] = channel.sent_data.get(sender.id, 0.0) + airtime
            sender.consume_energy(energy_model.cost_of_tx(message.size_bytes) * attempts)
            contact.consume_energy(energy_model.cost_of_rx(message.size_bytes) * attempts)
            metrics.record_transmission(message, airtime)
            _hand_over(now, sender, contact, message, is_delivery, routing_algorithm, energy_model, metrics,
                       event_log, on_delivery, attempts, airtime_left, radio_budget_bytes, channel)
    return sent_to


def _broadcast_messages(
    now: float,
    sender: BaseNode,
    neighbors: List[BaseNode],
    messages: List[Message],
    routing_algorithm: RoutingAlgorithm,
    energy_model: EnergyModel,
    metrics: MetricsCollector,
    ble_config: BleConfig,
    rng: Optional[random.Random],
    channel: Optional[ChannelState],
    event_log: Optional[List[Dict[str, Any]]],
    on_delivery: Optional[Callable[[Message, BaseNode, float], None]],
    airtime_left: Dict[int, float],
    fades: Optional[Dict[Tuple[int, int], float]] = None,
) -> List[int]:
    # Connectionless bearer (Bluetooth Mesh advertising bearer): no
    # connection to wait for, each message goes out once to every neighbor
    # decide() picks, on the advertising channels' load; each reception is
    # lost or not, nothing is resent.
    budget = _radio_budget_bytes(ble_config)
    for message in messages:
        if not sender.is_active:
            break
        if message.msg_id not in sender.buffer:
            continue
        receivers = []
        for contact in neighbors:
            if contact.is_active:
                is_delivery = _wanted(message, sender, contact, routing_algorithm, now)
                if is_delivery is not None:
                    receivers.append((contact, is_delivery))
        left = airtime_left.get(sender.id, budget)
        if not receivers or message.size_bytes > left:
            continue
        airtime_left[sender.id] = left - message.size_bytes
        sender.consume_energy(energy_model.cost_of_tx(message.size_bytes))
        metrics.record_transmission(message, message.size_bytes)
        if channel is not None:
            channel.sent_control[sender.id] = channel.sent_control.get(sender.id, 0.0) + message.size_bytes
        for contact, is_delivery in receivers:
            contact_left = airtime_left.get(contact.id, budget)
            if message.size_bytes > contact_left:
                continue
            airtime_left[contact.id] = contact_left - message.size_bytes
            failure = _link_failure_probability(
                sender, contact, ble_config, rng,
                channel.heard_control if channel is not None else None,
                channel.duty_control if channel is not None else None,
                ble_config.advertising_channels, fades,
            )
            if failure >= 1.0 or (rng is not None and failure > 0.0 and rng.random() < failure):
                metrics.record_packet_loss(message)
                continue
            contact.consume_energy(energy_model.cost_of_rx(message.size_bytes))
            _hand_over(now, sender, contact, message, is_delivery, routing_algorithm, energy_model, metrics,
                       event_log, on_delivery)
    # No connection to keep alive.
    return []


def _wanted(
    message: Message, sender: BaseNode, contact: BaseNode, routing_algorithm: RoutingAlgorithm, now: float,
) -> Optional[bool]:
    # None: nothing to send this contact; else whether it is the delivery.
    if contact.id == message.dst_id:
        return None if contact.has_message(message.msg_id) else True
    # Network-layer hop TTL only caps relaying, not direct delivery: a
    # holder still carries and can hand off a hop-exhausted message straight
    # to its destination, it just stops spreading it to other relays — the
    # same "wait phase" semantics Spray & Wait already uses for its last copy.
    if message.hop_limit_reached():
        return None
    if routing_algorithm.decide(message, sender, contact, now) is not RoutingDecision.FORWARD:
        return None
    return False


def _hand_over(
    now: float,
    sender: BaseNode,
    contact: BaseNode,
    message: Message,
    is_delivery: bool,
    routing_algorithm: RoutingAlgorithm,
    energy_model: EnergyModel,
    metrics: MetricsCollector,
    event_log: Optional[List[Dict[str, Any]]],
    on_delivery: Optional[Callable[[Message, BaseNode, float], None]],
    attempts: float = 1.0,
    airtime_left: Optional[Dict[int, float]] = None,
    radio_budget_bytes: Optional[float] = None,
    channel: Optional[ChannelState] = None,
) -> None:
    copy = replace(message, hops=message.hops + 1, routing_state=dict(message.routing_state))
    if is_delivery:
        contact.mark_delivered(copy.msg_id, copy.creation_time + copy.ttl_s)
        if routing_algorithm.uses_delivery_acks:
            # The destination acks straight back on this connection: same
            # resends, airtime and channel load as the data it answers. The
            # airtime may overshoot the tick's budget by an ack at most (it
            # can't be deferred), the next sends just find less left.
            expiry = copy.creation_time + copy.ttl_s
            contact.acked[copy.msg_id] = expiry
            sender.learn_ack(copy.msg_id, expiry)
            ack_airtime = routing_algorithm.ack_size_bytes * attempts
            contact.consume_energy(energy_model.cost_of_tx(routing_algorithm.ack_size_bytes) * attempts)
            sender.consume_energy(energy_model.cost_of_rx(routing_algorithm.ack_size_bytes) * attempts)
            metrics.record_overhead_bytes("ack", ack_airtime, now)
            if airtime_left is not None and radio_budget_bytes is not None:
                for node in (sender, contact):
                    airtime_left[node.id] = max(0.0, airtime_left.get(node.id, radio_budget_bytes) - ack_airtime)
            if channel is not None:
                channel.sent_data[contact.id] = channel.sent_data.get(contact.id, 0.0) + ack_airtime
        if copy.src_position is not None:
            contact.record_known_position(copy.src_id, copy.src_position, copy.creation_time)
        metrics.record_delivery(copy, now)
        routing_algorithm.on_delivered(copy, sender)
        if on_delivery is not None:
            on_delivery(copy, contact, now)
    else:
        contact.store_message(copy, choose_victim=lambda node: routing_algorithm.choose_eviction(node, now))
        routing_algorithm.on_forward(message, sender, contact, copy)
    if event_log is not None:
        event_log.append(_relay_event(now, sender.id, contact.id, copy, is_delivery))

def _relay_event(now: float, from_id: int, to_id: int, message: Message, delivered: bool, backhaul: bool = False) -> Dict[str, Any]:
    event = {
        "time": now, "from": from_id, "to": to_id, "delivered": delivered,
        "msg": message.msg_id, "hops": message.hops,
        "src": message.src_id, "dst": message.dst_id, "created": message.creation_time,
    }
    if backhaul:
        event["backhaul"] = True
    return event


def beacon_backhaul_relay(
    now: float,
    beacon_ids: List[int],
    nodes: Dict[int, BaseNode],
    snapshot: Dict[int, List[Message]],
    metrics: MetricsCollector,
    contact_check_interval_s: float = 1.0,
    beacon_config: Optional[BeaconConfig] = None,
    rng: Optional[random.Random] = None,
    event_log: Optional[List[Dict[str, Any]]] = None,
) -> None:
    # Simulates a WiFi/wired backhaul between fixed beacons: no radio-range
    # check, no BLE bandwidth/contention, and (like the hop count it
    # deliberately never increments) no BLE mesh network-layer hop TTL
    # either — it's a separate wired backbone, not a mesh relay. It isn't
    # perfectly instant or lossless though: see BeaconConfig.backhaul_latency_s
    # / backhaul_loss_probability. Reads only the pre-tick snapshot and
    # writes into other beacons' live buffers, so a message relayed here
    # only becomes visible for further relay (BLE or backhaul) starting
    # next tick — preserving the tick-snapshot invariant. A message not yet
    # attempted (still "in flight") or lost this tick is retried
    # automatically next tick, since the source still holds it and the
    # target still doesn't.
    if len(beacon_ids) < 2:
        return

    attempt_prob = 1.0
    loss_prob = 0.0
    if beacon_config is not None:
        attempt_prob = min(1.0, contact_check_interval_s / beacon_config.backhaul_latency_s)
        loss_prob = beacon_config.backhaul_loss_probability

    for src_id in beacon_ids:
        source = nodes[src_id]
        if not source.is_active:
            continue
        for message in snapshot[src_id]:
            if message.msg_id not in source.buffer or message.is_expired(now):
                continue
            for dst_id in beacon_ids:
                if dst_id == src_id:
                    continue
                target = nodes[dst_id]
                if not target.is_active or target.has_message(message.msg_id):
                    continue
                if rng is not None and attempt_prob < 1.0 and rng.random() >= attempt_prob:
                    continue
                if rng is not None and loss_prob > 0.0 and rng.random() < loss_prob:
                    metrics.record_backhaul_loss(message)
                    continue
                relayed = replace(message, routing_state=dict(message.routing_state))
                target.store_message(relayed)
                metrics.record_backhaul_transmission(message)
                if event_log is not None:
                    event_log.append(_relay_event(now, src_id, dst_id, relayed, False, backhaul=True))


def _share_beacon_acks(beacons: List[BaseNode]) -> None:
    # The backhaul is a separate backbone: whatever one beacon learned,
    # they all know.
    merged: Dict[int, float] = {}
    for beacon in beacons:
        merged.update(beacon.acked)
    for beacon in beacons:
        for mid in merged.keys() - beacon.acked.keys():
            beacon.learn_ack(mid, merged[mid])


def network_engine(
    env,
    nodes: Dict[int, BaseNode],
    grid: SpatialGrid,
    routing_algorithm: RoutingAlgorithm,
    energy_model: EnergyModel,
    metrics: MetricsCollector,
    contact_check_interval_s: float,
    ble_config: Optional[BleConfig] = None,
    beacon_config: Optional[BeaconConfig] = None,
    rng: Optional[random.Random] = None,
    event_log: Optional[List[Dict[str, Any]]] = None,
    on_delivery: Optional[Callable[[Message, BaseNode, float], None]] = None,
):
    beacon_ids = [node_id for node_id, node in nodes.items() if isinstance(node, BeaconNode)]
    channel: Optional[ChannelState] = ChannelState() if ble_config is not None else None
    connections: Dict[Tuple[int, int], _Connection] = {}
    idle_closed: Dict[Tuple[int, int], Tuple[float, int, int]] = {}
    crowd_ranges: Dict[Tuple[int, float], float] = {}
    pair_reach = (
        _pair_reach(ble_config)
        if ble_config is not None and any(loss > 0.0 for _, loss in ble_config.carry_loss_bins) else None
    )
    coherence_s = ble_config.shadowing_coherence_s if ble_config is not None else 0.0
    fade_memory: Optional[Dict[Tuple[int, int], Tuple[float, float]]] = {} if coherence_s > 0.0 else None
    next_sweep = 0.0
    while True:
        yield env.timeout(contact_check_interval_s)
        now = env.now
        if now >= next_sweep:
            # Pairs that parted long ago: both tables would otherwise grow
            # with every pair that ever met.
            next_sweep = now + 60.0
            if ble_config is not None:
                for key in [k for k, v in idle_closed.items() if now - v[0] >= ble_config.reconnect_backoff_s]:
                    del idle_closed[key]
            if fade_memory:
                for key in [k for k, v in fade_memory.items() if now - v[1] > 5.0 * coherence_s]:
                    del fade_memory[key]
        if ble_config is not None and ble_config.body_loss_db > 0.0:
            _update_crowd(nodes, grid, ble_config, crowd_ranges)
        if routing_algorithm.uses_delivery_acks and len(beacon_ids) > 1:
            _share_beacon_acks([nodes[b] for b in beacon_ids if nodes[b].is_active])
        snapshot = {node_id: list(node.buffer.values()) for node_id, node in nodes.items()}
        beacon_backhaul_relay(
            now, beacon_ids, nodes, snapshot, metrics,
            contact_check_interval_s=contact_check_interval_s,
            beacon_config=beacon_config,
            rng=rng,
            event_log=event_log,
        )
        neighbors_by_node = _compute_neighbors(nodes, grid, pair_reach) if ble_config is not None else None
        broadcasts: Dict[int, int] = {}
        if neighbors_by_node is not None:
            routing_algorithm.on_tick(now, neighbors_by_node)
            broadcasts = routing_algorithm.control_broadcasts(now)
            channel = channel.next_tick(neighbors_by_node, _radio_budget_bytes(ble_config))
        airtime_left: Dict[int, float] = {}
        fades: Dict[Tuple[int, int], float] = _Fades(now, coherence_s, fade_memory)
        received: Dict[int, List[int]] = {}
        sent: List[int] = []
        # Senders compete for receivers' airtime, so a fixed order would let
        # the lowest ids (the beacons) always win it.
        order = list(nodes.items())
        if rng is not None:
            rng.shuffle(order)
        links = (
            _update_connections(
                now, order, neighbors_by_node, snapshot, routing_algorithm, ble_config, connections, energy_model,
                idle_closed, pair_reach,
            )
            if neighbors_by_node is not None and not routing_algorithm.advertising_bearer else None
        )
        if links is not None:
            for node_id, node_links in links.items():
                if len(node_links) > 1:
                    nodes[node_id].consume_energy(
                        energy_model.connection_holding_cost(len(node_links), contact_check_interval_s),
                        connection=True,
                    )
        if links is not None:
            for (a_id, b_id), conn in connections.items():
                if conn.ready_at <= now:
                    _exchange_metadata(
                        nodes[a_id], nodes[b_id], conn, routing_algorithm, energy_model, ble_config, rng, channel,
                        airtime_left, metrics, now, fades,
                    )
        for node_id, sender in order:
            # A node's control broadcast goes out at its turn, just before its
            # data: no global priority of control over data or the reverse.
            if node_id in broadcasts and sender.is_active and _send_control_broadcast(
                sender, broadcasts[node_id], neighbors_by_node.get(node_id, []), energy_model, metrics,
                ble_config, rng, channel, airtime_left, received, now, fades,
            ):
                sent.append(node_id)
            sent_to = process_node_contacts(
                now, sender, grid, routing_algorithm, energy_model, metrics,
                messages=snapshot[node_id],
                ble_config=ble_config,
                rng=rng,
                channel=channel,
                event_log=event_log,
                neighbors=(
                    links.get(node_id, []) if links is not None
                    else neighbors_by_node.get(node_id, []) if neighbors_by_node is not None else None
                ),
                on_delivery=on_delivery,
                airtime_left=airtime_left,
                fades=fades,
            )
            for contact_id in sent_to:
                key = (min(node_id, contact_id), max(node_id, contact_id))
                if key in connections:
                    connections[key].last_used = now
        if broadcasts:
            routing_algorithm.on_control_received(now, received, sent)
