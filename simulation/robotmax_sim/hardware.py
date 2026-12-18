"""Matériel simulé : passerelles des modules, hub RP2350 du corps et bus RS-485.

C'est le « monde réel » du simulateur. Le Pi (voir `runtime.py`) ne le voit qu'à
travers des trames : il ne connaît les modules que par la découverte, comme sur
le vrai robot. On peut y injecter des défauts (liaison coupée, bruit, module
débranché, Pi figé) pour tester les connexions.
"""
from __future__ import annotations

import hashlib
import random
import struct
from dataclasses import dataclass, field

from . import catalog
from .protocol import (HOP_LATENCY_S, Cmd, Frame, FrameError, Identity, Nack, pack_values,
                       unpack_values)
from .topology import Node, Topology

MODULE_WATCHDOG_S = 0.100     # niveau 3 : module en sécurité après 100 ms sans interrogation
PI_STOP_S = 0.5               # niveau 1 : STOP à tous les modules
PI_RESET_S = 5.0              # niveau 1 : reset du Pi par sa broche RUN
PLUG_DETECT_S = 0.2           # HELLO toutes les 200 ms sur un port libre
UNPLUG_DETECT_S = 0.6         # 3 silences de suite


def serial_for(addr: str, type_key: str, seed: int = 0) -> int:
    h = hashlib.blake2b(f"{seed}:{addr}:{type_key}".encode(), digest_size=8).digest()
    return struct.unpack(">Q", h)[0]


