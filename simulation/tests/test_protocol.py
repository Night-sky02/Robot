import pytest

from robotmax_sim.protocol import (Cmd, Frame, FrameError, Identity, crc16, pack_values,
                                   unpack_values, route_from_addr, addr_from_route)


def test_crc16_reference():
    # valeur de référence CRC-16/CCITT-FALSE
    assert crc16(b"123456789") == 0x29B1


def test_frame_roundtrip():
    f = Frame((3, 1, 2), Cmd.WRITE, pack_values([(0, 0.5), (2, -1.0)]))
    raw = f.encode()
    assert raw[0] == 0xA5 and raw[1] == len(raw) - 2
    g = Frame.decode(raw)
    assert g == f
    assert unpack_values(g.data) == [(0, 0.5), (2, -1.0)]


def test_frame_corruption_detected():
    raw = bytearray(Frame((2,), Cmd.HELLO).encode())
    raw[4] ^= 0x10
    with pytest.raises(FrameError):
        Frame.decode(bytes(raw))


def test_frame_limits():
    with pytest.raises(FrameError):
        Frame(tuple([1] * 33), Cmd.HELLO).encode()
    with pytest.raises(FrameError):
        Frame((1,), Cmd.WRITE, bytes(241)).encode()


def test_identity_32_bytes_roundtrip():
    ident = Identity(type_id=0x0101, serial=0x1122334455667788, power_class=-30,
                     downstream_ports=3, channels=2, model_ref=0x0042, fw_version=(1, 3))
    raw = ident.encode()
    assert len(raw) == 32 and raw[:4] == b"RMAX"
    assert Identity.decode(raw) == ident
    bad = bytearray(raw)
    bad[10] ^= 1
    with pytest.raises(FrameError):
        Identity.decode(bytes(bad))


def test_addresses():
    assert route_from_addr("2.1") == (2, 1)
    assert addr_from_route((2, 1)) == "2.1"
    assert route_from_addr("") == ()
