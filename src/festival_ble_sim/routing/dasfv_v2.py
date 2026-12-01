from __future__ import annotations
from typing import Any, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from .base import RoutingDecision
from .dasfv import _FORWARD_REASON, _TOKENS, DasfVRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode

_REINJECTIONS = "reinjections"


class DasfVV2Routing(DasfVRouting):
    # Each v2 rule is a constructor switch whose off value is DASF-V's own
    # behavior (pinned by tests/test_routing_dasfv_v2.py); the defaults are
    # the v2 values, so scripts/sweep_routing.py can switch them off.
    def __init__(
        self,
        hold_when_destination_seen: bool = True,
        reinjection_schedule_s: Optional[Tuple[float, ...]] = (180.0, 600.0),
        k_min: int = 4,
        **kwargs: Any,
    ) -> None:
        super().__init__(k_min=k_min, **kwargs)
        self._hold_when_destination_seen = hold_when_destination_seen
        self._reinjection_schedule_s = tuple(reinjection_schedule_s or ())

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        if contact.has_message(message.msg_id):
            return RoutingDecision.IGNORE
        if self._reinjection_schedule_s and holder.id == message.src_id:
            self._maybe_reinject(message, holder, now)
        if message.routing_state.get(_TOKENS) == 0:
            return RoutingDecision.IGNORE
        # The holder hears the destination itself and the engine already gives
        # it the first link slot: handing the copy on only spends a hop and a
        # connection setup (DASF-V copies otherwise wander to the hop limit).
        if self._hold_when_destination_seen and self._recently_seen(holder.id, message.dst_id, now):
            return RoutingDecision.IGNORE
        return super().decide(message, holder, contact, now)

    def _maybe_reinject(self, message: Message, holder: "BaseNode", now: float) -> None:
        state = message.routing_state
        due = sum(1 for at_s in self._reinjection_schedule_s if now - message.creation_time >= at_s)
        done = state.get(_REINJECTIONS)
        state[_REINJECTIONS] = due
        if done is not None and _TOKENS in state and due > done:
            budget = self._initial_tokens(self._density(holder.id, now))
            state[_TOKENS] = min(self._l_max, state[_TOKENS] + (due - done) * budget)

    def on_forward(self, message: Message, holder: "BaseNode", contact: "BaseNode", forwarded_copy: Message) -> None:
        state = message.routing_state
        if (
            self._reinjection_schedule_s and holder.id == message.src_id
            and state.get(_FORWARD_REASON) in ("focus", "two_hop") and state.get(_TOKENS, 1) <= 1
        ):
            # The source keeps an empty copy to reinject from until the ack comes back.
            state.pop(_FORWARD_REASON)
            forwarded_copy.routing_state.pop(_FORWARD_REASON, None)
            forwarded_copy.routing_state[_TOKENS] = 1
            state[_TOKENS] = 0
            return
        super().on_forward(message, holder, contact, forwarded_copy)
