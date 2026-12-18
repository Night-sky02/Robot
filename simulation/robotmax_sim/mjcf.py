"""Génère le modèle MuJoCo (MJCF) d'un robot à partir de son arbre de modules.

Le même générateur sert au « monde réel » simulé (config physique) et au
modèle du jumeau numérique (arbre découvert) : seul l'arbre d'entrée change.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import catalog
from .topology import Node, Topology


def _f(*v: float) -> str:
    return " ".join(f"{x:.5g}" for x in v)


def _name(addr: str, part: str) -> str:
    return f"m{addr.replace('.', '_')}_{part}"


@dataclass
class ModelInfo:
    """Correspondance entre canaux des modules et éléments MuJoCo."""

    xml: str
    actuators: dict[tuple[str, int], str] = field(default_factory=dict)  # (adresse, canal) -> nom actuateur
    feet: list[str] = field(default_factory=list)


def _port_attrs(pose: catalog.PortPose) -> str:
    return f'pos="{_f(*pose.pos)}" euler="0 0 {math.degrees(pose.yaw):.6g}"'


def _module(node: Node, pose: catalog.PortPose, info: ModelInfo, out: list[str], ind: str) -> None:
    m = node.mtype
    p = m.params
    root = _name(node.addr, "root")
    out.append(f'{ind}<body name="{root}" {_port_attrs(pose)}>')
    i2 = ind + "  "
    if m.key in ("hub", "battery"):
        hx, hy, hz = p["half"]
        rgba = "0.35 0.35 0.4 1" if m.key == "hub" else "0.15 0.5 0.2 1"
        out.append(f'{i2}<geom type="box" size="{_f(hx, hy, hz)}" pos="{_f(hx, 0, 0)}" mass="{p["mass"]}" rgba="{rgba}"/>')
    elif m.key == "wheel":
        r, w = p["radius"], p["width"]
        out.append(f'{i2}<geom type="box" size="0.015 0.015 0.012" pos="0.015 0 0" mass="{p["mass"]}" rgba="0.3 0.3 0.3 1"/>')
        wb = _name(node.addr, "wheel")
        out.append(f'{i2}<body name="{wb}" pos="{_f(0.03 + w / 2, 0, 0)}">')
        out.append(f'{i2}  <joint name="{wb}_j" type="hinge" axis="1 0 0" damping="0.001"/>')
        out.append(f'{i2}  <geom type="cylinder" fromto="{_f(-w / 2, 0, 0, w / 2, 0, 0)}" size="{r}" '
                   f'mass="{p["wheel_mass"]}" friction="1.2 0.01 0.001" rgba="0.1 0.1 0.1 1"/>')
        out.append(f'{i2}</body>')
        act = _name(node.addr, "vitesse")
        info.actuators[(node.addr, 0)] = (act, "velocity", wb + "_j", p)
    elif m.key == "hex_leg":
        s = p["servo"]
        cl, fl, tl = p["coxa"], p["femur"], p["tibia"]
        out.append(f'{i2}<geom type="box" size="0.012 0.015 0.01" pos="0.012 0 0" mass="{p["gateway_mass"] + s["mass"]}" rgba="0.2 0.25 0.6 1"/>')
        names = [_name(node.addr, c.name) for c in m.channels]
        # hanche : lacet (axe z) ; fémur et tibia : tangage (axe y, positif = vers le bas)
        segs = [("0 0 1", f"0 0 0 {cl} 0 0", f"{0.024}"),
                ("0 1 0", f"0 0 0 {fl} 0 0", f"{cl}"),
                ("0 1 0", f"0 0 0 0 0 {-tl}", f"{fl}")]
        pos = "0.024 0 0"
        depth = 0
        for k, (axis, fromto, nxt) in enumerate(segs):
            out.append(f'{i2}{"  " * k}<body name="{names[k]}_b" pos="{pos}">')
            ii = i2 + "  " * (k + 1)
            out.append(f'{ii}<joint name="{names[k]}_j" type="hinge" axis="{axis}" range="-90 90" '
                       f'damping="{s["damping"]}" armature="{s["armature"]}" limited="true"/>')
            mass = s["mass"] if k < 2 else 0.008
            out.append(f'{ii}<geom type="capsule" fromto="{fromto}" size="0.007" mass="{mass}" rgba="0.85 0.85 0.9 1"/>')
            pos = f"{nxt} 0 0"
            info.actuators[(node.addr, k)] = (names[k], "position", names[k] + "_j", s)
            depth = k
        foot = _name(node.addr, "pied")
        out.append(f'{i2}{"  " * 3}<geom name="{foot}" type="sphere" pos="0 0 {-tl}" size="0.009" mass="0.002" '
                   f'friction="1.2 0.01 0.001" rgba="0.1 0.1 0.1 1"/>')
        info.feet.append(foot)
        for k in reversed(range(depth + 1)):
            out.append(f'{i2}{"  " * k}</body>')
    for port in sorted(node.children):
        _module(node.children[port], m.ports[port - 1], info, out, i2)
    out.append(f'{ind}</body>')


def build(topology: Topology, timestep: float = 0.002, camera: bool = True) -> ModelInfo:
    info = ModelInfo(xml="")
    hx, hy, hz = catalog.BODY_HALF
    out: list[str] = []
    out.append(f'<mujoco model="robotmax_{topology.name}">')
    out.append('  <compiler angle="degree" autolimits="true"/>')
    out.append(f'  <option timestep="{timestep}" integrator="implicitfast"/>')
    out.append('  <visual><global offwidth="640" offheight="480"/></visual>')
    out.append('  <asset>')
    out.append('    <texture name="grid" type="2d" builtin="checker" rgb1="0.82 0.84 0.86" rgb2="0.72 0.74 0.76" width="256" height="256"/>')
    out.append('    <texture type="skybox" builtin="gradient" rgb1="0.6 0.75 0.9" rgb2="0.95 0.95 1" width="64" height="64"/>')
    out.append('    <material name="grid" texture="grid" texrepeat="8 8" reflectance="0"/>')
    out.append('  </asset>')
    out.append('  <worldbody>')
    out.append('    <light pos="0 0 3" dir="0 0 -1" directional="true"/>')
    out.append('    <geom name="sol" type="plane" size="20 20 0.1" material="grid" friction="1 0.005 0.0001"/>')
    out.append('    <body name="corps" pos="0 0 0.3">')
    out.append('      <freejoint name="corps_libre"/>')
    out.append(f'      <geom name="corps_boitier" type="box" size="{_f(hx, hy, hz)}" mass="{catalog.BODY_MASS}" rgba="0.9 0.55 0.1 1"/>')
    out.append('      <site name="imu" pos="0 0 0" size="0.005"/>')
    # capteur de distance (type VL53L1X) à l'avant, axe z du site vers l'avant
    out.append(f'      <site name="telemetre" pos="{_f(hx + 0.001, 0, 0.01)}" zaxis="1 0 0" size="0.004" rgba="1 0 0 1"/>')
    if camera:
        out.append(f'      <camera name="pi_cam" pos="{_f(hx + 0.002, 0, 0.018)}" xyaxes="0 -1 0 0 0 1" fovy="62"/>')
    out.append('      <camera name="suivi" pos="-0.6 -0.6 0.45" xyaxes="1 -1 0 0.35 0.35 0.85" mode="trackcom"/>')
    for port in sorted(topology.roots):
        _module(topology.roots[port], catalog.BODY_PORTS[port - 1], info, out, "      ")
    out.append('    </body>')
    out.append('  </worldbody>')
    out.append('  <actuator>')
    acts: dict[tuple[str, int], str] = {}
    for key, (name, kind, joint, p) in info.actuators.items():
        if kind == "position":
            out.append(f'    <position name="{name}" joint="{joint}" kp="{p["kp"]}" ctrlrange="-1.5708 1.5708" '
                       f'forcerange="{-p["torque"]} {p["torque"]}"/>')
        else:
            out.append(f'    <velocity name="{name}" joint="{joint}" kv="{p["kv"]}" ctrlrange="-20 20" '
                       f'forcerange="{-p["torque"]} {p["torque"]}"/>')
        acts[key] = name
    info.actuators = acts
    out.append('  </actuator>')
    out.append('  <sensor>')
    out.append('    <gyro name="gyro" site="imu"/>')
    out.append('    <accelerometer name="accel" site="imu"/>')
    out.append('    <rangefinder name="distance" site="telemetre" cutoff="2.0"/>')
    out.append('  </sensor>')
    out.append('</mujoco>')
    info.xml = "\n".join(out)
    return info
