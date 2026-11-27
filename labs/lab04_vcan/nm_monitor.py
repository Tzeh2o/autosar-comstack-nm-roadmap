"""Lab 4 - Live NM monitor for a real or virtual CAN bus (requires python-can).

Install:   pip install python-can
Linux virtual bus (SocketCAN):
    sudo modprobe vcan
    sudo ip link add dev vcan0 type vcan
    sudo ip link set up vcan0
Run:
    python nm_monitor.py --interface socketcan --channel vcan0
    python nm_monitor.py --interface virtual --demo      # no hardware, no Linux needed

In another terminal you can inject NM PDUs with can-utils, e.g.
    cansend vcan0 512#1210000000000000       (node 0x12, Active Wake-up bit)

The monitor decodes every NM PDU in the NM range, tracks each node's last
NM PDU and estimates the cluster state the way a CanNm node would see it.
"""
import argparse
import threading
import time

try:
    import can
except ImportError:  # pragma: no cover - friendly message for learners
    raise SystemExit("python-can is not installed. Run:  pip install python-can")

CBV_BITS = {0x01: "RMR", 0x08: "CSR", 0x10: "AW", 0x40: "PNI"}


def decode_cbv(cbv: int) -> str:
    names = [name for bit, name in CBV_BITS.items() if cbv & bit]
    return "|".join(names) if names else "-"


def demo_sender(interface: str, channel: str) -> None:
    """Pretend to be node 0x12: wake actively, send NM PDUs for 2 s, then go quiet."""
    bus = can.Bus(interface=interface, channel=channel)
    try:
        time.sleep(0.2)
        for _ in range(3):                                   # immediate transmissions
            bus.send(can.Message(arbitration_id=0x512, data=[0x12, 0x10, 0, 0, 0, 0, 0, 0], is_extended_id=False))
            time.sleep(0.02)
        for _ in range(4):                                   # normal cycle
            time.sleep(0.5)
            bus.send(can.Message(arbitration_id=0x512, data=[0x12, 0x00, 0, 0, 0, 0, 0, 0], is_extended_id=False))
    finally:
        bus.shutdown()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interface", default="socketcan", help="python-can interface (socketcan, pcan, vector, kvaser, virtual…)")
    ap.add_argument("--channel", default="vcan0")
    ap.add_argument("--nm-base", type=lambda x: int(x, 0), default=0x500)
    ap.add_argument("--nm-mask", type=lambda x: int(x, 0), default=0x780, help="ID mask selecting the NM range")
    ap.add_argument("--nm-timeout", type=float, default=2.0, help="NM-Timeout in seconds")
    ap.add_argument("--wait-bus-sleep", type=float, default=1.5, help="WaitBusSleepTime in seconds")
    ap.add_argument("--demo", action="store_true", help="start a simulated sender on the same (virtual) channel")
    ap.add_argument("--duration", type=float, default=0.0, help="stop after N seconds (0 = run until Ctrl+C)")
    args = ap.parse_args()

    bus = can.Bus(interface=args.interface, channel=args.channel)
    if args.demo:
        threading.Thread(target=demo_sender, args=(args.interface, args.channel), daemon=True).start()
        if not args.duration:
            args.duration = 7.0

    start = time.monotonic()
    last_nm = None
    nodes = {}
    state = "BUS_SLEEP"
    print(f"Listening on {args.interface}:{args.channel}, NM range base 0x{args.nm_base:03X} mask 0x{args.nm_mask:03X}")
    try:
        while not args.duration or time.monotonic() - start < args.duration:
            msg = bus.recv(timeout=0.05)
            now = time.monotonic() - start
            if msg is not None and (msg.arbitration_id & args.nm_mask) == args.nm_base and len(msg.data) >= 2:
                node, cbv = msg.data[0], msg.data[1]
                nodes[node] = now
                last_nm = now
                print(f"{now:8.3f}s  NM 0x{msg.arbitration_id:03X}  node 0x{node:02X}  CBV 0x{cbv:02X} [{decode_cbv(cbv)}]  "
                      f"user data {bytes(msg.data[2:]).hex(' ').upper()}")
                if state != "NETWORK_MODE":
                    state = "NETWORK_MODE"
                    print(f"{now:8.3f}s  >>> cluster state: {state}")
            if last_nm is not None:
                silence = now - last_nm
                new = state
                if silence >= args.nm_timeout + args.wait_bus_sleep:
                    new = "BUS_SLEEP"
                elif silence >= args.nm_timeout:
                    new = "PREPARE_BUS_SLEEP"
                if new != state:
                    state = new
                    print(f"{now:8.3f}s  >>> cluster state: {state}  (silence {silence:.2f} s)")
    except KeyboardInterrupt:
        pass
    finally:
        bus.shutdown()
    print("\nNodes seen (last NM PDU):", ", ".join(f"0x{n:02X}@{t:.2f}s" for n, t in sorted(nodes.items())) or "none")


if __name__ == "__main__":
    main()
