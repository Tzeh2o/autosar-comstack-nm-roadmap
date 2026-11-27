"""Lab 1 - Python reference for signal packing (same test vectors as signal_packing.c).

Run:  python signal_packing.py

Bit numbering (DBC convention): position = byte * 8 + bit, bit 0 = LSB.
Intel:    start bit = LSB, next bits at higher positions.
Motorola: start bit = MSB, next bits go down inside the byte, then bit 7 of the next byte.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    name: str
    start: int
    length: int
    motorola: bool = False
    signed: bool = False
    factor: float = 1.0
    offset: float = 0.0


def _get_bit(data: bytearray, pos: int) -> int:
    return (data[pos >> 3] >> (pos & 7)) & 1


def _set_bit(data: bytearray, pos: int, value: int) -> None:
    mask = 1 << (pos & 7)
    if value:
        data[pos >> 3] |= mask
    else:
        data[pos >> 3] &= ~mask & 0xFF


def _motorola_next(pos: int) -> int:
    return pos + 15 if (pos & 7) == 0 else pos - 1


def unpack(data: bytearray, s: Signal) -> int:
    raw = 0
    if not s.motorola:
        for i in range(s.length):
            raw |= _get_bit(data, s.start + i) << i
    else:
        pos = s.start
        for _ in range(s.length):
            raw = (raw << 1) | _get_bit(data, pos)
            pos = _motorola_next(pos)
    return raw


def pack(data: bytearray, s: Signal, raw: int) -> None:
    raw &= (1 << s.length) - 1
    if not s.motorola:
        for i in range(s.length):
            _set_bit(data, s.start + i, (raw >> i) & 1)
    else:
        pos = s.start
        for i in range(s.length - 1, -1, -1):
            _set_bit(data, pos, (raw >> i) & 1)
            pos = _motorola_next(pos)


def to_physical(s: Signal, raw: int) -> float:
    if s.signed and raw & (1 << (s.length - 1)):
        raw -= 1 << s.length
    return raw * s.factor + s.offset


def main() -> int:
    gear = Signal("Gear", 0, 4)
    gear_ub = Signal("Gear_UB", 7, 1)
    eng_speed = Signal("EngSpeed", 8, 16, factor=0.25)
    torque = Signal("Torque", 27, 12, motorola=True, factor=0.5, offset=-500)
    coolant = Signal("CoolantTemp", 40, 8, offset=-40)
    counter = Signal("AliveCnt", 56, 4)
    accel = Signal("LongAccel", 0, 12, signed=True, factor=0.01)

    pdu = bytearray(8)
    for sig, raw in [(gear, 5), (gear_ub, 1), (eng_speed, 0x1234), (torque, 0xABC), (coolant, 0x7B), (counter, 3)]:
        pack(pdu, sig, raw)

    expected = bytes([0x85, 0x34, 0x12, 0x0A, 0xBC, 0x7B, 0x00, 0x03])
    failures = 0
    print("Packed I-PDU :", pdu.hex(" ").upper())
    print("Expected     :", expected.hex(" ").upper())
    failures += pdu != expected

    for sig, exp in [(gear, 5), (gear_ub, 1), (eng_speed, 0x1234), (torque, 0xABC), (coolant, 0x7B), (counter, 3)]:
        got = unpack(pdu, sig)
        ok = got == exp
        failures += not ok
        print(f"  {sig.name:<12} raw=0x{got:X}  phys={to_physical(sig, got):g}  {'PASS' if ok else 'FAIL'}")

    pdu2 = bytearray(2)
    pack(pdu2, accel, -100)
    got = unpack(pdu2, accel)
    ok = got == 0xF9C and abs(to_physical(accel, got) + 1.0) < 1e-9
    failures += not ok
    print(f"  {accel.name:<12} bytes={pdu2.hex(' ').upper()} raw=0x{got:X} phys={to_physical(accel, got):.2f}  {'PASS' if ok else 'FAIL'}")

    print("ALL TESTS PASSED" if failures == 0 else f"{failures} TEST(S) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
