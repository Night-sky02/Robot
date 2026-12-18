"""Génère docs/img/schema-cartes.svg : synoptique de la carte centrale et de la carte de port.

Usage : python docs/img/gen_schema.py
"""
from pathlib import Path

W, H = 1700, 1150
out: list[str] = []

PWR, DATA, CTRL = "#c62828", "#1565c0", "#6d6d6d"
FILL = {"pwr": "#fdecea", "mcu": "#e8f0fe", "io": "#eef7ee", "sens": "#fff6e0", "ext": "#f3e9fb"}


def box(x, y, w, h, title, lines=(), kind="io", bold=False):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{FILL[kind]}" '
               f'stroke="#444" stroke-width="{2 if bold else 1.2}"/>')
    out.append(f'<text x="{x + w / 2}" y="{y + 22}" class="t">{title}</text>')
    for i, l in enumerate(lines):
        out.append(f'<text x="{x + w / 2}" y="{y + 42 + i * 17}" class="s">{l}</text>')


def line(pts, color, dash=False, arrow=True, width=2.2, label=None, lpos=None):
    d = " ".join(f"{'M' if i == 0 else 'L'}{x},{y}" for i, (x, y) in enumerate(pts))
    marker = f' marker-end="url(#a{color[1:]})"' if arrow else ""
    da = ' stroke-dasharray="6 4"' if dash else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{da}{marker}/>')
    if label:
        x, y = lpos
        out.append(f'<text x="{x}" y="{y}" class="l" fill="{color}">{label}</text>')


def frame(x, y, w, h, title):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" stroke="#222" '
               f'stroke-width="2.5" stroke-dasharray="10 6"/>')
    out.append(f'<text x="{x + 16}" y="{y + 30}" class="f">{title}</text>')


def dot(x, y, c):
    out.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{c}"/>')


# ------------------------------------------------------------------ cerveau
box(430, 50, 860, 60, "CERVEAU interchangeable", ["Pi, Radxa, Jetson, PC, ou ESP32 « interface réseau »"], "ext", True)
frame(20, 135, 1290, 1000, "CARTE CENTRALE  (4 couches)")
frame(1390, 600, 290, 390, "CARTE DE PORT  × 10")

box(430, 180, 250, 75, "Connecteur cerveau", ["Micro-Fit 2×3 : 5 V · VSEL · GND", "TX · RX · /RESET"], "ext", True)
box(710, 180, 180, 75, "USB-C DONNÉES", ["cerveau = hôte USB"], "ext", True)
box(910, 180, 180, 75, "USB-C ALIM 5 V", ["classique, type Pi"], "ext", True)
box(1110, 180, 180, 75, "XT30 réglable", ["+ cavalier de tension"], "ext", True)
for cx in (555, 800, 1000, 1200):
    line([(cx, 180), (cx, 110)], "#000", arrow=False, width=3)

# ------------------------------------------------------------------ chaîne batterie
box(50, 185, 240, 60, "Batterie 9–15 V", ["XT60"], "pwr", True)
box(50, 275, 240, 45, "Fusible lame 15 A", [], "pwr")
box(50, 350, 240, 80, "Diode idéale LM74700", ["+ MOSFET N 40 V : inversion", "EN = interrupteur général"], "pwr")
box(50, 460, 240, 60, "INA226 + shunt 2 mΩ", ["tension, courant batterie"], "pwr")
line([(170, 245), (170, 275)], PWR)
line([(170, 320), (170, 350)], PWR)
line([(170, 430), (170, 460)], PWR)
line([(170, 520), (170, 570)], PWR, arrow=False, width=3)
out.append(f'<line x1="170" y1="570" x2="1300" y2="570" stroke="{PWR}" stroke-width="7"/>')
dot(170, 570, PWR)
out.append('<text x="380" y="592" class="l" fill="#c62828">rail VBAT 9–15 V</text>')

