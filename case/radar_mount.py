"""Screwless holder for the LD2450, on the inside of the rear half's front wall.

The top edge of the board tucks under two fixed tabs; the bottom edge is pushed
past a spring clip, like the screen. Both short ends stay open, because the cable
plugs in through one of them. Run it to check the fit:  python3 radar_mount.py

Sizes in mm, centred on the radar, seen from inside the case: x to the right,
y down, z forward and out of the case. The front of the board is at z = 0.
"""
import sys

import numpy as np
from manifold3d import CrossSection, Manifold

# --- LD2450 board. Length and width are from the seller; MEASURE the thickness ---
LENGTH, WIDTH, BOARD_T = 44.0, 15.0, 1.6

# --- Fit ---
GAP, SLACK, HOOK_OVER, TAB_OVER = 0.3, 0.05, 0.8, 0.8
AIR = 6.2           # space in front of the antenna, half a wavelength at 24 GHz
WINDOW_T = 1.6      # plastic the radar looks through

# --- Spring clip: a thin bar held at both ends, hook in the middle ---
SPAN, BAR_T, HOOK_W = 26.0, 1.2, 7.0
BAR_Z0, BAR_Z1 = -7.5, -1.2
CLIP_X = 14.5       # beside the flat test pads, where no parts are near the edge
TABS_X = (-15.5, 3.0)
X, Y = LENGTH / 2, WIDTH / 2


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def prism(points_yz, x0, x1):
    """Extrudes a (y, z) outline along x."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points_yz, points_yz[1:] + points_yz[:1]))
    m = CrossSection([points_yz if area > 0 else points_yz[::-1]]).extrude(x1 - x0)
    return m.transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]])


def pocket():
    """Space to cut from the front wall so the antenna has clear air."""
    return box(-X + 1.5, X - 1.5, -Y - 2, Y + 2, -0.01, AIR)


def holder(root=0.5, hook=True):
    """Tabs, end stops and clip. root is how far they run into the wall."""
    back = -BOARD_T - SLACK
    m = Manifold()
    for x in TABS_X:      # undersides sloped so they print without support
        m += prism([(-Y - 5, root), (-Y - 2.1, root), (-Y - GAP, -0.1), (-Y - GAP, back), (-Y + TAB_OVER, back - 0.9),
                    (-Y + TAB_OVER, back - 2.1), (-Y - 5, back - 2.1)], x - 3, x + 3)
    for s in (-1, 1):     # end stops, no higher than the board so the plug clears them
        m += box(*sorted((s * (X + GAP), s * (X + GAP + 3))), -2, 2, -BOARD_T, root)
    inner = Y + GAP + 0.1
    m += box(CLIP_X - SPAN / 2 - 1, CLIP_X + SPAN / 2 + 1, inner, inner + BAR_T, BAR_Z0, BAR_Z1)
    for x in (CLIP_X - SPAN / 2 - 3, CLIP_X + SPAN / 2):
        m += box(x, x + 3, Y + GAP, inner + 4, BAR_Z0, root)
    if hook:
        tip = Y - HOOK_OVER
        m += prism([(inner + 0.2, back + 0.2), (Y, back), (tip, back - 0.5), (tip, back - 1.0),
                    (inner, back - 3.4), (inner + 0.2, back - 3.4)], CLIP_X - HOOK_W / 2, CLIP_X + HOOK_W / 2)
    return m


def pieces():
    """The radar as (kind, model). Part positions were read off the seller's photos."""
    b = -BOARD_T
    pins = Manifold()
    for i in range(4):
        for px in (15.8, 18.2):
            pins += box(px - 0.25, px + 0.25, -4.1 + i * 2 - 0.25, -4.1 + i * 2 + 0.25, b - 7, b - 1.9)
    return [("board", box(-X, X, -Y, Y, b, 0)),
            ("plug", box(-X + 0.8, -X + 6.2, -4.9, 4.9, b - 4, b)),
            ("chip", box(-9.5, -5, -4.8, -0.4, b - 0.9, b) + box(4.5, 7.5, 4.2, 7, b - 1.5, b) + box(13.7, 20.6, -4.9, 4.0, b - 2, b)),
            ("pins", pins + box(-12.2, -8.7, 4, 7.2, b - 1.2, b)),
            ("antenna", box(-20, -5, -5.2, 2, 0, 0.05) + box(0.5, 16, -5.7, 7, 0, 0.05))]


def board(grow=0.0):
    """Space the radar needs, with room for all the parts on its back."""
    m = box(-X - grow, X + grow, -Y - grow, Y + grow, -BOARD_T, 0)
    m += box(-13, 21, -Y + 1.0, Y - 0.9, -BOARD_T - 2, -BOARD_T)
    for kind, piece in pieces():
        if kind in ("plug", "chip", "pins"):
            m += piece
    return m


def wall():
    return box(-34, 34, -17, 17, 0, AIR + WINDOW_T) - pocket()


def main():
    ok = True

    def check(text, good, detail=""):
        nonlocal ok
        ok &= bool(good)
        print(("ok    " if good else "FAIL  ") + text, detail)

    full = wall() + holder()
    check("one solid piece", len(full.decompose()) == 1)
    check("radar fits, nominal", (full ^ board()).volume() < 0.01)
    check("radar fits, 0.2 mm bigger each side", (full ^ board(0.2)).volume() < 0.01)
    check("antenna has clear air", (full ^ box(-X + 1.6, X - 1.6, -Y, Y, 0.01, AIR - 0.01)).volume() < 0.01)
    check("cable can plug in at the end", (full ^ box(-X - 12, -X + 1, -5, 5, -BOARD_T - 5, -BOARD_T - 0.05)).volume() < 0.01)
    for name, sign in (("tabs", -1), ("clip", 1)):
        half = box(-40, 40, *sorted((sign * 4, sign * 15)), -20, 9)
        out = (holder() ^ half ^ board().translate([0, 0, -0.8])).volume()
        check(name + " stop it coming out", out > 0.5, "%.1f mm3 overlap" % out)
    # Tilting it in: the hook is left out because it bends away
    rigid, worst = wall() + holder(hook=False), 0
    for deg in range(0, 16, 1):
        best = 1e9
        for dy in np.arange(-0.3, 1.0, 0.1):
            for dz in np.arange(0, 2.0, 0.1):
                b = tilted(board(), deg).translate([0, dy, -dz])
                best = min(best, (rigid ^ b).volume())
                if best < 0.01: break
            if best < 0.01: break
        worst = max(worst, best)
    check("can be tilted in under the tabs", worst < 0.05, "worst overlap %.2f mm3" % worst)
    strain = 12 * BAR_T * HOOK_OVER / SPAN ** 2
    force = 192 * 2000 * (BAR_Z1 - BAR_Z0) * BAR_T ** 3 / 12 * HOOK_OVER / SPAN ** 3
    check("clip bending within PETG's limit", strain < 0.02, "%.1f%% strain, about %.0f N to open" % (strain * 100, force))
    return 0 if ok else 1


def tilted(m, deg):
    """Turns the radar around its top edge, with the bottom edge out into the case."""
    return m.translate([0, Y, 0]).rotate([-deg, 0, 0]).translate([0, -Y, 0])


if __name__ == "__main__":
    sys.exit(main())
