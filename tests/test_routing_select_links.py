from festival_ble_sim.models import Position
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.epidemic import EpidemicRouting


def _node(node_id, x):
    return BaseNode(node_id=node_id, position=Position(x, 0.0), radio_range_m=30.0, buffer_capacity=10, battery_mah=100.0)


def test_default_select_links_keeps_the_nearest_contacts_first():
    sender = _node(1, 0.0)
    contacts = [_node(2, 9.0), _node(3, 1.0), _node(4, 5.0), _node(5, 20.0)]
    kept = EpidemicRouting().select_links(sender, contacts, 3)
    assert [c.id for c in kept] == [3, 4, 2]


def test_default_select_links_returns_everyone_when_under_the_cap():
    sender = _node(1, 0.0)
    contacts = [_node(2, 9.0), _node(3, 1.0)]
    assert len(EpidemicRouting().select_links(sender, contacts, 6)) == 2


def test_default_select_links_puts_destinations_of_carried_messages_first():
    from festival_ble_sim.models import Message
    sender = _node(1, 0.0)
    sender.store_message(Message(msg_id=1, src_id=1, dst_id=5, size_bytes=10, creation_time=0.0, ttl_s=100.0))
    contacts = [_node(2, 9.0), _node(3, 1.0), _node(4, 5.0), _node(5, 20.0)]
    kept = EpidemicRouting().select_links(sender, contacts, 2)
    assert [c.id for c in kept] == [5, 3]



def test_band_ranked_puts_destinations_then_the_band_farthest_first_then_the_gap():
    import dataclasses
    import random
    from festival_ble_sim.config import BleConfig
    from festival_ble_sim.models import Message
    from festival_ble_sim.routing.base import band_ranked
    ble = BleConfig()
    ble = dataclasses.replace(ble, phone_radio=dataclasses.replace(ble.phone_radio, shadowing_std_db=0.0))
    sender = _node(1, 0.0)
    sender.store_message(Message(msg_id=1, src_id=1, dst_id=6, size_bytes=10, creation_time=0.0, ttl_s=100.0))
    # default phone range ~30 m, band 0.4-0.7 ~ 12-21 m
    contacts = [_node(2, 1.0), _node(3, 13.0), _node(4, 20.0), _node(5, 25.0), _node(6, 2.0)]
    rng = random.Random(0)
    assert [c.id for c in band_ranked(sender, contacts, (0.4, 0.7), ble, rng)] == [6, 4, 3, 5, 2]
    assert [c.id for c in band_ranked(sender, contacts, (0.4, 0.4), ble, rng)] == [6, 3, 4, 5, 2]
    # out of the band the gap is in dB: the very close neighbor (2) is the furthest from the target margin


def test_rssi_range_fraction_is_noisy_and_counts_carry_loss():
    import random
    from festival_ble_sim.config import BleConfig
    from festival_ble_sim.routing.base import rssi_range_fraction
    ble = BleConfig()
    a, b = _node(1, 0.0), _node(2, 15.0)
    draws = {round(rssi_range_fraction(a, b, ble, random.Random(s)), 6) for s in range(5)}
    assert len(draws) == 5
    rng_a, rng_b = random.Random(1), random.Random(1)
    clear = rssi_range_fraction(a, b, ble, rng_a)
    b.carry_loss_db = 6.0
    assert rssi_range_fraction(a, b, ble, rng_b) > clear


def test_rssi_range_fraction_grows_with_crowd_density():
    import dataclasses
    import random
    from festival_ble_sim.config import BleConfig
    from festival_ble_sim.routing.base import rssi_range_fraction
    ble = BleConfig(body_loss_db=0.8)
    ble = dataclasses.replace(ble, phone_radio=dataclasses.replace(ble.phone_radio, shadowing_std_db=0.0))
    a, b = _node(1, 0.0), _node(2, 10.0)
    sparse = rssi_range_fraction(a, b, ble, random.Random(0))
    a.crowd_density = 1.0
    dense = rssi_range_fraction(a, b, ble, random.Random(0))
    assert dense > sparse
