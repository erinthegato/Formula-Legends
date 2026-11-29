#!/usr/bin/env python3
"""Give radio lines recorded only on the 2016 radio the other eras' radios.

  python3 tools/radio/derive_eras.py DATA/sfx [--all]

Endurance Motor Racing 2.0's engineer takes (results, retirements, the weather, the pit plans...) exist
only as radio_16_<line>.raw: the clean take through the 2016 radio. The engineer is the same in every
era; only the radio changes. This takes each such clip, cuts off the 2016 radio's double beep (always
the first 0.17 s) and its tail of silence, and runs the voice through the 1980, 2010 and 2025 radios
of make_radio.py, writing radio_80_ / radio_10_ / radio_25_<line>.raw. The 2016 band (200-5200 Hz) is
wider than the 1980 and 2010 radios', so those come out as if recorded on them; the 2025 radio is a
touch narrower than a fresh take would be.
Lines that already have an era's clip are left alone (--all: rebuild them too).
"""
import os, sys, struct
import numpy as np
from scipy.signal import resample_poly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sfx"))
import make_radio as MR
from adpcm import ulaw

BEEP_S, TAIL_S = 0.17, 0.05


def read_ulaw(path):
    b = open(path, "rb").read()
    assert b[:4] == b"ULW1", path
    rate, n = struct.unpack("<II", b[4:12])
    code = np.frombuffer(b[12:12 + n], np.uint8).astype(np.int32)
    # G.711 mu-law decode
    code = ~code & 0xFF
    sign, exp, mant = code & 0x80, (code >> 4) & 7, code & 0x0F
    mag = (((mant << 3) + 0x84) << exp) - 0x84
    x = np.where(sign != 0, -mag, mag).astype(np.float32) / 32768.0
    return x, rate


def main():
    out = sys.argv[1]
    rebuild = "--all" in sys.argv
    lines = sorted(f[len("radio_16_"):-4] for f in os.listdir(out) if f.startswith("radio_16_") and f.endswith(".raw"))
    made = 0
    for line in lines:
        want = [tag for tag in ("80", "10", "25") if rebuild or not os.path.exists(os.path.join(out, f"radio_{tag}_{line}.raw"))]
        if not want: continue
        x, rate = read_ulaw(os.path.join(out, f"radio_16_{line}.raw"))
        x = x[int(BEEP_S * rate):len(x) - int(TAIL_S * rate)]          # the voice alone
        x = resample_poly(x, MR.SR, rate).astype(np.float32)               # back to the radios' 22050 Hz
        x = x / max(1e-6, np.max(np.abs(x))) * 0.7
        for tag in want:
            rng = np.random.default_rng(len(tag) * 7 + int(tag) + len(line))
            y = MR.ERAS[tag](x.copy(), rng)
            y = resample_poly(y, 1, 2)
            y = y / max(1e-6, np.max(np.abs(y))) * 0.82
            with open(os.path.join(out, f"radio_{tag}_{line}.raw"), "wb") as f:
                f.write(ulaw((np.clip(y, -1, 1) * 32767).astype("<i2"), MR.SR // 2))
            made += 1
    print(f"{made} clips made from the 2016 radio's lines")


if __name__ == "__main__":
    main()
