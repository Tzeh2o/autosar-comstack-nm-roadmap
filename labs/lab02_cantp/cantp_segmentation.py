"""Lab 2 - ISO 15765-2 (CanTp) segmentation, flow control and reassembly.

Run:
    python cantp_segmentation.py                 # VIN example + self tests
    python cantp_segmentation.py --len 40 --bs 2 --stmin 10
    python cantp_segmentation.py --len 300 --fd 64

What it shows
  * Single Frame / First Frame / Consecutive Frame / Flow Control encoding
  * CAN FD escape sequences (SF > 7 bytes, FF > 4095 bytes)
  * A simulated trace with block size (BS) and STmin handled by the receiver
  * Reassembly with sequence-number checking

This is a teaching model of what CanTp does - not a full implementation
(no N_xx timers, no WAIT frames, normal addressing only).
"""
import argparse

FD_LENGTHS = [8, 12, 16, 20, 24, 32, 48, 64]


def frame_len(n: int, fd: bool) -> int:
    """Smallest valid CAN(FD) payload length >= n."""
    if not fd:
        return 8
    return next(length for length in FD_LENGTHS if length >= n)


def pad(frame: bytes, fd: bool, padding: int) -> bytes:
    return frame + bytes([padding]) * (frame_len(len(frame), fd) - len(frame))


def segment(payload: bytes, dl: int = 8, padding: int = 0x55) -> list:
    """Split an N-SDU into N-PDUs. dl = max CAN data length (8 classic, up to 64 FD)."""
    fd = dl > 8
    n = len(payload)
    if n <= 7:                                     # normal Single Frame
        return [pad(bytes([n]) + payload, fd, padding)]
    if fd and n <= dl - 2:                         # CAN FD Single Frame with escape
        return [pad(bytes([0x00, n]) + payload, fd, padding)]
    frames = []
    if n <= 4095:                                  # First Frame, 12-bit length
        head = bytes([0x10 | (n >> 8), n & 0xFF])
    else:                                          # First Frame escape, 32-bit length
        head = bytes([0x10, 0x00]) + n.to_bytes(4, "big")
    first = dl - len(head)
    frames.append(head + payload[:first])
    pos, sn = first, 1
    while pos < n:
        chunk = payload[pos:pos + dl - 1]
        frames.append(pad(bytes([0x20 | sn]) + chunk, fd, padding))
        pos += len(chunk)
        sn = (sn + 1) & 0x0F
    return frames


def flow_control(fs: int = 0, bs: int = 0, stmin_ms: int = 0, padding: int = 0x55) -> bytes:
    """FS: 0 = ContinueToSend, 1 = Wait, 2 = Overflow."""
    return pad(bytes([0x30 | fs, bs, stmin_ms]), False, padding)


def reassemble(frames: list) -> bytes:
    pci = frames[0][0] >> 4
    if pci == 0:                                   # Single Frame
        n = frames[0][0] & 0x0F
        if n == 0:                                 # escape SF
            n = frames[0][1]
            return bytes(frames[0][2:2 + n])
        return bytes(frames[0][1:1 + n])
    if pci != 1:
        raise ValueError("first frame must be SF or FF")
    n = ((frames[0][0] & 0x0F) << 8) | frames[0][1]
    data = bytearray(frames[0][2:])
    if n == 0:                                     # FF escape
        n = int.from_bytes(frames[0][2:6], "big")
        data = bytearray(frames[0][6:])
    expected_sn = 1
    for f in frames[1:]:
        if f[0] >> 4 != 2:
            raise ValueError("expected Consecutive Frame")
        if f[0] & 0x0F != expected_sn:
            raise ValueError(f"wrong sequence number {f[0] & 0x0F}, expected {expected_sn}")
        data += f[1:]
        expected_sn = (expected_sn + 1) & 0x0F
    return bytes(data[:n])


