# Hands-on labs

Small, self-contained exercises that accompany the roadmap
(see `docs/04-practice/20-labs.html` for the full instructions).

| Lab | Folder | Needs | Topic |
|-----|--------|-------|-------|
| 1 | `lab01_signal_packing/` | C99 compiler (gcc/clang/MSVC) **or** Python 3.8+ | Pack/unpack Intel and Motorola signals like AUTOSAR COM |
| 2 | `lab02_cantp/` | Python 3.8+ | ISO 15765-2 segmentation, flow control, reassembly (CanTp) |
| 3 | `lab03_cannm/` | Python 3.8+ | Multi-node CanNm state machine simulator incl. partial networking |
| 4 | `lab04_vcan/` | Python 3.8+, `pip install python-can`; Linux SocketCAN or `--interface virtual` | Live NM monitor on a (virtual) CAN bus |

## Quick start

```bash
# Lab 1 (C)
cd lab01_signal_packing
gcc -std=c99 -Wall -Wextra -o signal_packing signal_packing.c && ./signal_packing
# Lab 1 (Python reference with the same test vectors)
python signal_packing.py

# Lab 2
cd ../lab02_cantp
python cantp_segmentation.py
python cantp_segmentation.py --len 40 --bs 2 --stmin 10
python cantp_segmentation.py --len 300 --fd 64

# Lab 3
cd ../lab03_cannm
python cannm_simulator.py                     # basic: synchronized sleep
python cannm_simulator.py --scenario restart  # NM PDU during Prepare Bus-Sleep
python cannm_simulator.py --scenario rmr      # Repeat Message Request
python cannm_simulator.py --scenario pn       # partial networking filter

# Lab 4 (needs python-can)
cd ../lab04_vcan
python nm_monitor.py --interface virtual --demo
```

The Python labs use only the standard library (except Lab 4).
They are teaching models — simplified on purpose — not production code.
