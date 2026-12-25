"""Rear half, pistol grip and battery cap of the handheld. No screws.

  Rear half  clicks onto the back of the top shell; holds the radar and the ESP32.
  Grip       slides into the rear half from the radar side. The battery then
             passes through both, so the grip can't slide out while it is in.
  Cap        pops out of the bottom of the grip to unplug or remove the battery.

Needs: pip install numpy manifold3d
Run:   python3 body_grip.py      (writes the STL files and checks the fit)

Sizes in mm, seen from your side: x right, y down, z away from you. The grip has
its own frame: y runs down along the grip, z to the front, centred on the battery.
Made for the 3.2" screen.
"""
import os
import sys

import numpy as np
from manifold3d import CrossSection, Manifold, OpType

import radar_mount as rm
import top_shell as ts
from top_shell import WALL, X0, box, cyl, prism_x, rounded, save_stl, shell, x_end, y_half

M = ts.MODULES["3.2"]

# --- Battery: Miady HYD001 (Amazon B083VRD7CX), listed as 4 x 1.1 x 1.1 in. MEASURE ---
BAT_L, BAT_W = 101.6, 28.0
BAT_GAP = 0.8        # each side; the listing is rounded to 0.1 in
PLUG_ROOM = 22.0     # below the battery, for a right-angle USB-A plug
CABLE = 5.0          # groove for the cable beside the battery

# --- ESP32-S3 SuperMini. Sellers give 22.5 to 24 mm long: MEASURE ---
ESP_L, ESP_W, ESP_T = 23.5, 18.0, 1.6

# --- Body ---
TILT = 25.0          # screen leans back towards your eyes
OX0, OX1, YI = X0 - WALL, x_end(M) + WALL, y_half(M)
OY = YI + WALL
CX = (OX0 + OX1) / 2
REAR = 69.0          # outside of the front wall, where the radar looks out
TOP = -25.5          # top of the front wall
T = 2.4              # wall thickness
INSET = 1.5

# --- Grip ---
LEAN, GRIP_Z = 10.0, 44.0
BORE = BAT_W / 2 + BAT_GAP
G = BORE + 2.4       # half the outside width
INTO_BODY = 20.0     # how far the battery reaches up into the body
CAP_T = 2.4
GRIP_L = BAT_L - INTO_BODY + PLUG_ROOM   # underside of the body to the cap
NECK, FLARE, FLANGE, FIT = G + 0.1, 3.2, 4.4, 0.3

# --- Positions ---
RADAR = (CX - 4, -10.0, REAR - rm.AIR - rm.WINDOW_T)
ESP_X, ESP_Y1, ESP_Z = 80.4, 29.8, REAR - T - 4.0 - ESP_T   # centre, low end, face towards you


def tilt(m):
    """Leans a part back around the lower rear edge of the top shell."""
    return m.translate([0, -OY, -18]).rotate([-TILT, 0, 0]).translate([0, OY, 18])


def lean(m):
    """Puts a part from the grip's frame onto the body."""
    return m.rotate([-LEAN, 0, 0]).translate([CX, OY, GRIP_Z])


def slab(x0, x1, y0, y1, r, z0, z1):
    return Manifold.batch_hull([cyl(x, y, r, z0, z1) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r)])


def post(x0, x1, z0, z1, r, y0, y1):
    """Rounded column along y."""
    return Manifold.batch_hull([Manifold.cylinder(y1 - y0, r, r, 48).rotate([-90, 0, 0]).translate([x, y0, z])
                                for x in (x0 + r, x1 - r) for z in (z0 + r, z1 - r)])


def bore(y0, y1, extra=0.0):
    b = BORE + extra
    return post(-b, b, -b, b, 2.0, y0, y1)


def groove(y0, y1):
    return box(-CABLE / 2, CABLE / 2, y0, y1, 0, BORE + CABLE - 0.4)


