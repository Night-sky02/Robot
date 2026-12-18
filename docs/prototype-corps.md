# Prototype du corps central (v0)

18 décembre 2026 · @SAMM

Ce document décrit le premier montage réel du corps : cartes de développement sur plaque à pastilles, 4 ports câblés d'abord, brochage prévu pour 10. Il applique l'[architecture validée](architecture.md) et sert de plan de câblage.

Version 0.2 (18 décembre 2026) : composants revus pour que le corps complet (10 ports) tienne dans un budget de 100 €, à la demande de SAMM. Voir la nomenclature à 100 €.

## Choix et hypothèses

Choix de SAMM (18 décembre 2026) : cartes de développement plutôt qu'un PCB, 4 ports câblés pour tester le hub, la patte et la roue, les 6 autres ajoutés ensuite sans changer le brochage.

Mes choix, à corriger si besoin :

- **P1** Carte hub : [WeAct RP2350B Core](https://www.cnx-software.com/2025/02/03/tiny-weact-rp2350b-core-board-exposes-all-48-i-os-from-the-raspberry-pi-rp2350b-microcontroller/) (RP2350B, 48 GPIO, 16 Mo de flash, 41 × 41 mm, environ 5 €). Une Raspberry Pi Pico 2 ne sort que 26 GPIO, or 10 ports demandent 30 broches (émission, réception, sens).
- **P2** Interrupteur de port simple (un P-MOSFET), pas bidirectionnel : tant qu'aucun module batterie n'existe, le courant ne vient que du corps. À remplacer par deux MOSFET tête-bêche sur le PCB.
- **P3** Fusible de 5 A par port, car l'alimentation de labo (supposée 5 A) limite déjà le total. Le PCB passera à 10 A comme prévu dans l'architecture.
- **P4** Améliorations retenues pour ce prototype : une LED d'état par port (chaîne de LED adressables, une seule broche), un arrêt d'urgence qui coupe le 12 V des ports en matériel, et une mesure de la tension du rail par pont diviseur. Reportés pour tenir le budget : mesure de courant (INA226, +3,59 €), mesure par port, supercondensateur, capteur de température.
- **P5** Composants traversants (TO-220, TO-92) pour souder sur plaque à pastilles : 2N7000 au lieu du 2N7002 (même composant en boîtier CMS).

## Schéma bloc

```mermaid
flowchart LR
    LAB["Alim de labo<br/>12 V, 5 A"] --> IN["Bornier d'entrée<br/>+ fusible 10 A, diode d'inversion<br/>+ interrupteur général"]
    IN --> RAIL["Rail 12 V corps"]
    RAIL --> BUCK["Convertisseur<br/>12 V vers 5,1 V, 3 A"]
    BUCK --> PI["Pi Zero 2W"]
    BUCK --> HUB["WeAct RP2350B"]
    BUCK --> LED["LED d'état<br/>x10"]
    RAIL --> ESTOP["Arrêt d'urgence<br/>(contact NF)"]
    ESTOP --> RAILP["Rail 12 V ports"]
    RAILP --> SW["Par port : fusible 5 A<br/>+ P-MOSFET"]
    SW --> PORT["Bornier 4 points<br/>12V, A, B, GND"]
    HUB -- "TX, RX, DE" --> XCVR["MAX3485<br/>+ 120 Ω"]
    XCVR --> PORT
    HUB -- "ENx" --> SW
    PI -- "UART 1 Mbit/s" --- HUB
    PI -- "I2C" --> SENS["LSM6DS3<br/>VL53L1X"]
    PI -- CSI --> CAM["Caméra OV5647"]
    HUB -- "2N7000" --> PIRUN["RUN du Pi"]
    PI -- "2N7000" --> HUBRUN["RUN du RP2350"]
```

L'arrêt d'urgence coupe tous les modules mais laisse le Pi et le hub allumés, pour garder les journaux et redémarrer proprement.

## Alimentation

| Bloc | Composant proposé | Détail |
| --- | --- | --- |
| Entrée | Bornier 2 points 5,08 mm | Couleurs : rouge +12 V, noir GND |
| Protection inversion | Fusible 5x20 de 10 A en série, puis diode 1N5408 en inverse entre +12 V et GND | Si l'alim est branchée à l'envers, la diode conduit et fait sauter le fusible. Aucune perte en fonctionnement normal |
| Interrupteur général | Interrupteur à bascule 10 A | Coupe tout le corps |
| Mesure | Pont diviseur 10 kΩ / 2,2 kΩ du rail 12 V vers GP47 (entrée analogique) | Option : module INA226 sur l'I2C du Pi pour le courant ; remplacer alors son shunt R100 par un R010, sinon il sature à 0,8 A |
| 5 V | Module Mini560 sortie 5 V, 5 A | Entrée 7 à 20 V environ, suffisant pour un rail 9-15 V. Vérifier 5,0-5,1 V à vide avant de brancher le Pi. Repli plus sûr mais plus cher : [Pololu D36V28F5](https://www.pololu.com/product/3782) (environ 13 €) |
| Alim du Pi | 5 V sur les broches 2 et 4 du connecteur GPIO | Contourne le polyfusible de l'USB, câbler court en 0,5 mm² |
| Alim du hub | 5 V sur la broche VBUS/5V de la WeAct | La carte accepte 3,6 à 6,5 V (hypothèse : broche 5 V présente sur le connecteur, à vérifier sur le brochage WeAct) |
| Arrêt d'urgence | Bouton coup-de-poing à accrochage, contact NF 10 A | En série entre le rail du corps et le rail des ports |

Le rail des ports est surveillé par le RP2350 (pont diviseur 10 kΩ / 3,3 kΩ vers GP0) : il sait quand l'arrêt d'urgence est enfoncé et le signale au Pi.

## Étage d'un port

```
Rail 12 V ports ──[fusible 5 A]──┬── S  IRF4905  D ──┬──► Bornier broche 1 (+12V)
                                 │        G          │
                                [10 kΩ]   │        [LED verte + 4,7 kΩ] (option)
                                 │        │          │
                                 └────────┤         GND
                                          │
                                     D  2N7000
                    ENx (GPIO) ──[100 Ω]── G
                                 [10 kΩ]   S
                                    │      │
                                   GND    GND

MAX3485 (module 3,3 V)          Bornier
  DI  ◄── TXx (GPIO)             2  A
  RO  ──► RXx (GPIO, pull-up)    3  B
  DE+/RE ◄── DEx (GPIO) + 10 kΩ vers GND
  A, B ─────────────────────────►
  GND ──────────────────────────► 4  GND
```

Règles :

- **DE et /RE reliés** : une seule broche fixe le sens. Le pull-down externe de 10 kΩ garde le port en réception pendant le démarrage du RP2350, quand ses broches flottent.
- **Pull-up sur RX** (interne au RP2350) : quand le port émet, le MAX3485 laisse sa sortie RO en haute impédance.
- **Pas de pull-down interne** sur les entrées du RP2350 : elles sont peu fiables sur certaines révisions de la puce (erratum E9). On met des résistances externes.
- **Terminaison 120 Ω** : beaucoup de modules MAX3485 l'ont déjà soudée (résistance « 121 » entre A et B). La garder, car chaque liaison est point à point et terminée aux deux bouts. Vérifier aussi la polarisation (résistances vers 3,3 V et GND sur A et B) ; s'il n'y en a pas, ajouter 680 Ω côté corps seulement.
- **Grille du MOSFET** : à 12 V, la tension grille-source vaut -12 V, sous la limite de ±20 V de l'IRF4905. Avec une future batterie à plus de 18 V il faudrait une zener de protection.
- **Transistor de commande** : 2N7000, ou un NPN (2N3904, 2N2222) avec 4,7 kΩ en base, qui fait le même travail ici.
- **Module MAX3485 au format DIP-8** : il ne porte que la puce, sans terminaison. Souder la résistance de 120 Ω entre A et B près du bornier, et la polarisation (680 Ω vers 3,3 V sur A, 680 Ω vers GND sur B) côté corps.
- **Câblage de puissance** en 0,75 mm² du fusible jusqu'au bornier, signaux en fil fin.

## Brochage du RP2350B

Le RP2350 a 3 blocs PIO de 4 machines. Chaque bloc ne voit que 32 GPIO consécutives : GP0 à GP31, ou GP16 à GP47. Les ports sont donc groupés par bloc.

| Port | Bloc PIO (fenêtre) | TX | RX | DE | EN (alim) | Câblé en v0 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PIO0 (GP0-31) | GP2 | GP3 | GP4 | GP14 | Oui |
| 2 | PIO0 | GP5 | GP6 | GP7 | GP15 | Oui |
| 3 | PIO0 | GP8 | GP9 | GP10 | GP38 | Oui |
| 4 | PIO0 | GP11 | GP12 | GP13 | GP39 | Oui |
| 5 | PIO1 (GP16-47) | GP18 | GP19 | GP20 | GP40 | Non |
| 6 | PIO1 | GP21 | GP22 | GP24 | GP41 | Non |
| 7 | PIO1 | GP26 | GP27 | GP28 | GP42 | Non |
| 8 | PIO1 | GP29 | GP30 | GP31 | GP43 | Non |
| 9 | PIO2 (GP16-47) | GP32 | GP33 | GP34 | GP44 | Non |
| 10 | PIO2 | GP35 | GP36 | GP37 | GP45 | Non |

Autres broches :

| GPIO | Rôle | Remarque |
| --- | --- | --- |
| GP16 | UART0 TX vers le Pi (GPIO15, RXD) | 1 Mbit/s |
| GP17 | UART0 RX depuis le Pi (GPIO14, TXD) | |
| GP0 | Mesure du rail des ports (arrêt d'urgence) | Pont 10 kΩ / 3,3 kΩ. GP0 sert aussi au boîtier PSRAM optionnel de la WeAct, à laisser vide |
| GP1 | Données des LED d'état (WS2812 ou SK6812) | Une LED par port, résistance 330 Ω en série. Si les LED en 5 V lisent mal le 3,3 V, ajouter un 74AHCT125 |
| GP46 | Reset du Pi (2N7000 sur la pastille RUN) | Chien de garde niveau 1 |
| GP47 | Mesure du rail 12 V (entrée analogique) | Pont 10 kΩ / 2,2 kΩ : 15 V donnent 2,7 V |
| GP23 | Bouton utilisateur de la carte | Non utilisé |
| GP25 | LED de la carte | Battement de vie du firmware |

Il reste 2 machines PIO libres (PIO2) pour plus tard, par exemple 2 ports de plus jusqu'à 12.

## Brochage côté Pi Zero 2W

| Broche (GPIO) | Rôle |
| --- | --- |
| 2 et 4 (5 V) | Alimentation depuis le convertisseur 5,1 V |
| 6 (GND) | Masse commune |
| 3 (GPIO2, SDA) et 5 (GPIO3, SCL) | I2C : LSM6DS3 0x6A, VL53L1X 0x29 (INA226 0x40 en option) |
| 8 (GPIO14, TXD) | Vers GP17 du RP2350 |
| 10 (GPIO15, RXD) | Depuis GP16 du RP2350 |
| 11 (GPIO17) | Reset du RP2350 (2N7000 sur sa broche RUN) |
| Pastille RUN | Tirée à la masse par le 2N7000 commandé par GP46 |
| Connecteur CSI | Caméra OV5647, livrée avec la nappe pour Zero |

Le Bluetooth du Pi doit libérer l'UART matériel : `dtoverlay=disable-bt` dans `config.txt`, et désactiver la console série.

Point à vérifier : la broche RUN de la WeAct. Si elle n'est pas sur le connecteur, souder le fil du 2N7000 sur le bouton Reset de la carte.

## Nomenclature à 100 €

Corps complet avec 10 ports. Prix relevés le 18 décembre 2026 sur AliExpress France (livraison en 1 à 3 semaines) et Kubii pour le Pi, car Amazon.fr n'a pas pu être consulté. Les prix AliExpress changent souvent et dépendent de la variante choisie dans la page.

| Qté | Composant | Où | Prix |
| --- | --- | --- | --- |
| 1 | Raspberry Pi Zero 2 W | [Kubii](https://kubii.com/en/nano-computers/3455-raspberry-pi-zero-2-w-wh.html) (en rupture le 18/12) | 20,40 € |
| 1 | WeAct RP2350B Core, 16 Mo | [AliExpress](https://fr.aliexpress.com/item/1005009941853538.html) | 4,99 € |
| 1 | Caméra OV5647 5 Mpx pour Pi Zero 2 W, nappe fournie | [AliExpress](https://fr.aliexpress.com/item/1005013460537130.html) | 6,89 € |
| 1 | Gyroscope + accéléromètre GY-LSM6DS3 | [AliExpress](https://fr.aliexpress.com/item/1005003660795141.html) | 1,93 € |
| 1 | Capteur de distance VL53L1X (4 m) | [AliExpress](https://fr.aliexpress.com/w/wholesale-VL53L1X-module.html) | 5,49 € |
| 10 | Module MAX3485 3,3 V format DIP-8 | [AliExpress](https://fr.aliexpress.com/item/1005005708559767.html) | 10 × 0,61 = 6,10 € |
| 10 | IRF4905 (lot de 10) | [AliExpress](https://fr.aliexpress.com/item/1005013499167022.html) | 5,19 € |
| 100 | 2N7000 (lot de 100) | [AliExpress](https://fr.aliexpress.com/item/1005013163438420.html) | 7,79 € |
| 1 | Convertisseur Mini560 5 V 5 A | [AliExpress](https://fr.aliexpress.com/w/wholesale-mini560-5V-buck.html) | 1,63 € |
| 15 | Bornier enfichable 5,08 mm (3 lots de 5 : 10 en 4 points + entrée) | [AliExpress](https://fr.aliexpress.com/item/1005007613685703.html) | 3 × 3,79 = 11,37 € |
| 1 | Bande de LED adressables SK6812/WS2812, 60 LED (10 utilisées) | [AliExpress](https://fr.aliexpress.com/item/1005001812704746.html) | 5,09 € |
| 20 | Porte-fusible 5x20 pour circuit imprimé (2 lots de 10) | [AliExpress](https://fr.aliexpress.com/item/32893938013.html) | 2 × 2,11 = 4,22 € |
| 1 | Assortiment de fusibles 5x20 (5 A pour les ports, 10 A en entrée) | [AliExpress](https://fr.aliexpress.com/item/1005010608386771.html) | 2,31 € |
| 1 | Bouton d'arrêt d'urgence 22 mm, contact NF | [AliExpress](https://fr.aliexpress.com/item/1005012941340420.html) | 9,39 € |
| 1 | Interrupteur à bascule 10 A | [AliExpress](https://fr.aliexpress.com/item/1005013802004573.html) | 1,42 € |
| 20 | Diode 1N5408 (lot de 20) | [AliExpress](https://fr.aliexpress.com/item/1005002345577655.html) | 1,14 € |
| 5 | Plaque à pastilles 9 × 15 cm (lot de 5) | [AliExpress](https://fr.aliexpress.com/item/1005013782880363.html) | 2,56 € |
| | **Total** | | **97,91 €** |

Non compté : résistances, connecteurs femelles 2,54 mm, fil 0,75 mm² et 0,25 mm², étain (environ 5 € si tu ne les as pas), frais de port quand une boutique est sous 10 € d'achat, et l'alimentation de labo.

Ce qui change par rapport à la v0.1 (143 € pour 4 ports seulement) :

| Avant | Maintenant | Ce qu'on perd |
| --- | --- | --- |
| LSM6DSOX + LIS3MDL Adafruit (environ 20 €) | GY-LSM6DS3 (1,93 €) | Le magnétomètre (cap absolu), qui était optionnel. Même famille ST, même adresse 0x6A |
| Camera Module 3 (environ 28 €) | OV5647 5 Mpx (6,89 €) | Autofocus et HDR. Reste supportée par libcamera et picamera2 |
| VL53L1X de marque | VL53L1X générique | Rien à l'usage, qualité de fabrication variable |
| Pololu D36V28F5 (13 €) | Mini560 5 V (1,63 €) | Marge de qualité : vérifier la tension à vide avant de brancher le Pi |
| P-MOSFET contre l'inversion | Fusible 10 A + diode 1N5408 | Un fusible à changer si on se trompe de sens |
| INA226 (courant d'entrée) | Pont diviseur sur GP47 | La mesure du courant ; on garde la tension. INA226 en option à 3,59 € |
| Fusibles lame | Fusibles verre 5x20 | Rien |
| Module MAX3485 avec terminaison | Puce MAX3485 sur adaptateur DIP-8 | Il faut souder soi-même la résistance de 120 Ω et la polarisation |

Avec la plaque complète, le premier test se fait toujours sur 4 ports : les 6 autres se soudent quand tout fonctionne.

## Disposition sur la plaque

Une plaque de 10 × 16 cm en trois zones, pour garder les courants forts loin des signaux :

```
┌───────────────────────────────────────────────────────┐
│ PUISSANCE : entrée, fusible, diode, interrupteur,     │
│ arrêt d'urgence, convertisseur 5 V, fusibles,         │
│ MOSFET de ports                                       │
├───────────────────────────────────────────────────────┤
│ LOGIQUE : WeAct RP2350B (sur connecteurs femelles),   │
│ 2N7000 de reset, nappe vers le Pi                     │
├───────────────────────────────────────────────────────┤
│ PORTS : MAX3485 x4 (place pour 10) + borniers au bord │
│ [P1] [P2] [P3] [P4] [ . ] [ . ] [ . ] ...             │
└───────────────────────────────────────────────────────┘
```

Le Pi et ses capteurs se montent à part, reliés par 6 fils (5 V, GND, TX, RX, RUN du hub, RUN du Pi). Les cartes vont sur connecteurs femelles pour pouvoir les retirer.

## Ordre de montage et tests

Chaque étape se teste avant de passer à la suivante, alimentation de labo limitée à 0,5 A au début.

1. **Alimentation** : entrée, fusible, diode, interrupteur, convertisseur. Vérifier 5,0 à 5,1 V à vide. Ne pas tester l'inversion volontairement : elle fait sauter le fusible.
2. **Pi** : démarrage sur le 5 V de la plaque, `i2cdetect -y 1` doit montrer 0x29 et 0x6A.
3. **Hub** : clignotement de GP25, puis écho UART entre le Pi et le RP2350 à 1 Mbit/s.
4. **Ports sans module** : relier le port 1 au port 2 avec un câble 4 fils. Le hub s'envoie des trames à lui-même, ce qui teste le programme PIO, les MAX3485 et les terminaisons sans aucun module.
5. **Alimentation des ports** : commande de EN1 à EN4, mesure du 12 V sur chaque bornier, puis court-circuit franc sur un port pour vérifier que seul son fusible saute.
6. **Arrêt d'urgence** : bouton enfoncé, les 4 ports tombent et GP0 le voit, le Pi reste allumé.
7. **Chien de garde** : arrêter le battement côté Pi et vérifier STOP à 0,5 s puis reset du Pi à 5 s ; bloquer le firmware du hub et vérifier qu'il redémarre.
8. **Premier module** : une passerelle de test (une seconde carte RP2350 ou RP2040 avec un MAX3485) répond à HELLO et READ\_ID.

## Suite

- Firmware du hub : programme PIO half-duplex, routage des trames, découverte, chien de garde.
- Service côté Pi : lien UART, arbre des modules, envoi vers le jumeau numérique (le code du simulateur dans `simulation/` sert de référence pour le protocole).
- Carte passerelle des modules (patte, roue, hub), qui réutilise l'étage de port décrit ici.
- PCB du corps quand ce montage aura validé le brochage.

## Questions ouvertes

- [ ] Brochage exact de la WeAct : broches 5 V et RUN présentes sur le connecteur ?
- [ ] Le Pi Zero 2 W est-il déjà en ta possession ? Il est en rupture chez Kubii le 18 décembre.
- [ ] Prix Amazon.fr à comparer : Amazon n'a pas pu être consulté.
- [ ] Courant maximum réel de l'alimentation de labo (5 A supposés).
