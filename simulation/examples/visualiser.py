"""Ouvre la fenêtre MuJoCo et fait marcher le robot avec la démarche tripode (ou une politique PPO).

    python examples/visualiser.py hexapode
    python examples/visualiser.py cascade --modele ppo_hexapode.zip
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mujoco.viewer

from robotmax_sim.env import RobotMaxEnv
from robotmax_sim.gaits import TripodGait

ap = argparse.ArgumentParser()
ap.add_argument("config", nargs="?", default="hexapode")
ap.add_argument("--modele", help="politique stable-baselines3 (.zip) à la place de la démarche scriptée")
args = ap.parse_args()

env = RobotMaxEnv(topology=args.config, episode_s=1e9)
obs, _ = env.reset(seed=0)
print(env.twin.describe())
policy = None
if args.modele:
    from stable_baselines3 import PPO
    policy = PPO.load(args.modele)
gait = TripodGait(env)

with mujoco.viewer.launch_passive(env.model, env.data) as viewer:
    t = 0.0
    while viewer.is_running():
        start = time.perf_counter()
        if policy is not None:
            action, _ = policy.predict(obs, deterministic=True)
        elif gait.legs:
            action = gait.action(t)
        else:  # robot à roues : tout droit
            action = [0.5 if addr.split(".")[0] in ("1", "2", "3", "4", "5") else -0.5 for addr, _ in env.layout]
        obs, _, term, _, info = env.step(action)
        for ev in info["events"]:
            print("événement :", ev)
        env.events.clear()
        t += env.control_dt
        viewer.sync()
        if term:
            obs, _ = env.reset()
            t = 0.0
        time.sleep(max(0.0, env.control_dt - (time.perf_counter() - start)))