# --------------------------------------------------------------------- rear half
def rim_clips(ridge=True):
    """Four spring bars that click into the V grooves of the top shell (its frame)."""
    out = Manifold()
    for s in (-1, 1):
        for x0, x1 in ((2.0, 24.0), (65.0, 87.0)):
            face = YI - 0.35
            for a, b in ((x0 - 3, x0), (x1, x1 + 3)):
                out += prism_x([(s * y, z) for y, z in ((OY - 1.2, 18.1), (OY - 1.2, 29), (OY - 2.6, 29), (28.2, 19.5),
                                                        (28.2, 11.9), (face, 11.9), (face, 18.1))], a, b)
            out += box(x0 - 1, x1 + 1, *sorted((s * (face - 1.0), s * face)), 11.9, 17.4)
            if ridge:
                mid = (x0 + x1) / 2
                out += prism_x([(s * (face - 0.3), 12.65), (s * face, 12.95), (s * (YI + 0.7), 14), (s * face, 15.05),
                                (s * (face - 0.3), 15.35)], mid - 4, mid + 4)
    return out


def flange(grow=0.0):
    """Dovetail on top of the grip, in the body's frame. grow > 0 makes the channel."""
    n, w, y0 = NECK + grow, NECK + FLARE + grow, OY - FLANGE - grow
    low = OY + 0.3
    prof = [(-n, low), (-n, OY), (-w, OY - FLARE), (-w, y0), (w, y0), (w, OY - FLARE), (n, OY), (n, low)]
    m = ts.outline(prof).extrude(REAR + 2).translate([CX, 0, 0])
    # The end towards you slopes at 45 degrees, so both parts print without support
    end = 26.2 - grow * 1.5
    return m ^ prism_x([(OY + 1, end + 1), (OY - 10, end - 10), (OY - 10, REAR + (2 if grow else -0.2)), (OY + 1, REAR + (2 if grow else -0.2))], 0, 100)


def detent(r):
    return Manifold.cylinder(16, r, r, 48).rotate([0, 90, 0]).translate([CX - 8, OY - FLANGE + 0.35, 65.8])


def esp_holder(hook=True):
    """Fixed tabs at the USB end (top), spring clip at the low end."""
    wall, y0, y1 = REAR - T + 0.5, ESP_Y1 - ESP_L, ESP_Y1
    back = ESP_Z + ESP_T
    m = Manifold()
    for s in (-1, 1):
        a, b = sorted((ESP_X + s * 6.8, ESP_X + s * 9.0))
        m += box(a, b, y0 - 3.5, y0 - 0.3, ESP_Z - 2.6, wall)                      # post beside the plug
        m += prism_x([(y0 - 1, ESP_Z + 0.9), (y0 - 0.3, ESP_Z - 0.05), (y0 + 1.2, ESP_Z - 1.3), (y0 + 1.2, ESP_Z - 2.6), (y0 - 1, ESP_Z - 2.6)], a, b)
        m += box(a, b, y0 - 1, y0 + 1.3, back, wall) + box(a, b, y1 - 1.5, y1, back, wall)   # ledges
        for y in (y0 + 3, y1 - 5):                                                  # side guides
            m += box(*sorted((ESP_X + s * 9.3, ESP_X + s * 10.5)), y, y + 2, ESP_Z + 0.3, wall)
    by = y1 + 0.3
    m += box(CX + NECK + FLARE + 1, OX1 - INSET - 1.5, by, by + 1.0, ESP_Z - 3, back + 1)
    if hook:
        m += prism_x([(by + 0.2, ESP_Z + 0.15), (y1, ESP_Z - 0.05), (y1 - 0.7, ESP_Z - 0.55), (y1 - 0.7, ESP_Z - 1.0),
                      (by, ESP_Z - 3), (by + 0.2, ESP_Z - 3)], ESP_X - 3.5, ESP_X + 3.5)
    return m


