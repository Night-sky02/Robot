from robotmax_sim.hardware import BodyHub, Bus
from robotmax_sim.protocol import Cmd, Frame, pack_values
from robotmax_sim.topology import Topology


def setup():
    topo = Topology(name="t")
    topo.attach("", 1, "hex_leg")
    topo.attach("", 2, "wheel")
    hub = BodyHub(topo)
    return hub, Bus(hub)


def write(bus, addr, pairs, now):
    route = tuple(int(p) for p in addr.split("."))
    return bus.transact(Frame(route, Cmd.WRITE, pack_values(pairs)).encode(), now)


def test_module_goes_safe_after_100ms():
    hub, bus = setup()
    write(bus, "1", [(0, 0.4)], 0.0)
    write(bus, "2", [(0, 10.0)], 0.0)
    hub.tick(0.05)
    assert not hub.gateway("2").safe
    hub.tick(0.15)
    leg, wheel = hub.gateway("1"), hub.gateway("2")
    assert leg.safe and wheel.safe
    assert abs(leg.targets[0] - 0.4) < 1e-6     # la patte garde sa position
    assert wheel.targets[0] == 0.0    # la roue s'arrête
    write(bus, "2", [(0, 5.0)], 0.2)
    assert not wheel.safe and abs(wheel.targets[0] - 5.0) < 1e-6


def test_pi_silence_stop_then_reset():
    hub, bus = setup()
    for k in range(10):
        t = k * 0.02
        write(bus, "2", [(0, 10.0)], t)
        hub.tick(t)
    hub.tick(0.75)
    assert hub.stopped and hub.gateway("2").targets[0] == 0.0
    assert not hub.pi_reset_requested
    hub.tick(5.3)
    assert hub.pi_reset_requested


def test_power_command_cuts_port():
    hub, bus = setup()
    raw = bus.transact(Frame((), Cmd.POWER, bytes([1, 0])).encode(), 0.0)
    assert Frame.decode(raw).cmd == Cmd.POWER | 0x80
    assert hub.gateway("1").powered is False
    assert write(bus, "1", [(0, 0.1)], 0.01) is not None  # NACK PORT_OFF renvoyé par le corps
