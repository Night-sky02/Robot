# Architecture du corps central (v0.2)

> Copie du document de travail : https://claude.ai/artifact/TJQoAfG6ZiSKcJiM7NGwDv

Dec 17, 2026 · @SAMM

> Suite : les circuits imprimés du corps (carte centrale, cartes de port, cerveau interchangeable) sont décrits dans [pcb-corps.md](pcb-corps.md).

## Résumé et hypothèses

Le corps et les modules sont reliés par des liaisons point à point : chaque port relie exactement deux cartes, et chaque carte passerelle relaie les messages vers ses propres ports, comme un hub USB. Le connecteur n’a que 4 broches (12 V, masse et une paire de données RS-485). La batterie est un module comme les autres, et le corps reconstruit l’arbre des modules branchés pour mettre à jour le jumeau numérique.

Version 0.2 : intègre le bus 12 V, le module batterie placé librement, la cascade de modules et la carte passerelle par module. Validé par SAMM le 18 décembre 2026 : connecteur 4 broches avec liaison RS-485 point à point, et microcontrôleur hub (RP2350) dans le corps.

Hypothèses de cette v0.2, à confirmer :

- **H1** Rail 12 V, fourni par une alimentation de labo pendant le prototypage, puis complété par des modules batterie. Les modules acceptent 9 à 15 V pour rester compatibles avec la future batterie, dont la chimie n’est pas choisie.
- **H2** Chaque module a une carte passerelle custom avec un microcontrôleur (ex. RP2040 ou STM32G0). Elle parle le protocole du robot côté connecteur, et le protocole propre à ses composants côté module (I2C, SPI, PWM, UART).
- **H3** Le corps a au moins 10 ports (exigence de SAMM). Un module d’extension (hub) en ajoute, et la cascade n’a pas de limite fixe. Chaque module accepte une seule orientation. Premiers modules : hub, patte d’hexapode (3 servos) et roue (petit moteur DC 5 V).
- **H4** L’identification d’un module est déterministe (lue dans sa passerelle). L’IA s’appuie sur cette identité au lieu de deviner le module.
- **H5** Les boucles rapides (asservissement d’un moteur) tournent dans la passerelle du module, pas dans le Pi : le bus n’a pas besoin de temps réel dur.
- **H6** Un module est dimensionné pour piloter jusqu’à 4 servomoteurs moyens. Un module plus gourmand embarque sa propre batterie.

## Capteurs du corps central

Tous les capteurs du corps sont en I2C 3,3 V, sauf la caméra qui utilise le connecteur CSI du Pi. Aucun n’a besoin d’adaptation de niveau logique.

