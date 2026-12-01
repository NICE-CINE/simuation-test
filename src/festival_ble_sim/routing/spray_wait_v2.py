from __future__ import annotations
from .spray_and_wait import SprayAndWaitRouting


class SprayAndWaitV2Routing(SprayAndWaitRouting):
    def __init__(self, initial_copies: int = 8) -> None:
        super().__init__(initial_copies)
