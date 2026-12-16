from __future__ import annotations
import random
from typing import Dict, List, Optional, Set, Tuple, TYPE_CHECKING
from ..models import Message
from .base import RoutingDecision, band_ranked, check_band
from .spray_wait_v2 import SprayAndWaitV2Routing

if TYPE_CHECKING:
    from ..config import BleConfig
    from ..nodes import BaseNode

_SPRAY_SINCE = "spray_since"
_MOVE_WINDOW_S = 10.0
_MOVE_MIN_M = 3.0
_PURGE_EVERY_S = 60.0


class SprayAndWaitV3Routing(SprayAndWaitV2Routing):
    def __init__(
        self,
        initial_copies: int = 8,
        useful_links_only: bool = True,
        spray_band: Optional[Tuple[float, float]] = (0.3, 0.3),
        needed_dials_spare: Optional[int] = 1,
        skip_friends: bool = True,
        mover_first_s: float = 0.0,
        seed: Optional[int] = 0,
    ) -> None:
        check_band(spray_band)
        super().__init__(initial_copies, useful_links_only)
        self._spray_band = spray_band
        self._needed_dials_spare = needed_dials_spare
        self._skip_friends = skip_friends
        self._mover_first_s = mover_first_s
        self._band_rng = random.Random(f"{seed}-band") if spray_band is not None else None
        self._ble: Optional["BleConfig"] = None
        self._gave: Dict[Tuple[int, int], Set[int]] = {}
        self._nodes: Dict[int, "BaseNode"] = {}
        self._ref: Dict[int, Tuple[float, object]] = {}
        self._moving: Dict[int, bool] = {}
        self._tick_now = 0.0
        self._next_purge = _PURGE_EVERY_S

    def on_simulation_start(self, nodes: Dict[int, "BaseNode"]) -> None:
        super().on_simulation_start(nodes)
        self._nodes = nodes

    def on_ble_config(self, ble_config: "BleConfig") -> None:
        super().on_ble_config(ble_config)
        self._ble = ble_config

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        super().on_tick(now, neighbors_by_node)
        self._tick_now = now
        if now >= self._next_purge:
            # A key is only read for a message still in that node's buffer.
            self._next_purge = now + _PURGE_EVERY_S
            self._gave = {k: v for k, v in self._gave.items() if k[1] in self._nodes[k[0]].buffer}
        if self._mover_first_s <= 0.0:
            return
        # Each phone's own motion sensor: its displacement over the last window.
        for node_id, node in self._nodes.items():
            ref = self._ref.get(node_id)
            if ref is None:
                self._ref[node_id] = (now, node.position)
            elif now - ref[0] >= _MOVE_WINDOW_S:
                self._moving[node_id] = node.position.distance_to(ref[1]) >= _MOVE_MIN_M
                self._ref[node_id] = (now, node.position)

    def connection_table_bytes(self, node: "BaseNode", peer: "BaseNode") -> int:
        return 1 if self._mover_first_s > 0.0 else 0

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        decision = super().decide(message, holder, contact, now)
        if decision is RoutingDecision.IGNORE:
            return decision
        if self._skip_friends and contact.id in holder.friends and contact.id != message.dst_id:
            return RoutingDecision.IGNORE
        if self._mover_first_s > 0.0:
            since = message.routing_state.get(_SPRAY_SINCE, message.creation_time)
            if now - since < self._mover_first_s and not self._moving.get(contact.id, False):
                return RoutingDecision.IGNORE
        return decision

    def on_forward(self, message: Message, holder: "BaseNode", contact: "BaseNode", forwarded_copy: Message) -> None:
        super().on_forward(message, holder, contact, forwarded_copy)
        if self._needed_dials_spare is not None:
            self._gave.setdefault((holder.id, message.msg_id), set()).add(contact.id)
            self._gave.setdefault((contact.id, message.msg_id), set()).add(holder.id)
        if self._mover_first_s > 0.0:
            forwarded_copy.routing_state[_SPRAY_SINCE] = self._tick_now

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        messages = list(sender.buffer.values())
        spraying = [m for m in messages if self._copies_left(m) > 1]
        if not spraying:
            return super().select_links(sender, neighbors, max_links)
        dst_ids = {m.dst_id for m in messages}
        if self._skip_friends:
            neighbors = [n for n in neighbors if n.id in dst_ids or n.id not in sender.friends]
        if self._needed_dials_spare is not None:
            # Only what the phone itself remembers giving or receiving.
            neighbors = [
                n for n in neighbors
                if n.id in dst_ids or any(n.id not in self._gave.get((sender.id, m.msg_id), ()) for m in spraying)
            ]
        if self._spray_band is not None and self._ble is not None:
            ranked = band_ranked(sender, neighbors, self._spray_band, self._ble, self._band_rng)
        else:
            ranked = sorted(
                neighbors, key=lambda n: (n.id not in dst_ids, sender.position.distance_squared_to(n.position))
            )
        if self._needed_dials_spare is not None and self._ble is not None and self._ble.max_concurrent_links is not None:
            # Same count as tide_v2's dial_link_cap: links already held = engine max - offered.
            room = (
                sum((self._copies_left(m) - 1).bit_length() for m in spraying)
                + self._needed_dials_spare
                - (self._ble.max_concurrent_links - max_links)
            )
            kept = []
            for n in ranked:
                if n.id in dst_ids:
                    kept.append(n)
                elif room > 0:
                    kept.append(n)
                    room -= 1
            ranked = kept
        return ranked[:max_links]
