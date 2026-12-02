from __future__ import annotations
from typing import List, Optional, TYPE_CHECKING
from .gossip_a import GossipARouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class GossipAV2Routing(GossipARouting):
    # Each idea is a constructor argument whose v1 value calls the parent
    # unchanged. seed is named, not left in **kwargs: sweep_routing.py only
    # passes the run seed to a constructor whose signature names it.
    def __init__(self, reserved_dst_slots: int = 3, seed: Optional[int] = 0, **kwargs) -> None:
        if reserved_dst_slots < 0:
            raise ValueError("reserved_dst_slots must be >= 0")
        super().__init__(seed=seed, **kwargs)
        self._reserved_dst_slots = reserved_dst_slots

    def _v1_links(self) -> bool:
        return self._reserved_dst_slots == 0

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._v1_links():
            return super().select_links(sender, neighbors, max_links)
        # Same RSSI proxy as the base select_links.
        position = sender.position
        # GOSSIP-A relays only see an anonymous tag (GOSSIP-A.md §2.2): the
        # reserve is for the destinations of the sender's own messages. A
        # relayed copy's destination keeps the base's "destinations first"
        # (inherited from v1) but only within the capped links.
        all_dsts = {m.dst_id for m in sender.buffer.values()}
        own = {m.dst_id for m in sender.buffer.values() if m.src_id == sender.id}
        relayed = all_dsts - own
        dsts = sorted((n for n in neighbors if n.id in own), key=lambda n: position.distance_squared_to(n.position))
        others = [n for n in neighbors if n.id not in own]
        others.sort(key=lambda n: (n.id not in relayed, position.distance_squared_to(n.position)))
        # max_links is the sender's free slots: once it holds
        # max_concurrent_links - reserved_dst_slots links it only dials its own
        # destinations, which frees slots at both ends (soft cap: others may
        # still dial it).
        return (dsts + others[:max(0, max_links - self._reserved_dst_slots)])[:max_links]
