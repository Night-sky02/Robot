# Cartes électroniques du corps (v1)

Schémas électriques KiCad de la [conception des PCB](../docs/pcb-corps.md).

| Dossier | Contenu |
| --- | --- |
| `carte-centrale/` | Projet KiCad 7 : 6 feuilles (alimentation, cerveau et USB-C, RP2350B, commandes et capteurs, ports 1-5, ports 6-10), 323 composants. `carte-centrale.pdf` pour le lire sans KiCad, `nomenclature.csv` pour la liste des pièces |
| `carte-port/` | Projet KiCad 7 de la petite carte de port (× 10) |
| `outils/` | Le générateur Python qui écrit ces schémas. On modifie `outils/carte_centrale.py`, puis on relance `python hardware/outils/carte_centrale.py` |

## Comment c'est dessiné

Chaque composant est relié par des **étiquettes globales** portant le nom du réseau (`VBAT`, `P3_A`, `I2C_SDA`…), plutôt que par des fils tirés à la main. C'est un style courant pour les gros schémas : tout ce qui porte le même nom est relié. Les noms suivent `docs/pcb-corps.md` (ex. `P4_EN` = commande du port 4, `IMON_P4` = son courant).

## Ce qui a été vérifié

- Les fichiers s'ouvrent dans KiCad 7.0.11 et s'exportent en PDF et en netlist.
- La netlist exportée par KiCad est identique, réseau par réseau, à celle voulue par le générateur (259 réseaux, 0 différence), et aucun réseau n'a une seule broche.
- Le brochage du RP2350B vient du symbole officiel KiCad (bibliothèque 10.0, `outils/symboles/RP2350B.kicad_sym`, licence CC-BY-SA 4.0). Ceux des autres puces viennent des bibliothèques KiCad 7, sauf trois.

## Ce qui reste à faire avant le routage

1. **Vérifier trois brochages recopiés des fiches techniques TI**, absents de KiCad 7 : TPS259470 (eFuse), TPS56637 (buck 5 V), TPS552882 (buck-boost). Le TPS552882 est le plus délicat : broches DR1L et DR1H laissées en l'air, valeurs de FSW, ILIM et compensation à recalculer.
2. **Dessiner ou importer 4 empreintes** (marquées « à dessiner » ou « à importer » dans la nomenclature) : RP2350B QFN-80, TPS259470 VQFN-10, TPS56637 VQFN-HR-10, TPS552882 VQFN-HR-26. KiCad 9 a déjà celle du RP2350B.
3. **Lancer l'ERC dans KiCad** (l'ERC n'existe pas en ligne de commande dans KiCad 7). Toutes les broches des symboles sont « passives » : l'ERC vérifie les connexions, pas les sens des signaux.
4. Ajouter les références LCSC manquantes, puis passer au placement et au routage.
