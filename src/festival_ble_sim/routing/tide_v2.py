from __future__ import annotations
from typing import Any, Optional, Tuple
from .tide import TideRouting


class TideV2Routing(TideRouting):
    # TIDE v2 (docs/algorithmes/specs/TIDE-V2.md): TideRouting with the ideas
    # of the 2026-12 ablation (latency or energy criterion). Their v1 values
    # stay TideRouting's defaults, which tide_g and tide_g2 inherit.
    def __init__(
        self,
        reinjection_schedule_s: Tuple[float, float, float] = (60.0, 120.0, 600.0),
        max_syncs_per_minute: Optional[int] = None,
        seed: Optional[int] = 0,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            reinjection_schedule_s=reinjection_schedule_s, max_syncs_per_minute=max_syncs_per_minute, seed=seed, **kwargs
        )
