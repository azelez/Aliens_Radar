"""Exploded picture of the handheld, with labels.

The printed parts are the real models. The MPU6050, amplifier and speaker are
drawn at typical sizes.

Needs: the same packages as render_concept.py
Run:   python3 render_exploded.py [samples] [scale]
"""
import math
import os
import sys
import tempfile

import mitsuba as mi
import numpy as np
from manifold3d import Manifold
from PIL import Image, ImageDraw

import radar_mount
import render_concept as rc
import body_grip as bg
from body_grip import CX, M, OX0, OY, TILT, lean, tilt
from render_concept import HERE, area, font, plastic, ply
from top_shell import FACE, box, shell

SPP = int(sys.argv[1]) if len(sys.argv) > 1 else 128
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
W, H = 2400, 1500
SCREEN_FWD = -195
CAM, TARGET, FOV = np.array([-900.0, -900.0, 420.0]), np.array([0.0, -62.0, -62.0]), 18.0

GREEN, BLACK = plastic([0.24, 0.28, 0.22]), plastic([0.028, 0.03, 0.03], 0.35)
RED, BLUE, DARK = plastic([0.42, 0.03, 0.03]), plastic([0.02, 0.07, 0.30]), plastic([0.02, 0.022, 0.025])
METAL = {"type": "roughconductor", "material": "Al", "alpha": 0.25}
GOLD = plastic([0.65, 0.42, 0.08], 0.15)


def board(x, y, w, h, z=40.0, t=1.6):
    """Upright circuit board, centred on x, y."""
    return box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, z, z + t)


def parts():
    """name, list of (model, material), move (x, up, forward)"""
    m = M
    w = m.width / 2
    front = FACE + m.glass_t
    screen = [(tilt(box(0, m.length, -w, w, front, front + m.board_t)), RED),
              (tilt(box(m.glass_x0, m.glass_x1, -w, w, 2, front)), plastic([0.006, 0.007, 0.007], 0.06)),
              (tilt(box(m.length - 3.2, m.length - 0.8, -17.8, 17.8, front + m.board_t, front + 10)), DARK)]
    x, y, z = bg.ESP_X, bg.ESP_Y1 - bg.ESP_L, bg.ESP_Z
    esp = [(box(x - 9, x + 9, y, bg.ESP_Y1, z, z + bg.ESP_T), DARK),
           (box(x - 4.5, x + 4.5, y - 1.5, y + 6, z - 3.2, z), METAL),
           (box(x - 3.5, x + 3.5, y + 9, y + 16, z - 1, z), plastic([0.08, 0.08, 0.09], 0.15))]
    mpu = [(board(CX - 10, -15, 21, 16), BLUE), (board(CX - 10, -15, 4, 4, 39, 1), DARK)]
    amp = [(board(CX + 24, -15, 18, 19), BLUE), (board(CX + 24, -17, 4, 4, 39, 1), DARK), (board(CX + 24, -8, 9, 5, 34, 6), plastic([0.03, 0.25, 0.06]))]
    radar = [(m.translate(bg.RADAR), rc.RADAR_LOOK[kind]) for kind, m in radar_mount.pieces()]
    sx, sy, sz = OX0 + 9, 8.5, 46
    def disc(r, x0, x1, r2=None):
        return Manifold.cylinder(x1 - x0, r, r if r2 is None else r2, 96).rotate([0, 90, 0]).translate([sx + x0, sy, sz])
    speaker = [(disc(14, 0, 3) - disc(12.4, -1, 1), METAL), (disc(12.4, 0.6, 1.2), DARK), (disc(5, 0, 0.8), BLACK), (disc(8, 3, 5.5), METAL)]
    y = bg.BAT_L - bg.INTO_BODY
    cell = [(lean(bg.battery()), plastic([0.02, 0.25, 0.42], 0.15)), (lean(box(-6.5, 6.5, y - 1, y + 0.1, -9, -3)), METAL)]
    return [("shell", [(tilt(shell(m)), GREEN)], (0, 0, -285)),
            ("screen", screen, (0, 0, SCREEN_FWD)),
            ("esp", esp, (0, 0, -130)), ("mpu", mpu, (0, 12, -130)), ("amp", amp, (0, 12, -130)),
            ("radar", radar, (0, 0, -80)),
            ("rear", [(bg.rear_half(), GREEN)], (0, 0, 15)),
            ("speaker", speaker, (-75, -12, 5)),
            ("grip", [(bg.grip(), BLACK)], (0, -28, 15)),
            ("battery", cell, (95, -125, -60)),
            ("cap", [(lean(bg.cap()), plastic([0.75, 0.25, 0.03]))], (0, -62, 9))]


