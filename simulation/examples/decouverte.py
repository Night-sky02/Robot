"""Teste la découverte des modules et affiche le jumeau numérique.

    python examples/decouverte.py                 # config hexapode
    python examples/decouverte.py cascade --bruit 0.002 --json jumeau.json
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robotmax_sim.hardware import BodyHub, Bus
from robotmax_sim.topology import Topology
from robotmax_sim.twin import DigitalTwin

ap = argparse.ArgumentParser()
ap.add_argument("config", nargs="?", default="hexapode", help="nom dans robotmax_sim/configs ou chemin d'un JSON")
ap.add_argument("--bruit", type=float, default=0.0, help="taux d'erreur par bit sur toutes les liaisons")
ap.add_argument("--coupe", action="append", default=[], help="adresse dont la liaison est coupée (ex. 3)")
ap.add_argument("--alim", type=float, default=5.0, help="courant max de l'alim de labo (A)")
ap.add_argument("--json", help="écrit le jumeau numérique dans ce fichier")
args = ap.parse_args()

topo = Topology.load(args.config)
hub = BodyHub(topo)
for addr in args.coupe:
    hub._owner(addr).links[int(addr.split(".")[-1])].down_until = 1e9
for gw in hub.gateways():
    for link in gw.links.values():
        link.bit_error_rate = args.bruit
for link in hub.links.values():
    link.bit_error_rate = args.bruit

twin = DigitalTwin(supply_a=args.alim)
rep = twin.discover(Bus(hub), 0.0)
print(twin.describe())
print(f"\n{rep.frames} trames, ~{rep.duration_s * 1000:.1f} ms de bus")
if rep.timeouts:
    print("Sans réponse :", ", ".join(rep.timeouts))
if rep.cut_ports:
    print("Coupés (budget de puissance) :", ", ".join(rep.cut_ports))
if rep.errors:
    print("Erreurs :", *rep.errors, sep="\n  ")
missing = [n.addr for n in topo.walk() if n.addr not in twin.modules]
print("Jumeau = réalité" if not missing else f"Absents du jumeau : {', '.join(missing)}")
if args.json:
    Path(args.json).write_text(twin.to_json(), encoding="utf-8")
    print("Jumeau écrit dans", args.json)
