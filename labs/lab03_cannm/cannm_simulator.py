"""Lab 3 - CanNm state machine simulator (several nodes on one virtual CAN bus).

Run:
    python cannm_simulator.py                    # scenario "basic"
    python cannm_simulator.py --scenario restart  # NM PDU during Prepare Bus-Sleep
    python cannm_simulator.py --scenario rmr      # Repeat Message Request bit
    python cannm_simulator.py --scenario pn       # partial networking filter
    python cannm_simulator.py --list-pdus         # also print every NM PDU

Model (simplified from AUTOSAR SWS CanNm):
  * States: BUS_SLEEP, REPEAT_MESSAGE, NORMAL_OPERATION, READY_SLEEP, PREPARE_BUS_SLEEP
  * NM-Timeout restarted on every NM PDU sent or received while in Network Mode
  * Repeat Message Time, Wait Bus-Sleep Time, cycle time + node offset,
    immediate transmissions after an active wake-up, passive mode,
    Repeat Message Request bit, Active Wake-up bit, PN filtering (PNI bit + mask)
  * In BUS_SLEEP a received NM PDU only raises "NetworkStartIndication";
    the simulated ComM then calls passive_startup() (auto_passive=True).
Time advances in 10 ms ticks (the CanNm_MainFunction period).
"""
import argparse

TICK = 10  # ms
BSM, RMS, NOS, RSS, PBSM = "BUS_SLEEP", "REPEAT_MESSAGE", "NORMAL_OPERATION", "READY_SLEEP", "PREPARE_BUS_SLEEP"
SYMBOL = {BSM: ".", RMS: "R", NOS: "N", RSS: "r", PBSM: "P"}
CBV_RMR, CBV_AW, CBV_PNI = 0x01, 0x10, 0x40


class NmPdu:
    def __init__(self, node_id, cbv, pn_info=0):
        self.node_id, self.cbv, self.pn_info = node_id, cbv, pn_info

    def data(self):
        return bytes([self.node_id, self.cbv, self.pn_info & 0xFF, (self.pn_info >> 8) & 0xFF, 0, 0, 0, 0])


