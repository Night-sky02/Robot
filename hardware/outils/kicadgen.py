"""Petit générateur de schémas KiCad 7 « par étiquettes ».

Chaque composant est une boîte ; chacune de ses broches reçoit un court fil et une
étiquette globale portant le nom du réseau (ou un drapeau « non connecté »).
C'est un schéma lisible, vérifiable par l'ERC de KiCad, et prêt pour le routage.
"""
from __future__ import annotations

import json
import uuid as _uuid
from dataclasses import dataclass, field
from pathlib import Path

G = 2.54
NC = None  # broche non connectée


def U() -> str:
    return str(_uuid.uuid4())


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def snap(v: float, g: float = 1.27) -> float:
    return round(round(v / g) * g, 4)


# ---------------------------------------------------------------- symboles
@dataclass
class Sym:
    name: str
    left: list[tuple[str, str]]          # (numéro, nom) de haut en bas
    right: list[tuple[str, str]]
    ref: str = "U"
    small: bool = False                  # composant passif : noms et numéros cachés
    descr: str = ""

    @property
    def width(self) -> float:
        if self.small:
            return 2 * G
        ln = max([len(n) for _, n in self.left] or [0])
        rn = max([len(n) for _, n in self.right] or [0])
        w = (ln + rn) * 1.05 + 4
        return max(4 * G, snap(w + (-w) % (2 * G), 2 * G))

    @property
    def rows(self) -> int:
        return max(len(self.left), len(self.right), 1)

    def pin_pos(self) -> dict[str, tuple[float, float, str]]:
        """numéro -> (x, y) du bout électrique dans le repère du symbole (y vers le haut), côté."""
        w = self.width
        out = {}
        for side, lst in (("L", self.left), ("R", self.right)):
            for i, (num, _) in enumerate(lst):
                x = -w / 2 - G if side == "L" else w / 2 + G
                out[num] = (x, -i * G, side)
        return out

    def box(self):
        w, h = self.width, (self.rows - 1) * G
        return (-w / 2, G * 0.75, w / 2, -h - G * 0.75)

    def sexp(self, lib_prefix: str = "") -> str:
        x0, y0, x1, y1 = self.box()
        nm = lib_prefix + self.name
        hide = " hide" if self.small else ""
        s = [f"(symbol {q(nm)} (pin_names (offset 0.762){hide}) (in_bom yes) (on_board yes)"]
        if self.small:
            s[0] = f"(symbol {q(nm)} (pin_numbers hide) (pin_names (offset 0.762) hide) (in_bom yes) (on_board yes)"
        s.append(f'(property "Reference" {q(self.ref)} (at 0 {y0 + 1.6:.3f} 0) (effects (font (size 1.27 1.27))))')
        s.append(f'(property "Value" {q(self.name)} (at 0 {y1 - 1.6:.3f} 0) (effects (font (size 1.27 1.27))))')
        s.append('(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
        s.append('(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
        if self.descr:
            s.append(f'(property "ki_description" {q(self.descr)} (at 0 0 0) (effects (font (size 1.27 1.27)) hide))')
        s.append(f'(symbol {q(self.name + "_0_1")} (rectangle (start {x0:.3f} {y0:.3f}) (end {x1:.3f} {y1:.3f}) '
                 f'(stroke (width 0.254) (type default)) (fill (type background))))')
        pins = []
        for num, (x, y, side) in self.pin_pos().items():
            name = dict(self.left + self.right)[num]
            ang = 0 if side == "L" else 180
            pins.append(f'(pin passive line (at {x:.3f} {y:.3f} {ang}) (length {G}) '
                        f'(name {q(name)} (effects (font (size 1.016 1.016)))) '
                        f'(number {q(num)} (effects (font (size 1.016 1.016)))))')
        s.append(f'(symbol {q(self.name + "_1_1")} ' + " ".join(pins) + ")")
        s.append(")")
        return "\n".join(s)


def two(name, ref, descr="", n1="1", n2="2"):
    return Sym(name, [(n1, n1)], [(n2, n2)], ref=ref, small=True, descr=descr)


def ic(name, pins: list[tuple[str, str]], ref="U", split: int | None = None, right: list[str] | None = None, descr=""):
    """pins dans l'ordre d'affichage ; `right` = noms (ou numéros) mis à droite, sinon moitié/moitié."""
    if right is not None:
        R = [p for p in pins if p[1] in right or p[0] in right]
        Lp = [p for p in pins if p not in R]
    else:
        k = split if split is not None else (len(pins) + 1) // 2
        Lp, R = pins[:k], pins[k:]
    return Sym(name, Lp, R, ref=ref, descr=descr)


# ---------------------------------------------------------------- composants
@dataclass
class Part:
    ref: str
    sym: Sym
    value: str
    nets: dict[str, str | None]          # numéro de broche -> réseau (None = NC)
    footprint: str = ""
    lcsc: str = ""
    x: float = 0
    y: float = 0


def connect(sym: Sym, by_name: dict[str, str | None] | None = None, by_num: dict[str, str | None] | None = None):
    """Construit {numéro: réseau} à partir des noms (une même étiquette s'applique à toutes les broches du nom)."""
    nets: dict[str, str | None] = {}
    allp = sym.left + sym.right
    for num, name in allp:
        if by_num and num in by_num:
            nets[num] = by_num[num]
        elif by_name and name in by_name:
            nets[num] = by_name[name]
    missing = [f"{num}:{name}" for num, name in allp if num not in nets]
    if missing:
        raise ValueError(f"{sym.name} : broches sans réseau {missing}")
    return nets


@dataclass
class Group:
    title: str
    parts: list[Part] = field(default_factory=list)
    note: str = ""


# ---------------------------------------------------------------- feuilles
class Sheet:
    def __init__(self, name: str, title: str, paper: str = "A1"):
        self.name, self.title, self.paper = name, title, paper
        self.uuid = U()
        self.groups: list[Group] = []

    def group(self, title, note="") -> Group:
        g = Group(title, note=note)
        self.groups.append(g)
        return g

    def parts(self):
        return [p for g in self.groups for p in g.parts]


PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}


def _label_w(net: str | None) -> float:
    return 0 if net is None else len(net) * 1.0 + 3


def layout(sheet: Sheet):
    """Range les composants en colonnes, groupe après groupe ; un groupe passe à la colonne suivante
    quand la feuille est pleine en hauteur."""
    pw, ph = PAPER[sheet.paper]
    x0, y_top, y_max = 15.24, 25.4, ph - 45
    x, y, col_w = x0, y_top, 0.0
    sheet.texts = []

    def new_col():
        nonlocal x, y, col_w
        x += col_w + 6
        y = y_top
        col_w = 0.0

    for g in sheet.groups:
        sizes = []
        for p in g.parts:
            pp = p.sym.pin_pos()
            lw = max([_label_w(p.nets[n]) for n, (_, _, s) in pp.items() if s == "L"] or [0])
            rw = max([_label_w(p.nets[n]) for n, (_, _, s) in pp.items() if s == "R"] or [0])
            w = p.sym.width + 4 * G + lw + rw
            h = (p.sym.rows - 1) * G + 3 * G + 2.54
            sizes.append((w, h, lw))
        head = 8.89 if g.note else 6.35
        if y > y_top and y + head + sizes[0][1] > y_max:
            new_col()
        tw = max(len(g.title) * 1.6, len(g.note) * 1.0)
        sheet.texts.append((snap(x), snap(y + 2.54), g.title, 2.0))
        if g.note:
            sheet.texts.append((snap(x), snap(y + 5.6), g.note, 1.27))
        y += head
        col_w = max(col_w, min(tw, 120))
        for p, (w, h, lw) in zip(g.parts, sizes):
            if y + h > y_max:
                new_col()
            p.x = snap(x + lw + 3 * G + p.sym.width / 2, 2.54)
            p.y = snap(y + 2 * G, 2.54)
            y += h
            col_w = max(col_w, w)
        y += 6
    if x + col_w > pw - 10:
        raise ValueError(f"feuille {sheet.name} trop pleine pour {sheet.paper} ({x + col_w:.0f} mm)")


def sheet_sexp(sheet: Sheet, project: str, root_uuid: str, libsyms: dict[str, Sym], lib: str, root=False,
               children=(), title_block=("", "")) -> str:
    out = [f'(kicad_sch (version 20230121) (generator eeschema)',
           f'(uuid {sheet.uuid})', f'(paper "{sheet.paper}")',
           f'(title_block (title {q(title_block[0])}) (date "2026-12-18") (rev "v1") (company "robot max") '
           f'(comment 1 {q(title_block[1])}))']
    used = {p.sym.name for p in sheet.parts()}
    out.append("(lib_symbols")
    for n in sorted(used):
        out.append(libsyms[n].sexp(lib + ":"))
    out.append(")")
    path = f"/{root_uuid}" if root else f"/{root_uuid}/{sheet.sheet_uuid}"
    for (x, y, t, sz) in sheet.texts:
        bold = " bold" if sz > 1.5 else ""
        out.append(f'(text {q(t)} (at {x} {y} 0) (effects (font (size {sz} {sz}){bold}) (justify left bottom)) (uuid {U()}))')
    for p in sheet.parts():
        pp = p.sym.pin_pos()
        x0, y0, x1, y1 = p.sym.box()
        out.append(f'(symbol (lib_id {q(lib + ":" + p.sym.name)}) (at {p.x} {p.y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {U()})')
        out.append(f'(property "Reference" {q(p.ref)} (at {p.x:.3f} {p.y - y0 - 1.6:.3f} 0) (effects (font (size 1.27 1.27))))')
        out.append(f'(property "Value" {q(p.value)} (at {p.x:.3f} {p.y - y1 + 1.8:.3f} 0) (effects (font (size 1.27 1.27))))')
        out.append(f'(property "Footprint" {q(p.footprint)} (at {p.x} {p.y} 0) (effects (font (size 1.27 1.27)) hide))')
        out.append(f'(property "Datasheet" "" (at {p.x} {p.y} 0) (effects (font (size 1.27 1.27)) hide))')
        out.append(f'(property "LCSC" {q(p.lcsc)} (at {p.x} {p.y} 0) (effects (font (size 1.27 1.27)) hide))')
        for num in pp:
            out.append(f'(pin {q(num)} (uuid {U()}))')
        out.append(f'(instances (project {q(project)} (path {q(path)} (reference {q(p.ref)}) (unit 1))))')
        out.append(")")
        for num, (px, py, side) in pp.items():
            X, Y = round(p.x + px, 4), round(p.y - py, 4)
            net = p.nets[num]
            if net is None:
                out.append(f"(no_connect (at {X} {Y}) (uuid {U()}))")
                continue
            dx = -G if side == "L" else G
            X2 = round(X + dx, 4)
            out.append(f"(wire (pts (xy {X} {Y}) (xy {X2} {Y})) (stroke (width 0) (type default)) (uuid {U()}))")
            ang, just = (180, "right") if side == "L" else (0, "left")
            out.append(f'(global_label {q(net)} (shape passive) (at {X2} {Y} {ang}) (fields_autoplaced) '
                       f'(effects (font (size 1.016 1.016)) (justify {just})) (uuid {U()}) '
                       f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {X2} {Y} 0) (effects (font (size 1.27 1.27)) hide)))')
    for i, ch in enumerate(children):
        x, y, w, h = 30, 60 + i * 22, 70, 15
        out.append(f'(sheet (at {x} {y}) (size {w} {h}) (fields_autoplaced) (stroke (width 0.1524) (type solid)) '
                   f'(fill (color 0 0 0 0.0000)) (uuid {ch.sheet_uuid}) '
                   f'(property "Sheetname" {q(ch.title)} (at {x} {y - 0.7} 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
                   f'(property "Sheetfile" {q(ch.name + ".kicad_sch")} (at {x} {y + h + 0.6} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
                   f'(instances (project {q(project)} (path "/{root_uuid}" (page "{i + 2}")))))')
    if root:
        out.append('(sheet_instances (path "/" (page "1")))')
    out.append(")")
    return "\n".join(out)


