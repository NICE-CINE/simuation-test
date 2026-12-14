from __future__ import annotations
from typing import Callable, Dict, Tuple
from .band_fanout import BandFanoutRouting
from .base import RoutingAlgorithm
from .beacon_priority import BeaconPriorityRouting
from .bitchat import BitchatRouting
from .bubble_f import BubbleFRouting
from .dasfv import DasfVRouting
from .dasfv_v2 import DasfVV2Routing
from .eco_sf import EcoSfRouting
from .epidemic import EpidemicRouting
from .fresh_spray import FreshSprayRouting
from .geo_spray_focus import GeoSprayFocusRouting
from .gossip_a import GossipARouting
from .gossip_a_v2 import GossipAV2EcoRouting, GossipAV2Routing
from .gossip_a_v3 import GossipAV3EcoRouting, GossipAV3Routing
from .horizon import HorizonRouting
from .horizon_v2 import HorizonV2Routing
from .managed_flood import ManagedFloodRouting
from .prophet import ProphetRouting
from .spray_and_wait import SprayAndWaitRouting
from .spray_wait_v2 import SprayAndWaitV2Routing
from .spray_wait_v3 import SprayAndWaitV3Routing
from .tide import TideRouting
from .tide_g import TIDE_G2_KWARGS, TideGRouting
from .tide_v2 import TideV2Routing
from .tide_v3 import TideV3Routing

# The one registry main.py and every script build algorithms from, so the
# same --seed gives the same run whichever entry point launched it.
# Arguments: (seed, spray_initial_copies).
_FACTORIES: Dict[str, Callable[[int, int], RoutingAlgorithm]] = {
    "epidemic": lambda seed, copies: EpidemicRouting(),
    "spray_wait": lambda seed, copies: SprayAndWaitRouting(initial_copies=copies),
    "spray_wait_v2": lambda seed, copies: SprayAndWaitV2Routing(initial_copies=copies),
    "spray_wait_v3": lambda seed, copies: SprayAndWaitV3Routing(initial_copies=copies, seed=seed),
    "prophet": lambda seed, copies: ProphetRouting(),
    "beacon_priority": lambda seed, copies: BeaconPriorityRouting(),
    "dasfv": lambda seed, copies: DasfVRouting(),
    "dasfv_v2": lambda seed, copies: DasfVV2Routing(),
    "gossip_a": lambda seed, copies: GossipARouting(seed=seed),
    "gossip_a_v2": lambda seed, copies: GossipAV2Routing(seed=seed),
    "gossip_a_v2_eco": lambda seed, copies: GossipAV2EcoRouting(seed=seed),
    "gossip_a_v3": lambda seed, copies: GossipAV3Routing(seed=seed),
    "gossip_a_v3_eco": lambda seed, copies: GossipAV3EcoRouting(seed=seed),
    "bubble_f": lambda seed, copies: BubbleFRouting(),
    "managed_flood": lambda seed, copies: ManagedFloodRouting(),
    "tide": lambda seed, copies: TideRouting(seed=seed),
    "tide_g": lambda seed, copies: TideGRouting(seed=seed),
    "tide_g2": lambda seed, copies: TideGRouting(seed=seed, **TIDE_G2_KWARGS),
    "fresh_spray": lambda seed, copies: FreshSprayRouting(),
    "geo_spray_focus": lambda seed, copies: GeoSprayFocusRouting(),
    "eco_sf": lambda seed, copies: EcoSfRouting(seed=seed),
    "band_fanout": lambda seed, copies: BandFanoutRouting(seed=seed),
    "bitchat": lambda seed, copies: BitchatRouting(),
    "horizon": lambda seed, copies: HorizonRouting(),
    "horizon_v2": lambda seed, copies: HorizonV2Routing(),
    "tide_v2": lambda seed, copies: TideV2Routing(seed=seed),
    "tide_v3": lambda seed, copies: TideV3Routing(seed=seed),
}

ROUTING_NAMES: Tuple[str, ...] = tuple(_FACTORIES)


def build_routing(name: str, seed: int, spray_initial_copies: int = 8) -> RoutingAlgorithm:
    return _FACTORIES[name](seed, spray_initial_copies)
