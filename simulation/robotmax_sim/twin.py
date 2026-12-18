"""Côté Pi : découverte des modules et jumeau numérique.

Le Pi ne connaît le robot que par les trames : il interroge les ports niveau
par niveau (HELLO), lit les identités, vérifie le budget de puissance, coupe
un port si besoin, puis tient l'arbre à jour avec les EVENT de branchement.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from . import catalog
from .hardware import Bus
from .protocol import (RESPONSE_BIT, Cmd, Frame, FrameError, Identity, Nack, addr_from_route,
                       pack_values, route_from_addr, unpack_values)
from .topology import Topology


@dataclass
class TwinModule:
    addr: str
    identity: Identity
    status: str = "ok"            # ok | coupé (budget) | perdu | type inconnu
    known_type: bool = True

    @property
    def mtype(self) -> catalog.ModuleType | None:
        return catalog.BY_TYPE_ID.get(self.identity.type_id)

    def to_dict(self) -> dict:
        m = self.mtype
        return {
            "addr": self.addr,
            "type": m.key if m else None,
            "type_id": f"0x{self.identity.type_id:04X}",
            "serial": f"{self.identity.serial:016X}",
            "model_ref": f"0x{self.identity.model_ref:04X}",
            "power_class": self.identity.power_class,
            "downstream_ports": self.identity.downstream_ports,
            "channels": self.identity.channels,
            "status": self.status,
        }


@dataclass
class DiscoveryReport:
    found: list[str] = field(default_factory=list)
    timeouts: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cut_ports: list[str] = field(default_factory=list)
    frames: int = 0
    duration_s: float = 0.0


class DigitalTwin:
    def __init__(self, supply_a: float = catalog.LAB_SUPPLY_A, retries: int = 2):
        self.modules: dict[str, TwinModule] = {}
        self.supply_a = supply_a
        self.retries = retries

    # --------------------------------------------------------- échanges
    def _ask(self, bus: Bus, route: tuple[int, ...], cmd: int, data: bytes, now: float,
             report: DiscoveryReport | None = None) -> Frame | None:
        for _ in range(self.retries + 1):
            raw = bus.transact(Frame(route, cmd, data).encode(), now)
            if report is not None:
                report.frames += 1
                report.duration_s += bus.last_latency_s
            if raw is None:
                continue
            try:
                return Frame.decode(raw)
            except FrameError:
                continue
        return None

    # --------------------------------------------------------- découverte
    def discover(self, bus: Bus, now: float = 0.0) -> DiscoveryReport:
        """Découverte complète, du corps jusqu'aux feuilles (en largeur)."""
        self.modules.clear()
        report = DiscoveryReport()
        queue: list[tuple[int, ...]] = [(p,) for p in range(1, len(catalog.BODY_PORTS) + 1)]
        while queue:
            route = queue.pop(0)
            self._probe(bus, route, now, report, queue)
        self._check_power(bus, now, report)
        return report

    def _probe(self, bus, route, now, report, queue) -> TwinModule | None:
        addr = addr_from_route(route)
        reply = self._ask(bus, route, Cmd.HELLO, b"", now, report)
        if reply is None:
            report.timeouts.append(addr)
            return None
        if reply.cmd == (Cmd.NACK | RESPONSE_BIT):
            if reply.data and reply.data[0] not in (Nack.NO_DEVICE, Nack.PORT_OFF):
                report.errors.append(f"{addr}: NACK {Nack(reply.data[0]).name}")
            return None
        try:
            ident = Identity.decode(reply.data)
        except FrameError as e:
            report.errors.append(f"{addr}: {e}")
            return None
        mod = TwinModule(addr, ident)
        if mod.mtype is None:
            mod.status, mod.known_type = "type inconnu", False
        self.modules[addr] = mod
        report.found.append(addr)
        queue.extend(route + (q,) for q in range(1, ident.downstream_ports + 1))
        return mod

    # -------------------------------------------------------- puissance
    def supply_capacity_a(self) -> float:
        bat = sum(-m.identity.current_a for m in self.active() if m.identity.power_class < 0)
        return self.supply_a + bat

    def demand_a(self) -> float:
        return catalog.BODY_DRAW_A + sum(m.identity.current_a for m in self.active() if m.identity.power_class > 0)

    def _check_power(self, bus: Bus, now: float, report: DiscoveryReport) -> None:
        """Coupe les derniers modules découverts tant que le budget global est dépassé."""
        for addr in reversed(list(self.modules)):
            if self.demand_a() <= self.supply_capacity_a():
                break
            m = self.modules[addr]
            if m.identity.power_class <= 0 or m.status != "ok":
                continue
            route = route_from_addr(addr)
            self._ask(bus, route[:-1], Cmd.POWER, bytes([route[-1], 0]), now, report)
            for sub in self.subtree(addr):
                sub.status = "coupé (budget)"
            report.cut_ports.append(addr)

    # ---------------------------------------------------------- arbre
    def active(self) -> list[TwinModule]:
        return [m for m in self.modules.values() if m.status == "ok"]

    def subtree(self, addr: str) -> list[TwinModule]:
        return [m for a, m in self.modules.items() if a == addr or a.startswith(addr + ".")]

    def topology(self, only_active: bool = False) -> Topology:
        topo = Topology(name="jumeau")
        for addr in sorted(self.modules, key=lambda a: [int(x) for x in a.split(".")]):
            m = self.modules[addr]
            if m.mtype is None or (only_active and m.status != "ok"):
                continue
            parent, port = addr.rsplit(".", 1) if "." in addr else ("", addr)
            if parent and topo.find(parent) is None:
                continue
            topo.attach(parent, int(port), m.mtype.key)
        return topo

    def actuators(self) -> list[tuple[str, int, catalog.Channel]]:
        """Canaux pilotables, dans un ordre stable (adresse puis canal) : l'espace d'action de l'IA."""
        out = []
        for m in self.active():
            if m.mtype:
                out.extend((m.addr, i, ch) for i, ch in enumerate(m.mtype.channels) if ch.kind != "sensor")
        return out

    # -------------------------------------------------------- événements
    def handle_event(self, bus: Bus, ev: Frame, now: float) -> str:
        addr = addr_from_route(ev.route)
        if ev.data and ev.data[0] == 1:
            report = DiscoveryReport()
            queue = [ev.route]
            while queue:
                self._probe(bus, queue.pop(0), now, report, queue)
            self._check_power(bus, now, report)
            return f"branché {addr} ({', '.join(report.found) or 'rien de lisible'})"
        for sub in self.subtree(addr):
            del self.modules[sub.addr]
        return f"débranché {addr}"

    # ------------------------------------------------------------- JSON
    def to_dict(self) -> dict:
        return {
            "version": 1,
            "body": {"ports": len(catalog.BODY_PORTS), "chassis": catalog.CHASSIS_FILE.name},
            "power": {"supply_a": round(self.supply_capacity_a(), 2), "demand_a": round(self.demand_a(), 2)},
            "modules": [m.to_dict() for m in self.modules.values()],
            "tree": self.topology().to_dict(),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def describe(self) -> str:
        lines = [f"Corps ({len(catalog.BODY_PORTS)} ports) - alim {self.supply_capacity_a():.1f} A, "
                 f"demande {self.demand_a():.1f} A"]
        for m in self.modules.values():
            label = m.mtype.label if m.mtype else f"type 0x{m.identity.type_id:04X}"
            indent = "  " * m.addr.count(".")
            lines.append(f"  {indent}[{m.addr}] {label}  série {m.identity.serial:016X}  {m.status}")
        return "\n".join(lines)


class PiRuntime:
    """Boucle du Pi : battement de cœur, consignes groupées par module, événements."""

    def __init__(self, bus: Bus, twin: DigitalTwin):
        self.bus = bus
        self.twin = twin
        self.frozen_until = -1.0  # injection de défaut : Pi figé
        self.log: list[str] = []

    def send_targets(self, targets: dict[str, list[tuple[int, float]]], now: float) -> dict[str, bool]:
        """Une trame WRITE par module. Renvoie, par adresse, si le module a acquitté."""
        if now < self.frozen_until:
            return {a: False for a in targets}
        self.bus.hub.heartbeat(now)  # battement UART toutes les périodes de commande
        acks = {}
        for addr, pairs in targets.items():
            raw = self.bus.transact(Frame(route_from_addr(addr), Cmd.WRITE, pack_values(pairs)).encode(), now)
            acks[addr] = raw is not None and Frame.decode(raw).cmd == (Cmd.WRITE | RESPONSE_BIT)
        return acks

    def read(self, addr: str, now: float) -> list[tuple[int, float]] | None:
        raw = self.bus.transact(Frame(route_from_addr(addr), Cmd.READ, b"").encode(), now)
        if raw is None:
            return None
        f = Frame.decode(raw)
        return unpack_values(f.data) if f.cmd == (Cmd.READ | RESPONSE_BIT) else None

    def poll_events(self, now: float) -> list[str]:
        if now < self.frozen_until:
            return []
        msgs = [self.twin.handle_event(self.bus, ev, now) for ev in self.bus.hub.pop_events(now)]
        self.log.extend(msgs)
        return msgs
