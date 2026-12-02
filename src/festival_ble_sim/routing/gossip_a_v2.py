from __future__ import annotations
from typing import Optional
from .gossip_a import GossipARouting


class GossipAV2Routing(GossipARouting):
    # Each idea is a constructor argument whose v1 value calls the parent
    # unchanged. seed is named, not left in **kwargs: sweep_routing.py only
    # passes the run seed to a constructor whose signature names it.
    def __init__(self, seed: Optional[int] = 0, **kwargs) -> None:
        super().__init__(seed=seed, **kwargs)
