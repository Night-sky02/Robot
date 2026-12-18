"""Schéma de la carte centrale et de la carte de port du corps (robot max, v1).

Usage : python hardware/outils/carte_centrale.py
Écrit hardware/carte-centrale/ et hardware/carte-port/ (projets KiCad 7).
Réf. : docs/pcb-corps.md. Les valeurs marquées « à vérifier » doivent être recalculées
avec la fiche technique avant le routage.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kicadgen import NC, Part, Sheet, connect, ic, two, write_project  # noqa: E402
from sexp import pins as libpins  # noqa: E402
from sexp import symbols  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KLIB = Path("/usr/share/kicad/symbols")
RP2350B_SYM = Path(__file__).parent / "symboles" / "RP2350B.kicad_sym"

# ------------------------------------------------------------------ symboles
S = {}


def from_lib(libfile, name, newname=None, right=None, rename=None, order=None):
    p = [(n, nm) for n, nm, _ in libpins(symbols(KLIB / f"{libfile}.kicad_sym"), name)]
    if rename:
        p = [(n, rename.get(n, nm)) for n, nm in p]
    if order:
        p = sorted(p, key=lambda t: order.index(t[1]) if t[1] in order else len(order))
    sym = ic(newname or name, p, right=right)
    S[sym.name] = sym
    return sym


for name, ref, d in [("R", "R", "Résistance"), ("C", "C", "Condensateur"), ("L", "L", "Inductance"),
                     ("Fuse", "F", "Fusible"), ("SW_Push", "SW", "Bouton"), ("NTC", "TH", "Thermistance")]:
    S[name] = two(name, ref, d)
S["D_TVS"] = ic("D_TVS", [("1", "K"), ("2", "A")], split=1)
S["D_TVS"].ref = "D"
S["Q_NMOS"] = ic("Q_NMOS", [("1", "G"), ("2", "S"), ("3", "D")], split=1)
S["Q_NMOS"].ref = "Q"
for n in (2, 3, 4, 6):
    S[f"Conn_{n}"] = ic(f"Conn_{n}", [(str(i), str(i)) for i in range(1, n + 1)], split=n)
    S[f"Conn_{n}"].ref = "J"
S["Conn_2x3"] = ic("Conn_2x3", [(str(i), str(i)) for i in range(1, 7)], right=["2", "4", "6"])
S["Conn_2x3"].ref = "J"
S["Crystal"] = ic("Crystal", [("1", "1"), ("3", "3"), ("2", "GND"), ("4", "GND")], split=2)
S["Crystal"].ref = "Y"

# circuits intégrés de la bibliothèque KiCad (brochage lu dans les fichiers officiels)
from_lib("Power_Management", "LM74700", right=["CATHODE", "GATE", "VCAP"])
from_lib("Sensor_Energy", "INA226", right=["Vin+", "Vin-", "Vbus", "~{Alert}"])
from_lib("Sensor_Motion", "LSM6DS3", newname="LSM6DS3TR-C", right=["SCL", "SDA", "INT1", "INT2", "SDO/SA0", "CS"])
from_lib("Interface_USB", "TUSB320", right=["SDA/OUT1", "SCL/OUT2", "~{INT}/OUT3", "ID", "ADDR", "~{EN}"])
from_lib("Interface_UART", "SP3485EN", right=["A", "B", "VCC", "GND"])
from_lib("Analog_Switch", "CD4051B", right=["X", "A", "B", "C", "INH", "VDD", "VSS", "VEE"])
from_lib("74xx", "74HC595", right=["QA", "QB", "QC", "QD", "QE", "QF", "QG", "QH", "QH'"])
from_lib("LED", "SK6812MINI", right=["DOUT", "VSS"])
from_lib("Memory_Flash", "W25Q128JVS", right=["DO(IO1)", "IO2", "IO3", "DI(IO0)"])
from_lib("Diode", "SM712_SOT23", newname="SM712")
from_lib("Connector", "USB_C_Receptacle_USB2.0_16P", newname="USB_C_16P",
         right=["D+", "D-", "CC1", "CC2", "SBU1", "SBU2"])
from_lib("Regulator_Switching", "TLV62569DBV", right=["SW", "FB"])
from_lib("Transistor_FET", "2N7002", right=["D", "S"])
from_lib("74xGxx", "74AHCT1G125", rename={"1": "~{OE}", "2": "A", "4": "Y"}, right=["Y", "VCC"])
from_lib("Power_Protection", "USBLC6-2SC6", right=["5", "4", "6"])

# circuits absents de KiCad 7 : brochage d'après les fiches techniques TI (à revérifier)
S["TPS259470"] = ic("TPS259470", [("5", "IN"), ("1", "EN/UVLO"), ("2", "OVLO"), ("7", "DVDT"), ("10", "ITIMER"),
                                  ("6", "OUT"), ("4", "~{FLT}"), ("3", "AUXOFF"), ("9", "ILM"), ("8", "GND")],
                    split=5, descr="eFuse 2,7-23 V 6 A, TI TPS25947 variante 0 (FLT, OVLO réglable)")
S["TPS56637"] = ic("TPS56637", [("8", "VIN"), ("1", "EN"), ("10", "MODE"), ("3", "AGND"), ("9", "PGND"),
                                ("6", "SW"), ("7", "BOOT"), ("2", "FB"), ("4", "PG"), ("5", "NC")],
                   split=5, descr="Buck 4,5-28 V 6 A, TI")
S["TPS552882"] = ic("TPS552882", [("3", "VIN"), ("4", "EN/UVLO"), ("15", "MODE"), ("8", "FSW"), ("7", "DITH/SYNC"),
                                  ("17", "ILIM"), ("18", "COMP"), ("19", "VCC"), ("10", "AGND"), ("9", "PGND"),
                                  ("24", "PGND"), ("1", "DR1L"), ("2", "DR1H"),
                                  ("22", "BOOT1"), ("23", "SW1"), ("21", "SW2"), ("25", "SW2"), ("20", "BOOT2"),
                                  ("11", "VOUT"), ("26", "VOUT"), ("12", "ISP"), ("13", "ISN"), ("14", "FB"),
                                  ("5", "PG"), ("6", "CC"), ("16", "CDC")],
                    split=13, descr="Buck-boost 2,7-36 V, TI (brochage à revérifier)")
rp = [(n, nm) for n, nm, _ in libpins(symbols(RP2350B_SYM), "RP2350B")]
S["RP2350B"] = ic("RP2350B", sorted(rp, key=lambda t: int(t[0])),
                  right=[n for n, nm in rp if nm.startswith("GPIO") and int(nm[4:].split("/")[0]) >= 24])

# ------------------------------------------------------------------ empreintes
FP = {
    "R": "Resistor_SMD:R_0402_1005Metric", "C": "Capacitor_SMD:C_0402_1005Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric", "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "CP": "Capacitor_SMD:CP_Elec_8x10", "SHUNT": "Resistor_SMD:R_2512_6332Metric",
    "L_BIG": "Inductor_SMD:L_Bourns_SRP1038C_10.0x10.0mm", "L_MED": "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm",
    "L_SMALL": "Inductor_SMD:L_0805_2012Metric",
    "SOT23": "Package_TO_SOT_SMD:SOT-23", "SOT23-5": "Package_TO_SOT_SMD:SOT-23-5",
    "SOT23-6": "Package_TO_SOT_SMD:SOT-23-6", "TDSON": "Package_TO_SOT_SMD:TDSON-8-1",
    "SOIC8": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "SOIC8W": "Package_SO:SOIC-8_5.23x5.23mm_P1.27mm",
    "TSSOP16": "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", "VSSOP10": "Package_SO:VSSOP-10_3x3mm_P0.5mm",
    "LGA14": "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
    "X2QFN12": "Package_DFN_QFN:Texas_X2QFN-12_1.6x1.6mm_P0.4mm",
    "SMB": "Diode_SMD:D_SMB", "LED": "LED_SMD:LED_SK6812MINI_PLCC4_3.5x3.5mm_P1.75mm",
    "XTAL": "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "BTN": "Button_Switch_SMD:SW_SPST_TL3342",
    "USBC": "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
    "VH4": "Connector_JST:JST_VH_B4P-VH-B_1x04_P3.96mm_Vertical",
    "MICROFIT6": "Connector_Molex:Molex_Micro-Fit_3.0_43045-0600_2x03_P3.00mm_Horizontal",
    "XT60": "Connector_AMASS:AMASS_XT60-M_1x02_P7.20mm_Vertical",
    "XT30": "Connector_AMASS:AMASS_XT30PW-F_1x02_P2.50mm_Horizontal",
    "SH4": "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
    "XH2": "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical",
    "HDR2x3": "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical",
    "HDR1x3": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
    "FUSE": "Fuse:Fuseholder_Blade_ATO_Littelfuse_Pudenz_2_Pin",
    # boîtiers absents de KiCad 7 : à importer (KiCad 9+) ou à dessiner
    "RP2350B": "robotmax:QFN-80-1EP_10x10mm_P0.4mm (à importer de KiCad 9)",
    "RPW10": "robotmax:TI_RPW0010A_VQFN-10_2x2mm (à dessiner)",
    "RPA10": "robotmax:TI_RPA0010A_VQFN-HR-10_3x3mm (à dessiner)",
    "RPM26": "robotmax:TI_RPM0026A_VQFN-HR-26_4x4mm (à dessiner)",
}


class Board:
    def __init__(self):
        self.count: dict[str, int] = {}

    def ref(self, prefix):
        self.count[prefix] = self.count.get(prefix, 0) + 1
        return f"{prefix}{self.count[prefix]}"

    def part(self, g, sym, value, fp="", lcsc="", by_name=None, by_num=None):
        s = S[sym]
        p = Part(self.ref(s.ref), s, value, connect(s, by_name, by_num), FP.get(fp, fp), lcsc)
        g.parts.append(p)
        return p

    def R(self, g, value, a, b, fp="R"):
        return self.part(g, "R", value, fp, by_num={"1": a, "2": b})

    def C(self, g, value, a, b="GND", fp="C"):
        return self.part(g, "C", value, fp, by_num={"1": a, "2": b})

    def L(self, g, value, a, b, fp="L_SMALL"):
        return self.part(g, "L", value, fp, by_num={"1": a, "2": b})


def efuse(b: Board, g, vin, vout, en, ovlo, ilm_r, imon, dvdt="22nF", note=""):
    """TPS259470 : FLT sur la ligne commune, OVLO par pont commun ou dédié."""
    b.part(g, "TPS259470", "TPS259470ARPWR" + note, "RPW10", "",
           by_name={"IN": vin, "OUT": vout, "EN/UVLO": en, "OVLO": ovlo, "DVDT": f"{vout}_DVDT",
                    "ITIMER": NC, "~{FLT}": "FLT_N", "AUXOFF": NC, "ILM": imon, "GND": "GND"})
    b.C(g, dvdt, f"{vout}_DVDT")
    b.R(g, ilm_r, imon, "GND")


# ================================================================== carte centrale
def carte_centrale():
    b = Board()
    root = Sheet("carte-centrale", "Carte centrale", "A4")
    alim = Sheet("alimentation", "Alimentation", "A2")
    cerv = Sheet("cerveau", "Cerveau et USB-C", "A3")
    mcu = Sheet("mcu", "RP2350B", "A3")
    cmd = Sheet("commandes", "Commandes, mesures, capteurs", "A3")
    portsA = Sheet("ports_1_5", "Ports 1 à 5", "A2")
    portsB = Sheet("ports_6_10", "Ports 6 à 10", "A2")

    # ---------------------------------------------------- entrée batterie
    g = alim.group("Entrée batterie", "XT60, fusible 15 A, diode idéale (inversion + marche/arrêt), mesure INA226")
    b.part(g, "Conn_2", "XT60 batterie", "XT60", by_num={"1": "BAT_P", "2": "GND"})
    b.part(g, "Fuse", "15A ATO", "FUSE", by_num={"1": "BAT_P", "2": "BAT_F"})
    b.part(g, "LM74700", "LM74700QDBVRQ1", "SOT23-6", "C2941042",
           by_name={"ANODE": "BAT_F", "CATHODE": "VBAT_Q", "GATE": "MAIN_GATE", "VCAP": "MAIN_VCAP",
                    "EN": "PWR_EN", "GND": "GND"})
    b.C(g, "100nF", "MAIN_VCAP", "BAT_F")
    b.part(g, "Q_NMOS", "BSC026N04LS (40 V, 2,6 mΩ)", "TDSON", by_num={"1": "MAIN_GATE", "2": "BAT_F", "3": "VBAT_Q"})
    b.part(g, "Conn_2", "Interrupteur général (XH)", "XH2", by_num={"1": "BAT_F", "2": "PWR_SW"})
    b.R(g, "10k", "PWR_SW", "PWR_EN")
    b.R(g, "100k", "PWR_EN", "GND")
    b.part(g, "R", "2mΩ 3W", "SHUNT", by_num={"1": "VBAT_Q", "2": "VBAT"})
    b.part(g, "INA226", "INA226AIDGSR", "VSSOP10", "C49851",
           by_name={"Vin+": "VBAT_Q", "Vin-": "VBAT", "Vbus": "VBAT", "VS": "+3V3", "GND": "GND",
                    "SDA": "I2C_SDA", "SCL": "I2C_SCL", "~{Alert}": "INA_ALERT_N", "A0": "GND", "A1": "GND"})
    b.C(g, "100nF", "+3V3")
    b.part(g, "D_TVS", "SMBJ18A", "SMB", by_num={"1": "VBAT", "2": "GND"})
    b.part(g, "C", "470µF 25V", "CP", by_num={"1": "VBAT", "2": "GND"})
    b.C(g, "10µF 25V", "VBAT", fp="C1206")

    # ---------------------------------------------------- 5 V
    g = alim.group("5,1 V 6 A", "TPS56637, VOUT = 0,6 × (1 + 75k/10k) = 5,1 V")
    b.part(g, "TPS56637", "TPS56637RPAR", "RPA10", "C841386",
           by_name={"VIN": "VBAT", "EN": "BUCK5_EN", "MODE": "GND", "AGND": "GND", "PGND": "GND",
                    "SW": "BUCK5_SW", "BOOT": "BUCK5_BOOT", "FB": "BUCK5_FB", "PG": NC, "NC": NC})
    b.R(g, "100k", "VBAT", "BUCK5_EN")
    b.R(g, "22k", "BUCK5_EN", "GND")
    b.C(g, "100nF", "BUCK5_BOOT", "BUCK5_SW")
    b.L(g, "3.3µH 8A", "BUCK5_SW", "+5V", "L_MED")
    b.R(g, "75k", "+5V", "BUCK5_FB")
    b.R(g, "10k", "BUCK5_FB", "GND")
    b.C(g, "150pF", "+5V", "BUCK5_FB")
    for v in ("10µF 25V", "10µF 25V", "100nF"):
        b.C(g, v, "VBAT", fp="C1206" if "µ" in v else "C")
    for _ in range(3):
        b.C(g, "22µF 10V", "+5V", fp="C1206")

    # ---------------------------------------------------- 3,3 V
    g = alim.group("3,3 V 2 A", "TLV62569, VOUT = 0,6 × (1 + 453k/100k) = 3,32 V")
    b.part(g, "TLV62569DBV", "TLV62569DBVR", "SOT23-5", "",
           by_name={"VIN": "+5V", "EN": "+5V", "GND": "GND", "SW": "BUCK3_SW", "FB": "BUCK3_FB"})
    b.L(g, "2.2µH 3A", "BUCK3_SW", "+3V3")
    b.R(g, "453k", "+3V3", "BUCK3_FB")
    b.R(g, "100k", "BUCK3_FB", "GND")
    b.C(g, "10µF", "+5V", fp="C0805")
    b.C(g, "22µF", "+3V3", fp="C0805")

    # ---------------------------------------------------- sortie réglable
    g = alim.group("Sortie réglable du cerveau", "Buck-boost TPS552882 : 5 V sans cavalier ; 9, 12 ou 19 V avec UN cavalier")
    b.part(g, "TPS552882", "TPS552882RPMR", "RPM26", "C3188898",
           by_name={"VIN": "VBAT", "EN/UVLO": "BB_EN", "MODE": "BB_MODE", "FSW": "BB_FSW", "DITH/SYNC": "GND",
                    "ILIM": "BB_ILIM", "COMP": "BB_COMP", "VCC": "BB_VCC", "AGND": "GND", "PGND": "GND",
                    "DR1L": NC, "DR1H": NC, "BOOT1": "BB_BOOT1", "SW1": "BB_SW1", "SW2": "BB_SW2",
                    "BOOT2": "BB_BOOT2", "VOUT": "BB_VOUT", "ISP": "BB_VOUT", "ISN": "VSEL_BB", "FB": "BB_FB",
                    "PG": NC, "CC": NC, "CDC": NC})
    b.R(g, "100k", "VBAT", "BB_EN")
    b.R(g, "18k", "BB_EN", "GND")
    b.R(g, "24.9k", "BB_MODE", "GND")
    b.R(g, "100k (fréq. à vérifier)", "BB_FSW", "GND")
    b.R(g, "20k (à vérifier)", "BB_ILIM", "GND")
    b.R(g, "10k", "BB_COMP", "BB_COMP_RC")
    b.C(g, "4.7nF", "BB_COMP_RC")
    b.C(g, "4.7µF", "BB_VCC", fp="C0805")
    b.C(g, "100nF", "BB_BOOT1", "BB_SW1")
    b.C(g, "100nF", "BB_BOOT2", "BB_SW2")
    b.L(g, "4.7µH 10A", "BB_SW1", "BB_SW2", "L_BIG")
    b.part(g, "R", "10mΩ (limite 5 A)", "SHUNT", by_num={"1": "BB_VOUT", "2": "VSEL_BB"})
    b.R(g, "100k", "VSEL_BB", "BB_FB")
    b.R(g, "31.6k (5 V)", "BB_FB", "GND")
    b.part(g, "Conn_2x3", "Cavalier 9/12/19 V", "HDR2x3",
           by_num={"1": "BB_FB", "2": "BB_J9", "3": "BB_FB", "4": "BB_J12", "5": "BB_FB", "6": "BB_J19"})
    b.R(g, "30.1k (9 V)", "BB_J9", "GND")
    b.R(g, "17.4k (12 V)", "BB_J12", "GND")
    b.R(g, "8.66k (19 V)", "BB_J19", "GND")
    for _ in range(2):
        b.C(g, "10µF 25V", "VBAT", fp="C1206")
    for _ in range(4):
        b.C(g, "22µF 25V", "VSEL_BB", fp="C1206")

    # ---------------------------------------------------- cerveau
    g = cerv.group("Sorties d'alimentation du cerveau", "TPS25947 : ILM 665 Ω = 5 A, 1,1 kΩ = 3 A")
    efuse(b, g, "+5V", "+5V_CERVEAU", "CERV5_EN", "OVLO_5V", "665", "IMON_CERV5")
    efuse(b, g, "+5V", "VBUS_USB", "VBUS_EN", "OVLO_5V", "1.1k", "IMON_VBUS")
    efuse(b, g, "VSEL_BB", "VSEL_OUT", "VSEL_EN", "OVLO_VSEL", "1.1k", "IMON_VSEL")
    b.R(g, "40.2k", "+5V", "OVLO_5V")
    b.R(g, "10k", "OVLO_5V", "GND")
    b.R(g, "165k", "VSEL_BB", "OVLO_VSEL")
    b.R(g, "10k", "OVLO_VSEL", "GND")
    for n in ("CERV5_EN", "VBUS_EN", "VSEL_EN"):
        b.R(g, "100k", n, "GND")
    b.C(g, "22µF 10V", "+5V_CERVEAU", fp="C1206")
    b.C(g, "10µF 25V", "VSEL_OUT", fp="C1206")
    g = cerv.group("Connecteurs du cerveau", "Micro-Fit 2×3 : 5 V, VSEL, GND, TX, RX, /RESET ; XT30 : sortie réglable")
    b.part(g, "Conn_2x3", "Micro-Fit 2x3 cerveau", "MICROFIT6",
           by_num={"1": "+5V_CERVEAU", "2": "VSEL_OUT", "3": "GND", "4": "CERV_TX", "5": "CERV_RX_C", "6": "CERV_RESET_N"})
    b.R(g, "1k", "CERV_RX_C", "CERV_RX")
    b.part(g, "2N7002", "2N7002", "SOT23", by_name={"G": "CERV_RST", "S": "GND", "D": "CERV_RESET_N"})
    b.R(g, "100k", "CERV_RST", "GND")
    b.part(g, "Conn_2", "XT30 sortie réglable", "XT30", by_num={"1": "VSEL_OUT", "2": "GND"})
    g = cerv.group("USB-C du cerveau", "Données + 5 V. TUSB320 : la carte est source (hôte) si le cerveau se laisse alimenter")
    b.part(g, "USB_C_16P", "USB-C 16P", "USBC",
           by_name={"VBUS": "VBUS_USB", "GND": "GND", "SHIELD": "GND", "CC1": "USB_CC1", "CC2": "USB_CC2",
                    "D+": "USB_DP_C", "D-": "USB_DM_C", "SBU1": NC, "SBU2": NC})
    b.part(g, "USBLC6-2SC6", "USBLC6-2SC6", "SOT23-6",
           by_num={"1": "USB_DP_C", "6": "USB_DP_C", "3": "USB_DM_C", "4": "USB_DM_C", "2": "GND", "5": "VBUS_USB"})
    b.R(g, "27", "USB_DP_C", "USB_DP")
    b.R(g, "27", "USB_DM_C", "USB_DM")
    b.part(g, "TUSB320", "TUSB320IRWBR", "X2QFN12", "C80170",
           by_name={"CC1": "USB_CC1", "CC2": "USB_CC2", "PORT": NC, "VBUS_DET": "TUSB_VBUS",
                    "ADDR": "GND", "~{INT}/OUT3": "USBC_INT_N", "SDA/OUT1": "I2C_SDA", "SCL/OUT2": "I2C_SCL",
                    "ID": NC, "~{EN}": "GND", "VDD": "+3V3", "GND": "GND"})
    b.R(g, "900k", "VBUS_USB", "TUSB_VBUS")
    b.R(g, "10k", "USBC_INT_N", "+3V3")
    b.C(g, "100nF", "+3V3")
    b.R(g, "100k", "VBUS_USB", "VBUS_SENSE")
    b.R(g, "68k", "VBUS_SENSE", "GND")
    b.C(g, "10µF", "VBUS_USB", fp="C0805")

    # ---------------------------------------------------- RP2350B
    g = mcu.group("RP2350B", "Brochage : docs/pcb-corps.md")
    gp = {
        0: "CERV_TX", 1: "CERV_RX", 10: "SR_SER", 11: "SR_CLK", 12: "SR_LATCH", 13: "SR_OE_CTRL",
        14: "I2C_SDA", 15: "I2C_SCL", 28: "LED_DIN_3V3", 29: "SR_OE_N", 30: "FLT_N", 31: "CERV5_EN",
        32: "VSEL_EN", 33: "CERV_RST", 34: "IMU_INT", 35: "INA_ALERT_N", 36: "VBUS_SENSE", 37: "MUX_A",
        38: "MUX_B", 39: "MUX_C", 40: "IMON_MUX1", 41: "IMON_MUX2", 42: "IMON_CERV5", 43: "IMON_VSEL",
        44: "V5_SENSE", 45: "NTC", 46: "VBUS_EN", 47: "USBC_INT_N"}
    port_gpio = [2, 4, 6, 8, 16, 18, 20, 22, 24, 26]
    for i, g0 in enumerate(port_gpio, start=1):
        gp[g0], gp[g0 + 1] = f"P{i}_D", f"P{i}_DE"
    by_name = {"IOVDD": "+3V3", "DVDD": "+1V1", "VREG_VIN": "+3V3", "VREG_AVDD": "VREG_AVDD", "VREG_PGND": "GND",
               "VREG_LX": "VREG_LX", "VREG_FB": "+1V1", "USB_OTP_VDD": "+3V3", "ADC_AVDD": "+3V3",
               "QSPI_IOVDD": "+3V3", "XIN": "XIN", "XOUT": "XOUT", "SWCLK": "SWCLK", "SWDIO": "SWDIO", "RUN": "RUN",
               "USB_DM": "USB_DM", "USB_DP": "USB_DP", "QSPI_SD0": "QSPI_SD0", "QSPI_SD1": "QSPI_SD1",
               "QSPI_SD2": "QSPI_SD2", "QSPI_SD3": "QSPI_SD3", "QSPI_SCLK": "QSPI_SCLK", "~{QSPI_SS}": "QSPI_SS",
               "GND": "GND"}
    for k in range(48):
        nm = f"GPIO{k}" + (f"/ADC{k - 40}" if k >= 40 else "")
        by_name[nm] = gp[k]
    b.part(g, "RP2350B", "RP2350B", "RP2350B", "C42415655", by_name=by_name)
    g = mcu.group("Autour du RP2350B", "Régulateur interne 1,1 V, quartz 12 MHz, flash 16 Mo, boutons, SWD")
    b.L(g, "3.3µH (régulateur interne)", "VREG_LX", "+1V1", "L_SMALL")
    b.R(g, "33", "+3V3", "VREG_AVDD")
    b.C(g, "4.7µF", "VREG_AVDD", fp="C0805")
    for _ in range(2):
        b.C(g, "4.7µF", "+1V1", fp="C0805")
    for _ in range(8):
        b.C(g, "100nF", "+3V3")
    b.C(g, "10µF", "+3V3", fp="C0805")
    b.part(g, "Crystal", "12MHz ABM8-272-T3", "XTAL", by_name={"1": "XIN", "3": "XTAL_O", "GND": "GND"})
    b.R(g, "1k", "XOUT", "XTAL_O")
    b.C(g, "15pF", "XIN")
    b.C(g, "15pF", "XTAL_O")
    b.part(g, "W25Q128JVS", "W25Q128JVSIQ", "SOIC8W", "",
           by_name={"~{CS}": "QSPI_SS", "DO(IO1)": "QSPI_SD1", "IO2": "QSPI_SD2", "GND": "GND",
                    "DI(IO0)": "QSPI_SD0", "CLK": "QSPI_SCLK", "IO3": "QSPI_SD3", "VCC": "+3V3"})
    b.C(g, "100nF", "+3V3")
    b.R(g, "10k", "+3V3", "QSPI_SS")
    b.part(g, "SW_Push", "BOOTSEL", "BTN", by_num={"1": "BOOTSEL_R", "2": "GND"})
    b.R(g, "1k", "QSPI_SS", "BOOTSEL_R")
    b.part(g, "SW_Push", "RESET", "BTN", by_num={"1": "RUN", "2": "GND"})
    b.R(g, "10k", "+3V3", "RUN")
    b.C(g, "100nF", "RUN")
    b.part(g, "Conn_3", "SWD", "HDR1x3", by_num={"1": "SWCLK", "2": "GND", "3": "SWDIO"})

    # ---------------------------------------------------- commandes et capteurs
    g = cmd.group("Commande des ports et arrêt d'urgence", "/OE à 1 (sorties en l'air, EN tirés à 0) sauf si le RP2350 ET le contact NF le mettent à 0")
    b.part(g, "74HC595", "74HC595 (ports 1-8)", "TSSOP16", "",
           by_name={"SER": "SR_SER", "SRCLK": "SR_CLK", "RCLK": "SR_LATCH", "~{SRCLR}": "+3V3", "~{OE}": "SR_OE_N",
                    "VCC": "+3V3", "GND": "GND", "QH'": "SR_CHAIN",
                    **{f"Q{c}": f"P{i}_EN" for i, c in enumerate("ABCDEFGH", start=1)}})
    b.part(g, "74HC595", "74HC595 (ports 9-10)", "TSSOP16", "",
           by_name={"SER": "SR_CHAIN", "SRCLK": "SR_CLK", "RCLK": "SR_LATCH", "~{SRCLR}": "+3V3", "~{OE}": "SR_OE_N",
                    "VCC": "+3V3", "GND": "GND", "QH'": NC, "QA": "P9_EN", "QB": "P10_EN",
                    **{f"Q{c}": NC for c in "CDEFGH"}})
    b.C(g, "100nF", "+3V3")
    b.C(g, "100nF", "+3V3")
    b.R(g, "10k", "+3V3", "SR_OE_N")
    b.part(g, "2N7002", "2N7002", "SOT23", by_name={"G": "SR_OE_CTRL", "S": "ESTOP_NF", "D": "SR_OE_N"})
    b.R(g, "100k", "SR_OE_CTRL", "GND")
    b.part(g, "Conn_2", "Arrêt d'urgence NF (XH)", "XH2", by_num={"1": "ESTOP_NF", "2": "GND"})
    for i in range(1, 11):
        b.R(g, "100k", f"P{i}_EN", "GND")
    b.R(g, "10k", "FLT_N", "+3V3")

    g = cmd.group("Mesure du courant des ports", "IMON = I × 665 Ω × 182 µA/A : 0,6 V à 5 A")
    b.part(g, "CD4051B", "CD4051B (ports 1-8)", "TSSOP16", "",
           by_name={"X": "IMON_MUX1", "A": "MUX_A", "B": "MUX_B", "C": "MUX_C", "INH": "GND", "VDD": "+3V3",
                    "VSS": "GND", "VEE": "GND", **{f"X{k}": f"IMON_P{k + 1}" for k in range(8)}})
    b.part(g, "CD4051B", "CD4051B (ports 9-10)", "TSSOP16", "",
           by_name={"X": "IMON_MUX2", "A": "MUX_A", "B": "MUX_B", "C": "MUX_C", "INH": "GND", "VDD": "+3V3",
                    "VSS": "GND", "VEE": "GND", "X0": "IMON_P9", "X1": "IMON_P10",
                    **{f"X{k}": "GND" for k in range(2, 8)}})
    b.C(g, "100nF", "+3V3")
    b.C(g, "100nF", "+3V3")
    b.R(g, "10k", "+5V", "V5_SENSE")
    b.R(g, "10k", "V5_SENSE", "GND")
    b.R(g, "10k", "+3V3", "NTC")
    b.part(g, "NTC", "NTC 10k B3950", "R", by_num={"1": "NTC", "2": "GND"})

    g = cmd.group("LED d'état", "SK6812 en 5 V, données remises à niveau par un 74AHCT1G125")
    b.part(g, "74AHCT1G125", "74AHCT1G125", "SOT23-5", "",
           by_name={"~{OE}": "GND", "A": "LED_DIN_3V3", "Y": "LED_DIN_R", "GND": "GND", "VCC": "+5V"})
    b.R(g, "33", "LED_DIN_R", "LED_D0")
    for i in range(1, 12):
        b.part(g, "SK6812MINI", "SK6812MINI-E" + (" (état)" if i == 11 else f" (port {i})"), "LED",
               by_name={"DIN": f"LED_D{i - 1}", "DOUT": f"LED_D{i}" if i < 11 else NC, "VDD": "+5V", "VSS": "GND"})
    for _ in range(3):
        b.C(g, "1µF", "+5V")

    g = cmd.group("Capteurs et Qwiic", "I2C : LSM6DS3TR-C 0x6A, INA226 0x40, TUSB320 0x47, Qwiic (VL53L1X 0x29)")
    b.part(g, "LSM6DS3TR-C", "LSM6DS3TR-C", "LGA14", "C967633",
           by_name={"VDD": "+3V3", "VDDIO": "+3V3", "GND": "GND", "SCL": "I2C_SCL", "SDA": "I2C_SDA",
                    "SDO/SA0": "GND", "CS": "+3V3", "INT1": "IMU_INT", "INT2": NC, "SDX": "GND", "SCX": "GND", "NC": NC})
    b.C(g, "100nF", "+3V3")
    b.R(g, "4.7k", "+3V3", "I2C_SDA")
    b.R(g, "4.7k", "+3V3", "I2C_SCL")
    b.R(g, "10k", "+3V3", "INA_ALERT_N")
    for _ in range(2):
        b.part(g, "Conn_4", "Qwiic (JST SH 4)", "SH4", by_num={"1": "GND", "2": "+3V3", "3": "I2C_SDA", "4": "I2C_SCL"})

    # ---------------------------------------------------- ports
    for sheet, rng in ((portsA, range(1, 6)), (portsB, range(6, 11))):
        for n in rng:
            g = sheet.group(f"Port {n}", "eFuse 5 A en sortie, diode idéale en retour, RS-485")
            efuse(b, g, "VBAT", f"P{n}_12V", f"P{n}_EN", "OVLO_PORTS", "665", f"IMON_P{n}")
            b.part(g, "LM74700", "LM74700QDBVRQ1", "SOT23-6", "C2941042",
                   by_name={"ANODE": f"P{n}_12V", "CATHODE": "VBAT", "GATE": f"P{n}_RG", "VCAP": f"P{n}_RVCAP",
                            "EN": f"P{n}_12V", "GND": "GND"})
            b.C(g, "100nF", f"P{n}_RVCAP", f"P{n}_12V")
            b.part(g, "Q_NMOS", "BSC026N04LS", "TDSON", by_num={"1": f"P{n}_RG", "2": f"P{n}_12V", "3": "VBAT"})
            b.C(g, "10µF 25V", f"P{n}_12V", fp="C1206")
            b.part(g, "SP3485EN", "SP3485EN-L/TR", "SOIC8", "C8963",
                   by_name={"RO": f"P{n}_D", "DI": f"P{n}_D", "~{RE}": f"P{n}_DE", "DE": f"P{n}_DE",
                            "A": f"P{n}_A", "B": f"P{n}_B", "VCC": "+3V3", "GND": "GND"})
            b.C(g, "100nF", "+3V3")
            b.R(g, "10k", "+3V3", f"P{n}_D")
            b.R(g, "10k", f"P{n}_DE", "GND")
            b.R(g, "120", f"P{n}_A", f"P{n}_B")
            b.R(g, "680", "+3V3", f"P{n}_A")
            b.R(g, "680", f"P{n}_B", "GND")
            b.part(g, "Conn_4", f"Port {n} (JST VH 4)", "VH4",
                   by_num={"1": f"P{n}_12V", "2": f"P{n}_A", "3": f"P{n}_B", "4": "GND"})
        if sheet is portsA:
            g = sheet.group("Seuil OVLO commun des ports", "16 V = 1,2 × (124k + 10k) / 10k")
            b.R(g, "124k", "VBAT", "OVLO_PORTS")
            b.R(g, "10k", "OVLO_PORTS", "GND")

    children = [alim, cerv, mcu, cmd, portsA, portsB]
    nets = write_project(ROOT / "carte-centrale", "carte-centrale", root, children, S, "robotmax",
                         "robot max · carte centrale v1")
    return nets


def carte_port():
    b = Board()
    root = Sheet("carte-port", "Carte de port", "A4")
    g = root.group("Carte de port (×10)", "Rien d'actif : connecteurs et protections")
    b.part(g, "Conn_4", "JST VH 4 (câble)", "VH4", by_num={"1": "+12V", "2": "A", "3": "B", "4": "GND"})
    b.part(g, "Conn_4", "GX12 4 broches (fils)", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
           by_num={"1": "+12V", "2": "A", "3": "B", "4": "GND"})
    b.part(g, "SM712", "SM712", "SOT23", by_name={"A1": "A", "A2": "B", "common": "GND"})
    b.part(g, "D_TVS", "SMBJ15A", "SMB", by_num={"1": "+12V", "2": "GND"})
    return write_project(ROOT / "carte-port", "carte-port", root, [], S, "robotmax", "robot max · carte de port v1")


def check(nets, name):
    lonely = {n: p for n, p in nets.items() if len(p) < 2}
    print(f"{name} : {len(nets)} réseaux, {sum(len(p) for p in nets.values())} connexions")
    for n, p in sorted(lonely.items()):
        print(f"  réseau à une seule broche : {n} {p}")
    return not lonely


if __name__ == "__main__":
    ok = check(carte_centrale(), "carte centrale") & check(carte_port(), "carte de port")
    sys.exit(0 if ok else 1)
