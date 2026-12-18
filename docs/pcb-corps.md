# PCB du corps : carte centrale et cartes de port (v1)

18 décembre 2026 · @SAMM

Ce document décrit les circuits imprimés sur mesure du corps, à fabriquer et assembler chez JLCPCB. Il remplace le montage sur cartes de dev du [prototype v0](prototype-corps.md) pour la version suivante, et applique l'[architecture](architecture.md). C'est la base pour dessiner les schémas dans KiCad, l'étape suivante.

## Ce que SAMM a fixé

- **Trois étages** : un cerveau interchangeable, une carte centrale avec les capteurs, et des cartes de port séparées, reliées par câble pour suivre la forme du châssis.
- **Cerveau au choix** : Pi, Radxa, Jetson, PC, ou un simple ESP32 qui sert d'interface réseau pour piloter à distance. Deux entrées au même protocole : USB-C (qui alimente aussi le cerveau en 5 V), et un connecteur à verrou 6 broches. L'USB est prioritaire.
- **Batterie branchée sur la carte centrale**, sans gestion de la charge (une carte de charge viendra quand la batterie sera choisie). La carte reçoit le 12 V, l'adapte et le répartit.
- **Au moins 10 ports**, RS-485 point à point, connecteur 4 broches (12 V, A, B, GND), une seule orientation.
- **Chien de garde à 3 niveaux** (validé le 18/12).
- **Améliorations retenues** : coupure si la batterie est trop faible (1), mise à jour du firmware depuis le cerveau (3), connecteur d'extension I2C type Qwiic (4).
- **Pas de puce d'identité sur les cartes de port** : la position de chaque port dans le châssis vient d'un fichier de configuration (voir « Jumeau numérique »).
- Budget visé : environ 100 € pour le corps. Voir la nomenclature : la première commande dépasse ce budget.

## Mes choix, à valider

