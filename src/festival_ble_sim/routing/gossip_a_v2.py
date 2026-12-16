from __future__ import annotations
import math
from typing import Callable, Dict, List, Optional, TYPE_CHECKING
from .gossip_a import GossipARouting

if TYPE_CHECKING:
    from ..nodes import BaseNode

_LINK_CHOICES = ("nearest", "least_recent")


class GossipAV2Routing(GossipARouting):
    # Each idea is a constructor argument whose v1 value calls the parent
    # unchanged. seed is named, not left in **kwargs: sweep_routing.py only
    # passes the run seed to a constructor whose signature names it.
    def __init__(
        self,
        reserved_dst_slots: int = 1,
        link_choice: str = "nearest",
        link_memory_s: float = 600.0,
        seed: Optional[int] = 0,
        **kwargs,
    ) -> None:
        if reserved_dst_slots < 0:
            raise ValueError("reserved_dst_slots must be >= 0")
        if link_choice not in _LINK_CHOICES:
            raise ValueError(f"link_choice must be one of {_LINK_CHOICES}")
        if link_memory_s <= 0:
            raise ValueError("link_memory_s must be > 0")
        super().__init__(seed=seed, **kwargs)
        self._reserved_dst_slots = reserved_dst_slots
        self._link_choice = link_choice
        self._link_memory_s = link_memory_s
        # node -> {peer: last opening of a link between them}: a phone only
        # knows its own connections.
        self._linked: Dict[int, Dict[int, float]] = {}
        self._last_link_prune = 0.0
        self._tick_now = 0.0
        self._link_cap = True

    def on_ble_config(self, ble_config) -> None:
        super().on_ble_config(ble_config)
        # Without a link cap max_links is every neighbor: a reserve would only
        # drop the farthest ones.
        self._link_cap = ble_config.max_concurrent_links is not None

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        self._tick_now = now
        if self._linked and now - self._last_link_prune >= self._link_memory_s:
            self._last_link_prune = now
            horizon = now - self._link_memory_s
            for peers in self._linked.values():
                for peer in [p for p, t in peers.items() if t <= horizon]:
                    del peers[peer]
        super().on_tick(now, neighbors_by_node)

    def _v1_links(self) -> bool:
        return self._reserved_dst_slots == 0 and self._link_choice == "nearest"

    def _neighbor_rank(self, sender: "BaseNode", neighbors: List["BaseNode"]) -> Callable[["BaseNode"], float]:
        position = sender.position
        return lambda n: position.distance_squared_to(n.position)

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._v1_links():
            return super().select_links(sender, neighbors, max_links)
        now = self._tick_now
        # Same RSSI proxy as the base select_links.
        rank = self._neighbor_rank(sender, neighbors)
        # GOSSIP-A relays only see an anonymous tag (GOSSIP-A.md §2.2): the
        # reserve is for the destinations of the sender's own messages. A
        # relayed copy's destination keeps the base's "destinations first"
        # (inherited from v1) but only within the capped links. Without a
        # reserve every destination ranks first, as in the base.
        all_dsts = {m.dst_id for m in sender.buffer.values()}
        own = {m.dst_id for m in sender.buffer.values() if m.src_id == sender.id} if self._reserved_dst_slots else all_dsts
        relayed = all_dsts - own
        dsts = sorted((n for n in neighbors if n.id in own), key=rank)
        others = [n for n in neighbors if n.id not in own]
        if self._link_choice == "least_recent":
            linked = self._linked.get(sender.id, {})
            horizon = now - self._link_memory_s

            def last_link(n: "BaseNode") -> float:
                t = linked.get(n.id, -math.inf)
                return t if t > horizon else -math.inf

            others.sort(key=lambda n: (n.id not in relayed, last_link(n), rank(n)))
        else:
            others.sort(key=lambda n: (n.id not in relayed, rank(n)))
        # max_links is the sender's free slots: once it holds
        # max_concurrent_links - reserved_dst_slots links it only dials its own
        # destinations, which frees slots at both ends (soft cap: others may
        # still dial it).
        reserve = self._reserved_dst_slots if self._link_cap else 0
        chosen = (dsts + others[:max(0, max_links - reserve)])[:max_links]
        if self._link_choice == "least_recent":
            for n in chosen:
                self._linked.setdefault(sender.id, {})[n.id] = now
                self._linked.setdefault(n.id, {})[sender.id] = now
        return chosen


class GossipAV2EcoRouting(GossipAV2Routing):
    # Energy-oriented defaults; seed stays named for sweep_routing.py.
    def __init__(
        self,
        reserved_dst_slots: int = 3,
        link_choice: str = "least_recent",
        seed: Optional[int] = 0,
        **kwargs,
    ) -> None:
        super().__init__(reserved_dst_slots=reserved_dst_slots, link_choice=link_choice, seed=seed, **kwargs)