def describe(frame: bytes) -> str:
    t = frame[0] >> 4
    if t == 0:
        n = frame[0] & 0x0F or frame[1]
        return f"SF  len={n}"
    if t == 1:
        n = ((frame[0] & 0x0F) << 8) | frame[1]
        if n == 0:
            n = int.from_bytes(frame[2:6], "big")
        return f"FF  total len={n}"
    if t == 2:
        return f"CF  SN={frame[0] & 0x0F}"
    if t == 3:
        fs = ["CTS", "WAIT", "OVFLW"][frame[0] & 0x0F] if (frame[0] & 0x0F) < 3 else "?"
        return f"FC  {fs} BS={frame[1]} STmin={frame[2]}ms"
    return "??"


def simulate(payload: bytes, dl: int, bs: int, stmin: int, tx_id: int = 0x7E8, fc_id: int = 0x7E0) -> list:
    """Print a trace as a bus analyzer would show it. Returns the data frames."""
    frames = segment(payload, dl)
    t = 0.0
    print(f"{'time':>8}  {'ID':>5}  data")

    def show(can_id: int, f: bytes) -> None:
        print(f"{t:8.3f}  0x{can_id:03X}  {f.hex(' ').upper():<26}  {describe(f)}")

    show(tx_id, frames[0])
    if len(frames) == 1:
        return frames
    block = 0
    t += 0.002
    show(fc_id, flow_control(0, bs, stmin))       # receiver answers the FF
    for f in frames[1:]:
        t += max(stmin, 1) / 1000.0
        show(tx_id, f)
        block += 1
        if bs and block == bs and f is not frames[-1]:
            block = 0
            t += 0.002
            show(fc_id, flow_control(0, bs, stmin))
    return frames


def self_test() -> None:
    vin_response = bytes([0x62, 0xF1, 0x90]) + b"WVWZZZ1JZ3W123456"
    frames = segment(vin_response)
    expected = [
        "10 14 62 F1 90 57 56 57",
        "21 5A 5A 5A 31 4A 5A 33",
        "22 57 31 32 33 34 35 36",
    ]
    got = [f.hex(" ").upper() for f in frames]
    assert got == expected, got
    assert reassemble(frames) == vin_response
    for n in (1, 7, 8, 62, 63, 100, 4095, 4096, 5000):
        data = bytes(i & 0xFF for i in range(n))
        for dl in (8, 64):
            assert reassemble(segment(data, dl)) == data, (n, dl)
    assert segment(bytes(10), 64)[0][:2] == bytes([0x00, 10])          # FD SF escape
    assert segment(bytes(5000), 64)[0][:6] == bytes([0x10, 0, 0, 0, 0x13, 0x88])  # FF escape
    print("self test: ALL PASSED (VIN trace, round trips classic + FD, escapes)\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--len", type=int, help="payload length to simulate (default: VIN example)")
    ap.add_argument("--fd", type=int, default=8, help="max CAN data length: 8 (classic) or 12..64 (FD)")
    ap.add_argument("--bs", type=int, default=0, help="block size the receiver sends in FC (0 = no further FC)")
    ap.add_argument("--stmin", type=int, default=0, help="STmin in ms the receiver requests")
    args = ap.parse_args()

    self_test()
    if args.len is None:
        payload = bytes([0x62, 0xF1, 0x90]) + b"WVWZZZ1JZ3W123456"
        print("ReadDataByIdentifier(VIN) positive response, 20 bytes:")
    else:
        payload = bytes(i & 0xFF for i in range(args.len))
        print(f"{args.len}-byte payload, DL={args.fd}, BS={args.bs}, STmin={args.stmin} ms:")
    frames = simulate(payload, args.fd, args.bs, args.stmin)
    assert reassemble(frames) == payload
    print(f"\nreassembled {len(payload)} bytes from {len(frames)} frame(s) - OK")
    print("\nExercises: (1) add FC.WAIT handling, (2) add N_Cr timeout detection,"
          "\n           (3) support extended addressing (target address in byte 0).")


if __name__ == "__main__":
    main()
