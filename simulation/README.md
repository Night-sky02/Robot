# Simulateur et jumeau numérique — robot max

Base de simulation pour :

1. **tester la connexion des modules** : découverte RS-485, identité 32 octets, budget de puissance,
   branchement / débranchement à chaud, liaisons coupées ou bruitées, chien de garde ;
2. **entraîner l'IA par renforcement** (Gymnasium, compatible stable-baselines3) sur n'importe quelle
   combinaison de modules ;
3. **tenir le jumeau numérique** : l'arbre des modules découverts, exporté en JSON, d'où l'on régénère
   le modèle 3D.

Tout est en Python avec [MuJoCo](https://mujoco.org) et tourne sous Windows, Linux et macOS.

## Installation (PC Windows)

```powershell
cd simulation
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]          # simulateur + tests
pip install -e .[rl]           # + stable-baselines3 / PyTorch pour l'entraînement
pytest                         # 27 tests, quelques secondes
```

## Démarrer

```powershell
python examples/decouverte.py hexapode                    # découverte + jumeau numérique
python examples/decouverte.py cascade --bruit 0.002 --coupe 1.1 --json jumeau.json
python examples/visualiser.py hexapode                    # fenêtre 3D, démarche tripode scriptée
python examples/entrainer_ppo.py hexapode --pas 2000000   # entraînement PPO
python examples/visualiser.py hexapode --modele ppo_hexapode.zip
```

## Comment c'est découpé

```
Politique IA ──action──▶ PiRuntime (côté Pi) ──trames WRITE──▶ Bus ──▶ BodyHub (RP2350) ──▶ Gateway (passerelles)
                              ▲                                                               │ consignes
                         DigitalTwin  ◀── HELLO / READ_ID / EVENT ──                          ▼
                       (arbre découvert)                                              MuJoCo (physique)
                                                                                              │
Observation ◀──────────── gyro + accéléro + distance (capteurs du corps) ◀────────────────────┘
```

| Fichier | Rôle |
|---|---|
| `robotmax_sim/protocol.py` | Trame `SYNC A5, LEN, ROUTE, CMD, DATA, CRC-16`, table d'identité 32 octets (CRC-8), commandes HELLO, READ_ID, READ, WRITE, EVENT, POWER (+ STOP). Code pensé pour être porté tel quel sur le RP2350. |
| `robotmax_sim/catalog.py` | Catalogue central : type, classe de puissance, ports aval, canaux, géométrie. Corps à 10 ports. |
| `robotmax_sim/configs/chassis.json` | Position de chaque port du corps dans le châssis (les cartes de port sont câblées librement). À modifier si on recâble ; les ports des modules d'extension, eux, viennent du catalogue. |
| `robotmax_sim/topology.py` | Arbre de modules en JSON (adresse = chemin, ex. `1.1.3`), topologies aléatoires. |
| `robotmax_sim/hardware.py` | « Monde réel » simulé : passerelles, hub RP2350, liaisons, eFuse 10 A, chien de garde 3 niveaux, détection de branchement (200 ms) et de débranchement (3 silences = 600 ms). |
| `robotmax_sim/twin.py` | Côté Pi : découverte en largeur, budget de puissance (coupe le dernier module si ça dépasse), mise à jour sur EVENT, export JSON du jumeau. |
| `robotmax_sim/mjcf.py` | Génère le modèle MuJoCo à partir de n'importe quel arbre de modules. |
| `robotmax_sim/env.py` | Environnement Gymnasium `RobotMax-v0` + injection de défauts. |
| `robotmax_sim/gaits.py` | Démarche tripode générique (référence physique et point de départ pour l'IA). |

**Principe important** : la physique est construite à partir de ce qui est *réellement* branché, mais
l'IA ne pilote que ce que le Pi a *découvert*. Un module mal découvert est donc là physiquement mais
n'obéit pas, comme sur le vrai robot.

## Modules disponibles

| Clé | Type | Classe de puissance | Ports aval | Canaux |
|---|---|---|---|---|
| `hex_leg` | 0x0201 | 0,4 A (en marche) | 0 | hanche, fémur, tibia (MG90S, consigne d'angle) |
| `wheel` | 0x0101 | 0,5 A | 0 | vitesse (moteur DC 5 V) |
| `hub` | 0x0010 | 0,1 A | 3 | — |
| `battery` | 0x0020 | fournit 3 A | 0 | — |

Ajouter un module = ajouter un `ModuleType` dans `catalog.py` et sa géométrie dans `mjcf.py`.

## Écrire une configuration

`robotmax_sim/configs/*.json` (ou n'importe quel fichier) :

```json
{"name": "cascade",
 "ports": {"2": {"type": "hex_leg"},
           "5": {"type": "battery"},
           "1": {"type": "hub", "ports": {"1": {"type": "hub", "ports": {"3": {"type": "hex_leg"}}}}}}}
```

Ports du corps, vus de dessus, dans le sens trigonométrique : 1 avant gauche, 2-3-4 flanc gauche
(avant → arrière), 5-6 arrière, 7-8-9 flanc droit (arrière → avant), 10 avant droit.

## Environnement RL

```python
import gymnasium as gym
import robotmax_sim

env = gym.make("RobotMax-v0", topology="hexapode", randomize=True)
obs, info = env.reset(seed=0)
```

- **Action** : une valeur dans [-1, 1] par canal découvert (angle servo = a × 90°, vitesse roue = a × 20 rad/s).
  L'ordre est fixé à la première découverte (`env.layout`). `pad_actions=N` donne une taille fixe pour
  entraîner une seule IA sur plusieurs corps.
- **Observation** : gyro (3), accéléromètre en g (3), distance avant en m (1), dernière action (N),
  masque des actionneurs réellement présents (N). Les MG90S n'ont pas de retour de position : on ne
  donne donc pas les angles mesurés, pour que la politique reste utilisable sur le vrai robot.
- **Récompense** (réglable avec `reward_weights`) : vitesse vers l'avant − énergie − amplitude
  d'action − inclinaison − chute.
- **Fin d'épisode** : chute (corps à plus de ~70° de la verticale) ou reset du Pi demandé par le chien de garde.
- `options={"topology": ...}` au `reset` change de corps.
- `randomize=True` fait varier frottement, masses et couple des servos à chaque épisode.

## Tester les connexions

```python
env.cut_link("3", 0.5)          # liaison du port 3 coupée 0,5 s -> la patte passe en sécurité après 100 ms
env.set_line_noise("1.1", 1e-3) # bruit sur la liaison qui mène à 1.1
env.unplug("9")                 # débranchement à chaud -> EVENT après 600 ms, jumeau mis à jour
env.plug("1", 3, "wheel")       # branchement à chaud -> découvert après 200 ms (ajouté à la physique au prochain reset)
env.freeze_pi(1.0)              # Pi figé -> STOP à tous les modules après 0,5 s
```

## Hypothèses à vérifier sur le vrai matériel

- Couple MG90S 0,21 N·m, gain de position et amortissement estimés ; masses estimées (corps 300 g).
- Moteur de roue : 0,08 N·m, 20 rad/s à vide (type motoréducteur « TT »).
- Classes de puissance en marche (doc v0.3) : patte 0,4 A, roue 0,5 A, corps 0,5 A ; alim de labo 5 A.
- STOP est une commande ajoutée par le simulateur (le doc parle d'une « commande STOP » sans lui donner de code).
- Un module débranché à chaud reste physiquement en place jusqu'au prochain `reset` ; un module branché
  à chaud n'entre dans la physique qu'au `reset` suivant.