- **C1 — 5 A par port, pas 10 A (retenu le 18/12, SAMM nous a laissé trancher).** Le connecteur GX12 est donné pour 5 A ([Olimex](https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX12-4/)), et un fusible électronique de 10 A ou plus coûte environ 4 $ pièce ([TPS25982 chez LCSC](https://www.lcsc.com/product-detail/C2155772.html)), soit 40 $ pour 10 ports. Le [TPS25947](https://www.ti.com/product/TPS25947) (jusqu'à 6 A, environ 1,4 $) suffit pour 4 MG90S (1,9 A en pic) et pour un module à 4 MG996R en marche (2,2 A). Un hub qui porte plusieurs pattes en aval sera limité à 5 A en marche. Pour passer à 10 A plus tard : GX16 et TPS25982, même brochage logique.
- **C2 — Les 10 ports sont réversibles (choix de SAMM, 18/12).** Le TPS25947 bloque le courant de retour : chaque port reçoit donc en plus une diode idéale (LM74700 + MOSFET N) qui laisse entrer le courant d'un module batterie d'appoint vers le rail. Une batterie d'appoint marche ainsi sur n'importe quel port, comme dans l'architecture. Elle alimente le rail même si le port est coupé côté sortie.
- **C3 — Deux sorties d'alimentation pour le cerveau (demande de SAMM, 18/12).** Une sortie classique 5 V « type Pi » sur la prise USB-C du cerveau, qui alimente un Pi avec un câble standard. Et une sortie réglable, dont on choisit la tension physiquement avec un cavalier : 5, 9, 12 ou 19 V, régulés par un convertisseur buck-boost, donc stables quelle que soit la charge de la batterie. Sans cavalier, elle sort 5 V, la tension la plus sûre.
- **C4 — Une seule prise USB-C pour le cerveau, données et 5 V (demande de SAMM, 18/12).** Un câble USB-C suffit pour alimenter un Pi et parler avec lui. Pour ça, la prise change de rôle toute seule grâce à une petite puce [TUSB320](https://jlcpcb.com/partdetail/TexasInstruments-TUSB320IRWBR/C80170) qui lit les broches CC du câble :
  - **Cerveau qui se laisse alimenter** (Pi Zero 2 W sur sa prise « USB », Pi 4 et Pi 5 sur leur USB-C, Radxa Zero 3W, ESP32-S3) : la carte fournit le 5 V (3 A annoncés) et le RP2350 est l'hôte USB. Le cerveau se présente comme un port série USB (mode « gadget » sous Linux, une ligne dans `config.txt`).
  - **Cerveau qui fournit lui-même le 5 V** (PC, Jetson) : la carte ne met pas de tension sur la prise, et le RP2350 redevient un périphérique USB, comme avant.
  - Le 5 V de la prise passe par son propre fusible électronique, qui bloque aussi le courant de retour : un PC branché ne peut pas alimenter la carte par erreur.
  - Limite : un Pi 5 demande 5 A en USB Power Delivery. Sur 3 A, il démarre mais limite ses ports USB ; pour plus, l'alimenter par la broche 5 V du connecteur cerveau.
- **C5 — Le cerveau ne peut plus redémarrer le RP2350 par une broche RUN** (niveau 2 du chien de garde), puisqu'il n'est plus forcément un Pi. Le watchdog matériel du RP2350 le remplace, et le cerveau peut demander un redémarrage par commande.
- **C6 — Le capteur de distance n'est pas soudé sur la carte centrale** : il doit voir dehors alors que la carte est au fond du châssis. Il se branche sur le connecteur Qwiic par un petit câble, et se visse en façade.

## Schéma bloc

![Synoptique de la carte centrale et de la carte de port](img/schema-cartes.png)

Image générée par `docs/img/gen_schema.py` (version vectorielle : `img/schema-cartes.svg`). Le détail en texte :

```mermaid
flowchart LR
    BAT["Batterie 9-15 V<br/>XT60"] --> FUSE["Fusible lame 15 A"]
    FUSE --> IDEAL["Diode idéale LM74700<br/>inversion + marche/arrêt"]
    SW["Interrupteur général<br/>(signal)"] -.-> IDEAL
    IDEAL --> SHUNT["Shunt 2 mΩ + INA226<br/>tension, courant"]
    SHUNT --> VBAT(("Rail VBAT"))
    VBAT --> EF["10 × TPS25947<br/>5 A, mesure du courant<br/>+ 10 diodes idéales retour"]
    EF --> VH["10 × JST VH 4 broches"]
    VH -- câble --> PB["10 × carte de port<br/>GX12 + protection ESD"]
    VBAT --> BUCK5["Buck TPS56637<br/>5,1 V 6 A"]
    BUCK5 --> EFB5["TPS25947 cerveau 5 V"]
    VBAT --> BB["Buck-boost TPS552882<br/>5 / 9 / 12 / 19 V par cavalier"]
    BB --> EFB12["TPS25947 sortie réglable"]
    EFB5 --> BRC["Connecteur cerveau<br/>Micro-Fit 2×3"]
    EFB5 --> EFV["eFuse VBUS 3 A<br/>si le cerveau est récepteur"]
    EFV --> USB
    EFB12 --> BRC
    EFB12 --> XT30["XT30<br/>sortie réglable"]
    BUCK5 --> BUCK3["Buck 3,3 V 2 A"]
    BUCK3 --> MCU["RP2350B<br/>+ flash 16 Mo"]
    MCU -- "UART 1 Mbit/s" --- BRC
    USB["USB-C cerveau<br/>données + 5 V<br/>TUSB320 : rôle auto"] --- MCU
    MCU -- "10 × data + DE" --> XCVR["10 × SP3485"]
    XCVR --> VH
    MCU -- "I2C" --> IMU["LSM6DS3TR-C"]
    MCU -- "I2C" --> QW["2 × Qwiic<br/>VL53L1X, extensions"]
    MCU -- "registres 74HC595" --> EF
    ESTOP["Arrêt d'urgence<br/>(contact NF)"] -.-> EF
```

## Alimentation

| Bloc | Composant | Rôle |
| --- | --- | --- |
| Entrée | XT60 pour circuit imprimé, genre opposé à celui de la batterie | Courant de toute la carte |
| Fusible | Porte-fusible lame (ATO) pour circuit imprimé, fusible 15 A | Dernier rempart si tout le reste échoue |
| Inversion et marche/arrêt | [LM74700-Q1](https://www.lcsc.com/product-detail/C2941042.html) + MOSFET N 40 V (boîtier 5×6 mm) | Une batterie branchée à l'envers ne passe pas, sans chute de tension. Sa broche EN sert d'interrupteur général : un petit interrupteur à levier coupe toute la carte sans faire passer les 15 A dans l'interrupteur |
| Surtension | TVS SMBJ18A en entrée | Pics à l'arrêt brutal des moteurs |
| Mesure batterie | [INA226](https://www.lcsc.com/product-detail/C49851.html) + shunt 2 mΩ 2512 | Tension et courant de la batterie, lus par le RP2350 (jusqu'à 40 A de mesure) |
| 12 V des ports | 10 × [TPS25947](https://www.ti.com/product/TPS25947) | Limite à 5 A, démarrage progressif (fini l'appel de courant au branchement), coupure en court-circuit et en surtension (OVLO réglé à 16 V par pont diviseur), sortie IMON proportionnelle au courant |
| Retour batterie d'appoint (× 10) | LM74700 + MOSFET N, en parallèle de chaque eFuse, sens port vers VBAT | Laisse entrer le courant d'un module batterie d'appoint, sans chute de tension. Plusieurs batteries se partagent la charge : la plus chargée débite d'abord (choix C2) |
| 5 V cerveau | Buck [TPS56637](https://www.lcsc.com/product-detail/C841386.html) 5,1 V 6 A (entrée 4,5 à 28 V) puis un TPS25947 limité à 5 A | Le RP2350 coupe et rallume le cerveau (chien de garde, batterie faible) |
| Sortie réglable du cerveau | Buck-boost [TPS552882](https://lcsc.com/product-detail/DC-DC-Converters_Texas-Instruments-TPS552882RPMR_C3188898.html) (entrée 2,7 à 36 V, sortie 0,8 à 22 V), puis un TPS25947 limité à 3 A (OVLO à 21 V) | Tension choisie par un cavalier sur la contre-réaction : une résistance de base donne 5 V, le cavalier en ajoute une en parallèle pour 9, 12 ou 19 V. Un cavalier oublié ou mal mis retombe donc à 5 V, jamais plus haut. Puissance : environ 36 W (3 A à 12 V, 1,9 A à 19 V). Changer le cavalier hors tension (choix C3) |
| 3,3 V | Petit buck 2 A depuis le 5 V (TLV62569 ou équivalent en pièce « basique » JLCPCB) | RP2350, 10 SP3485, capteurs, Qwiic. Un régulateur linéaire chaufferait trop quand plusieurs ports émettent en même temps |

Le RP2350, le 3,3 V et les capteurs restent allumés quand l'arrêt d'urgence est enfoncé : on garde les journaux et le cerveau voit ce qui s'est passé.

### Arrêt d'urgence

Les 10 commandes EN des ports sortent de deux registres 74HC595 en chaîne. Leur broche /OE est tirée vers le haut (sorties en haute impédance, des résistances de 100 kΩ mettent alors tous les EN à 0). Un transistor 2N7002 commandé par le RP2350 la met à la masse **à travers le contact NF de l'arrêt d'urgence**. Bouton enfoncé, ou RP2350 planté au démarrage : tous les ports s'éteignent, sans aucun logiciel. Le RP2350 relit l'état de /OE pour savoir que l'arrêt est enfoncé. Le bouton ne transporte qu'un signal, un modèle simple à 3 € suffit.

### Coupure batterie faible (amélioration 1)

Le RP2350 lit la batterie sur l'INA226 toutes les 100 ms, avec une moyenne sur 2 s pour ignorer les creux des servos.

| Étape | Seuil par défaut (3S Li-ion) | Réaction |
| --- | --- | --- |
| Alerte | 10,5 V | EVENT au cerveau, LED orange |
| Coupure des ports | 10,0 V | Tous les modules s'arrêtent (position de sécurité d'abord), le cerveau est prévenu qu'il doit s'éteindre |
| Coupure du cerveau | 9,6 V, ou 30 s après l'étape précédente | Les deux sorties cerveau sont coupées, le RP2350 passe en veille profonde |

Les seuils sont réglables par le cerveau (commande WRITE sur des registres du corps) et gardés en flash, pour s'adapter à la chimie choisie plus tard. Il faut 0,3 V au-dessus du seuil pour rallumer, sinon le robot clignote.

Limite : en veille, la carte consomme encore quelques milliampères (convertisseurs, INA226). Il faut couper l'interrupteur général pour stocker le robot. La future carte de charge, avec son BMS, apportera la coupure définitive.

## Étage d'un port (×10)

```
VBAT ──┬── TPS25947 (sortie) ───────────┬──► VH broche 1 (+12V)
       └── MOSFET N ◄─ LM74700 (retour) ┘
          EN  ◄── sortie 74HC595 (+ 100 kΩ vers GND)
          IMON ──► multiplexeur CD4051 ──► ADC du RP2350
          FLT ──► ligne commune « défaut port » (drain ouvert)
          OVLO ◄── pont diviseur, 16 V
          ILIM ◄── résistance, 5 A

3,3 V ── SP3485
          DI ─┬── GPIO données du port (PIO)
          RO ─┘   (+ 10 kΩ vers 3,3 V)
          DE + /RE ◄── GPIO sens (PIO) + 10 kΩ vers GND
          A ──┬── 120 Ω ──┬──► VH broche 2
          B ──┴───────────┴──► VH broche 3
          polarisation : 680 Ω de A vers 3,3 V, 680 Ω de B vers GND
GND ───────────────────────────────────────► VH broche 4
LED SK6812-mini en chaîne, une par port, près du connecteur VH
```

**Une seule broche de données par port** : comme DE et /RE sont reliés, la sortie RO du SP3485 est en haute impédance pendant l'émission. On relie donc DI et RO sur la même GPIO, que le programme PIO passe d'entrée à sortie. On gagne 10 broches, ce qui fait tenir tout le reste sur le RP2350B sans extenseur. À valider en premier sur le prototype v0 (il suffit d'un fil entre TX et RX d'un port).

## Brochage du RP2350B

Le RP2350 a 3 blocs PIO de 4 machines. PIO0 voit GP0 à GP31 ; PIO1 et PIO2 sont réglés sur la fenêtre GP16 à GP47. Les entrées analogiques sont GP40 à GP47.

| GPIO | Rôle |
| --- | --- |
| GP0, GP1 | UART0 TX et RX vers le connecteur cerveau, 1 Mbit/s |
| GP2 à GP9 | Ports 1 à 4 : données puis sens (port 1 = GP2 données, GP3 sens, etc.), PIO0 |
| GP10 à GP13 | 74HC595 : données, horloge, verrou, et commande de /OE (via 2N7002 et l'arrêt d'urgence) |
| GP14, GP15 | I2C1 SDA et SCL : LSM6DS3TR-C (0x6A), INA226 (0x40), 2 × Qwiic (VL53L1X 0x29, extensions) |
| GP16 à GP23 | Ports 5 à 8, PIO1 |
| GP24 à GP27 | Ports 9 et 10, PIO2 |
| GP28 | Chaîne de LED SK6812 (une par port + une d'état) |
| GP29 | Lecture de /OE : arrêt d'urgence enfoncé |
| GP30 | Défaut d'un port (lignes FLT reliées), interruption |
| GP31 | EN du TPS25947 cerveau 5 V |
| GP32 | EN du TPS25947 de la sortie réglable du cerveau |
| GP33 | /RESET du cerveau (2N7002, drain ouvert), pour un ESP32 par exemple |
| GP34 | Interruption du gyroscope |
| GP35 | Alerte de l'INA226 (seuil de tension matériel) |
| GP36 | Détection USB : présence d'un 5 V venu du cerveau (PC) sur la prise USB-C, par pont diviseur |
| GP37 à GP39 | Sélection des deux CD4051 |
| GP40 (ADC0) | IMON des ports 1 à 8 (CD4051 n°1) |
| GP41 (ADC1) | IMON des ports 9 et 10 (CD4051 n°2, 6 entrées libres) |
| GP42 (ADC2) | IMON cerveau 5 V |
| GP43 (ADC3) | IMON de la sortie réglable du cerveau |
| GP44 (ADC4) | Tension du 5 V |
| GP45 (ADC5) | Thermistance près des eFuse et du buck |
| GP46 | EN du TPS25947 VBUS de la prise USB-C |
| GP47 | Interruption du TUSB320 (branchement, rôle du cerveau) |

Plus aucune GPIO libre : un buzzer ou des ports en plus passeront par un extenseur I2C sur le Qwiic.

Autour du RP2350B : flash QSPI 16 Mo (W25Q128), quartz 12 MHz, boutons RESET (RUN) et BOOTSEL, régulateur interne 1,1 V selon le schéma de référence de Raspberry Pi ([guide de conception RP2350](https://datasheets.raspberrypi.com/rp2350/hardware-design-with-rp2350.pdf)), points de test SWD.

## Connecteurs

**Connecteur cerveau** : Molex Micro-Fit 3.0, 2 × 3 broches, à verrou, 5 A par broche.

| Broche | Signal | Remarque |
| --- | --- | --- |
| 1 | +5 V | 5 A max, coupé par le RP2350 |
| 2 | VSEL | Sortie réglable (5, 9, 12 ou 19 V selon le cavalier), 3 A max (choix C3) |
| 3 | GND | Retour commun |
| 4 | TX | Du RP2350 vers le cerveau, 3,3 V |
| 5 | RX | Du cerveau vers le RP2350, 3,3 V (série 1 kΩ, tolère un cerveau éteint) |
| 6 | /RESET | Drain ouvert vers le cerveau, actif à 0 |

**Sortie réglable** : XT30, avec le cavalier de tension juste à côté et les tensions sérigraphiées. Le 5 V et la sortie réglable sont aussi sur le connecteur cerveau, pour un petit cerveau comme un ESP32 qui n'a besoin que d'un câble.

**USB-C cerveau** : prise 16 broches, données USB 2.0 et 5 V. Le TUSB320 (I2C 0x47, interruption sur GP47) détecte le rôle du cerveau. Si le cerveau se laisse alimenter, le RP2350 allume le fusible électronique VBUS (3 A annoncés par les résistances Rp) et démarre en hôte USB. Sinon il reste périphérique et ne met aucune tension sur la prise. Diode ESD sur D+/D-. Si le cerveau parle sur l'USB, le RP2350 ignore les commandes de l'UART, mais continue d'y répondre « occupé ».

**Câble vers une carte de port** : JST VH 4 broches au pas de 3,96 mm (détrompé, 7 à 10 A par broche selon le fil), câble 2 × 0,75 mm² pour l'alimentation et 2 × 0,25 mm² torsadés pour A et B, 50 cm au plus. Même brochage que le connecteur standard : 1 = +12 V, 2 = A, 3 = B, 4 = GND.

**Qwiic** (× 2) : JST SH 4 broches 1 mm, GND, 3,3 V, SDA, SCL (brochage Qwiic/STEMMA QT). L'un reçoit le capteur de distance, l'autre une extension.

**Façade** : XH 2 broches pour l'interrupteur général et pour l'arrêt d'urgence (simples signaux).

## Carte de port (× 10)

Une carte de 25 × 25 mm environ, sans rien d'actif, à souder soi-même :

- un JST VH 4 broches côté câble ;
- une embase GX12 4 broches, vissée dans le châssis, ou ses fils soudés sur la carte ;
- un SM712 sur A et B : protection contre les décharges électrostatiques, adaptée au RS-485 (-7 / +12 V) ;
- une TVS SMBJ15A entre +12 V et GND ;
- 4 trous de fixation M3, et un repère du numéro de port sérigraphié.

La terminaison de 120 Ω reste sur la carte centrale, à côté du SP3485 : elle termine la liaison de ce côté-là, câble compris.

## Jumeau numérique : où sont les ports

Le corps connaît le numéro électrique de chaque port, pas l'endroit où sa carte est vissée. Le fichier [`simulation/robotmax_sim/configs/chassis.json`](../simulation/robotmax_sim/configs/chassis.json) donne pour chaque port sa position et sa direction dans le châssis ; le simulateur et le jumeau le lisent au démarrage. Si on recâble une carte de port, on corrige ce fichier, rien d'autre.

Ce fichier ne concerne **que les ports du corps**. Les ports d'un module d'extension ou d'un module en cascade sont soudés à une place fixe : le catalogue donne leur position pour chaque type de module, et l'adresse par chemin (ex. 3.2 = port 2 du module branché sur le port 3) suffit pour placer automatiquement tout ce qui s'y branche. Règle à garder : **pas de câble libre sur les ports d'un module d'extension**, sinon il faudrait un fichier de configuration par module.

## Mise à jour du firmware (amélioration 3)

- **RP2350 depuis un PC en USB** : le PC envoie une commande qui fait redémarrer le RP2350 en mode BOOTSEL, puis le programme avec `picotool`. Rien à démonter.
- **RP2350 depuis un Pi en USB** : le RP2350 est alors l'hôte, BOOTSEL ne marche pas dans ce sens. La mise à jour passe par les trames, comme pour l'UART ci-dessous.
- **RP2350 par l'UART** (cerveau sans USB, comme un ESP32) : la flash est découpée en deux emplacements A et B grâce aux tables de partition du RP2350. Le nouveau firmware arrive dans l'emplacement libre par trames, est vérifié (CRC), puis le RP2350 redémarre dessus. S'il ne démarre pas correctement, le bootloader revient à l'ancien (fonction « try before you buy » du RP2350).
- **Passerelles des modules, à terme** : mêmes trames, relayées par le RS-485 jusqu'au module visé. Trois commandes à réserver dans le protocole : FW_BEGIN, FW_DATA, FW_END. Chaque passerelle devra avoir un petit bootloader.

## Chien de garde, adapté au cerveau interchangeable

| Niveau | Avant (Pi soudé) | Maintenant |
| --- | --- | --- |
| 1 — RP2350 surveille le cerveau | Reset par la broche RUN du Pi | STOP à 0,5 s sans battement, puis coupure et rallumage des deux sorties d'alimentation du cerveau à 5 s, plus une impulsion sur /RESET. Après 3 échecs, ports coupés |
| 2 — Le hub se surveille | Watchdog matériel, plus le Pi sur le RUN du RP2350 | Watchdog matériel seul, plus une commande de redémarrage envoyée par le cerveau (choix C5) |
| 3 — Modules | Sécurité après 100 ms sans interrogation | Inchangé |

## Fabrication

- **Carte centrale** : 4 couches (signaux, masse pleine, alimentations, signaux), environ 100 × 80 mm. Les courants forts (VBAT jusqu'à 15 A) passent en plans de cuivre sur deux couches, loin du RP2350 et des lignes RS-485. Les connecteurs VH en bord de carte. CMS assemblés par JLCPCB (« Economic PCBA », 2 cartes minimum), connecteurs traversants à souder soi-même.
- **Cartes de port** : 2 couches, en panneau de 10 sur une carte de 100 × 100 mm, sans assemblage.
- Pièces choisies quand possible parmi les pièces « basiques » JLCPCB : chaque pièce « étendue » coûte environ 3 $ de chargement par commande ([tarifs JLCPCB](https://jlcpcb.com/help/article/pcb-assembly-price)).

## Nomenclature et budget

Prix relevés le 18 décembre 2026 sur LCSC (fournisseur de JLCPCB) quand la page l'affichait, sinon estimés. Taux supposé : 1 $ ≈ 0,90 €.

**Composants CMS d'une carte centrale**

| Qté | Composant | Prix unitaire | Total |
| --- | --- | --- | --- |
| 1 | [RP2350B](https://www.lcsc.com/product-detail/C42415655.html) | 1,10 $ | 1,10 $ |
| 1 | Flash W25Q128, quartz 12 MHz | estimé | 0,70 $ |
| 12 | [TPS25947](https://www.flux.ai/lcsc/tps259474lrpwr~74ql.md) (10 ports + 2 cerveau) | 1,42 $ | 17,03 $ |
| 10 | [SP3485EN](https://lcsc.com/product-detail/RS-485-RS-422-ICs_MaxLinear-SP3485EN-L-TR_C8963.html) | 0,12 $ | 1,16 $ |
| 1 | [TPS56637](https://www.lcsc.com/product-detail/C841386.html) + inductance | 1,36 $ + 0,40 $ | 1,76 $ |
| 1 | Buck 3,3 V 2 A | estimé | 0,30 $ |
| 11 | [LM74700-Q1](https://www.lcsc.com/product-detail/C2941042.html) + MOSFET N (entrée + retour des 10 ports) | 1,28 $ + 0,40 $ | 18,48 $ |
| 1 | [INA226](https://www.lcsc.com/product-detail/C49851.html) + shunt 2 mΩ | 0,38 $ + 0,20 $ | 0,58 $ |
| 1 | [LSM6DS3TR-C](https://www.lcsc.com/product-image/C967633.html) | 1,33 $ | 1,33 $ |
| 2 + 2 | CD4051, 74HC595 | estimé | 0,60 $ |
| 11 | LED SK6812-mini | estimé | 0,90 $ |
| 1 | USB-C 16 broches, ESD, TVS d'entrée | estimé | 0,55 $ |
| 1 | TUSB320 + TPS25947 pour le 5 V de la prise | 0,50 $ (estimé) + 1,42 $ | 1,92 $ |
| 1 | [TPS552882](https://lcsc.com/product-detail/DC-DC-Converters_Texas-Instruments-TPS552882RPMR_C3188898.html) + inductance + résistances de réglage | 4,93 $ + 0,80 $ | 5,73 $ |
| | Résistances, condensateurs, 2N7002 | estimé | 3,00 $ |
| | **Par carte** | | **≈ 55,1 $** |

**Coût de la première commande**

| Poste | Estimation |
| --- | --- |
| Carte centrale : PCB 4 couches (5 ex.) | ≈ 10 $ |
| Carte centrale : assemblage (mise en route 8,18 $, pochoir 1,53 $, ~11 pièces étendues × 3 $, soudures) | ≈ 45 $ |
| Carte centrale : composants CMS pour 2 cartes (une de rechange, minimum JLCPCB) | ≈ 110 $ |
| Connecteurs traversants (XT60, XT30, 10 VH, Micro-Fit, porte-fusible, 2 Qwiic, barrette du cavalier) + arrêt d'urgence simple + interrupteur | ≈ 11 € |
| Cartes de port : PCB, 10 SM712 + 10 SMBJ15A, 10 paires GX12, 10 câbles VH | ≈ 21 € |
| Capteur de distance VL53L1X sur petite carte | ≈ 5,50 € |
| Port JLCPCB et TVA 20 % | ≈ 25 € |
| **Total du corps, hors cerveau et caméra** | **≈ 210 €** |

Le corps ne tient donc pas dans 100 € pour la première commande. Ce qui coûte : les frais d'assemblage fixes (environ 35 €, payés une seule fois quel que soit le nombre de cartes), la deuxième carte imposée, les 12 eFuse, les 11 diodes idéales (les ports réversibles ajoutent environ 24 € sur les 2 cartes), la sortie réglable du cerveau (environ 14 €) et la TVA. Pistes pour se rapprocher de 100 € :

| Piste | Gain | Ce qu'on perd |
| --- | --- | --- |
| Ne faire monter que 4 ports sur 10 à la première commande (les autres se soudent plus tard, ou à la commande suivante) | ≈ 25 € | 6 ports à compléter à la main (boîtier eFuse difficile à souder) |
| Remplacer les pièces étendues par des pièces basiques quand il en existe | 3 € par pièce | Un peu de choix de composants |
| Considérer la 2e carte comme celle d'un second robot | ≈ 30 € par robot | Rien, si un 2e robot est prévu |

Une 2e commande à l'identique, une fois les frais fixes payés, revient à environ 95 € par corps.

## Questions ouvertes

- [ ] Taille et forme du châssis : elles fixent la taille de la carte centrale et la longueur des câbles.
- [ ] Le fonctionnement « une broche de données par port » est à vérifier sur le prototype v0 avant de dessiner le schéma.
- [ ] Prix exacts : à confirmer par un devis JLCPCB une fois les fichiers KiCad prêts.

## Schémas électriques

Les schémas KiCad des deux cartes sont dans [`hardware/`](../hardware/README.md), avec un PDF lisible sans KiCad. Avant le routage, il reste à vérifier trois brochages recopiés des fiches techniques, à dessiner 4 empreintes et à lancer l'ERC (détail dans le README).