@dataclass
class Link:
    """Liaison point à point entre un port et le module branché dessus."""

    bit_error_rate: float = 0.0   # probabilité d'erreur par bit (trame jetée sur CRC faux)
    down_until: float = -1.0      # liaison coupée jusqu'à cet instant (s)
    rng: random.Random = field(default_factory=random.Random)

    def passes(self, frame: Frame, now: float) -> bool:
        if now < self.down_until:
            return False
        if self.bit_error_rate <= 0.0:
            return True
        raw = bytearray(frame.encode())
        for i in range(len(raw) * 8):
            if self.rng.random() < self.bit_error_rate:
                raw[i // 8] ^= 1 << (i % 8)
        try:
            Frame.decode(bytes(raw))
            return True
        except FrameError:
            return False


class Gateway:
    """Carte passerelle d'un module : identité, ports aval, canaux, chien de garde."""

    def __init__(self, node: Node, seed: int = 0):
        self.node = node
        self.mtype = node.mtype
        self.addr = node.addr
        serial = node.extra.get("serial", serial_for(node.addr, node.type_key, seed))
        self.identity = Identity(
            type_id=self.mtype.type_id, serial=int(serial), power_class=self.mtype.power_class,
            downstream_ports=self.mtype.downstream_ports, channels=len(self.mtype.channels),
            model_ref=self.mtype.model_ref,
        )
        self.children: dict[int, Gateway] = {}
        self.links: dict[int, Link] = {}
        self.port_on: dict[int, bool] = {p: True for p in range(1, self.mtype.downstream_ports + 1)}
        self.targets = [0.0] * len(self.mtype.channels)
        self.powered = True
        self.safe = False
        self.last_poll = 0.0
        self.parent: Gateway | BodyHub | None = None

    # ---------------------------------------------------------- watchdog
    def tick(self, now: float) -> None:
        if not self.safe and now - self.last_poll > MODULE_WATCHDOG_S:
            self.enter_safe()
        for c in self.children.values():
            c.tick(now)

    def enter_safe(self) -> None:
        self.safe = True
        for i, ch in enumerate(self.mtype.channels):
            if ch.safe == "zero":
                self.targets[i] = 0.0

    def set_powered(self, on: bool, now: float) -> None:
        self.powered = on
        if on:
            self.last_poll = now
            self.safe = False
        for p, c in self.children.items():
            c.set_powered(on and self.port_on[p], now)

    # ------------------------------------------------------------ trames
    def handle(self, frame: Frame, rest: tuple[int, ...], now: float) -> Frame | None:
        if not self.powered:
            return None
        self.last_poll = now
        if rest:
            return _forward(self, frame, rest, now)
        cmd = frame.cmd
        if cmd in (Cmd.HELLO, Cmd.READ_ID):
            return frame.reply(self.identity.encode())
        if cmd == Cmd.WRITE:
            try:
                pairs = unpack_values(frame.data)
            except FrameError:
                return frame.nack(Nack.BAD_CMD)
            for ch, v in pairs:
                if ch >= len(self.targets):
                    return frame.nack(Nack.BAD_CHANNEL)
                c = self.mtype.channels[ch]
                self.targets[ch] = min(max(v, c.low), c.high)
            self.safe = False
            return frame.reply()
        if cmd == Cmd.READ:
            chans = list(frame.data) or list(range(len(self.targets)))
            if any(ch >= len(self.targets) for ch in chans):
                return frame.nack(Nack.BAD_CHANNEL)
            # Pas de capteur de position sur MG90S : on relit la consigne appliquée.
            return frame.reply(pack_values([(ch, self.targets[ch]) for ch in chans]))
        if cmd == Cmd.POWER:
            if len(frame.data) != 2 or frame.data[0] not in self.port_on:
                return frame.nack(Nack.BAD_PORT)
            port, on = frame.data[0], bool(frame.data[1])
            self.port_on[port] = on
            if port in self.children:
                self.children[port].set_powered(on, now)
            return frame.reply(frame.data)
        if cmd == Cmd.STOP:
            self.enter_safe()
            return frame.reply()
        return frame.nack(Nack.BAD_CMD)

    def all(self):
        yield self
        for p in sorted(self.children):
            yield from self.children[p].all()


def _forward(owner, frame: Frame, rest: tuple[int, ...], now: float) -> Frame | None:
    port = rest[0]
    if port not in owner.port_on:
        return frame.nack(Nack.BAD_PORT)
    if not owner.port_on[port]:
        return frame.nack(Nack.PORT_OFF)
    child = owner.children.get(port)
    if child is None:
        return frame.nack(Nack.NO_DEVICE)
    link = owner.links[port]
    if not link.passes(frame, now):
        return None  # perdue : le Pi verra un timeout
    reply = child.handle(frame, rest[1:], now)
    if reply is not None and not link.passes(reply, now):
        return None
    return reply


class BodyHub:
    """Hub RP2350 du corps : 10 ports RS-485, chien de garde du Pi, événements de branchement."""

    def __init__(self, topology: Topology, seed: int = 0):
        self.seed = seed
        self.n_ports = len(catalog.BODY_PORTS)
        self.port_on = {p: True for p in range(1, self.n_ports + 1)}
        self.children: dict[int, Gateway] = {}
        self.links: dict[int, Link] = {p: Link(rng=random.Random(seed * 1000 + p)) for p in self.port_on}
        self.last_heartbeat = 0.0
        self.stopped = False
        self.pi_reset_requested = False
        self.events: list[tuple[float, str, int]] = []  # (instant visible, adresse, 1=branché/0=débranché)
        self.efuse_tripped: set[int] = set()
        for node in topology.walk():
            self._build(node)

    # ------------------------------------------------------------ montage
    def _owner(self, addr: str):
        parts = addr.split(".")
        if len(parts) == 1:
            return self
        return self.gateway(".".join(parts[:-1]))

    def _build(self, node: Node) -> Gateway:
        gw = Gateway(node, self.seed)
        owner = self._owner(node.addr)
        owner.children[node.port] = gw
        gw.parent = owner
        if node.port not in owner.links:
            owner.links[node.port] = Link(rng=random.Random(serial_for(node.addr, "link", self.seed)))
        return gw

    def gateway(self, addr: str) -> Gateway | None:
        cur = self
        for p in addr.split("."):
            cur = cur.children.get(int(p)) if cur else None
        return cur if isinstance(cur, Gateway) else None

    def gateways(self):
        for p in sorted(self.children):
            yield from self.children[p].all()

    def plug(self, node: Node, now: float) -> Gateway:
        """Branche un module (et son sous-arbre) à chaud."""
        gw = self._build(node)
        for sub in _subtree(node)[1:]:
            self._build(sub)
        owner = gw.parent
        gw.set_powered(owner.port_on[node.port] and getattr(owner, "powered", True), now)
        self.events.append((now + PLUG_DETECT_S, node.addr, 1))
        return gw

    def unplug(self, addr: str, now: float) -> Gateway:
        owner = self._owner(addr)
        port = int(addr.split(".")[-1])
        gw = owner.children.pop(port)
        gw.set_powered(False, now)
        self.events.append((now + UNPLUG_DETECT_S, addr, 0))
        return gw

    # ------------------------------------------------------------ temps
    def heartbeat(self, now: float) -> None:
        self.last_heartbeat = now
        self.stopped = False

    def tick(self, now: float) -> None:
        silence = now - self.last_heartbeat
        if silence > PI_STOP_S and not self.stopped:
            self.stopped = True
            for gw in self.gateways():
                gw.enter_safe()
        if silence > PI_RESET_S:
            self.pi_reset_requested = True
        # eFuse matériel : coupe un port dont le sous-arbre dépasse la limite.
        for p, gw in self.children.items():
            draw = sum(max(g.mtype.power_class, 0) for g in gw.all()) / 10.0
            if self.port_on[p] and draw > catalog.BODY_PORT_LIMIT_A:
                self.port_on[p] = False
                self.efuse_tripped.add(p)
                gw.set_powered(False, now)
        for gw in self.children.values():
            gw.tick(now)

    def pop_events(self, now: float) -> list[Frame]:
        ready = [e for e in self.events if e[0] <= now]
        self.events = [e for e in self.events if e[0] > now]
        out = []
        for _, addr, plugged in ready:
            route = tuple(int(p) for p in addr.split("."))
            out.append(Frame(route, Cmd.EVENT, bytes([plugged])))
        return out

    # ------------------------------------------------------------ trames
    def handle(self, frame: Frame, now: float) -> Frame | None:
        self.heartbeat(now)
        if not frame.route:
            if frame.cmd == Cmd.POWER and len(frame.data) == 2 and frame.data[0] in self.port_on:
                port, on = frame.data[0], bool(frame.data[1])
                self.port_on[port] = on
                if port in self.children:
                    self.children[port].set_powered(on, now)
                return frame.reply(frame.data)
            if frame.cmd == Cmd.STOP:
                for gw in self.gateways():
                    gw.enter_safe()
                return frame.reply()
            return frame.nack(Nack.BAD_CMD)
        return _forward(self, frame, frame.route, now)


def _subtree(node: Node) -> list[Node]:
    out = [node]
    for p in sorted(node.children):
        out.extend(_subtree(node.children[p]))
    return out


class Bus:
    """Liaison UART Pi ↔ RP2350, puis RS-485 jusqu'aux modules. Travaille en octets."""

    def __init__(self, hub: BodyHub):
        self.hub = hub
        self.frames_sent = 0
        self.timeouts = 0
        self.last_latency_s = 0.0

    def transact(self, raw: bytes, now: float) -> bytes | None:
        self.frames_sent += 1
        frame = Frame.decode(raw)
        reply = self.hub.handle(frame, now)
        self.last_latency_s = 2 * max(len(frame.route), 1) * HOP_LATENCY_S
        if reply is None:
            self.timeouts += 1
            return None
        return reply.encode()
