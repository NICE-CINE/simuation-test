from __future__ import annotations
import random
from typing import Callable, List, Optional, Tuple, TYPE_CHECKING
from ..models import Message
from .base import band_ranked, check_band
from .gossip_a_v2 import GossipAV2Routing

if TYPE_CHECKING:
    from ..nodes import BaseNode


class GossipAV3Routing(GossipAV2Routing):
    # Each idea is a constructor argument whose off value (None, factors 1.0)
    # gives the v2 back; seed stays named for sweep_routing.py.
    def __init__(
        self,
        link_band: Optional[Tuple[float, float]] = (0.4, 0.4),
        young_age_s: float = 90.0,
        young_factor: float = 4.0,
        old_age_s: float = 300.0,
        old_factor: float = 0.5,
        seed: Optional[int] = 0,
        **kwargs,
    ) -> None:
        check_band(link_band)
        if young_factor < 0 or old_factor < 0:
            raise ValueError("age factors must be >= 0")
        if young_age_s > old_age_s:
            raise ValueError("young_age_s must be <= old_age_s")
        super().__init__(seed=seed, **kwargs)
        self._link_band = link_band
        self._young_age_s = young_age_s
        self._young_factor = young_factor
        self._old_age_s = old_age_s
        self._old_factor = old_factor
        self._ble = None
        # Own RNG, only created when the idea is on, so v2's draws never shift.
        self._band_rng = random.Random(f"{seed}-band") if link_band is not None else None

    def on_ble_config(self, ble_config) -> None:
        super().on_ble_config(ble_config)
        self._ble = ble_config

    def _v1_links(self) -> bool:
        return self._link_band is None and super()._v1_links()

    def _neighbor_rank(self, sender: "BaseNode", neighbors: List["BaseNode"]) -> Callable[["BaseNode"], float]:
        if self._link_band is None or self._ble is None:
            return super()._neighbor_rank(sender, neighbors)
        order = {n.id: i for i, n in enumerate(band_ranked(sender, neighbors, self._link_band, self._ble, self._band_rng))}
        return lambda n: order[n.id]

    def forward_probability(self, message: Message, holder: "BaseNode", now: float) -> float:
        p = super().forward_probability(message, holder, now)
        if p <= 0.0 or message.hops < self._k_flood:
            return p
        age = now - message.creation_time
        if age < self._young_age_s:
            return min(1.0, p * self._young_factor)
        if age > self._old_age_s:
            return min(1.0, p * self._old_factor)
        return p


class GossipAV3EcoRouting(GossipAV3Routing):
    def __init__(
        self,
        link_band: Optional[Tuple[float, float]] = (0.3, 0.3),
        reserved_dst_slots: int = 3,
        link_choice: str = "least_recent",
        seed: Optional[int] = 0,
        **kwargs,
    ) -> None:
        super().__init__(
            link_band=link_band, reserved_dst_slots=reserved_dst_slots, link_choice=link_choice, seed=seed, **kwargs
        )
