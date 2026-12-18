"""Protocole RS-485 du robot max (doc d'architecture v0.3).

Trame : SYNC(0xA5) | LEN | ROUTE (profondeur + 1 octet par saut) | CMD | DATA (0..240) | CRC-16
- LEN = taille du reste de la trame (ROUTE + CMD + DATA + CRC).
- CRC-16/CCITT-FALSE calculé sur LEN..DATA.
- Une réponse reprend la route d'origine et met le bit 0x80 dans CMD.

Table d'identité (32 octets) : voir `Identity`.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

SYNC = 0xA5
MAX_DATA = 240
MAX_HOPS = 32
RESPONSE_BIT = 0x80
HOP_LATENCY_S = 0.3e-3  # ~0,3 ms par saut pour une trame de 32 octets


class Cmd(IntEnum):
    HELLO = 0x01
    READ_ID = 0x02
    READ = 0x03
    WRITE = 0x04
    EVENT = 0x05
    POWER = 0x06
    # Ajout du simulateur (non encore dans la doc) : arrêt d'urgence envoyé
    # par le RP2350 quand le Pi ne bat plus (chien de garde niveau 1).
    STOP = 0x07
    # Réponse d'erreur : DATA[0] = code d'erreur.
    NACK = 0x7F


class Nack(IntEnum):
    NO_DEVICE = 0x01      # rien n'est branché sur le port visé
    BAD_PORT = 0x02       # numéro de port inexistant
    BAD_CHANNEL = 0x03
    PORT_OFF = 0x04       # port coupé (budget de puissance ou défaut)
    BAD_CMD = 0x05


class FrameError(ValueError):
    pass


# --------------------------------------------------------------------- CRC
def _make_crc16_table() -> list[int]:
    table = []
    for i in range(256):
        crc = i << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
        table.append(crc & 0xFFFF)
    return table


_CRC16 = _make_crc16_table()


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF). Facile à porter sur RP2350."""
    crc = 0xFFFF
    for b in data:
        crc = ((crc << 8) & 0xFFFF) ^ _CRC16[((crc >> 8) ^ b) & 0xFF]
    return crc


def crc8(data: bytes) -> int:
    """CRC-8 (poly 0x07, init 0x00), utilisé pour la table d'identité."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


# ------------------------------------------------------------------- Trame
@dataclass(frozen=True)
class Frame:
    route: tuple[int, ...]
    cmd: int
    data: bytes = b""

    @property
    def is_response(self) -> bool:
        return bool(self.cmd & RESPONSE_BIT)

    def encode(self) -> bytes:
        if len(self.route) > MAX_HOPS:
            raise FrameError(f"route trop longue ({len(self.route)} > {MAX_HOPS})")
        if len(self.data) > MAX_DATA:
            raise FrameError(f"DATA trop long ({len(self.data)} > {MAX_DATA})")
        if any(not 1 <= p <= 255 for p in self.route):
            raise FrameError("les numéros de port vont de 1 à 255")
        body = bytes([len(self.route), *self.route, self.cmd & 0xFF]) + self.data
        length = len(body) + 2
        payload = bytes([length]) + body
        return bytes([SYNC]) + payload + struct.pack(">H", crc16(payload))

    @staticmethod
    def decode(raw: bytes) -> "Frame":
        if len(raw) < 6:
            raise FrameError("trame trop courte")
        if raw[0] != SYNC:
            raise FrameError("SYNC absent")
        length = raw[1]
        if len(raw) != length + 2:
            raise FrameError("LEN incohérent")
        payload, crc = raw[1:-2], struct.unpack(">H", raw[-2:])[0]
        if crc16(payload) != crc:
            raise FrameError("CRC-16 faux")
        depth = raw[2]
        route = tuple(raw[3 : 3 + depth])
        cmd = raw[3 + depth]
        data = bytes(raw[4 + depth : -2])
        return Frame(route, cmd, data)

    def reply(self, data: bytes = b"", cmd: int | None = None) -> "Frame":
        c = self.cmd if cmd is None else cmd
        return Frame(self.route, (c | RESPONSE_BIT) & 0xFF, data)

    def nack(self, code: Nack) -> "Frame":
        return Frame(self.route, Cmd.NACK | RESPONSE_BIT, bytes([code]))


def route_from_addr(addr: str) -> tuple[int, ...]:
    """'2.1' -> (2, 1). Chaîne vide -> () (le corps lui-même)."""
    return tuple(int(p) for p in addr.split(".")) if addr else ()


def addr_from_route(route: tuple[int, ...]) -> str:
    return ".".join(str(p) for p in route)


# ---------------------------------------------- Canaux : valeurs encodées
def pack_values(pairs: list[tuple[int, float]]) -> bytes:
    """WRITE : suite de (canal u8, valeur float32 LE)."""
    return b"".join(struct.pack("<Bf", ch, v) for ch, v in pairs)


def unpack_values(data: bytes) -> list[tuple[int, float]]:
    if len(data) % 5:
        raise FrameError("DATA WRITE/READ mal formé")
    return [struct.unpack("<Bf", data[i : i + 5]) for i in range(0, len(data), 5)]


# --------------------------------------------------------------- Identité
SIGNATURE = b"RMAX"
PROTOCOL_VERSION = 2
FLAG_READY = 0x01
FLAG_ERROR = 0x02


@dataclass(frozen=True)
class Identity:
    """Table d'identité 32 octets, lecture seule, portée par chaque passerelle.

    0x00 4o signature 'RMAX' | 0x04 1o version protocole | 0x05 2o type
    0x07 1o révision matérielle | 0x08 2o firmware (maj, min) | 0x0A 8o série
    0x12 1o classe de puissance (pas 100 mA, signée, négatif = fournit)
    0x13 1o nb ports aval | 0x14 1o nb canaux | 0x15 2o réf. modèle 3D
    0x17 7o réservé | 0x1E 1o drapeaux | 0x1F 1o CRC-8 de 0x00..0x1E
    """

    type_id: int
    serial: int
    power_class: int
    downstream_ports: int
    channels: int
    model_ref: int
    hw_rev: int = 1
    fw_version: tuple[int, int] = (0, 1)
    flags: int = FLAG_READY
    protocol_version: int = PROTOCOL_VERSION

    def encode(self) -> bytes:
        raw = (
            SIGNATURE
            + struct.pack(">BHB", self.protocol_version, self.type_id, self.hw_rev)
            + bytes(self.fw_version)
            + struct.pack(">Q", self.serial)
            + struct.pack(">bBBH", self.power_class, self.downstream_ports, self.channels, self.model_ref)
            + bytes(7)
            + bytes([self.flags])
        )
        assert len(raw) == 31
        return raw + bytes([crc8(raw)])

    @staticmethod
    def decode(raw: bytes) -> "Identity":
        if len(raw) != 32:
            raise FrameError("identité : 32 octets attendus")
        if raw[:4] != SIGNATURE:
            raise FrameError("identité : signature 'RMAX' absente")
        if crc8(raw[:31]) != raw[31]:
            raise FrameError("identité : CRC-8 faux")
        ver, type_id, hw = struct.unpack(">BHB", raw[4:8])
        serial = struct.unpack(">Q", raw[10:18])[0]
        pclass, nports, nch, mref = struct.unpack(">bBBH", raw[18:23])
        return Identity(
            type_id=type_id, serial=serial, power_class=pclass, downstream_ports=nports,
            channels=nch, model_ref=mref, hw_rev=hw, fw_version=(raw[8], raw[9]),
            flags=raw[30], protocol_version=ver,
        )

    @property
    def current_a(self) -> float:
        return self.power_class / 10.0
