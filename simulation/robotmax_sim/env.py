"""Environnement Gymnasium du robot max (renforcement + tests de connexion).

Chaîne à chaque pas de commande (50 Hz par défaut) :
    action IA -> consignes par module -> trames WRITE (Pi) -> bus RS-485 simulé
    -> passerelles (chien de garde, alim) -> actionneurs MuJoCo -> capteurs du corps -> observation

La physique est construite à partir de ce qui est *réellement* branché ; l'IA ne
pilote que ce que le Pi a *découvert*. Un module mal découvert reste donc
physiquement là, mais n'obéit pas : c'est voulu, c'est ce qui se passera en vrai.
"""
from __future__ import annotations

import random
from typing import Any

import gymnasium as gym
import mujoco
import numpy as np
from gymnasium import spaces

from . import catalog, mjcf
from .hardware import Bus, BodyHub
from .topology import Topology
from .twin import DigitalTwin, PiRuntime


class RobotMaxEnv(gym.Env):
    metadata = {"render_modes": ["human", "rgb_array"], "render_fps": 50}

    def __init__(
        self,
        topology: str | dict | Topology = "hexapode",
        control_hz: float = 50.0,
        timestep: float = 0.002,
        episode_s: float = 20.0,
        settle_s: float = 0.5,
        randomize: bool = False,
        pad_actions: int | None = None,
        supply_a: float = catalog.LAB_SUPPLY_A,
        render_mode: str | None = None,
        seed: int | None = None,
        reward_weights: dict[str, float] | None = None,
    ):
        super().__init__()
        if isinstance(topology, Topology):
            self.physical = topology
        elif isinstance(topology, dict):
            self.physical = Topology.from_dict(topology)
        else:
            self.physical = Topology.load(topology)
        self.timestep = timestep
        self.frame_skip = max(1, round(1.0 / (control_hz * timestep)))
        self.control_dt = self.frame_skip * timestep
        self.max_steps = int(episode_s / self.control_dt)
        self.settle_s = settle_s
        self.randomize = randomize
        self.supply_a = supply_a
        self.render_mode = render_mode
        self.w = {"avance": 1.0, "energie": 0.02, "action": 0.005, "debout": 0.1, "chute": 2.0}
        self.w.update(reward_weights or {})
        self._py_rng = random.Random(seed)
        self._viewer = None
        self._renderer = None
        self._model_cache: dict[str, tuple[mujoco.MjModel, mjcf.ModelInfo]] = {}

        # Première découverte : elle fixe la disposition des actions (adresse, canal) pour tout l'entraînement.
        self._build_world(now=0.0)
        self.layout = [(a, c) for a, c, _ in self.twin.actuators()]
        n = pad_actions or len(self.layout)
        if n < len(self.layout):
            raise ValueError(f"pad_actions={n} < {len(self.layout)} actionneurs découverts")
        self.n_act = n
        self.action_space = spaces.Box(-1.0, 1.0, (n,), dtype=np.float32)
        # gyro(3) + accéléro/g(3) + distance(1) + dernière action(n) + masque d'actionneurs présents(n)
        self.observation_space = spaces.Box(-np.inf, np.inf, (7 + 2 * n,), dtype=np.float32)

    # ------------------------------------------------------------ monde
    def _build_world(self, now: float) -> None:
        self.hub = BodyHub(self.physical, seed=self._py_rng.randrange(1 << 30))
        self.bus = Bus(self.hub)
        self.twin = DigitalTwin(supply_a=self.supply_a)
        self.discovery = self.twin.discover(self.bus, now)
        self.pi = PiRuntime(self.bus, self.twin)

        key = self.physical.to_json(indent=0)
        if key not in self._model_cache:
            info = mjcf.build(self.physical, timestep=self.timestep)
            self._model_cache[key] = (mujoco.MjModel.from_xml_string(info.xml), info)
        self.model, self.info = self._model_cache[key]
        self.data = mujoco.MjData(self.model)
        self._act_ids = {k: self.model.actuator(n).id for k, n in self.info.actuators.items()}
        self._gain0 = self.model.actuator_gainprm.copy()
        self._bias0 = self.model.actuator_biasprm.copy()
        self._force0 = self.model.actuator_forcerange.copy()
        self._fric0 = self.model.geom_friction.copy()
        self._mass0 = self.model.body_mass.copy()
        self._gyro = self.model.sensor("gyro").adr[0]
        self._acc = self.model.sensor("accel").adr[0]
        self._dist = self.model.sensor("distance").adr[0]
        self._corps = self.model.body("corps").id

    def _randomize(self, rng: np.random.Generator) -> None:
        m = self.model
        m.geom_friction[:] = self._fric0
        m.body_mass[:] = self._mass0
        m.actuator_forcerange[:] = self._force0
        if not self.randomize:
            return
        m.geom_friction[:, 0] = self._fric0[:, 0] * rng.uniform(0.6, 1.4)
        m.body_mass[:] = self._mass0 * rng.uniform(0.85, 1.15, size=self._mass0.shape)
        m.actuator_forcerange[:] = self._force0 * rng.uniform(0.8, 1.15, size=(m.nu, 1))

    def _spawn(self) -> None:
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)
        geoms = [g for g in range(self.model.ngeom) if self.model.geom_bodyid[g] != 0]
        low = min(self.data.geom_xpos[g, 2] - self.model.geom_rbound[g] for g in geoms)
        self.data.qpos[2] += -low + 0.003
        mujoco.mj_forward(self.model, self.data)

    # -------------------------------------------------------- gym API
    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        if seed is not None:
            self._py_rng.seed(seed)
        options = options or {}
        if "topology" in options:
            t = options["topology"]
            self.physical = t if isinstance(t, Topology) else Topology.from_dict(t) if isinstance(t, dict) else Topology.load(t)
        self._build_world(now=0.0)
        self._randomize(self.np_random)
        self._spawn()
        self.steps = 0
        self.last_action = np.zeros(self.n_act, dtype=np.float32)
        self.events: list[str] = []
        t = 0.0
        while t < self.settle_s:
            self._control(self.last_action)
            t += self.control_dt
        self._x0 = self.data.qpos[0]
        if self.render_mode == "human":
            self.render()
        return self._obs(), self._info()

    def step(self, action):
        action = np.clip(np.asarray(action, dtype=np.float32), -1.0, 1.0)
        x_before = self.data.qpos[0]
        energy = self._control(action)
        self.steps += 1
        self.last_action = action

        up = self._up_z()
        vx = (self.data.qpos[0] - x_before) / self.control_dt
        fell = up < 0.3
        r = (self.w["avance"] * vx - self.w["energie"] * energy
             - self.w["action"] * float(np.sum(action[: len(self.layout)] ** 2))
             - self.w["debout"] * (1.0 - up) - (self.w["chute"] if fell else 0.0))
        terminated = bool(fell or self.hub.pi_reset_requested)
        truncated = self.steps >= self.max_steps
        if self.render_mode == "human":
            self.render()
        return self._obs(), float(r), terminated, truncated, self._info()

    # ------------------------------------------------- chaîne de commande
    def _control(self, action: np.ndarray) -> float:
        now = self.data.time
        twin_addrs = {m.addr for m in self.twin.active()}
        targets: dict[str, list[tuple[int, float]]] = {}
        chans = {(a, c): ch for a, c, ch in self.twin.actuators()}
        for i, (addr, c) in enumerate(self.layout):
            if addr not in twin_addrs or (addr, c) not in chans:
                continue
            ch = chans[(addr, c)]
            targets.setdefault(addr, []).append((c, float(action[i]) * ch.high))
        self.pi.send_targets(targets, now)

        # côté matériel : quelle passerelle commande quel actionneur
        drive = []
        m = self.model
        for (addr, c), aid in self._act_ids.items():
            gw = self.hub.gateway(addr)
            live = gw is not None and gw.powered
            if live:
                m.actuator_gainprm[aid] = self._gain0[aid]
                m.actuator_biasprm[aid] = self._bias0[aid]
            else:  # module sans alimentation : actionneur mou
                m.actuator_gainprm[aid, 0] = 0.0
                m.actuator_biasprm[aid, 1:3] = 0.0
            drive.append((aid, gw if live else None, c))

        energy = 0.0
        for _ in range(self.frame_skip):
            self.hub.tick(self.data.time)
            for aid, gw, c in drive:
                self.data.ctrl[aid] = gw.targets[c] if gw is not None else 0.0
            mujoco.mj_step(m, self.data)
            energy += float(np.sum(np.abs(self.data.actuator_force * self.data.actuator_velocity))) * self.timestep
        self.events.extend(self.pi.poll_events(self.data.time))
        return energy

    # ---------------------------------------------------------- mesures
    def _up_z(self) -> float:
        return float(self.data.xmat[self._corps][8])

    def _obs(self) -> np.ndarray:
        s = self.data.sensordata
        dist = s[self._dist]
        dist = 2.0 if dist < 0 else min(dist, 2.0)
        present = {(a, c) for a, c, _ in self.twin.actuators()}
        mask = np.zeros(self.n_act, dtype=np.float32)
        for i, key in enumerate(self.layout):
            mask[i] = key in present
        return np.concatenate([
            s[self._gyro:self._gyro + 3],
            s[self._acc:self._acc + 3] / 9.81,
            [dist],
            self.last_action,
            mask,
        ]).astype(np.float32)

    def _info(self) -> dict[str, Any]:
        return {
            "modules": len(self.twin.active()),
            "timeouts": self.bus.timeouts,
            "events": list(self.events),
            "stopped": self.hub.stopped,
            "x": float(self.data.qpos[0] - getattr(self, "_x0", 0.0)),
        }

    # ------------------------------------------------- injection de défauts
    def cut_link(self, addr: str, duration_s: float) -> None:
        """Coupe la liaison RS-485 qui mène au module `addr` pendant `duration_s`."""
        owner = self.hub._owner(addr)
        owner.links[int(addr.split(".")[-1])].down_until = self.data.time + duration_s

    def set_line_noise(self, addr: str, bit_error_rate: float) -> None:
        owner = self.hub._owner(addr)
        owner.links[int(addr.split(".")[-1])].bit_error_rate = bit_error_rate

    def freeze_pi(self, duration_s: float) -> None:
        """Le Pi n'envoie plus rien (ni battement ni consigne) pendant `duration_s`."""
        self.pi.frozen_until = self.data.time + duration_s

    def unplug(self, addr: str) -> None:
        """Débranche un module à chaud. Il reste physiquement présent jusqu'au prochain reset, mais sans alimentation."""
        self.hub.unplug(addr, self.data.time)

    def plug(self, parent_addr: str, port: int, type_key: str) -> None:
        """Branche un module à chaud : le jumeau le découvre tout de suite, la physique l'ajoute au prochain reset."""
        node = self.physical.attach(parent_addr, port, type_key)
        self.hub.plug(node, self.data.time)

    # ------------------------------------------------------------ rendu
    def render(self):
        if self.render_mode == "rgb_array":
            if self._renderer is None:
                self._renderer = mujoco.Renderer(self.model, 480, 640)
            self._renderer.update_scene(self.data, camera="suivi")
            return self._renderer.render()
        if self.render_mode == "human":
            if self._viewer is None:
                from mujoco import viewer as mj_viewer
                self._viewer = mj_viewer.launch_passive(self.model, self.data)
            self._viewer.sync()
        return None

    def camera_image(self, width: int = 320, height: int = 240) -> np.ndarray:
        """Image de la caméra Pi simulée."""
        r = mujoco.Renderer(self.model, height, width)
        r.update_scene(self.data, camera="pi_cam")
        img = r.render()
        r.close()
        return img

    def close(self):
        if self._viewer is not None:
            self._viewer.close()
            self._viewer = None
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None