class CanNmNode:
    def __init__(self, name, node_id, cycle=500, timeout=2000, repeat=1500, wait_bus_sleep=1500,
                 offset=0, immediate_n=0, immediate_cycle=20, passive=False,
                 pn_mask=None, auto_passive=True):
        self.name, self.node_id = name, node_id
        self.cycle, self.timeout, self.repeat, self.wait_bs = cycle, timeout, repeat, wait_bus_sleep
        self.offset, self.immediate_n, self.immediate_cycle = offset, immediate_n, immediate_cycle
        self.passive, self.pn_mask, self.auto_passive = passive, pn_mask, auto_passive
        self.state = BSM
        self.requested = False
        self.pn_request = 0              # PNC bits this node requests (sent in its NM PDUs)
        self.active_wakeup = False
        self.rmr_pending = False         # send Repeat Message Request bit in next PDUs
        self.nm_timer = self.repeat_timer = self.wbs_timer = 0
        self.msg_timer = None
        self.immediate_left = 0
        self.just_entered = False        # entered via API before this tick: don't age timers yet
        self.log = []                    # (time, text)

    # ---- helpers -------------------------------------------------------
    def _enter(self, now, new, why):
        if new != self.state:
            self.log.append((now, f"{self.state:>17} -> {new:<17} ({why})"))
        self.state = new

    def _enter_network_mode(self, now, why, active):
        self._enter(now, RMS, why)
        self.just_entered = True
        self.nm_timer = self.timeout
        self.repeat_timer = self.repeat
        self.active_wakeup = active
        if active and self.immediate_n:
            self.immediate_left = self.immediate_n
            self.msg_timer = 0
        else:
            self.immediate_left = 0
            self.msg_timer = self.offset

    def _accepts(self, pdu):
        """PN filter: ignore PDUs that carry PN info without a relevant PNC bit."""
        if self.pn_mask is None or not (pdu.cbv & CBV_PNI):
            return True
        return (pdu.pn_info & self.pn_mask) != 0

    # ---- API (as called by ComM / Nm) ---------------------------------
    def network_request(self, now):
        self.requested = True
        if self.state in (BSM, PBSM):
            self._enter_network_mode(now, "NetworkRequest", active=True)
        elif self.state == RSS:
            self._enter(now, NOS, "NetworkRequest")
            self.msg_timer = 0

    def network_release(self, now):
        self.requested = False
        if self.state == NOS:
            self._enter(now, RSS, "NetworkRelease")

    def passive_startup(self, now):
        if self.state in (BSM, PBSM):
            self._enter_network_mode(now, "PassiveStartUp", active=False)

    def repeat_message_request(self, now):
        if self.state in (NOS, RSS):
            self.rmr_pending = True
            self._enter_network_mode(now, "RepeatMessageRequest (API)", active=False)

    # ---- bus side --------------------------------------------------------
    def rx(self, now, pdu):
        if not self._accepts(pdu):
            return
        if self.state == BSM:
            self.log.append((now, f"NetworkStartIndication (NM PDU from 0x{pdu.node_id:02X})"))
            if self.auto_passive:
                self.passive_startup(now)
                self.just_entered = False                  # rx happens after this tick
            return
        if self.state == PBSM:
            self._enter_network_mode(now, f"NM PDU from 0x{pdu.node_id:02X} in PBSM", active=False)
            self.just_entered = False
            return
        self.nm_timer = self.timeout                       # Network Mode: restart NM-Timeout
        if pdu.cbv & CBV_RMR and self.state in (NOS, RSS):
            self._enter_network_mode(now, f"RMR bit from 0x{pdu.node_id:02X}", active=False)
            self.just_entered = False

    def tick(self, now):
        """Advance timers by one main-function period; return NM PDUs to transmit."""
        out = []
        fresh, self.just_entered = self.just_entered, False
        if fresh:
            pass                                           # timers start counting next tick
        elif self.state in (RMS, NOS, RSS):
            self.nm_timer -= TICK
            if self.nm_timer <= 0:
                if self.state == RSS:
                    self._enter(now, PBSM, "NM-Timeout expired")
                    self.wbs_timer = self.wait_bs
                    return out
                self.nm_timer = self.timeout              # RMS/NOS: restart (and report)
        if self.state == RMS and not fresh:
            self.repeat_timer -= TICK
            if self.repeat_timer <= 0:
                self.rmr_pending = False
                if self.requested:
                    self._enter(now, NOS, "RepeatMessageTime over, requested")
                else:
                    self._enter(now, RSS, "RepeatMessageTime over, released")
        elif self.state == PBSM:
            self.wbs_timer -= TICK
            if self.wbs_timer <= 0:
                self._enter(now, BSM, "WaitBusSleepTime over")
                self.requested = False
            return out
        if self.state in (RMS, NOS) and not self.passive:
            if not fresh:
                self.msg_timer -= TICK
            if self.msg_timer <= 0:
                cbv = (CBV_AW if self.active_wakeup else 0) | (CBV_RMR if self.rmr_pending else 0)
                if self.pn_request:
                    cbv |= CBV_PNI
                out.append(NmPdu(self.node_id, cbv, self.pn_request))
                self.nm_timer = self.timeout              # Tx confirmation restarts NM-Timeout
                if self.immediate_left > 1:
                    self.immediate_left -= 1
                    self.msg_timer = self.immediate_cycle
                else:
                    self.immediate_left = 0
                    self.msg_timer = self.cycle
        return out


def run(nodes, events, duration_ms, list_pdus=False):
    timeline = {n.name: [] for n in nodes}
    events = sorted(events, key=lambda e: e[0])
    last_nm = None
    for now in range(0, duration_ms + 1, TICK):
        while events and events[0][0] <= now:
            _, node, action = events.pop(0)
            action(node, now)
        sent = []
        for n in nodes:
            for pdu in n.tick(now):
                sent.append((n, pdu))
        for sender, pdu in sent:
            last_nm = now
            if list_pdus:
                print(f"{now / 1000:7.2f}s  NM PDU 0x{0x500 + pdu.node_id:03X}  {pdu.data().hex(' ').upper()}  ({sender.name})")
            for n in nodes:
                if n is not sender:
                    n.rx(now, pdu)
        if now % 100 == 0:
            for n in nodes:
                timeline[n.name].append(SYMBOL[n.state])
    return timeline, last_nm