| Fonction | Choix proposé | Liaison | Adresse I2C | Pourquoi |
| --- | --- | --- | --- | --- |
| Carte principale | [Raspberry Pi Zero 2 W](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/) | — | — | 4 cœurs Cortex-A53 à 1 GHz, 512 Mo de RAM |
| Gyroscope + accéléromètre | LSM6DSOX (carte breakout 3,3 V) | I2C | 0x6A | 6 axes, bien supporté sous Linux et Python. Le MPU-6050 est en fin de vie |
| Magnétomètre (option) | LIS3MDL | I2C | 0x1C | Donne un cap absolu, utile pour s’orienter |
| Distance | [VL53L1X](https://www.st.com/en/imaging-and-photonics-solutions/vl53l1x.html), capteur temps de vol | I2C (400 kHz) | 0x29 | Jusqu’à 4 m, champ de 27°, pas d’écho parasite comme l’ultrason |
| Caméra | Raspberry Pi Camera Module 3 | CSI (nappe spéciale Zero) | — | Supportée par libcamera et picamera2 |

Hypothèse : on prend des cartes breakout qui ont leur propre régulateur 3,3 V (le VL53L1X nu est en 2,8 V). La combinaison LSM6DSOX + LIS3MDL existe sur une seule carte, ce qui économise un câble.

## Alimentation

Le 12 V est un rail partagé qui traverse le corps et chaque module. Pour le prototype, il vient d’une alimentation de laboratoire 12 V branchée sur une entrée dédiée du corps. Ensuite, des modules batterie branchés sur n’importe quel port ajoutent de l’autonomie. Le corps prend son 5 V sur ce rail.

| Ligne | Tension | Source | Courant prévu | Rôle |
| --- | --- | --- | --- | --- |
| Rail 12 V | 9 à 15 V (H1) | Module(s) batterie | 10 A max par connecteur | Alimente tous les modules, traverse la cascade |
| 5 V corps | 5,1 V | Convertisseur buck depuis le rail | 2,5 A | Pi Zero 2W, caméra, passerelle du corps |
| 3,3 V logique | 3,3 V | Régulateur du Pi | quelques dizaines de mA | Capteurs du corps |

Règles :

- **Module batterie** : BMS, eFuse de sortie et diode idéale. Il fournit du courant au rail mais n’en reçoit jamais, donc plusieurs batteries peuvent être branchées ensemble sans se décharger l’une dans l’autre. Il porte l’interrupteur général (hypothèse).
- **Entrée de chaque module** : protection contre l’inversion de polarité et eFuse qui limite l’appel de courant au branchement et coupe en cas de court-circuit.
- **Ports aval de chaque passerelle** : interrupteur commandé et bidirectionnel (deux MOSFET tête-bêche), car le courant peut venir de l’aval si la batterie y est branchée. Le corps allume les branches une par une au démarrage et isole une branche en défaut.
- **Budget** : chaque module déclare sa classe de puissance. Le corps calcule le courant qui passe dans chaque connecteur entre la batterie et les modules, et refuse d’activer un module qui dépasserait la limite.

Point d’attention : tout le courant passe par les connecteurs situés entre la batterie et les modules qui consomment. Une batterie au bout d’une longue cascade fait donc chauffer chaque connecteur du chemin. Mieux vaut la placer près du corps ou des moteurs.

### Dimensionnement

Premiers tests : micro-servos [MG90S](https://www.tinytronics.nl/product_files/000263_Data_Sheet_of_MG90S_Analog_Servo_Motor.pdf) (90 mA à vide, 0,86 A bloqué sous 6 V ; environ 0,25 A en charge, hypothèse). Alimentation de labo supposée : modèle courant 30 V / 5 A, réglé à 12 V avec limite à 5 A (hypothèse). Convertisseurs à 90 % de rendement.

| Cas (MG90S) | Courant sur le 12 V en marche | Pic (servos bloqués) | Tient sur 5 A ? |
| --- | --- | --- | --- |
| Corps (Pi, caméra, hub) | 0,5 A | 0,5 A | Oui |
| Patte hexapode (3 servos) | 0,4 A | 1,4 A | Oui |
| Module à 4 servos | 0,6 A | 1,9 A | Oui |
| Roue (petit moteur DC 5 V) | 0,5 A environ | 1 A environ | Oui |
| Corps + hexapode complet (6 pattes) | 3 A | 9 A | En marche oui, en pic non |

Conséquence pour les tests : en pic, l’alimentation passe en limite de courant et sa tension chute. Pour que le Pi ne redémarre pas, les eFuse des ports coupent les modules sous 10 V, alors que le convertisseur 5 V du corps fonctionne jusqu’à 7 V environ : les pattes lâchent avant le cerveau. Le firmware évite aussi de faire forcer toutes les pattes en même temps.

Base de calcul pour la suite : 4 servomoteurs moyens par module (type MG996R, hypothèse : environ 1 A en marche et 2,5 A bloqué sous 6 V), alimentés par un convertisseur 12 V vers 6 V dans le module, rendement 90 %.

| Cas | Courant sur le 12 V en marche | Pic (servos bloqués) | Conséquence |
| --- | --- | --- | --- |
| 1 module à 4 servos | 2,2 A | 5,6 A | Le convertisseur 6 V du module doit tenir 10 A en pic |
| Patte hexapode (3 servos) | 1,7 A | 4,2 A | — |
| Roue (petit moteur DC 5 V) | 0,5 A environ | 1 A environ | Convertisseur 5 V et pont en H dans le module |
| Hexapode complet (6 pattes) | 10 A | 25 A | Dépasse une alimentation de labo courante : limiter le courant de l’alim et éviter que toutes les pattes forcent en même temps |
| Hub avec 3 pattes en aval | 5 A | 13 A | Le connecteur amont du hub porte la somme de sa branche |

Ce qui en découle :

- **10 A par connecteur et par fil**, et un eFuse réglé à 10 A sur chaque port. Les borniers à vis au pas de 5,08 mm et le fil de 0,75 mm² tiennent ce courant sur des longueurs courtes.
- **La cascade n’a pas de limite fixe, mais le courant en a une** : le corps additionne les classes de puissance de chaque branche et refuse d’activer un module qui ferait dépasser 10 A sur un connecteur du chemin. Le calcul se fait sur le courant en marche ; un blocage prolongé de plusieurs servos fait déclencher l’eFuse, ce qui protège le câblage.
- **Un module trop gourmand embarque sa batterie**, comme prévu : il se déclare alors à consommation nulle (ou négative) sur le rail.

## Bus de communication

Recommandation : une liaison RS-485 half-duplex point à point sur chaque port, à 1 Mbit/s. Chaque passerelle reçoit les messages sur son port amont et les relaie vers le bon port aval. Le chemin d’un message (port 2 du corps, puis port 1 du module suivant) sert aussi d’adresse, donc le corps sait où est branché chaque module sans configuration.

```mermaid
flowchart TD
    PI["Pi Zero 2W<br/>IA, jumeau numérique"] -- UART --> GW["Passerelle du corps<br/>RP2350 · 10 ports et plus"]
    PI --> SENS["Capteurs, caméra<br/>I2C et CSI du Pi"]
    GW -- "RS-485 + 12 V" --> BAT["Module batterie<br/>adr. 1 · source 12 V"]
    GW -- "RS-485 + 12 V" --> HUB["Module hub<br/>adr. 2 · 2 ports aval"]
    GW -- "RS-485 + 12 V" --> BRAS["Module bras<br/>adr. 3"]
    HUB --> R1["Module roue<br/>adr. 2.1"]
    HUB --> R2["Module roue<br/>adr. 2.2"]
```

Exemple de montage : la batterie est sur le port 1, un hub sur le port 2 porte deux roues (adresses 2.1 et 2.2). Le 12 V suit les mêmes liens que les données, dans les deux sens.

| Option | Pour | Contre | Verdict |
| --- | --- | --- | --- |
| RS-485 point à point, relayé par les passerelles | 2 fils, résiste au bruit des moteurs 12 V, topologie connue automatiquement, détection par simple message | Un transceiver par port, environ 0,3 ms de délai par saut pour une trame de 32 octets | Retenu |
| I2C + multiplexeur (v0.1) | Natif sur le Pi | Fils de détection et d’interruption en plus, fragile en cascade et près des moteurs | Abandonné |
| Bus partagé (CAN ou RS-485 multipoint) | Robuste, 2 fils | Ne dit pas où un module est branché : il faudrait un fil de position en plus | Écarté |
| UART sur un seul fil | 3 broches au total | Sensible au bruit, câbles très courts | Écarté |

Côté corps :

- Le Pi Zero 2W n’a qu’un ou deux UART, il ne peut pas tenir 10 liaisons série, et Linux gère mal les temps de réponse à la microseconde. Le corps a donc un microcontrôleur hub, relié au Pi en UART à 1 Mbit/s : un RP2350 (2 UART matériels et 12 machines PIO). Avec une machine PIO par port en half-duplex, il gère jusqu’à 14 ports (programme PIO à écrire et tester). Repli : deux RP2040. Le même design sert de module d’extension.
- Les capteurs du corps restent sur l’I2C du Pi (multiplexeur, expandeur et adresse 0x42 ne servent plus).

Règles de la liaison :

- **Le côté amont parle en premier.** Le parent interroge chaque enfant toutes les 10 ms, et l’enfant répond avec ses événements en attente. Pas de collision possible sur un fil half-duplex.
- **Détection par message.** Sur un port libre, la passerelle envoie HELLO toutes les 200 ms. Une réponse signale un branchement, 3 silences de suite un débranchement.
- **Polarisation (failsafe)** des lignes côté amont, pour un état de repos stable quand rien n’est branché.

## Brochage du connecteur standard

Le connecteur a 4 broches. C’est le minimum pour garder une liaison résistante au bruit : la détection et les interruptions de la v0.1 passent désormais par des messages. Chaque module a un connecteur amont (vers le corps) et, s’il accepte la cascade, un ou plusieurs connecteurs aval.

| Broche | Nom | Sens | Niveau | Rôle |
| --- | --- | --- | --- | --- |
| 1 | +12V | dans les deux sens | 9 à 15 V | Rail d’alimentation, alimenté par n’importe quel module batterie |
| 2 | A | bidirectionnel | différentiel RS-485 | Données |
| 3 | B | bidirectionnel | différentiel RS-485 | Données |
| 4 | GND | — | 0 V | Masse, broche la plus longue pour toucher en premier |

Règles :

- **Détrompage obligatoire** : le brochage n’est pas symétrique, un connecteur retourné mettrait le 12 V sur la masse. La protection d’inversion de chaque module est un filet de sécurité, pas la règle.
- **10 A minimum par broche d’alimentation**, car le courant de toute une branche peut y passer (voir Dimensionnement).
- Terminaison RS-485 de 120 Ω aux deux bouts de chaque liaison (intégrée à chaque port).

Mécanique : pour les tests, bornier à vis 4 points au pas de 5,08 mm. Un bornier n’a pas de détrompage, donc marquer chaque borne (couleur ou étiquette) et garder la protection d’inversion dans chaque module. Le connecteur définitif évoluera, avec une seule orientation possible, ce qui permet au jumeau numérique de placer chaque module sans capteur en plus. Avec des vis, on branche hors tension : la détection par message reste utile au démarrage.

## Protocole d’identification des modules

Chaque passerelle porte une identité fixe de 32 octets, et le corps construit l’arbre des modules en interrogeant les ports niveau par niveau. L’adresse d’un module est son chemin depuis le corps : 2.1 veut dire port 2 du corps, puis port 1 du module branché dessus.

Format d’une trame :

| Champ | Taille | Rôle |
| --- | --- | --- |
| SYNC | 1 o | 0xA5, début de trame |
| LEN | 1 o | Taille du reste de la trame |
| ROUTE | 1 + n o | Profondeur, puis numéro de port à chaque saut |
| CMD | 1 o | HELLO, READ\_ID, READ, WRITE, EVENT, POWER |
| DATA | 0 à 240 o | Charge utile |
| CRC | 2 o | CRC-16 |

Profondeur : pas de limite fixe dans le protocole, la trame accepte jusqu’à 32 sauts. Chaque saut ajoute environ 0,3 ms, donc une patte au 10e niveau répond en 6 ms environ aller-retour. Routage : chaque passerelle lit le premier port de la route, le retire et relaie la trame sur ce port. Une route vide veut dire « c’est pour moi ». La réponse remonte par le même chemin.

Découverte au démarrage :

1. La passerelle du corps alimente ses ports un par un et envoie HELLO sur chacun.
2. Chaque voisin répond avec sa table d’identité.
3. Le corps enregistre le module à son adresse, vérifie le budget de puissance et recoupe le port s’il est dépassé.
4. Si le module a des ports aval, le corps lui demande de faire HELLO à son tour, et ainsi de suite jusqu’aux feuilles.
5. Ensuite, chaque passerelle surveille ses ports et signale tout branchement ou débranchement par un EVENT. Le corps met à jour l’arbre.

Table d’identité (32 octets, lecture seule) :

| Registre | Taille | Champ | Exemple |
| --- | --- | --- | --- |
| 0x00 | 4 o | Signature | « RMAX » |
| 0x04 | 1 o | Version du protocole | 2 |
| 0x05 | 2 o | Type de module (catalogue central) | 0x0101 = roue motorisée |
| 0x07 | 1 o | Révision matérielle | 2 |
| 0x08 | 2 o | Version du firmware | 1.3 |
| 0x0A | 8 o | Numéro de série unique | UID du microcontrôleur |
| 0x12 | 1 o | Classe de puissance (pas de 100 mA, signée) | 15 = consomme 1,5 A ; négatif = fournit (batterie) |
| 0x13 | 1 o | Nombre de ports aval | 0 = module terminal, 3 = hub |
| 0x14 | 1 o | Nombre de canaux (capteurs ou actionneurs) | 2 |
| 0x15 | 2 o | Référence du modèle 3D (jumeau numérique) | 0x0042 |
| 0x17 | 7 o | Réservé | 0 |
| 0x1E | 1 o | Drapeaux (erreur, prêt) | bit 0 = prêt |
| 0x1F | 1 o | CRC-8 des octets 0x00 à 0x1E | — |

Rôle de passerelle : côté robot, la carte expose des canaux génériques (lire une mesure, écrire une consigne). Côté module, elle parle à chaque composant dans son propre protocole (I2C, SPI, PWM, UART). Le Pi n’a jamais besoin de connaître ces détails.

Jumeau numérique : le corps tient l’arbre dans un fichier (par exemple JSON) avec, pour chaque module, son adresse, son type, son numéro de série et sa référence 3D. Un catalogue sur le Pi donne pour chaque type sa géométrie et la position de ses ports, ce qui suffit pour placer chaque module dans le modèle. L’IA, entraînée sur le PC Windows, part de cet arbre pour savoir de quel corps elle dispose.

## Chien de garde

Trois niveaux surveillent le robot, validés par SAMM le 18 décembre 2026 : le hub du corps surveille le Pi, le Pi et le watchdog matériel surveillent le hub, et chaque module se met en sécurité seul s’il n’a plus de nouvelles.

| Niveau | Qui surveille qui | Déclencheur | Réaction |
| --- | --- | --- | --- |
| 1 | Le RP2350 surveille le Pi | Pas de battement depuis 0,5 s (le Pi en envoie un toutes les 100 ms) | Commande STOP à tous les modules |
| 1 | Le RP2350 surveille le Pi | Pas de battement depuis 5 s | Reset du Pi par sa broche RUN (transistor 2N7002 et résistance) |
| 1 | Le RP2350 surveille le Pi | 3 resets sans retour du battement | Coupure de tous les ports |
| 2 | Watchdog matériel du RP2350 | Firmware du hub bloqué | Le RP2350 redémarre seul |
| 2 | Le Pi surveille le RP2350 | Le hub ne répond plus | Une GPIO du Pi tire la broche RUN du RP2350 pour le relancer |
| 3 | Chaque passerelle de module | Pas interrogée depuis 100 ms | Actionneurs en position de sécurité |

La position de sécurité dépend du type de module et figure dans son pilote : une roue s’arrête, une patte d’hexapode garde sa position plutôt que de relâcher ses servos, pour que le robot ne s’effondre pas. Le niveau 3 marche même si un câble est coupé au milieu d’une cascade.

## Questions ouvertes

- [ ] Vérifier le courant maximum réel de l’alimentation de labo (5 A supposés).
- [ ] Quel servomoteur après les tests en MG90S ? Le calcul suppose des MG996R.
- [ ] Combien de ports aval sur le module hub ?
- [ ] Faut-il prévoir plus de 14 ports sur le corps ?
- [ ] Quelle chimie pour le futur module batterie ? Pas urgent tant que l’alimentation de labo sert.

## Sources

- [Raspberry Pi Zero 2 W, page produit](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/)
- [VL53L1X, page produit ST](https://www.st.com/en/imaging-and-photonics-solutions/vl53l1x.html)
- [Raspberry Pi I2C clock stretching fixes, Adafruit](https://learn.adafruit.com/raspberry-pi-i2c-clock-stretching-fixes/overview)
