"""Picture for the README: the handheld from your side, and from the front with
a see-through case so the parts show inside.

Needs: the same packages as render_concept.py
Run:   python3 render_inside.py [samples] [scale]
"""
import math
import os
import sys
import tempfile

import mitsuba as mi
import numpy as np
from PIL import Image, ImageDraw

import body_grip as bg
import radar_mount
import render_exploded as ex
from body_grip import CX, M, OY, TILT
from render_concept import HERE, area, font, plastic, ply

SPP = int(sys.argv[1]) if len(sys.argv) > 1 else 128
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
W, H, FOV = 1100, 1250, 27
TARGET = np.array([0.0, 32.0, -53.0])
VIEWS = [("From your side", (-135, -400, 70), False), ("From the front, case see-through", (-200, 385, 75), True)]

# part, label, label position in the second view, dot offset from the middle of the part
LABELS = [("radar", "LD2450 radar", (330, 42), (0, 0)), ("esp", "ESP32", (110, 800), (30, -25)),
          ("speaker", "Speaker", (965, 640), (0, 0)), ("battery", "Battery", (850, 900), (0, 0))]


def see_through(bsdf, opacity):
    return {"type": "mask", "opacity": opacity, "nested": {"type": "twosided", "nested": bsdf}}


def project(p, cam):
    cam = np.array(cam, float)
    f = (TARGET - cam) / np.linalg.norm(TARGET - cam)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
    u, d = np.cross(r, f), np.asarray(p, float) - cam
    k = H / 2 / math.tan(math.radians(FOV / 2)) / (d @ f)
    return W / 2 + (d @ r) * k, H / 2 - (d @ u) * k


def assembled(inside):
    """The parts in place, as (name, model, material)."""
    out = []
    for name, models, _ in ex.parts():
        for m, bsdf in models:
            if inside and name == "rear":
                bsdf = see_through(bsdf, 0.16)
            elif inside and name == "grip":
                bsdf = see_through(bsdf, 0.35)
            out.append((name, m, bsdf))
    if inside:
        out.append(("holder", radar_mount.holder(root=-0.02).translate(bg.RADAR), plastic([0.75, 0.25, 0.03])))
    return out


def render(tmp, n, cam, inside):
    T = mi.ScalarTransform4f
    c = np.array([cam[0], cam[1], 0.0]); c /= np.linalg.norm(c)
    right = np.array([-c[1], c[0], 0])
    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 24, "rr_depth": 14},
         "sensor": {"type": "perspective", "fov": FOV, "fov_axis": "y",
                    "to_world": T().look_at(origin=list(cam), target=TARGET.tolist(), up=[0, 0, 1]),
                    "film": {"type": "hdrfilm", "width": int(W * SCALE), "height": int(H * SCALE), "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": SPP}},
         "sky": {"type": "constant", "radiance": {"type": "rgb", "value": [0.70, 0.73, 0.76]}},
         "key": area(list(c * 260 + right * 260 + [0, 0, 330]), [0, 25, -20], 110, [5.5, 5.2, 4.8])}
    spots = {}
    for i, (name, m, bsdf) in enumerate(assembled(inside)):
        path = os.path.join(tmp, f"{n}_{i}.ply")
        ply(m, path)
        s[f"p{i}"] = {"type": "ply", "filename": path, "face_normals": True, "bsdf": bsdf}
        if name not in spots:
            b = m.bounding_box()
            spots[name] = ((b[0] + b[3]) / 2 - CX, (b[2] + b[5]) / 2, -(b[1] + b[4]) / 2)
    img = Image.open(os.path.join(HERE, "../docs/images/tracker-screen.png")).convert("RGB")
    img.resize((1280, 960), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM).save(os.path.join(tmp, "screen.png"))
    w, h, mid = (M.view_x1 - M.view_x0) / 2, M.view_w / 2, (M.view_x0 + M.view_x1) / 2 - CX
    s["picture"] = {"type": "rectangle", "to_world": T().translate([0, 18, -OY]) @ T().rotate([1, 0, 0], -TILT)
                    @ T().translate([mid, 1.9 - 18, OY]) @ T().rotate([1, 0, 0], 90) @ T().scale([w, h, 1]),
                    "bsdf": {"type": "diffuse", "reflectance": {"type": "rgb", "value": 0.005}},
                    "emitter": {"type": "area", "radiance": {"type": "bitmap", "filename": os.path.join(tmp, "screen.png")}}}
    out = np.array(mi.util.convert_to_bitmap(mi.render(mi.load_dict(s))))[:, :, :3]
    return Image.fromarray(out).resize((W, H), Image.LANCZOS), spots


def main():
    head, ink = 80, (28, 33, 31)
    out = Image.new("RGB", (W * 2, H + head), (255, 255, 255))
    d = ImageDraw.Draw(out)
    with tempfile.TemporaryDirectory() as tmp:
        for n, (title, cam, inside) in enumerate(VIEWS):
            img, spots = render(tmp, n, cam, inside)
            out.paste(img, (n * W, head))
            d.text((n * W + W // 2, head // 2), title, fill=ink, font=font(38), anchor="mm")
            if not inside:
                continue
            for name, text, (x, y), (dx, dy) in LABELS:
                tx, ty = project(spots[name], cam)
                tx, ty, x, y = tx + dx + n * W, ty + dy + head, x + n * W, y + head
                half = d.textlength(text, font(34)) / 2 + 12
                start = (x, y + 26) if y < ty - 150 else (x - half if x > tx else x + half, y)
                d.line([start, (tx, ty)], fill=ink, width=3)
                d.ellipse([tx - 8, ty - 8, tx + 8, ty + 8], fill=ink, outline=(255, 255, 255), width=2)
                d.text((x, y), text, fill=ink, font=font(34), anchor="mm")
    path = os.path.join(HERE, "images", "handheld-inside.png")
    out.save(path, optimize=True)
    print("Wrote", path)


if __name__ == "__main__":
    main()
