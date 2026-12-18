"""Entraîne une politique PPO (stable-baselines3) pour faire avancer le robot.

    pip install -e .[rl]
    python examples/entrainer_ppo.py hexapode --pas 2000000
    tensorboard --logdir runs        # suivre l'entraînement

Astuce : --aleatoire active la randomisation de la physique (frottement, masses, couple
des servos) pour que la politique supporte mieux le passage au vrai robot.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import SubprocVecEnv

from robotmax_sim.env import RobotMaxEnv

if __name__ == "__main__":  # nécessaire sous Windows pour les sous-processus
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?", default="hexapode")
    ap.add_argument("--pas", type=int, default=1_000_000)
    ap.add_argument("--envs", type=int, default=8)
    ap.add_argument("--aleatoire", action="store_true")
    ap.add_argument("--sortie", default=None)
    args = ap.parse_args()

    kwargs = dict(topology=args.config, randomize=args.aleatoire, episode_s=10.0)
    venv = make_vec_env(RobotMaxEnv, n_envs=args.envs, env_kwargs=kwargs,
                        vec_env_cls=SubprocVecEnv if args.envs > 1 else None)
    try:
        import tensorboard  # noqa: F401
        tb = "runs"
    except ImportError:
        tb = None
    model = PPO("MlpPolicy", venv, n_steps=1024, batch_size=2048, learning_rate=3e-4, gamma=0.99,
                policy_kwargs=dict(net_arch=[256, 256]), verbose=1, tensorboard_log=tb)
    model.learn(total_timesteps=args.pas)
    out = args.sortie or f"ppo_{args.config}"
    model.save(out)
    print("Politique enregistrée :", out + ".zip")