# ------------------------------------------------------------------ alim du cerveau et logique
box(320, 470, 180, 60, "Buck TPS56637", ["5,1 V · 6 A"], "pwr")
box(320, 290, 180, 60, "eFuse cerveau 5 V", ["TPS25947 · 5 A"], "pwr")
line([(410, 570), (410, 530)], PWR)
line([(410, 470), (410, 350)], PWR)
line([(460, 270), (460, 255)], PWR)
line([(410, 290), (410, 270), (1000, 270), (1000, 255)], PWR)
dot(460, 270, PWR)
out.append('<text x="940" y="265" class="l" fill="#c62828">5 V</text>')

box(640, 400, 170, 60, "Buck 3,3 V · 2 A", ["RP2350, capteurs, RS-485"], "pwr")
line([(500, 500), (560, 500), (560, 430), (640, 430)], PWR)
line([(725, 460), (725, 620)], PWR, width=1.6)
out.append('<text x="745" y="605" class="l" fill="#c62828">3,3 V</text>')

box(1090, 460, 200, 80, "Buck-boost TPS552882", ["5 / 9 / 12 / 19 V par cavalier", "5 V sans cavalier"], "pwr")
box(1090, 300, 200, 60, "eFuse sortie réglable", ["TPS25947 · 3 A"], "pwr")
line([(1190, 570), (1190, 540)], PWR)
line([(1190, 460), (1190, 360)], PWR)
line([(1200, 300), (1200, 255)], PWR)
line([(1090, 330), (650, 330), (650, 255)], PWR, label="VSEL", lpos=(950, 322))

# ------------------------------------------------------------------ RP2350B
box(470, 620, 330, 150, "RP2350B", ["48 GPIO · 3 blocs PIO (12 machines)", "flash 16 Mo · quartz 12 MHz",
                                      "watchdog matériel", "boutons RESET + BOOTSEL, SWD"], "mcu", True)
line([(600, 255), (600, 620)], DATA, label="UART 1 Mbit/s", lpos=(555, 400))
line([(860, 255), (860, 380), (840, 380), (840, 600), (780, 600), (780, 620)], DATA, label="USB", lpos=(880, 400))
line([(470, 700), (310, 700), (310, 320), (320, 320)], CTRL, dash=True)
out.append('<text x="310" y="720" class="l" fill="#6d6d6d">EN sorties cerveau</text>')
line([(470, 650), (240, 650), (240, 520)], DATA, label="I2C", lpos=(270, 643))

box(430, 810, 180, 65, "LSM6DS3TR-C", ["gyroscope + accéléro"], "sens")
box(630, 810, 170, 65, "2 × Qwiic", ["VL53L1X + extension"], "sens")
line([(520, 770), (520, 810)], DATA)
line([(715, 770), (715, 810)], DATA)
out.append('<text x="618" y="795" class="l" fill="#1565c0">I2C</text>')
box(430, 905, 180, 70, "2 × 74HC595", ["EN des 10 ports"], "mcu")
box(630, 905, 170, 70, "2 × CD4051", ["IMON des 10 ports"], "mcu")
box(430, 1005, 180, 65, "Arrêt d'urgence", ["contact NF → /OE"], "ext")
box(630, 1005, 170, 65, "11 LED SK6812", ["une par port + état"], "io")
line([(470, 750), (415, 750), (415, 940), (430, 940)], CTRL, dash=True)
line([(800, 750), (820, 750), (820, 1037), (800, 1037)], CTRL, dash=True)
line([(820, 940), (800, 940)], CTRL, dash=True)
line([(520, 1005), (520, 975)], CTRL, dash=True)

# ------------------------------------------------------------------ étage de port ×10
out.append('<rect x="880" y="615" width="410" height="500" rx="10" fill="#fafafa" stroke="#444" stroke-width="1.5"/>')
out.append('<text x="1085" y="640" class="t">ÉTAGE DE PORT  × 10</text>')
box(900, 655, 370, 80, "eFuse TPS25947 (sortie)", ["5 A · démarrage progressif · OVLO 16 V",
                                                   "EN ← 74HC595 · IMON → CD4051"], "pwr")
