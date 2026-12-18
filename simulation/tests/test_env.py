import numpy as np
from gymnasium.utils.env_checker import check_env

from robotmax_sim.env import RobotMaxEnv
from robotmax_sim.gaits import TripodGait


def test_gymnasium_api():
    env = RobotMaxEnv(topology="rover", episode_s=1.0)
    check_env(env, skip_render_check=True)


def test_hexapod_stands_and_walks_forward():
    env = RobotMaxEnv(topology="hexapode")
    env.reset(seed=0)
    assert env.data.qpos[2] > 0.07
    gait = TripodGait(env)
    t = 0.0
    for _ in range(250):  # 5 s
        _, _, term, _, info = env.step(gait.action(t))
        t += env.control_dt
        assert not term
    assert info["x"] > 0.2
    assert env._up_z() > 0.9


def test_rover_drives():
    env = RobotMaxEnv(topology="rover")
    env.reset(seed=0)
    # roues gauches (ports 2, 4) et droites (7, 9) : sens opposés car montées en miroir
    a = np.array([1 if addr in ("2", "4") else -1 for addr, _ in env.layout], dtype=np.float32) * 0.5
    for _ in range(100):
        _, _, _, _, info = env.step(a)
    assert abs(info["x"]) > 0.3


def test_link_cut_makes_module_safe_and_limp_on_unplug():
    env = RobotMaxEnv(topology="rover")
    env.reset(seed=0)
    a = np.array([1 if addr in ("2", "4") else -1 for addr, _ in env.layout], dtype=np.float32)
    env.step(a)
    env.cut_link("2", 0.5)
    for _ in range(10):
        env.step(a)
    assert env.hub.gateway("2").safe and env.hub.gateway("2").targets[0] == 0.0
    env.unplug("9")
    for _ in range(40):
        _, _, _, _, info = env.step(a)
    assert "9" not in {m.addr for m in env.twin.active()}
    obs = env._obs()
    mask = obs[7 + env.n_act:]
    assert mask[env.layout.index(("9", 0))] == 0.0


def test_pi_freeze_triggers_stop():
    env = RobotMaxEnv(topology="rover")
    env.reset(seed=0)
    env.freeze_pi(1.0)
    for _ in range(30):
        _, _, _, _, info = env.step(env.action_space.sample())
    assert info["stopped"]


def test_padded_actions_and_topology_switch():
    env = RobotMaxEnv(topology="rover", pad_actions=24)
    obs, _ = env.reset(seed=0)
    assert env.action_space.shape == (24,) and obs.shape == (7 + 48,)
    env.step(env.action_space.sample())


def test_randomized_physics_runs():
    env = RobotMaxEnv(topology="hexapode", randomize=True)
    for s in range(3):
        env.reset(seed=s)
        for _ in range(20):
            env.step(env.action_space.sample())
