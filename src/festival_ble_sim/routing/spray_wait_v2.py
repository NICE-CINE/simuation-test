from __future__ import annotations
import math
from typing import Dict, List, Optional, TYPE_CHECKING
from ..models import Message
from .base import RoutingDecision, per_destination_table_bytes
from .spray_and_wait import SprayAndWaitRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class SprayAndWaitV2Routing(SprayAndWaitRouting):
    def __init__(
        self,
        initial_copies: int = 8,
        useful_links_only: bool = False,
        delivery_acks: bool = False,
        focus_min_gain_s: Optional[float] = None,
    ) -> None:
        super().__init__(initial_copies)
        self._useful_links_only = useful_links_only
        self.uses_delivery_acks = delivery_acks
        self._focus_min_gain = focus_min_gain_s
        self._last_seen: Dict[int, Dict[int, float]] = {}

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._useful_links_only and all(self._copies_left(m) <= 1 for m in sender.buffer.values()):
            # Only the destination can take a waiting copy: a link to anyone
            # else costs a 12 s setup on both ends and holds a slot on each.
            dst_ids = {m.dst_id for m in sender.buffer.values()}
            neighbors = [n for n in neighbors if n.id in dst_ids]
        return super().select_links(sender, neighbors, max_links)

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        if self._focus_min_gain is not None:
            for node_id, neighbors in neighbors_by_node.items():
                row = self._last_seen.setdefault(node_id, {})
                for n in neighbors:
                    row[n.id] = now

    def connection_table_bytes(self, node: "BaseNode", peer: "BaseNode") -> int:
        # When node last met each destination the peer carries messages for:
        # what decide() reads about the contact.
        return 0 if self._focus_min_gain is None else per_destination_table_bytes(peer)

    def _seen(self, node_id: int, other_id: int) -> float:
        return self._last_seen.get(node_id, {}).get(other_id, -math.inf)

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        decision = super().decide(message, holder, contact, now)
        if (
            decision is RoutingDecision.IGNORE
            and self._focus_min_gain is not None
            and not contact.has_message(message.msg_id)
            and self._seen(contact.id, message.dst_id) > self._seen(holder.id, message.dst_id) + self._focus_min_gain
        ):
            return RoutingDecision.FORWARD
        return decision

    def on_forward(self, message: Message, holder: "BaseNode", contact: "BaseNode", forwarded_copy: Message) -> None:
        if self._copies_left(message) > 1:
            super().on_forward(message, holder, contact, forwarded_copy)
            return
        # Focus handoff: the single copy moves rather than splitting.
        forwarded_copy.routing_state["copies_left"] = 1
        holder.buffer.pop(message.msg_id, None)
