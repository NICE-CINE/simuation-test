from __future__ import annotations
import math
import random
from typing import Callable, Dict, Optional, Set, Tuple
from .config import AreaConfig
from .mobility.base import MobilityModel
from .models import Message, Position


class BaseNode:
    def __init__(
        self,
        node_id: int,
        position: Position,
        radio_range_m: float,
        buffer_capacity: int,
        battery_mah: float,
        charge_fraction: float = 1.0,
    ) -> None:
        self.id = node_id
        self.position = position
        self.radio_range_m = radio_range_m
        self.buffer_capacity = buffer_capacity
        # battery_mah is the capacity (100 %): battery-aware routing reads
        # percentages against it, the energy report against the starting charge.
        self.battery_capacity_mah = battery_mah
        self.battery_mah = battery_mah * charge_fraction
        self.initial_charge_mah = self.battery_mah
        self.mesh_energy_consumed_mah = 0.0
        self.background_energy_consumed_mah = 0.0
        self.connection_energy_consumed_mah = 0.0
        self.is_active = True
        # Distinct from is_active=False, which also covers a churned-out/
        # not-yet-arrived node (see simulation._churn_process): only this
        # flag means "died from battery depletion", so the final report's
        # dead_node_count isn't inflated by ordinary churn departures.
        self.battery_depleted = False
        # The person, not the phone: only churn clears it. A dead phone's
        # owner still walks (and leads their group), unseen by the radio.
        self.on_site = True
        self.buffer: Dict[int, Message] = {}
        # msg_id -> expiry, like acked and outbox: once the message is dead
        # no copy can reach this node again, so the record can go.
        self.delivered_ids: Dict[int, float] = {}
        self.buffer_evictions = 0
        # Messages ever stored: whether this node has anything new to offer
        # a peer since their connection closed (network._nothing_new).
        self.buffer_additions = 0
        self.is_beacon = False
        # False: on site without the app (SimulationConfig.adoption_fraction),
        # never is_active.
        self.has_app = True
        # People per m2 around this node, kept by the engine when
        # BleConfig.body_loss_db is on.
        self.crowd_density = 0.0
        # Hand, pocket or bag (BleConfig.carry_loss_bins), drawn once by
        # run_simulation; 0 for beacons.
        self.carry_loss_db = 0.0
        self.friends: Set[int] = set()
        self.gps_noise_std_m = 0.0
        self.gps_rng: Optional[random.Random] = None
        self.gps_fix_failure_probability = 0.0
        self.known_positions: Dict[int, Tuple[Position, float]] = {}
        # msg_id -> expiry. acked: delivery acks this node has learned (only
        # spread when the routing algorithm uses them); outbox: its own
        # messages, whose acks it asks for even once it dropped the copy.
        self.acked: Dict[int, float] = {}
        self.outbox: Dict[int, float] = {}

    def gps_position(self) -> Position:
        if self.gps_noise_std_m <= 0 or self.gps_rng is None:
            return Position(self.position.x, self.position.y)
        return Position(
            self.position.x + self.gps_rng.gauss(0.0, self.gps_noise_std_m),
            self.position.y + self.gps_rng.gauss(0.0, self.gps_noise_std_m),
        )

    def gps_fix(self) -> Optional[Position]:
        if (
            self.gps_fix_failure_probability > 0
            and self.gps_rng is not None
            and self.gps_rng.random() < self.gps_fix_failure_probability
        ):
            return None
        return self.gps_position()

    def record_known_position(self, node_id: int, position: Position, time: float) -> None:
        known = self.known_positions.get(node_id)
        if known is None or time > known[1]:
            self.known_positions[node_id] = (position, time)

    def has_message(self, msg_id: int) -> bool:
        return msg_id in self.buffer or msg_id in self.delivered_ids or msg_id in self.acked

    def learn_ack(self, msg_id: int, expiry: float) -> None:
        self.acked[msg_id] = expiry
        self.buffer.pop(msg_id, None)
        self.outbox.pop(msg_id, None)

    def store_message(
        self, message: Message, choose_victim: Optional[Callable[["BaseNode"], Optional[int]]] = None
    ) -> None:
        if message.msg_id in self.buffer:
            return
        if len(self.buffer) >= self.buffer_capacity:
            victim_id = choose_victim(self) if choose_victim is not None else None
            if victim_id is None or victim_id not in self.buffer:
                victim_id = next(iter(self.buffer))
            del self.buffer[victim_id]
            self.buffer_evictions += 1
        self.buffer[message.msg_id] = message
        self.buffer_additions += 1

    def mark_delivered(self, msg_id: int, expiry: float = math.inf) -> None:
        self.delivered_ids[msg_id] = expiry
        self.buffer.pop(msg_id, None)

    def consume_energy(
        self, mah: float, mesh: bool = True, background: bool = False, connection: bool = False
    ) -> None:
        if self.battery_mah == math.inf:
            return
        spent = min(mah, self.battery_mah)
        self.battery_mah -= spent
        if mesh:
            self.mesh_energy_consumed_mah += spent
        if background:
            self.background_energy_consumed_mah += spent
        if connection:
            self.connection_energy_consumed_mah += spent
        if self.battery_mah <= 0.0:
            self.is_active = False
            self.battery_depleted = True

    @property
    def battery_fraction(self) -> float:
        if self.battery_capacity_mah == math.inf or self.battery_capacity_mah <= 0:
            return 1.0
        return self.battery_mah / self.battery_capacity_mah

    @property
    def energy_consumed_mah(self) -> float:
        if self.battery_capacity_mah == math.inf:
            return 0.0
        return self.initial_charge_mah - self.battery_mah


class MobileNode(BaseNode):
    def __init__(
        self,
        node_id: int,
        mobility: MobilityModel,
        radio_range_m: float,
        buffer_capacity: int,
        battery_mah: float,
        area: AreaConfig,
        charge_fraction: float = 1.0,
    ) -> None:
        position = mobility.initial_position(area)
        super().__init__(node_id, position, radio_range_m, buffer_capacity, battery_mah, charge_fraction)
        self.mobility = mobility

    def move(self, dt: float, area: AreaConfig) -> None:
        self.position = self.mobility.step(self.position, dt, area)


class BeaconNode(BaseNode):
    def __init__(
        self,
        node_id: int,
        position: Position,
        radio_range_m: float,
        buffer_capacity: int,
        unlimited_power: bool = True,
        battery_mah: float = 0.0,
    ) -> None:
        initial_battery = math.inf if unlimited_power else battery_mah
        super().__init__(node_id, position, radio_range_m, buffer_capacity, initial_battery)
        self.is_beacon = True
