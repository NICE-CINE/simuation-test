from __future__ import annotations
from typing import Any
from .dasfv import DasfVRouting


class DasfVV2Routing(DasfVRouting):
    # Each v2 rule is a constructor switch whose off value is DASF-V's own
    # behavior (pinned by tests/test_routing_dasfv_v2.py); the defaults are
    # the v2 values, so scripts/sweep_routing.py can switch them off.
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
