import random

from robotmax_sim import catalog
from robotmax_sim.hardware import BodyHub, Bus
from robotmax_sim.topology import Topology, random_topology
from robotmax_sim.twin import DigitalTwin, PiRuntime


def discover(topo, **kw):
    hub = BodyHub(topo, seed=1)
    bus = Bus(hub)
    twin = DigitalTwin(**kw)
    report = twin.discover(bus, 0.0)
    return hub, bus, twin, report


def test_hexapod_discovered():
    _, _, twin, report = discover(Topology.load("hexapode"))
    assert report.found == ["2", "3", "4", "7", "8", "9"]
    assert not report.timeouts and not report.errors and not report.cut_ports
    assert len(twin.actuators()) == 18


def test_cascade_addresses_and_twin_matches_reality():
    topo = Topology.load("cascade")
    _, _, twin, _ = discover(topo)
    assert "1.1.3" in twin.modules
    assert twin.modules["1.1"].mtype.key == "hub"
    assert twin.topology().to_dict()["ports"] == topo.to_dict()["ports"]


def test_random_topologies_are_discovered_exactly():
    rng = random.Random(0)
    for _ in range(30):
        topo = random_topology(rng, n_modules=rng.randint(1, 12))
        _, _, twin, _ = discover(topo, supply_a=100.0)
        assert twin.topology().to_dict()["ports"] == topo.to_dict()["ports"]


def test_power_budget_cuts_last_module():
    topo = Topology(name="trop")
    for p in range(1, 11):
        topo.attach("", p, "wheel")  # 10 x 0,5 A + 0,5 A corps > 5 A
    hub, _, twin, report = discover(topo)
    assert report.cut_ports
    assert twin.demand_a() <= twin.supply_capacity_a()
    cut = report.cut_ports[0]
    assert hub.port_on[int(cut)] is False
    assert hub.gateway(cut).powered is False


def test_battery_module_raises_budget():
    topo = Topology(name="bat")
    for p in range(1, 10):
        topo.attach("", p, "wheel")
    topo.attach("", 10, "battery")
    _, _, twin, report = discover(topo)
    assert not report.cut_ports
    assert twin.supply_capacity_a() == catalog.LAB_SUPPLY_A + 3.0


def test_dead_link_shows_as_timeout():
    topo = Topology.load("hexapode")
    hub = BodyHub(topo)
    hub.links[3].down_until = 10.0
    twin = DigitalTwin()
    report = twin.discover(Bus(hub), 0.0)
    assert "3" in report.timeouts and "3" not in twin.modules


def test_noisy_link_survives_with_retries():
    topo = Topology.load("hexapode")
    hub = BodyHub(topo, seed=3)
    for link in hub.links.values():
        link.bit_error_rate = 2e-3  # ~ 1 trame sur 3 perdue
    twin = DigitalTwin(retries=6)
    twin.discover(Bus(hub), 0.0)
    assert len(twin.modules) == 6


def test_hotplug_events_update_twin():
    topo = Topology.load("hexapode")
    hub, bus, twin, _ = discover(topo)
    pi = PiRuntime(bus, twin)
    node = topo.attach("", 1, "hub")
    hub.plug(node, now=1.0)
    assert pi.poll_events(1.1) == []          # pas encore détecté (HELLO toutes les 200 ms)
    msgs = pi.poll_events(1.25)
    assert msgs and "1" in twin.modules
    hub.unplug("3", now=2.0)
    pi.poll_events(2.3)
    assert "3" in twin.modules                # 3 silences = 600 ms
    pi.poll_events(2.7)
    assert "3" not in twin.modules


def test_twin_json_export():
    _, _, twin, _ = discover(Topology.load("cascade"))
    d = twin.to_dict()
    assert d["modules"][0]["serial"] and d["modules"][0]["type_id"].startswith("0x")
    assert d["tree"]["ports"]["1"]["type"] == "hub"
