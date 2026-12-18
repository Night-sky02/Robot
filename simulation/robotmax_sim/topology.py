"""Arbre de modules : format commun à la config « physique » et au jumeau numérique.

Format JSON (même forme pour ce qui est branché et pour ce que le corps a découvert) :

    {"name": "hexapode",
     "ports": {"2": {"type": "hex_leg"},
               "3": {"type": "hub", "ports": {"1": {"type": "wheel"}}}}}

L'adresse d'un module est son chemin depuis le corps : "3.1" = port 3 du corps, puis port 1 du hub.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from . import catalog

CONFIG_DIR = Path(__file__).parent / "configs"


@dataclass
class Node:
    addr: str
    type_key: str
    children: dict[int, "Node"] = field(default_factory=dict)
    extra: dict = field(default_factory=dict)  # champs libres (série forcée, défauts injectés…)

    @property
    def mtype(self) -> catalog.ModuleType:
        return catalog.get(self.type_key)

    @property
    def port(self) -> int:
        return int(self.addr.split(".")[-1])

    @property
    def depth(self) -> int:
        return self.addr.count(".") + 1


@dataclass
class Topology:
    name: str = "robot"
    roots: dict[int, Node] = field(default_factory=dict)  # port du corps -> module

    # ------------------------------------------------------------ parcours
    def walk(self) -> Iterator[Node]:
        """Parcours en largeur (ordre stable : profondeur, puis numéro de port)."""
        level = [self.roots[p] for p in sorted(self.roots)]
        while level:
            nxt = []
            for n in level:
                yield n
                nxt.extend(n.children[p] for p in sorted(n.children))
            level = nxt

    def find(self, addr: str) -> Node | None:
        return next((n for n in self.walk() if n.addr == addr), None)

    def __len__(self) -> int:
        return sum(1 for _ in self.walk())

    # -------------------------------------------------------- modification
    def attach(self, parent_addr: str, port: int, type_key: str, **extra) -> Node:
        catalog.get(type_key)
        if parent_addr:
            parent = self.find(parent_addr)
            if parent is None:
                raise KeyError(f"pas de module à l'adresse {parent_addr}")
            if not 1 <= port <= parent.mtype.downstream_ports:
                raise ValueError(f"{parent.type_key} n'a pas de port {port}")
            slots = parent.children
        else:
            if not 1 <= port <= len(catalog.BODY_PORTS):
                raise ValueError(f"le corps n'a pas de port {port}")
            slots = self.roots
        if port in slots:
            raise ValueError(f"port {parent_addr or 'corps'}:{port} déjà occupé")
        node = Node(f"{parent_addr}.{port}" if parent_addr else str(port), type_key, extra=dict(extra))
        slots[port] = node
        return node

    def detach(self, addr: str) -> Node:
        parts = addr.split(".")
        parent_addr, port = ".".join(parts[:-1]), int(parts[-1])
        slots = self.find(parent_addr).children if parent_addr else self.roots
        return slots.pop(port)

    # --------------------------------------------------------------- JSON
    def to_dict(self) -> dict:
        def enc(n: Node) -> dict:
            d = {"type": n.type_key, **n.extra}
            if n.children:
                d["ports"] = {str(p): enc(c) for p, c in sorted(n.children.items())}
            return d

        return {"name": self.name, "ports": {str(p): enc(n) for p, n in sorted(self.roots.items())}}

    @staticmethod
    def from_dict(d: dict) -> "Topology":
        topo = Topology(name=d.get("name", "robot"))

        def dec(parent_addr: str, ports: dict) -> None:
            for p_str, spec in sorted(ports.items(), key=lambda kv: int(kv[0])):
                spec = dict(spec)
                type_key = spec.pop("type")
                sub = spec.pop("ports", {})
                node = topo.attach(parent_addr, int(p_str), type_key, **spec)
                dec(node.addr, sub)

        dec("", d.get("ports", {}))
        return topo

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @staticmethod
    def load(path_or_name: str | Path) -> "Topology":
        p = Path(path_or_name)
        if not p.exists():
            p = CONFIG_DIR / f"{path_or_name}.json"
        return Topology.from_dict(json.loads(p.read_text(encoding="utf-8")))


def random_topology(rng: random.Random | None = None, n_modules: int = 6,
                    weights: dict[str, float] | None = None, max_depth: int = 3) -> Topology:
    """Topologie aléatoire, pour tester la découverte ou entraîner une IA multi-corps."""
    rng = rng or random.Random()
    weights = weights or {"hex_leg": 0.5, "wheel": 0.3, "hub": 0.15, "battery": 0.05}
    keys, w = zip(*weights.items())
    topo = Topology(name="aleatoire")
    free: list[tuple[str, int, int]] = [("", p, 1) for p in range(1, len(catalog.BODY_PORTS) + 1)]
    for _ in range(n_modules):
        if not free:
            break
        parent, port, depth = free.pop(rng.randrange(len(free)))
        key = rng.choices(keys, w)[0]
        if key == "hub" and depth >= max_depth:
            key = "hex_leg"
        node = topo.attach(parent, port, key)
        free.extend((node.addr, q, depth + 1) for q in range(1, node.mtype.downstream_ports + 1))
    return topo