def rear_half(clips=True):
    def hull(i, z_front, rim):
        front = slab(OX0 + INSET + i, OX1 - INSET - i, TOP + i, OY - i, 5 - min(i, 2), z_front - 0.1, z_front)
        return front, tilt(rounded(OX0 + i, OX1 - i, OY - i, 5 - min(i, 2), *rim))
    front, rim = hull(0, REAR - 1, (18.1, 18.15))
    face = slab(OX0 + INSET + 1, OX1 - INSET - 1, TOP + 1, OY - 1, 4, REAR - 0.1, REAR)
    body = Manifold.batch_hull([front, rim, face])
    body -= Manifold.batch_hull(list(hull(T, REAR - T, (17.0, 17.05))))
    # Closes the low pin end of the top shell
    end = rounded(OX0, OX1, OY, 5, 9.8, 18.4) ^ box(OX1 - 5 + 0.3, OX1 + 1, -OY, OY, 9, 19)
    end -= rounded(X0, x_end(M), YI, 2, 9, 20)
    body += tilt(end)
    if clips:
        body += tilt(rim_clips()) ^ box(OX0, OX1, -60, OY, 0, REAR - 1)
    # Thick floor with the channel for the grip
    w = NECK + FLARE + FIT + 2.4
    floor = box(CX - w, CX + w, OY - FLANGE - FIT - 2, OY - 0.01, 20, REAR - 1)
    inside = Manifold.batch_hull([tilt(rounded(OX0 + 1, OX1 - 1, OY - 0.5, 4, 18.3, 18.35)), front])
    body += floor ^ inside
    body -= flange(FIT) + detent(0.9) + lean(bore(-INTO_BODY - 3, 8, 0.2) + groove(-11, 8))
    # Stops the battery sliding up. Printed standing on the front wall.
    body += box(CX - 10, CX + 10, OY - INTO_BODY - 4.6, OY - INTO_BODY - 2.1, 54, REAR - T + 0.5)
    # Radar
    frame = box(-25, 31, -12.8, 12.2, 0, rm.AIR + 0.5) - rm.pocket()
    body += (frame + rm.holder()).translate(RADAR)
    window = box(-24, 24, -10, 10, 0, 2) - box(-23, 23, -9, 9, -1, 3)     # outline on the outside
    body -= window.translate([RADAR[0], RADAR[1], REAR - 0.5])
    body += esp_holder()
    for i in range(6):     # sound slots, left end
        body -= box(OX0 - 1, OX0 + 6, 2 + i * 5 - 1.1, 2 + i * 5 + 1.1, 45, 60)
    return body


# --------------------------------------------------------------------- grip and cap
V_Y = GRIP_L - 5.0       # height of the grooves the cap clicks into


def _bump(t, mid, width):
    return max(0.0, 1 - ((t - mid) / width) ** 2)


def grip_section(y):
    """Outside of the grip at height y, as (left, right, back, front, exponent), in the grip's frame.
    Shaped for a right hand: palm swell at the back, four finger scallops at the front,
    a thumb flat high on the left and a flared butt. The top blends into the old box so
    it still slides into the rear half."""
    t = y / GRIP_L
    s = min(1.0, max(0.0, (y - 2) / 16)) ** 2 * (3 - 2 * min(1.0, max(0.0, (y - 2) / 16)))   # 0 at the top, 1 below
    flare = max(0.0, (y - (GRIP_L - 14)) / 14) ** 2 * 1.8
    swell = 1.0 + 1.4 * _bump(t, 0.5, 0.45)
    right = G + s * (swell + flare)
    left = G + s * (swell + flare - 1.2 * _bump(t, 0.2, 0.2))                 # thumb rests here
    back = G + s * (1.6 + 3.0 * _bump(t, 0.45, 0.4) + flare)                  # fills the palm
    fy = (y - 12) / 19.0                                                       # four fingers, 19 mm apart
    scallop = 1.8 * np.sin(np.pi * fy) ** 2 if 0 <= fy <= 4 else 0.0
    front = G + CABLE - 0.6 + s * (1.4 - scallop + flare)
    return left, right, back, front, 8 - 3.5 * s + 2.5 * min(1.0, flare)


