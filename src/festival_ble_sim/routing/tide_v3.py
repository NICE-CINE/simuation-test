from __future__ import annotations
import random
from typing import Any, List, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from .base import RoutingDecision, band_ranked, check_band
from .tide import _L0, _REINJECTIONS, _TOKENS
from .tide_v2 import TideV2Routing

if TYPE_CHECKING:
    from ..config import BleConfig
    from ..nodes import BaseNode


class TideV3Routing(TideV2Routing):
    # TIDE v3 (docs/algorithmes/specs/TIDE-V3.md): TideV2Routing with two
    # latency ideas; None / 1.0 give tide_v2 back exactly.
    def __init__(
        self,
        spray_band: Optional[Tuple[float, float]] = (0.3, 0.45),
        far_dst_factor: float = 1.5,
        near_window_s: float = 300.0,
        seed: Optional[int] = 0,
        **kwargs: Any,
    ) -> None:
        check_band(spray_band)
        super().__init__(seed=seed, **kwargs)
        self._spray_band = spray_band
        self._far_dst_factor = far_dst_factor
        self._near_window_s = near_window_s
        # Own stream, only drawn when the band is on, so off shifts no draw.
        self._band_rng = random.Random(f"{seed}-band") if spray_band is not None else None
        self._ble: Optional["BleConfig"] = None

    def on_ble_config(self, ble_config: "BleConfig") -> None:
        super().on_ble_config(ble_config)
        self._ble = ble_config

    def _ranked_picks(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        # tokens > 1 = spray phase; a copy with no tokens yet is the source's new message.
        if (
            self._spray_band is None
            or self._ble is None
            or not any(m.routing_state.get(_TOKENS, 2) > 1 for m in sender.buffer.values())
        ):
            return super()._ranked_picks(sender, neighbors, max_links)
        return band_ranked(sender, neighbors, self._spray_band, self._ble, self._band_rng)[:max_links]

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        state = message.routing_state
        if (
            self._far_dst_factor != 1.0
            and _TOKENS not in state
            and holder.id == message.src_id
            and not contact.has_message(message.msg_id)
        ):
            # The source's own encounter memory, nothing read from a contact.
            met = self._last_met.get(holder.id, {}).get(message.dst_id)
            l0 = self._initial_tokens(holder.id)
            if met is None or now - met > self._near_window_s:
                l0 = min(self._l_max, round(l0 * self._far_dst_factor))
            state[_L0] = state[_TOKENS] = l0
            state[_REINJECTIONS] = 0
        return super().decide(message, holder, contact, now)
