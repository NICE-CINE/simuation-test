from __future__ import annotations
from typing import List, TYPE_CHECKING
from .spray_and_wait import SprayAndWaitRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class SprayAndWaitV2Routing(SprayAndWaitRouting):
    def __init__(self, initial_copies: int = 8, useful_links_only: bool = False, delivery_acks: bool = False) -> None:
        super().__init__(initial_copies)
        self._useful_links_only = useful_links_only
        self.uses_delivery_acks = delivery_acks

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._useful_links_only and all(self._copies_left(m) <= 1 for m in sender.buffer.values()):
            # Only the destination can take a waiting copy: a link to anyone
            # else costs a 12 s setup on both ends and holds a slot on each.
            dst_ids = {m.dst_id for m in sender.buffer.values()}
            neighbors = [n for n in neighbors if n.id in dst_ids]
        return super().select_links(sender, neighbors, max_links)
