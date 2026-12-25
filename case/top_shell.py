"""Top shell of the handheld tracker. The screen snaps in without screws.

Needs: pip install numpy manifold3d
Run:   python3 top_shell.py      (writes the STL files and checks the fit)

All sizes in mm. The shell is modelled as printed: outer face down at z = 0.
x runs along the screen module from its plain end (0) to its pin end (86),
y across it (centre 0), z from the outer face into the case.
"""
import math
import os
import struct
import sys
from dataclasses import dataclass

import numpy as np
from manifold3d import CrossSection, Manifold

@dataclass
class Module:
    """Screen module sizes. Measure yours and adjust."""
    length: float    # circuit board
    width: float
    glass_x0: float  # start and end of the glass, from the plain end of the board
    glass_x1: float
    glass_w: float
    glass_t: float   # height of the glass above the board
    view_x0: float   # visible picture
    view_x1: float
    view_w: float
    clip_x: float    # clip position, clear of the SD card slot
    sd: tuple        # SD card slot start and end
    smd: float       # height of parts on the back
    board_t: float = 1.6


MODULES = {
    # From LCDWiki's MSP2807, MSP3217 and MSP3520 drawings. The 3.2" drawing is for
    # the version without touch (2.9 mm); 4.0 is an estimate for the one with touch.
    "2.8": Module(86.0, 50.0, 6.4, 75.6, 50.0, 4.0, 9.3, 66.9, 43.2, 64.0, (24.5, 54.5), 2.2),
    "3.2": Module(89.3, 55.04, 5.8, 83.5, 55.04, 4.0, 9.3, 74.1, 48.6, 67.0, (27.5, 58.0), 3.0),
    "3.5": Module(98.0, 56.34, 6.54, 91.5, 55.5, 4.2, 9.95, 83.39, 48.96, 72.0, (17.0, 47.5), 3.0),
}

# --- Fit ---
GAP = 0.3          # clearance around the board, each side
HOOK_SLACK = 0.05  # gap between the hooks and the back of the board
HOOK_OVER = 0.9    # how far the snap hooks reach over the board

# --- Shell ---
FACE, WALL, HEIGHT = 2.0, 3.0, 18.0
X0 = -2.5                # inside starts this far before the board
CORNER = 5.0

# --- Spring clips: a thin bar held at both ends, with the hook in the middle ---
CLIP_SPAN, CLIP_T, CLIP_Z0, CLIP_Z1, HOOK_W = 32.0, 1.2, 3.6, 11.4, 8.0


def x_end(m):    # inside end of the shell
    return m.length + 3.0


def y_half(m):   # half the inside width
    return m.width / 2 + 4.1


def back(m):     # z of the back of the board
    return FACE + m.glass_t + m.board_t


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(x, y, r, z0, z1, r2=None):
    return Manifold.cylinder(z1 - z0, r, r if r2 is None else r2, 48).translate([x, y, z0])


def rounded(x0, x1, y, r, z0, z1):
    return Manifold.batch_hull([cyl(a, b, r, z0, z1) for a in (x0 + r, x1 - r) for b in (-y + r, y - r)])


