from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from .tide import _REINJECTIONS, _TOKENS, TideRouting

if TYPE_CHECKING:
    from ..config import BleConfig
    from ..nodes import BaseNode


class TideV2Routing(TideRouting):
    # TIDE v2 (docs/algorithmes/specs/TIDE-V2.md): TideRouting with the ideas
    # of the 2026-12 ablation (latency or energy criterion). Their v1 values
    # stay TideRouting's defaults, which tide_g and tide_g2 inherit.
    def __init__(
        self,
        passive_dst_links_only: bool = True,
        dial_link_cap: Optional[int] = 3,
        reinjection_schedule_s: Tuple[float, float, float] = (60.0, 120.0, 600.0),
        seed: Optional[int] = 0,
        **kwargs: Any,
    ) -> None:
        super().__init__(reinjection_schedule_s=reinjection_schedule_s, seed=seed, **kwargs)
        self._passive_dst_links_only = passive_dst_links_only
        self._dial_link_cap = dial_link_cap
        self._engine_max_links: Optional[int] = None
        self._tick_now = 0.0

    def on_ble_config(self, ble_config: "BleConfig") -> None:
        super().on_ble_config(ble_config)
        self._engine_max_links = ble_config.max_concurrent_links

    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        super().on_tick(now, neighbors_by_node)
        self._tick_now = now

    def _passive(self, holder: "BaseNode", message: Message, now: float) -> bool:
        # A 0-token copy (island copy, source's shadow) is passive: it spreads
        # only through the island rule, which needs a contact already seen with
        # its destination in range, unknown before dialing (2-hop view, an
        # oracle inherited from v1). Not dialing blindly drops some island
        # links; the rule still wins. Unless the source's reinjection is due.
        state = message.routing_state
        if state.get(_TOKENS, 1) != 0:
            return False
        if self._reinjection and holder.id == message.src_id:
            step = state.get(_REINJECTIONS, 0)
            if step < len(self._reinjection_schedule):
                return now - message.creation_time < self._reinjection_schedule[step][0]
        return True

    def _ranked_picks(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        return super().select_links(sender, neighbors, max_links)

    # Reads _tick_now, set by on_tick: needs on_tick, which run_simulation always fires (ble_config is passed).
    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        messages = list(sender.buffer.values())
        dst_ids = {m.dst_id for m in messages}
        if self._passive_dst_links_only and all(self._passive(sender, m, self._tick_now) for m in messages):
            neighbors = [n for n in neighbors if n.id in dst_ids]
        picks = self._ranked_picks(sender, neighbors, max_links)
        if self._dial_link_cap is None or self._engine_max_links is None:
            return picks
        # The engine offers max_concurrent_links minus the links already held.
        room = self._dial_link_cap - (self._engine_max_links - max_links)
        kept = []
        for n in picks:
            if n.id in dst_ids:
                kept.append(n)
            elif room > 0:
                kept.append(n)
                room -= 1
        return kept
