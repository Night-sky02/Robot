"""Catalogue central des types de modules.

C'est la même information que le catalogue qui tournera sur le Pi : pour chaque
type (identifiant 16 bits de la table d'identité), sa géométrie, la position de
ses ports aval et ses canaux. Le jumeau numérique s'en sert pour placer chaque
module découvert dans le modèle 3D.

Repère d'un module : origine au connecteur, x sort du port vers l'extérieur,
z vers le haut. Repère du corps : x vers l'avant, z vers le haut.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PortPose:
    """Position (m) et orientation (lacet, rad) d'un port dans le repère de son porteur."""

    pos: tuple[float, float, float]
    yaw: float


@dataclass(frozen=True)
class Channel:
    """Canal générique exposé par une passerelle (lire une mesure / écrire une consigne)."""

    name: str
    kind: str          # "servo" (consigne d'angle, rad) | "motor" (consigne de vitesse, rad/s) | "sensor"
    low: float
    high: float
    safe: str = "hold"  # réaction du chien de garde : "hold" (garde la position) | "zero" (s'arrête)


@dataclass(frozen=True)
class ModuleType:
    key: str
    type_id: int
    label: str
    power_class: int                  # pas de 100 mA à 12 V ; négatif = fournit
    model_ref: int
    ports: tuple[PortPose, ...] = ()
    channels: tuple[Channel, ...] = ()
    supply_a: float = 0.0             # pour une batterie : courant qu'elle peut fournir
    params: dict = field(default_factory=dict)

    @property
    def downstream_ports(self) -> int:
        return len(self.ports)


# ------------------------------------------------------------------ corps
BODY_HALF = (0.10, 0.07, 0.025)  # demi-dimensions du boîtier du corps (m)
BODY_MASS = 0.30                 # Pi Zero 2W + hub RP2350 + capteurs + boîtier (kg), estimé
BODY_PORT_LIMIT_A = 10.0         # eFuse par port (doc v0.3)
LAB_SUPPLY_A = 5.0               # alim de labo supposée 30 V / 5 A réglée à 12 V
BODY_DRAW_A = 0.5               # Pi + caméra + hub, en marche (doc v0.3)


CHASSIS_FILE = Path(__file__).parent / "configs" / "chassis.json"


def load_body_ports(path: str | Path = CHASSIS_FILE) -> tuple[PortPose, ...]:
    """Position de chaque port du corps dans le châssis, lue dans un fichier de configuration.

    Sur le vrai robot, les cartes de port sont reliées à la carte centrale par des câbles et
    vissées où le châssis le permet : le numéro électrique d'un port ne dit donc rien de sa
    place. Ce fichier fait le lien (voir docs/pcb-corps.md). Seuls les ports du corps en ont
    besoin : les ports aval d'un module (hub, cascade) sont fixes et viennent du catalogue.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ports = data["ports"]
    out = []
    for n in range(1, len(ports) + 1):
        p = ports[str(n)]
        out.append(PortPose(tuple(float(v) for v in p["pos_m"]), math.radians(float(p["lacet_deg"]))))
    return tuple(out)


BODY_PORTS = load_body_ports()

# ---------------------------------------------------------------- modules
# MG90S : ~2,2 kg·cm (0,21 N·m) à 6 V, 0,1 s/60°, 13,4 g. Pas de retour de position.
MG90S = dict(torque=0.21, kp=3.0, mass=0.0134, damping=0.02, armature=0.002)

HUB = ModuleType(
    key="hub", type_id=0x0010, label="Hub d'extension (3 ports)", power_class=1, model_ref=0x0010,
    ports=(
        PortPose((0.05, 0.0, 0.0), 0.0),
        PortPose((0.025, 0.025, 0.0), math.pi / 2),
        PortPose((0.025, -0.025, 0.0), -math.pi / 2),
    ),
    params=dict(half=(0.025, 0.025, 0.015), mass=0.04),
)

BATTERY = ModuleType(
    key="battery", type_id=0x0020, label="Batterie 12 V", power_class=-30, model_ref=0x0020,
    supply_a=3.0, params=dict(half=(0.035, 0.03, 0.02), mass=0.15),
)

WHEEL = ModuleType(
    key="wheel", type_id=0x0101, label="Roue motorisée (moteur DC 5 V)", power_class=5, model_ref=0x0101,
    channels=(Channel("vitesse", "motor", -20.0, 20.0, safe="zero"),),
    # petit motoréducteur 5 V type « TT » : ~0,08 N·m en sortie, ~20 rad/s à vide
    params=dict(radius=0.032, width=0.02, mass=0.05, wheel_mass=0.02, torque=0.08, kv=0.05),
)

HEX_LEG = ModuleType(
    key="hex_leg", type_id=0x0201, label="Patte hexapode (3 × MG90S)", power_class=4, model_ref=0x0201,
    channels=(
        Channel("hanche", "servo", -math.pi / 2, math.pi / 2),
        Channel("femur", "servo", -math.pi / 2, math.pi / 2),
        Channel("tibia", "servo", -math.pi / 2, math.pi / 2),
    ),
    params=dict(coxa=0.03, femur=0.06, tibia=0.08, gateway_mass=0.01, servo=MG90S),
)

CATALOG: dict[str, ModuleType] = {m.key: m for m in (HUB, BATTERY, WHEEL, HEX_LEG)}
BY_TYPE_ID: dict[int, ModuleType] = {m.type_id: m for m in CATALOG.values()}


def get(key_or_id: str | int) -> ModuleType:
    if isinstance(key_or_id, int):
        return BY_TYPE_ID[key_or_id]
    return CATALOG[key_or_id]