def write_project(outdir: Path, project: str, root: Sheet, children: list[Sheet], libsyms: dict[str, Sym],
                  lib: str, title: str):
    outdir.mkdir(parents=True, exist_ok=True)
    for ch in children:
        ch.sheet_uuid = U()
        layout(ch)
    layout(root)
    for ch in children:
        (outdir / f"{ch.name}.kicad_sch").write_text(
            sheet_sexp(ch, project, root.uuid, libsyms, lib, title_block=(f"{title} : {ch.title}", ch.title)),
            encoding="utf-8")
    (outdir / f"{project}.kicad_sch").write_text(
        sheet_sexp(root, project, root.uuid, libsyms, lib, root=True, children=children,
                   title_block=(title, "généré par hardware/outils")), encoding="utf-8")
    used = {p.sym.name for s in [root, *children] for p in s.parts()}
    (outdir / f"{lib}.kicad_sym").write_text(
        "(kicad_symbol_lib (version 20220914) (generator robotmax)\n"
        + "\n".join(libsyms[n].sexp() for n in sorted(used)) + "\n)\n", encoding="utf-8")
    (outdir / "sym-lib-table").write_text(
        f'(sym_lib_table\n  (lib (name "{lib}")(type "KiCad")(uri "${{KIPRJMOD}}/{lib}.kicad_sym")(options "")(descr ""))\n)\n',
        encoding="utf-8")
    (outdir / f"{project}.kicad_pro").write_text(json.dumps({"meta": {"filename": f"{project}.kicad_pro", "version": 1}},
                                                            indent=2), encoding="utf-8")
    # nomenclature et liste des réseaux (pour vérifier sans KiCad)
    rows = ["Référence;Valeur;Empreinte;LCSC;Feuille"]
    nets: dict[str, list[str]] = {}
    for s in [root, *children]:
        for p in s.parts():
            rows.append(f"{p.ref};{p.value};{p.footprint};{p.lcsc};{s.title}")
            for num, n in p.nets.items():
                if n:
                    nets.setdefault(n, []).append(f"{p.ref}.{num}")
    (outdir / "nomenclature.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return nets
