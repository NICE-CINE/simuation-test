from __future__ import annotations
from abc import ABC, abstractmethod
import random
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from ..radio import crowd_loss_db, link_margin_db

if TYPE_CHECKING:
    from ..config import BleConfig
    from ..energy import EnergyModel
    from ..nodes import BaseNode


def per_destination_table_bytes(peer: "BaseNode", entry_bytes: int = 8) -> int:
    # The usual table answer: one entry (id + value) per destination the
    # peer carries messages for, e.g. when this node last met it.
    return entry_bytes * len({m.dst_id for m in peer.buffer.values()})


def rssi_range_fraction(sender: "BaseNode", neighbor: "BaseNode", ble: "BleConfig", rng: random.Random) -> float:
    # What a phone can tell from an advertisement's RSSI before connecting:
    # its margin over the receiver sensitivity, with a fresh shadowing draw
    # and the same crowd and carry losses as the engine's link margin. With
    # the log-distance model, margin m puts the neighbor at
    # 10^(-m / (10 n)) of the range those losses leave, so the result is a
    # noisy fraction of the current (crowd-shrunk) range, no GPS needed.
    radio = ble.phone_radio
    distance_m = sender.position.distance_to(neighbor.position)
    margin_db = link_margin_db(distance_m, radio, rng)
    if ble.body_loss_db > 0.0:
        margin_db -= crowd_loss_db(
            distance_m, max(sender.crowd_density, neighbor.crowd_density), ble.body_loss_db, ble.body_width_m
        )
    margin_db -= sender.carry_loss_db + neighbor.carry_loss_db
    return 10.0 ** (-margin_db / (10.0 * radio.path_loss_exponent))


def band_ranked(
    sender: "BaseNode",
    neighbors: List["BaseNode"],
    band: Tuple[float, float],
    ble: "BleConfig",
    rng: random.Random,
) -> List["BaseNode"]:
    # Like the default select_links ranking (destinations first) but past
    # the destinations, neighbors whose RSSI-estimated range fraction falls
    # in band come first, farthest first, then the rest by gap to the band:
    # nearest-first keeps copies within a few metres of the source.
    low, high = band
    dst_ids = {m.dst_id for m in sender.buffer.values()}
    ratios = {n.id: rssi_range_fraction(sender, n, ble, rng) for n in neighbors}

    def key(n: "BaseNode") -> Tuple[bool, float, float]:
        ratio = ratios[n.id]
        return (n.id not in dst_ids, max(low - ratio, ratio - high, 0.0), -ratio)

    return sorted(neighbors, key=key)


class RoutingDecision(Enum):
    FORWARD = auto()
    IGNORE = auto()


class RoutingAlgorithm(ABC):
    # True: the engine spreads delivery acks over connections (the
    # destination mints one, each side acks the ids the other advertises, a
    # node that learns one drops its copy), billing ack_size_bytes each.
    # Never a global "delivered" set: a node only knows what reached it.
    uses_delivery_acks = False
    # ~210 bytes: a Nice app delivery receipt on the wire (docs/radio/mesures.md).
    ack_size_bytes = 210
    # True: data goes out connectionless (Bluetooth Mesh's advertising
    # bearer): no connection setup or slots, one broadcast per message to
    # the neighbors decide() picks, receptions lost rather than resent.
    advertising_bearer = False

    @abstractmethod
    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        # FORWARD is only an intention: the engine may still drop the copy
        # (link budget, packet loss) without calling on_forward. Anything
        # that assumes the copy arrived (token splits, "reached X" flags,
        # dropping the holder's copy) belongs in on_forward/on_delivered.
        # >>> POINT D'INJECTION : tes propres algos de routage
        # (Spray & Wait, PRoPHET, scoring base sur les bornes...)
        ...

    def on_simulation_start(self, nodes: Dict[int, "BaseNode"]) -> None:
        pass

    def on_energy_model(self, energy_model: "EnergyModel") -> None:
        # The run's own costs, for algorithms that bill extra traffic (acks,
        # beacons) themselves instead of letting the engine charge it.
        pass

    def on_ble_config(self, ble_config: "BleConfig") -> None:
        # The run's radio settings (airtime per tick), for algorithms that
        # size their own control traffic.
        pass

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        # Every in-range pair this tick, whether or not anything is sent:
        # decide() alone only sees contacts where the holder has a message,
        # which undersamples contact-history-driven algorithms.
        pass

    def control_broadcasts(self, now: float) -> Dict[int, int]:
        # {node_id: bytes} each node broadcasts this tick (announces, distance
        # vectors), called right after on_tick. The engine sends each one at
        # its node's turn, before that node's data, with the same airtime
        # budget and tx/rx energy as data, on the advertising channels'
        # load, lost rather than resent (no connection).
        return {}

    def on_control_received(self, now: float, received: Dict[int, List[int]], sent: List[int]) -> None:
        # {receiver_id: [sender_ids]} whose control_broadcasts got through,
        # and the senders whose broadcast actually went out (not backed off,
        # within airtime), once per tick after all data has been sent.
        pass

    def on_delivered(self, message: Message, holder: "BaseNode") -> None:
        pass

    def connection_table_bytes(self, node: "BaseNode", peer: "BaseNode") -> int:
        # Bytes `node` sends `peer` once their connection is up for the
        # algorithm's own state (encounter times, predictabilities,
        # utilities) that decide() then reads about the peer.
        return 0

    def on_forward(self, message: Message, holder: "BaseNode", contact: "BaseNode", forwarded_copy: Message) -> None:
        # Called right after `forwarded_copy` has been created (independent
        # routing_state dict) and stored in `contact`'s buffer. Lets an
        # algorithm split per-copy state asymmetrically between the holder's
        # remaining copy and the newly forwarded one (e.g. Spray & Wait).
        pass

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        # Which neighbors get the sender's limited concurrent links
        # (BleConfig.max_concurrent_links). Real BLE stacks only sustain a
        # handful of simultaneous GATT connections. By default the
        # destinations of what the sender carries come first (a phone
        # recognizes them in their advertisements; in a packed crowd the
        # destination is otherwise never among the few nearest), then the
        # closest contacts (stronger link/RSSI proxy). Squared distance sorts
        # identically to real distance without paying for the sqrt.
        dst_ids = {m.dst_id for m in sender.buffer.values()}
        ranked = sorted(
            neighbors, key=lambda n: (n.id not in dst_ids, sender.position.distance_squared_to(n.position))
        )
        return ranked[:max_links]

    def choose_eviction(self, node: "BaseNode", now: float) -> Optional[int]:
        # Called when a forwarded copy lands in a full buffer. None (or an id
        # not in the buffer) keeps BaseNode's default FIFO eviction.
        return None