def grip_outside():
    def ring(y):
        l, r, b, f, n = grip_section(y)
        pts = []
        for i in range(72):
            a = 2 * np.pi * i / 72
            c, d = np.cos(a), np.sin(a)
            pts.append(((r if c > 0 else l) * np.sign(c) * abs(c) ** (2 / n), (f if d > 0 else b) * np.sign(d) * abs(d) ** (2 / n)))
        return Manifold.extrude(CrossSection([pts]), 0.01).rotate([90, 0, 0]).translate([0, y + 0.01, 0])
    ys = list(np.arange(-12, GRIP_L, 2.0)) + [GRIP_L - 0.02]
    rings = [ring(y) for y in ys]
    return Manifold.batch_boolean([Manifold.batch_hull([a, b]) for a, b in zip(rings, rings[1:])], OpType.Add)


def grip():
    g = lean(grip_outside()) ^ box(0, 100, OY + 0.15, 300, -100, 200)
    wedge = Manifold.batch_hull([box(CX - 13, CX + 13, OY + 0.15, OY + 0.2, 60, REAR - 0.2), box(CX - 13, CX + 13, OY + 5, OY + 5.1, 60, 63.5)])
    g += flange() + detent(0.75) + wedge
    g -= lean(bore(-12, GRIP_L + 1) + groove(-12, GRIP_L + 1))
    v = Manifold()
    for s in (-1, 1):
        v += ts.outline([(s * (BORE - 0.01), V_Y - 1.2), (s * (BORE + 1.2), V_Y), (s * (BORE - 0.01), V_Y + 1.2)]).extrude(16).translate([0, 0, -8])
    g -= lean(v)
    # Fingernail slot to lever the cap off, at the back
    return g - lean(box(-6, 6, GRIP_L - 1.4, GRIP_L + 1, -G - 1, -G + 1.6))


def cap(ridge=True):
    """In the grip's frame. Prints standing on its outside."""
    y = GRIP_L
    c = Manifold.batch_hull([post(-G, G, -G, G + CABLE - 0.6, 6, y + 0.1, y + CAP_T - 0.8),
                             post(-G + 1, G - 1, -G + 1, G + CABLE - 1.6, 5, y, y + CAP_T)])
    e = BORE - 0.35
    for sx in (-1, 1):
        for sz in (-1, 1):    # corner posts carry the battery; the plug sits between them
            c += (box(*sorted((sx * e, sx * (e - 4))), y - PLUG_ROOM + 1, y + 0.5, *sorted((sz * e, sz * (e - 4)))) ^ post(-e, e, -e, e, 2, 0, y + 1))
        c += box(*sorted((sx * e, sx * (e - 1.0))), V_Y - 2.6, V_Y + 2.6, -e + 3, e - 3)
        if ridge:
            c += ts.outline([(sx * (e - 0.3), V_Y - 1.2), (sx * e, V_Y - 0.9), (sx * (BORE + 0.45), V_Y), (sx * e, V_Y + 0.9),
                             (sx * (e - 0.3), V_Y + 1.2)]).extrude(8).translate([0, 0, -4])
    return c


# --------------------------------------------------------------------- what goes inside
def battery(grow=0.0, up=0.0):
    h = BAT_W / 2 + grow
    return post(-h, h, -h, h, 2, -INTO_BODY - up, BAT_L - INTO_BODY - up)


def esp(grow=0.0):
    y0 = ESP_Y1 - ESP_L
    w = ESP_W / 2 + grow
    m = box(ESP_X - w, ESP_X + w, y0 - grow, ESP_Y1 + grow, ESP_Z, ESP_Z + ESP_T)
    m += box(ESP_X - 4.5, ESP_X + 4.5, y0 - 1.5, y0 + 6, ESP_Z - 3.2, ESP_Z)
    return m + box(ESP_X - 8, ESP_X + 8, y0 + 7, ESP_Y1 - 2, ESP_Z - 1.2, ESP_Z)