def outline(points):
    """Outlines must run anticlockwise, or they come out empty."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
    assert abs(area) > 1e-6
    return CrossSection([points if area > 0 else points[::-1]])


def prism_x(points_yz, x0, x1):
    """Extrudes a (y, z) outline along x."""
    m = outline(points_yz).extrude(x1 - x0)
    return m.transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]])


def prism_y(points_zx, y0, y1):
    """Extrudes a (z, x) outline along y."""
    m = outline(points_zx).extrude(y1 - y0)
    return m.transform([[0, 1, 0, 0], [0, 0, 1, y0], [1, 0, 0, 0]])


def clip(m):
    """Spring clip on the +y side."""
    Y, BACK, CLIP_X = y_half(m), back(m), m.clip_x
    x0, x1 = CLIP_X - CLIP_SPAN / 2, CLIP_X + CLIP_SPAN / 2
    edge = m.width / 2
    inner = edge + GAP + 0.1
    bar = box(x0 - 1, x1 + 1, inner, inner + CLIP_T, CLIP_Z0, CLIP_Z1)
    posts = box(x0 - 3, x0, edge + GAP, Y + 1, FACE - 0.5, CLIP_Z1) + box(x1, x1 + 3, edge + GAP, Y + 1, FACE - 0.5, CLIP_Z1)
    zb = BACK + HOOK_SLACK
    tip = edge - HOOK_OVER
    # Underside rises gently so it prints without support; the top is the lead-in ramp.
    hook = prism_x([(inner + 0.2, zb - 0.2), (edge, zb), (tip, zb + 0.5), (tip, zb + 1.0),
                    (inner, zb + 3.6), (inner + 0.2, zb + 3.6)], CLIP_X - HOOK_W / 2, CLIP_X + HOOK_W / 2)
    return bar + posts + hook


def shell(m, height=HEIGHT, rails=True):
    X1, Y, BACK = x_end(m), y_half(m), back(m)
    ox0, ox1, oy = X0 - WALL, X1 + WALL, Y + WALL
    body = Manifold.batch_hull([rounded(ox0 + 1, ox1 - 1, oy - 1, CORNER - 1, 0, 0.5),
                                rounded(ox0, ox1, oy, CORNER, 1, height)])
    body -= rounded(X0, X1, Y, CORNER - WALL, FACE, height + 1)
    # Window: shows the picture, bevelled outwards, with a relief so the frame
    # doesn't press on the touch layer.
    wx0, wx1, wy = m.view_x0 - 0.5, m.view_x1 + 0.5, m.view_w / 2 + 0.5
    body -= box(wx0, wx1, -wy, wy, -1, FACE + 1)
    e = 1.3
    body -= Manifold.batch_hull([box(wx0 - e, wx1 + e, -wy - e, wy + e, -0.01, 0), box(wx0, wx1, -wy, wy, e, e + 0.01)])
    body -= box(wx0 - 1.5, wx1 + 2, -wy - 1.2, wy + 1.2, FACE - 0.4, FACE + 1)

    inside = Manifold()
    for s in (-1, 1):
        # Corner pads just below the board, so pushing it doesn't load the glass.
        for x in (3.0, min(m.glass_x1 + 4.0, m.length - 2.5)):
            inside += cyl(x, s * (m.width / 2 - 3), 2.2, FACE - 0.5, FACE + m.glass_t - 0.25)
        # Side guide at the plain end
        inside += box(9, 14, *sorted((s * (m.width / 2 + GAP), s * (Y + 1))), FACE - 0.5, BACK)
        # Fixed tabs the plain end tucks under. Underside sloped to print without support.
        z = BACK + HOOK_SLACK
        inside += prism_y([(FACE - 0.5, X0 - 1), (FACE - 0.5, -GAP), (z, -GAP), (z + 1.3, 1.5), (z + 2.3, 1.5), (z + 2.3, X0 - 1)],
                          s * 14 - 5, s * 14 + 5)
        # End stops beside the pins
        inside += box(m.length + GAP, X1 + 1, s * (m.width / 2 - 4) - 2, s * (m.width / 2 - 4) + 2, FACE - 0.5, BACK)
    c = clip(m)
    body += inside + c + c.mirror([0, 1, 0])

    if rails:
        # V grooves for the rear half to slide in from the pin end, which is cut low.
        for s in (-1, 1):
            zc, d = height - 4, 1.4
            pts = [(s * (Y - 0.01), zc - d), (s * (Y + d), zc), (s * (Y - 0.01), zc + d)]
            body -= prism_x(pts, X0, X1 + WALL + 1)
        body -= box(X1 + WALL - CORNER, X1 + WALL + 1, -Y - WALL - 1, Y + WALL + 1, 9.5, height + 1)
    return body


def screen(m, extra=0.0, grow=0.0):
    """The module. extra thickens it and grow widens it, to test tolerances."""
    L, w, g = m.length, m.width / 2 + grow, m.glass_w / 2 + grow
    front = FACE + m.glass_t + extra
    b = front + m.board_t
    parts = box(m.glass_x0, m.glass_x1, -g, g, FACE, front) + box(-grow, L + grow, -w, w, front, b)
    parts += box(m.sd[0], m.sd[1], 5, m.width / 2 - 0.4, b, b + m.smd)
    parts += box(L - 3.3, L - 0.7, -17.8, 17.8, b, b + 2.54) + box(L - 2.3, L - 1.7, -17, 17, b, b + 8.4)
    return parts + box(L - 3.2, L - 0.8, -17.8, 17.8, front - 1.3, front + 0.1)  # solder


def save_stl(m, path):
    mesh = m.to_mesh()
    tri = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts)].astype("<f4")
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    with open(path, "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(tri)))
        for a, t in zip(n.astype("<f4"), tri):
            f.write(a.tobytes() + t.tobytes() + b"\0\0")
    edges = {}
    for t in np.asarray(mesh.tri_verts):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            k = (min(a, b), max(a, b)); edges[k] = edges.get(k, 0) + 1
    return all(v == 2 for v in edges.values())


def build(name, m, here):
    top, test = shell(m), shell(m, 12.0, rails=False)
    ok = True

    def check(text, good, detail=""):
        nonlocal ok
        ok &= bool(good)
        print(("ok    " if good else "FAIL  ") + text, detail)

    print(f'--- {name}" screen')
    for part_name, part in (("top_shell", top), ("fit_test", test)):
        tight = save_stl(part, os.path.join(here, f"{part_name}_{name.replace('.', '')}.stl"))
        b = part.bounding_box()
        check(part_name, tight and len(part.decompose()) == 1,
              "%.1f x %.1f x %.1f mm, about %.0f g solid" % (b[3] - b[0], b[4] - b[1], b[5] - b[2], part.volume() * 1.27e-3))
        check("  screen fits, nominal", (part ^ screen(m)).volume() < 0.01)
        check("  screen fits, 0.2 mm wider each side", (part ^ screen(m, grow=0.2)).volume() < 0.01)

    lifted = (top ^ screen(m).translate([0, 0, 0.8])).volume()
    check("hooks and tabs stop it lifting out", lifted > 1, "%.1f mm3 overlap" % lifted)

    # Tilting it in: the plain end goes under the tabs first. The hooks are left
    # out because they bend away.
    BACK, e = back(m), m.width / 2
    rigid = top
    for lo, hi in ((-e - 1.9, -e + 1), (e - 1, e + 1.9)):
        rigid -= box(m.clip_x - 5, m.clip_x + 5, lo, hi, BACK - 0.5, 12)
    worst = 0
    for deg in range(0, 11):
        best = 1e9
        for dx in np.arange(-0.3, 3.0, 0.1):
            for dz in np.arange(0, 1.6, 0.1):
                s = screen(m).translate([0, 0, -BACK]).rotate([0, -deg, 0]).translate([dx, 0, BACK + dz])
                best = min(best, (rigid ^ s).volume())
                if best < 0.01: break
            if best < 0.01: break
        worst = max(worst, best)
    check("can be tilted in under the tabs", worst < 0.05, "worst overlap %.2f mm3" % worst)

    strain = 12 * CLIP_T * HOOK_OVER / CLIP_SPAN ** 2
    force = 192 * 2000 * (CLIP_Z1 - CLIP_Z0) * CLIP_T ** 3 / 12 * HOOK_OVER / CLIP_SPAN ** 3
    check("clip bending within PETG's limit", strain < 0.02, "%.1f%% strain, about %.0f N to open each" % (strain * 100, force))
    check("clip has room to bend", y_half(m) - (e + GAP + 0.1 + CLIP_T) > HOOK_OVER + 0.5)
    check("clip clears the SD slot", m.clip_x - HOOK_W / 2 > m.sd[1] + 1)
    return ok


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    results = [build(name, m, here) for name, m in MODULES.items()]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
