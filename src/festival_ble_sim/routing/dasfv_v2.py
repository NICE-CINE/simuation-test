from __future__ import annotations
from typing import Any, TYPE_CHECKING
from ..models import Message
from .base import RoutingDecision
from .dasfv import DasfVRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class DasfVV2Routing(DasfVRouting):
    # Each v2 rule is a constructor switch whose off value is DASF-V's own
    # behavior (pinned by tests/test_routing_dasfv_v2.py); the defaults are
    # the v2 values, so scripts/sweep_routing.py can switch them off.
    def __init__(self, hold_when_destination_seen: bool = True, k_min: int = 4, **kwargs: Any) -> None:
        super().__init__(k_min=k_min, **kwargs)
        self._hold_when_destination_seen = hold_when_destination_seen

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        if contact.has_message(message.msg_id):
            return RoutingDecision.IGNORE
        # The holder hears the destination itself and the engine already gives
        # it the first link slot: handing the copy on only spends a hop and a
        # connection setup (DASF-V copies otherwise wander to the hop limit).
        if self._hold_when_destination_seen and self._recently_seen(holder.id, message.dst_id, now):
            return RoutingDecision.IGNORE
        return super().decide(message, holder, contact, now)