def usb_c():
    """Plug in the ESP32: 12.4 x 7 mm, 23 mm long."""
    y0 = ESP_Y1 - ESP_L - 2
    return box(ESP_X - 6.2, ESP_X + 6.2, y0 - 23, y0, ESP_Z - 5.1, ESP_Z + 1.9)


def usb_a():
    """Right-angle plug under the battery, in the grip's frame."""
    y = BAT_L - INTO_BODY
    return box(-8, 8, y + 0.2, y + 19, -9, 9)


def print_pose(name, m):
    if name == "rear_half":
        m = m.rotate([180, 0, 0])
    elif name == "grip":
        m = m.translate([-CX, -OY, -GRIP_Z]).rotate([LEAN, 0, 0]).rotate([-90, 0, 0])
    else:
        m = m.rotate([-90, 0, 0])
    b = m.bounding_box()
    return m.translate([0, 0, -b[2]])


def fit_test(g):
    """Small pieces to try first: ESP32 and radar clips, the end of the grip and the cap."""
    holders = rear_half(clips=False) ^ box(CX - 32, OX1 + 1, -24, OY + 1, 45, REAR + 1)
    holders -= box(CX - 35, CX + NECK + FLARE + 0.8, 7, OY + 2, 0, REAR + 1)
    ring = print_pose("grip", g) ^ Manifold.cube([100, 100, 14]).translate([-50, -50, 0])
    return print_pose("rear_half", holders), ring