box(900, 755, 370, 60, "Diode idéale LM74700 (retour)", ["batterie d'appoint → VBAT"], "pwr")
box(900, 835, 370, 85, "Transceiver SP3485", ["1 GPIO données (DI + RO) + 1 GPIO sens",
                                              "120 Ω + polarisation 680 Ω"], "mcu")
box(900, 945, 160, 60, "LED SK6812", ["état du port"], "io")
box(1080, 945, 190, 60, "JST VH 4", ["+12V · A · B · GND"], "io", True)
line([(1000, 570), (1000, 655)], PWR)
dot(1000, 570, PWR)
line([(900, 785), (868, 785), (868, 575)], PWR)
line([(1270, 695), (1284, 695), (1284, 930), (1240, 930), (1240, 945)], PWR)
line([(1270, 785), (1284, 785)], PWR, arrow=False)
dot(1284, 785, PWR)
line([(1150, 920), (1150, 945)], DATA)
line([(800, 690), (850, 690), (850, 877), (900, 877)], DATA, label="PIO", lpos=(830, 860))

# ------------------------------------------------------------------ câble + carte de port
line([(1270, 990), (1345, 990), (1345, 665), (1420, 665)], "#000", width=3.5)
out.append('<text x="1318" y="1012" class="l" fill="#000">câble ≤ 50 cm</text>')
box(1420, 640, 230, 55, "JST VH 4", ["depuis la carte centrale"], "io", True)
box(1420, 720, 230, 60, "SM712", ["ESD sur A et B"], "sens")
box(1420, 805, 230, 55, "TVS SMBJ15A", ["+12 V → GND"], "sens")
box(1420, 885, 230, 75, "Embase GX12 4 broches", ["vissée dans le châssis", "une seule orientation"], "ext", True)
line([(1535, 695), (1535, 720)], "#000")
line([(1535, 780), (1535, 805)], "#000")
line([(1535, 860), (1535, 885)], "#000")
box(1440, 1040, 190, 65, "MODULE", ["ou module d'extension"], "ext", True)
line([(1535, 960), (1535, 1040)], "#000", width=3)

# légende
lx, ly = 1405, 175
out.append(f'<rect x="{lx - 15}" y="{ly - 30}" width="290" height="140" rx="8" fill="#fff" stroke="#999"/>')
for i, (c, dash, t) in enumerate([(PWR, False, "alimentation"), (DATA, False, "données"),
                                   (CTRL, True, "commande, surveillance"), ("#000", False, "vers cerveau / module")]):
    y = ly + i * 28
    da = ' stroke-dasharray="6 4"' if dash else ""
    out.append(f'<line x1="{lx}" y1="{y}" x2="{lx + 50}" y2="{y}" stroke="{c}" stroke-width="3"{da}/>')
    out.append(f'<text x="{lx + 62}" y="{y + 5}" class="sl">{t}</text>')

defs = "".join(
    f'<marker id="a{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
    f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for c in (PWR, DATA, CTRL, "#000"))
style = """
.t{font:bold 15px sans-serif;text-anchor:middle;fill:#111}
.s{font:13px sans-serif;text-anchor:middle;fill:#333}
.l{font:bold 12px sans-serif;text-anchor:middle}
.f{font:bold 17px sans-serif;fill:#222}
.sl{font:13px sans-serif;fill:#333}
"""
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
       f'<defs>{defs}</defs><style>{style}</style><rect width="100%" height="100%" fill="#fff"/>'
       f'<text x="{W / 2}" y="38" style="font:bold 22px sans-serif;text-anchor:middle">'
       f'robot max · synoptique des cartes du corps (v1)</text>' + "".join(out) + "</svg>")
Path(__file__).with_name("schema-cartes.svg").write_text(svg, encoding="utf-8")
print("ok")
