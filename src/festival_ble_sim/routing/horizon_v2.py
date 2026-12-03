from __future__ import annotations
from typing import List, TYPE_CHECKING
from ..models import Message
from .fresh_spray import _TOKENS
from .horizon import HorizonRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class HorizonV2Routing(HorizonRouting):
    def __init__(self, useful_links_only: bool = True, **horizon_kwargs) -> None:
        super().__init__(**horizon_kwargs)
        self._useful_links_only = useful_links_only

    def _spreadable(self, message: Message, holder: "BaseNode") -> bool:
        return (
            message.routing_state.get(_TOKENS, self._initial_tokens) > 1
            and (message.ttl_hops is None or message.hops < message.ttl_hops - self._horizon)
            and self._pull_target(message, holder) is None
        )

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        # A waiting copy (one token) could still go to a neighbor that met its
        # destination or is fresher (fresh_spray's met_dst/focus), but who that is
        # is only known once connected (table billed per connection): dialing for
        # it blind is what costs the setups. Beacons have no battery to save.
        if (
            self._useful_links_only
            and not sender.is_beacon
            and not any(self._spreadable(m, sender) for m in sender.buffer.values())
        ):
            useful = {m.dst_id for m in sender.buffer.values()}
            useful.update(self._pull_target(m, sender) for m in sender.buffer.values())
            neighbors = [n for n in neighbors if n.id in useful]
        return super().select_links(sender, neighbors, max_links)
