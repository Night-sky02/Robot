"""Démarches scriptées : servent de référence (vérifier que la physique tient debout et avance)
et de point de départ pour l'IA (imitation, ou action résiduelle autour de la démarche)."""
from __future__ import annotations

import math

import numpy as np


class TripodGait:
    """Démarche « tripode » générique : marche pour n'importe quel nombre de pattes découvertes.

    Les pattes sont triées par angle autour du corps puis réparties une sur deux en deux groupes
    qui alternent appui et retour. La direction de la hanche est déduite de l'orientation réelle
    de chaque patte, donc cela marche aussi pour une patte branchée derrière un hub.
    """

    def __init__(self, env, freq_hz: float = 1.2, hip_amp: float = 0.35, lift: float = 0.5):
        self.env = env
        self.freq, self.hip_amp, self.lift = freq_hz, hip_amp, lift
        self.legs: list[tuple[str, int, float]] = []  # (adresse, groupe, signe de hanche)
        m, d = env.model, env.data
        corps = m.body("corps").id
        R = d.xmat[corps].reshape(3, 3)
        legs = []
        for addr, c in env.layout:
            if c != 0 or (addr, 1) not in env.layout:
                continue
            bid = m.body(f"m{addr.replace('.', '_')}_root").id
            rel = R.T @ (d.xpos[bid] - d.xpos[corps])
            out_dir = R.T @ d.xmat[bid].reshape(3, 3)[:, 0]   # axe x de la patte dans le repère du corps
            yaw = math.atan2(out_dir[1], out_dir[0])
            legs.append((math.atan2(rel[1], rel[0]), addr, -math.sin(yaw)))
        legs.sort()
        self.legs = [(addr, i % 2, sign) for i, (_, addr, sign) in enumerate(legs)]
        self.index = {k: i for i, k in enumerate(env.layout)}

    def action(self, t: float) -> np.ndarray:
        a = np.zeros(self.env.n_act, dtype=np.float32)
        half_pi = math.pi / 2
        for addr, group, sign in self.legs:
            phase = (t * self.freq + 0.5 * group) % 1.0
            if phase < 0.5:               # retour : patte levée, pied vers l'avant
                s = -math.cos(2 * math.pi * phase)          # -1 -> +1
                femur = -self.lift * math.sin(2 * math.pi * phase)
            else:                          # appui : pied au sol, pousse vers l'arrière
                s = 1 - 4 * (phase - 0.5)                   # +1 -> -1
                femur = 0.0
            a[self.index[(addr, 0)]] = self.hip_amp * s * (1 if sign >= 0 else -1) / half_pi
            a[self.index[(addr, 1)]] = femur / half_pi
            a[self.index[(addr, 2)]] = 0.0
        return a