# part, title, note, label position, where the dot goes from the middle of the part (pixels)
LABELS = [("rear", "Rear half", "clicks onto the top shell", (610, 130), (-40, -100)),
          ("radar", "LD2450 radar", "pushes in, held by a clip", (985, 130), (25, -10)),
          ("mpu", "MPU6050", "senses turning", (1300, 130), (0, 0)),
          ("amp", "MAX98357A", "speaker amplifier", (1560, 130), (0, -25)),
          ("screen", '3.2" screen', "pushes in, held by clips", (1850, 130), (45, -90)),
          ("shell", "Top shell", "designed, not printed yet", (2180, 130), (95, -85)),
          ("esp", "ESP32-S3 SuperMini", "pushes in, held by a clip", (1195, 745), (-8, 15)),
          ("speaker", "Speaker", "28 mm, as an example", (430, 820), (0, 0)),
          ("battery", "Battery", "Miady 5000 mAh, slides out from below", (1640, 1200), (0, 0)),
          ("grip", "Grip", "slides in, locked by the battery", (430, 1060), (0, 0)),
          ("cap", "Battery cap", "pops off to unplug the battery", (430, 1330), (0, 0))]


def project(p):
    f = (TARGET - CAM) / np.linalg.norm(TARGET - CAM)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    d = np.asarray(p, float) - CAM
    k = H / 2 / math.tan(math.radians(FOV / 2)) / (d @ f)
    return W / 2 + (d @ r) * k, H / 2 - (d @ u) * k


def main():
    T = mi.ScalarTransform4f
    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 6},
         "sensor": {"type": "perspective", "fov": FOV, "fov_axis": "y",
                    "to_world": T().look_at(origin=CAM.tolist(), target=TARGET.tolist(), up=[0, 0, 1]),
                    "film": {"type": "hdrfilm", "width": int(W * SCALE), "height": int(H * SCALE), "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": SPP}},
         "sky": {"type": "constant", "radiance": {"type": "rgb", "value": [0.72, 0.74, 0.76]}},
         "key": area([-500, -250, 520], [0, -60, -40], 170, [5.5, 5.2, 4.8])}
    spots = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, models, (mx, up, fwd) in parts():
            whole = Manifold()
            for i, (m, bsdf) in enumerate(models):
                m = m.translate([mx, -up, fwd])
                whole += m
                path = os.path.join(tmp, f"{name}{i}.ply")
                ply(m, path)
                s[f"{name}{i}"] = {"type": "ply", "filename": path, "face_normals": True, "bsdf": bsdf}
            b = whole.bounding_box()
            spots[name] = [(x - CX, z, -y) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
        img = Image.open(os.path.join(HERE, "../docs/images/tracker-screen.png")).convert("RGB")
        img.resize((1280, 960), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM).save(os.path.join(tmp, "screen.png"))
        w, h, c = (M.view_x1 - M.view_x0) / 2, M.view_w / 2, (M.view_x0 + M.view_x1) / 2 - CX
        s["picture"] = {"type": "rectangle", "to_world": T().translate([0, 18 + SCREEN_FWD, -OY]) @ T().rotate([1, 0, 0], -TILT)
                        @ T().translate([c, 1.9 - 18, OY]) @ T().rotate([1, 0, 0], 90) @ T().scale([w, h, 1]),
                        "bsdf": {"type": "diffuse", "reflectance": {"type": "rgb", "value": 0.005}},
                        "emitter": {"type": "area", "radiance": {"type": "bitmap", "filename": os.path.join(tmp, "screen.png")}}}
        out = mi.util.convert_to_bitmap(mi.render(mi.load_dict(s)))
        out = Image.fromarray(np.array(out)[:, :, :3]).resize((W, H), Image.LANCZOS)

    d = ImageDraw.Draw(out)
    ink, soft = (28, 33, 31), (84, 92, 89)
    for name, title, note, (x, y), (dx, dy) in LABELS:
        tx, ty = np.mean([project(p) for p in spots[name]], axis=0) + (dx, dy)
        half = max(d.textlength(title, font(38)), d.textlength(note, font(27))) / 2 + 18
        if name in ("battery", "grip", "cap"):
            start = (x + half if tx > x else x - half, y + 18)
        else:
            start = (x, y + 62 if y < ty else y - 28)
        d.line([start, (tx, ty)], fill=ink, width=3)
        d.ellipse([tx - 8, ty - 8, tx + 8, ty + 8], fill=ink, outline=(255, 255, 255), width=2)
        d.text((x, y), title, fill=ink, font=font(38), anchor="mm")
        if note:
            d.text((x, y + 40), note, fill=soft, font=font(27), anchor="mm")
    path = os.path.join(HERE, "images", "handheld-exploded.png")
    out.save(path, optimize=True)
    print("Wrote", path)


if __name__ == "__main__":
    main()