def overhangs(m, limit=55):
    """Places steeper than the limit, as (area, height, size), for checking by eye."""
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    t = v[f]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a = np.linalg.norm(n, axis=1)
    bad = (n[:, 2] < -np.sin(np.radians(limit)) * np.maximum(a, 1e-9)) & (t[:, :, 2].max(1) > 0.05)
    out = {}
    for tri, area in zip(t[bad], a[bad] / 2):
        out.setdefault(round(float(tri[:, 2].mean())), []).append((area, tri))
    return [(round(sum(x for x, _ in g), 1), z, np.round(np.concatenate([x for _, x in g]).min(0), 1).tolist(),
             np.round(np.concatenate([x for _, x in g]).max(0), 1).tolist()) for z, g in sorted(out.items()) if sum(x for x, _ in g) > 3]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ok = True

    def check(text, good, detail=""):
        nonlocal ok
        ok &= bool(good)
        print(("ok    " if good else "FAIL  ") + text, detail)

    def clear(text, a, b, limit=0.05):
        v = (a ^ b).volume()
        check(text, v < limit, "" if v < limit else "%.2f mm3 overlap %s" % (v, np.round((a ^ b).bounding_box(), 1)))

    top, scr = tilt(shell(M)), tilt(ts.screen(M))
    rear, g, c = rear_half(), grip(), cap()
    test_clips, test_ring = fit_test(g)
    parts = {"rear_half": print_pose("rear_half", rear), "grip": print_pose("grip", g), "battery_cap": print_pose("cap", c),
             "fit_test_clips": test_clips, "fit_test_grip": test_ring}
    for name, m in parts.items():
        tight = save_stl(m, os.path.join(here, name + ".stl"))
        b = m.bounding_box()
        check(name, tight and len(m.decompose()) == 1, "%.0f x %.0f x %.0f mm, about %.0f g solid, %d piece(s)" %
              (b[3] - b[0], b[4] - b[1], b[5] - b[2], m.volume() * 1.27e-3, len(m.decompose())))

    if "-v" in sys.argv:
        for name, m in parts.items():
            for o in overhangs(m):
                print("      overhang", name, "%.0f mm2 at height %d, from %s to %s" % o)

    radar, bat, plug_a = rm.board(0.2).translate(RADAR), lean(battery(0.6)), lean(usb_a())
    inside = {"top shell": top, "screen": scr, "grip": g, "battery": bat, "radar": radar, "ESP32": esp(0.2), "USB-C plug": usb_c()}
    for name, m in inside.items():
        clear("rear half clears the " + name, rear, m)
    names = ["battery", "radar", "ESP32", "USB-C plug", "screen", "top shell"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if {a, b} not in ({"screen", "top shell"}, {"ESP32", "USB-C plug"}):
                clear(f"{a} clears the {b}", inside[a], inside[b])
    clear("plugs on the screen's pins clear the ESP32, its plug and the radar",
          tilt(box(M.length - 3.4, M.length - 0.6, -18, 18, 10, 32)), esp() + usb_c() + radar + rear + bat)
    clear("grip clears the top shell", g, top)
    clear("battery fits the grip", g, bat)
    clear("USB-A plug fits under the battery", lean(c) + g, plug_a)
    clear("cap fits the grip", lean(c), g)
    clear("battery sits on the cap posts", lean(c), lean(battery()))

    rigid = rear_half(clips=False)
    for d in (2, 5, 8, 15, 30):
        push = np.array([0, -np.sin(np.radians(TILT)), -np.cos(np.radians(TILT))]) * d
        clear(f"top shell pushes straight on, {d} mm away", rigid, (top + scr).translate(push))
        clear(f"  spring bar posts, {d} mm away", tilt(rim_clips(ridge=False)), (top + scr).translate(push))
    no_bump = g - detent(1.2)
    for d in (3, 12, 25, 45):
        clear(f"grip slides in, {d} mm out", rear, no_bump.translate([0, 0, d]))
    for d in (10, 50, 100):
        clear(f"battery slides out, {d} mm down", rear + g, lean(battery(0.3, -d)))
    for d in (2, 6, 15):
        clear(f"cap pushes in, {d} mm out", g, lean(cap(ridge=False).translate([0, d, 0])))

    core = lean((bore(18, GRIP_L - 4, 1.6) + groove(18, GRIP_L - 4).translate([0, 0, 1.6])) ^ box(-50, 50, 18, GRIP_L - 4, -50, 50))
    v = (core - lean(grip_outside())).volume()
    check("grip walls at least 1.6 mm", v < 0.5, "" if v < 0.5 else "%.1f mm3 too thin" % v)
    check("battery locks the grip", (bat ^ rear.translate([0, 0, -3])).volume() > 5)
    check("dovetail holds the grip up", (g.translate([0, 1.5, 0]) ^ rear).volume() > 5)
    out = np.array([0, -np.sin(np.radians(TILT)), -np.cos(np.radians(TILT))])
    check("rim ridges hold the top shell", (top.translate(out * 1.0) ^ tilt(rim_clips())).volume() > 1)
    check("cap ridges hold the cap", (lean(cap().translate([0, 1.2, 0])) ^ g).volume() > 0.5)
    check("ESP32 can't lift out", (esp().translate([0, 0, -0.8]) ^ esp_holder()).volume() > 0.5)
    check("battery can't slide up", (lean(battery(0, 4)) ^ rear).volume() > 1)
    for name, t, over, span, h in (("rim", 1.0, 0.7, 22, 5.5), ("cap", 1.0, 0.45, 2 * (BORE - 4.35), 5.2), ("ESP32", 1.0, 0.7, 22.0, 5.6)):
        strain = 12 * t * over / span ** 2
        check(name + " clip bending within PETG's limit", strain < 0.02,
              "%.1f%% strain, about %.0f N each" % (strain * 100, 192 * 2000 * h * t ** 3 / 12 * over / span ** 3))
    b = (top + rear + g + lean(c)).bounding_box()
    print("Whole handheld: %.0f wide x %.0f tall x %.0f deep mm; grip %.0f x %.0f mm" % (b[3] - b[0], b[4] - b[1], b[5] - b[2], 2 * G, 2 * G + CABLE - 0.6))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
