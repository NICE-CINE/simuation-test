from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from .tide import _REINJECTIONS, _TOKENS, TideRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class TideV2Routing(TideRouting):
    # TIDE v2 (docs/algorithmes/specs/TIDE-V2.md): TideRouting with the ideas
    # of the 2026-12 ablation (latency or energy criterion). Their v1 values
    # stay TideRouting's defaults, which tide_g and tide_g2 inherit.
    def __init__(
        self,
        passive_dst_links_only: bool = True,
        reinjection_schedule_s: Tuple[float, float, float] = (60.0, 120.0, 600.0),
        max_syncs_per_minute: Optional[int] = None,
        seed: Optional[int] = 0,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            reinjection_schedule_s=reinjection_schedule_s, max_syncs_per_minute=max_syncs_per_minute, seed=seed, **kwargs
        )
        self._passive_dst_links_only = passive_dst_links_only
        self._tick_now = 0.0

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        super().on_tick(now, neighbors_by_node)
        self._tick_now = now

    def _passive(self, holder: "BaseNode", message: Message, now: float) -> bool:
        # A 0-token copy (island copy, source's shadow) can only reach its
        # destination, unless the source's next reinjection is due.
        state = message.routing_state
        if state.get(_TOKENS, 1) != 0:
            return False
        if self._reinjection and holder.id == message.src_id:
            step = state.get(_REINJECTIONS, 0)
            if step < len(self._reinjection_schedule):
                return now - message.creation_time < self._reinjection_schedule[step][0]
        return True

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._passive_dst_links_only:
            messages = list(sender.buffer.values())
            if all(self._passive(sender, m, self._tick_now) for m in messages):
                dst_ids = {m.dst_id for m in messages}
                neighbors = [n for n in neighbors if n.id in dst_ids]
        return super().select_links(sender, neighbors, max_links)