def report(nodes, timeline, last_nm, duration_ms):
    print("\nState transitions")
    print("-" * 78)
    entries = sorted((t, k, i, n.name, text) for k, n in enumerate(nodes) for i, (t, text) in enumerate(n.log))
    for t, _, _, name, text in entries:
        print(f"{t / 1000:7.2f}s  {name:<8} {text}")
    print("\nTimeline (one character = 100 ms)   . Bus-Sleep  R Repeat Msg  N Normal  r Ready Sleep  P Prepare Bus-Sleep")
    secs = duration_ms // 1000
    print("time [s]  " + "".join(f"{s:<10}" for s in range(secs + 1)))
    for n in nodes:
        print(f"{n.name:<9} " + "".join(timeline[n.name]))
    if last_nm is not None:
        print(f"\nLast NM PDU on the bus at {last_nm / 1000:.2f} s")


def scenario(name):
    a = CanNmNode("A(0x12)", 0x12, offset=0, immediate_n=3)
    b = CanNmNode("B(0x0A)", 0x0A, offset=250)
    c = CanNmNode("C(0x21)", 0x21, passive=True)
    if name == "basic":
        doc = ("A wakes actively at 0 s and releases at 1.6 s; B is woken passively, requests at 0.3 s "
               "and releases at 2.5 s; C is a passive node. Expect PBSM 2.0 s after the last NM PDU "
               "and Bus-Sleep 1.5 s later - for all nodes at the same time.")
        ev = [(0, a, CanNmNode.network_request), (300, b, CanNmNode.network_request),
              (1600, a, CanNmNode.network_release), (2500, b, CanNmNode.network_release)]
        return doc, [a, b, c], ev, 7000
    if name == "restart":
        doc = ("Like 'basic', but node C gets a local request at 4.8 s while everybody is in Prepare "
               "Bus-Sleep: the network restarts (Repeat Message) and sleeps again later.")
        ev = [(0, a, CanNmNode.network_request), (300, b, CanNmNode.network_request),
              (1600, a, CanNmNode.network_release), (2500, b, CanNmNode.network_release),
              (4800, c, CanNmNode.network_request), (5500, c, CanNmNode.network_release)]
        c.passive = False
        return doc, [a, b, c], ev, 11000
    if name == "rmr":
        doc = ("A and B are in Normal Operation / Ready Sleep. At 3.0 s B calls RepeatMessageRequest: "
               "its next NM PDU carries the RMR bit and all nodes re-enter Repeat Message State.")
        ev = [(0, a, CanNmNode.network_request), (300, b, CanNmNode.network_request),
              (2000, a, CanNmNode.network_release), (3000, b, CanNmNode.repeat_message_request),
              (5000, b, CanNmNode.network_release)]
        return doc, [a, b, c], ev, 10000
    if name == "pn":
        doc = ("Partial networking: G requests PNC 18 (bit 2 of PN byte 0). D's PN mask contains PNC 18, "
               "E's mask only PNC 20 (bit 4). E ignores all NM PDUs and stays asleep.")
        g = CanNmNode("G(0x01)", 0x01, immediate_n=3)
        d = CanNmNode("D(0x30)", 0x30, offset=100, passive=True, pn_mask=0x04)
        e = CanNmNode("E(0x31)", 0x31, offset=200, passive=True, pn_mask=0x10)
        g.pn_request = 0x04
        ev = [(0, g, CanNmNode.network_request), (2000, g, CanNmNode.network_release)]
        return doc, [g, d, e], ev, 7000
    raise SystemExit(f"unknown scenario {name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenario", default="basic", choices=["basic", "restart", "rmr", "pn"])
    ap.add_argument("--list-pdus", action="store_true", help="print every NM PDU")
    args = ap.parse_args()
    doc, nodes, events, duration = scenario(args.scenario)
    print(f"Scenario '{args.scenario}': {doc}")
    print("Timers: cycle 500 ms, NM-Timeout 2000 ms, RepeatMessage 1500 ms, WaitBusSleep 1500 ms\n")
    timeline, last_nm = run(nodes, events, duration, args.list_pdus)
    report(nodes, timeline, last_nm, duration)
    print("\nExercises: change one node's NM-Timeout to 1500 ms and observe the asynchronous shutdown;"
          "\n           add bus-load reduction; add remote sleep indication; add an NM coordinator.")


if __name__ == "__main__":
    main()
