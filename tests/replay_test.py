"""Replay test: run the bot's real vision code on saved game screenshots, no game needed.

Usage:  python tests\\replay_test.py
Each picture in tests/shots/ has an entry in tests/shots/expect.json saying what the bot
should see in it. Add new pictures (for example from debug_shots/) with their expected result
to catch a fix that breaks something that used to work.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.argv = [sys.argv[0]]

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import ether_macro as m  # noqa: E402

# Same regions and thresholds the farm loop uses (see _auto_farm_worker_inner)
INV_HDR_ROI = (560, 120, 900, 240)
INV_ITEMS_ROI = (630, 230, 1410, 880)
GOLD_THRESH = 0.85
INV_THRESH = 0.8


def load(path):
    return cv2.cvtColor(np.array(Image.open(path).convert("RGB")), cv2.COLOR_RGB2BGR)


def check(name, exp):
    f = load(os.path.join(HERE, "shots", name))
    v = m.FarmVision(m.TEMPLATES_DIR, f.shape[1], f.shape[0], aspect_mode=exp.get("aspect", "16:9"))
    got = {}
    fails = []

    if "map" in exp:
        got["map"] = bool(v.is_pause_map_visible(f))
        if got["map"] != exp["map"]:
            fails.append(f"map: expected {exp['map']}, got {got['map']}")

    if "inventory" in exp:
        c = v.match(f, "inv_header", INV_HDR_ROI, threshold=0.0).confidence
        got["inventory"] = round(c, 2)
        if (c >= INV_THRESH) != exp["inventory"]:
            fails.append(f"inventory: expected {exp['inventory']}, conf {c:.2f}")

    if "gold" in exp:
        g = v.match(f, "ore_gold", INV_ITEMS_ROI, threshold=0.0)
        found = g.confidence >= GOLD_THRESH
        got["gold"] = (round(g.confidence, 2), g.center_x, g.center_y)
        if found != bool(exp["gold"]):
            fails.append(f"gold: expected {'found' if exp['gold'] else 'none'}, best {g.confidence:.2f} at {g.center_x},{g.center_y}")
        elif found and isinstance(exp["gold"], list):
            ex, ey = exp["gold"]
            if abs(g.center_x - ex) > 40 or abs(g.center_y - ey) > 40:
                fails.append(f"gold: found at {g.center_x},{g.center_y}, expected near {ex},{ey}")
    return got, fails


def main():
    with open(os.path.join(HERE, "shots", "expect.json"), encoding="utf-8") as fh:
        cases = json.load(fh)
    bad = 0
    for name, exp in cases.items():
        try:
            got, fails = check(name, exp)
        except Exception as e:  # missing picture, broken template...
            got, fails = {}, [f"error: {e}"]
        status = "PASS" if not fails else "FAIL"
        bad += bool(fails)
        print(f"{status}  {name}  {got}")
        for f in fails:
            print(f"      - {f}")
    print(f"\n{len(cases) - bad}/{len(cases)} passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
