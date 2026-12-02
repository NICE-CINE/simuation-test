from __future__ import annotations
from typing import Dict, List, Optional, TYPE_CHECKING
from ..config import BleConfig
from ..models import Message
from .fresh_spray import _TOKENS
from .horizon import HorizonRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode

_PERIOD_BYTES = 2
# A vector is kept 3 sender periods: past 30 s (90 s kept) it would outlive
# most neighbor pairs (84 % still in range after 100 s, revue de realisme §3.2).
_MAX_PERIOD_S = 30.0


def _mix(dst_id: int, node_id: int) -> int:
    x = (dst_id * 0x9E3779B1 ^ node_id * 0x85EBCA77) & 0xFFFFFFFF
    x = (x ^ (x >> 15)) * 0x2C1B3C6D & 0xFFFFFFFF
    return x ^ (x >> 12)


class HorizonV2Routing(HorizonRouting):
    # horizon plus the ideas of docs/superpowers/specs/2026-11-30-horizon-v2-design.md,
    # each behind a constructor argument whose v1 value turns it off.
    def __init__(
        self,
        announce_load_share: Optional[float] = None,
        fair_truncation: bool = False,
        useful_links_only: bool = False,
        **horizon_kwargs,
    ) -> None:
        if announce_load_share is not None and announce_load_share <= 0:
            raise ValueError("announce_load_share must be None or > 0")
        super().__init__(**horizon_kwargs)
        self._load_share = announce_load_share
        self._rate = BleConfig().transfer_rate_bytes_per_s
        self._periods: Dict[int, float] = {}
        self._fair = fair_truncation
        self._useful_links_only = useful_links_only

    def on_ble_config(self, ble_config: BleConfig) -> None:
        super().on_ble_config(ble_config)
        self._rate = ble_config.transfer_rate_bytes_per_s

    def control_broadcasts(self, now: float) -> Dict[int, int]:
        if self._load_share is None and not self._fair:
            return super().control_broadcasts(now)
        # HorizonRouting.control_broadcasts with a period per node (n
        # neighbors each paying size bytes per announce take about
        # announce_load_share of every neighbor's airtime, whatever the
        # crowd) and/or a per-announcer hash to break hop ties at the cap:
        # by id, high ids are never announced past the first hop.
        sizes: Dict[int, int] = {}
        for node_id in self._neighbors:
            due = self._next_due.get(node_id)
            if due is None:
                due = self._next_due[node_id] = now + (node_id * 0.6180339887 % 1.0) * self._period
            if now < due:
                continue
            row, via = self._rebuild(node_id, now)
            self._dist[node_id] = row
            key = (lambda e: (e[1], _mix(e[0], node_id))) if self._fair else (lambda e: (e[1], e[0]))
            nearest = sorted(row.items(), key=key)[:self._max_entries]
            self._vectors[node_id] = {dst: (hops, via[dst]) for dst, hops in nearest}
            size = len(nearest) * self._entry_bytes
            period = self._period
            if self._load_share is not None:
                size += _PERIOD_BYTES
                load = len(self._heard.get(node_id, {})) * size / (self._load_share * self._rate)
                period = max(self._period, min(_MAX_PERIOD_S, load))
                self._periods[node_id] = period
            self._next_due[node_id] = now + period
            sizes[node_id] = size
        self._sizes = sizes
        return sizes

    def on_control_received(self, now: float, received: Dict[int, List[int]], sent: List[int]) -> None:
        super().on_control_received(now, received, sent)
        if self._load_share is None:
            return
        periods_kept = self._entry_ttl / self._period
        for node_id, senders in received.items():
            heard = self._heard.get(node_id, {})
            reachable = {n.id for n in self._neighbors.get(node_id, ())}
            for sender_id in senders:
                entry = heard.get(sender_id)
                # Only the vector stored just now by HorizonRouting: the
                # sender's fresh dict, from a sender the receiver can reach.
                if entry is not None and sender_id in reachable and entry[0] is self._vectors[sender_id]:
                    # _rebuild and _next_hop age entries against entry_ttl_s:
                    # shifting the stamp keeps them periods_kept sender periods.
                    ttl = periods_kept * self._periods.get(sender_id, self._period)
                    heard[sender_id] = (entry[0], now + ttl - self._entry_ttl)

    def _spreadable(self, message: Message, holder: "BaseNode") -> bool:
        # What HorizonRouting.decide may still hand to any contact: spare
        # tokens, outside the hop reserve, and no pull next hop (a copy that
        # has one only goes to it).
        return (
            message.routing_state.get(_TOKENS, self._initial_tokens) > 1
            and (message.ttl_hops is None or message.hops < message.ttl_hops - self._horizon)
            and self._pull_target(message, holder) is None
        )

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._useful_links_only and not any(self._spreadable(m, sender) for m in sender.buffer.values()):
            # Every copy waits for its destination or a pull next hop: a link
            # to anyone else costs a 12 s setup on both ends and holds a slot
            # on each (spray_wait_v2's useful_links_only).
            useful = {m.dst_id for m in sender.buffer.values()}
            useful.update(self._pull_target(m, sender) for m in sender.buffer.values())
            neighbors = [n for n in neighbors if n.id in useful]
        return super().select_links(sender, neighbors, max_links)
