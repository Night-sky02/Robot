"""Simulateur et jumeau numérique du robot max."""
from .catalog import CATALOG
from .topology import Topology, random_topology
from .hardware import BodyHub, Bus
from .twin import DigitalTwin, PiRuntime

__version__ = "0.1.0"


def make_env(**kwargs):
    from .env import RobotMaxEnv
    return RobotMaxEnv(**kwargs)


def _register() -> None:
    try:
        import gymnasium as gym
        if "RobotMax-v0" not in gym.registry:
            gym.register(id="RobotMax-v0", entry_point="robotmax_sim.env:RobotMaxEnv")
    except ImportError:
        pass


_register()
