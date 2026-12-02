from __future__ import annotations
from typing import List, TYPE_CHECKING
from ..models import Message
from .fresh_spray import _TOKENS
from .horizon import HorizonRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class HorizonV2Routing(HorizonRouting):
    # horizon plus the ideas of docs/superpowers/specs/2026-11-30-horizon-v2-design.md
    # kept by the ablation, each behind a constructor argument whose v1 value turns it off.
    # useful_links_only: a holder whose every copy waits (last token, or inside the hop
    # reserve) only dials the destinations and the pull next hops of its copies.
    def __init__(self, useful_links_only: bool = True, **horizon_kwargs) -> None:
        super().__init__(**horizon_kwargs)
        self._useful_links_only = useful_links_only

    def _spreadable(self, message: Message, holder: "BaseNode") -> bool:
        # What HorizonRouting.decide may still hand to any contact: spare
        # tokens, outside the hop reserve, and no pull next hop (a copy that
        # has one only goes to it).
        return (
            message.routing_state.get(_TOKENS, self._initial_tokens) > 1
            and (message.ttl_hops is None or message.hops < message.ttl_hops - self._horizon)
            and self._pull_target(message, holder) is None
        )

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._useful_links_only and not any(self._spreadable(m, sender) for m in sender.buffer.values()):
            # Every copy waits for its destination or a pull next hop: a link
            # to anyone else costs a 12 s setup on both ends and holds a slot
            # on each (spray_wait_v2's useful_links_only).
            useful = {m.dst_id for m in sender.buffer.values()}
            useful.update(self._pull_target(m, sender) for m in sender.buffer.values())
            neighbors = [n for n in neighbors if n.id in useful]
        return super().select_links(sender, neighbors, max_links)
