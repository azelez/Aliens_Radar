"""Picture of the whole handheld, from three sides, made from the printable parts
in top_shell.py and body_grip.py.

Needs: pip install numpy manifold3d mitsuba pillow
Run:   python3 render_concept.py [samples]
"""
import os
import sys
import tempfile

import mitsuba as mi
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from body_grip import CX, M, OX0, OX1, OY, TILT, cap, grip, lean, rear_half, tilt
from top_shell import box, shell

mi.set_variant("llvm_ad_rgb" if "llvm" in sys.argv else "scalar_rgb")
HERE = os.path.dirname(os.path.abspath(__file__))
SPP = int(sys.argv[1]) if len(sys.argv) > 1 else 128
W, H = 800, 1000


def ply(m, path):
    """Writes a model turned upright: x right, y away from the user, z up."""
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    v = np.stack([v[:, 0] - CX, v[:, 2], -v[:, 1]], 1).astype("<f4")
    f = np.asarray(mesh.tri_verts).astype("<i4")
    with open(path, "wb") as out:
        out.write((f"ply\nformat binary_little_endian 1.0\nelement vertex {len(v)}\nproperty float x\nproperty float y\n"
                   f"property float z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n").encode())
        out.write(v.tobytes())
        rec = np.zeros(len(f), dtype=[("n", "u1"), ("i", "<i4", 3)])
        rec["n"], rec["i"] = 3, f
        out.write(rec.tobytes())


def plastic(rgb, alpha=0.28):
    return {"type": "roughplastic", "diffuse_reflectance": {"type": "rgb", "value": rgb}, "alpha": alpha, "nonlinear": True}


# Colours for the parts listed in radar_mount.pieces()
RADAR_LOOK = {"board": plastic([0.01, 0.09, 0.30]), "plug": plastic([0.72, 0.72, 0.68]), "chip": plastic([0.02, 0.022, 0.025]),
              "pins": plastic([0.6, 0.5, 0.25], 0.15), "antenna": plastic([0.62, 0.50, 0.28])}


def area(origin, target, size, power):
    T = mi.ScalarTransform4f
    return {"type": "rectangle", "to_world": T().look_at(origin=origin, target=target, up=[0, 0.01, 1]) @ T().scale([size, size, 1]),
            "emitter": {"type": "area", "radiance": {"type": "rgb", "value": power}}}


def scene(tmp, camera, target, fov, side):
    T = mi.ScalarTransform4f
    parts = {
        "shell": (tilt(shell(M)), plastic([0.24, 0.28, 0.22])),
        "rear": (rear_half(), plastic([0.24, 0.28, 0.22])),
        "grip": (grip(), plastic([0.028, 0.03, 0.03], 0.35)),
        "cap": (lean(cap()), plastic([0.028, 0.03, 0.03], 0.35)),
        "glass": (tilt(box(M.glass_x0, M.glass_x1, -M.glass_w / 2, M.glass_w / 2, 2.1, 5)), plastic([0.006, 0.007, 0.007], 0.06)),
    }
    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 7},
         "sensor": {"type": "perspective", "fov": fov, "fov_axis": "y",
                    "to_world": T().look_at(origin=camera, target=target, up=[0, 0, 1]),
                    "film": {"type": "hdrfilm", "width": W, "height": H, "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": SPP}},
         "sky": {"type": "constant", "radiance": {"type": "rgb", "value": [0.62, 0.65, 0.68]}}}
    for name, (m, bsdf) in parts.items():
        path = os.path.join(tmp, name + ".ply")
        ply(m, path)
        s[name] = {"type": "ply", "filename": path, "face_normals": True, "bsdf": bsdf}
    # Picture on the screen
    w, h = (M.view_x1 - M.view_x0) / 2, M.view_w / 2
    centre = (M.view_x0 + M.view_x1) / 2 - CX
    img = Image.open(os.path.join(HERE, "../docs/images/tracker-screen.png")).convert("RGB").resize((1280, 960), Image.LANCZOS).transpose(Image.FLIP_TOP_BOTTOM)
    img.save(os.path.join(tmp, "screen.png"))
    s["picture"] = {"type": "rectangle", "to_world": T().translate([0, 18, -OY]) @ T().rotate([1, 0, 0], -TILT) @ T().translate([centre, 2.05 - 18, OY]) @ T().rotate([1, 0, 0], 90) @ T().scale([w, h, 1]),
                    "bsdf": {"type": "diffuse", "reflectance": {"type": "rgb", "value": 0.005}},
                    "emitter": {"type": "area", "radiance": {"type": "bitmap", "filename": os.path.join(tmp, "screen.png")}}}
    # Lights follow the side being looked at
    c = np.array(camera, float)
    c[2] = 0
    c /= np.linalg.norm(c)
    right = np.array([-c[1], c[0], 0])
    s["key"] = area(list(c * 260 + right * 260 + [0, 0, 330]), [0, 25, -20], 110, [5.5, 5.2, 4.8])
    s["rim"] = area(list(-c * 200 - right * 300 + [0, 0, 200]), [0, 25, -20], 90, [4.5, 5.0, 5.5])
    return mi.load_dict(s)


VIEWS = [("Your side", (-135, -400, 70), (0, 32, -53), 29),
         ("Side (screen tilted back %.0f°)" % TILT, (-440, 33, -42), (0, 33, -53), 29),
         ("Radar side", (-210, 390, 45), (0, 32, -53), 29)]


def font(size):
    for f in ("/System/Library/Fonts/Helvetica.ttc", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    head = 90
    out = Image.new("RGB", (W * 3, H + head), (255, 255, 255))
    d = ImageDraw.Draw(out)
    with tempfile.TemporaryDirectory() as tmp:
        for i, (label, cam, target, fov) in enumerate(VIEWS):
            img = mi.render(scene(tmp, cam, target, fov, i))
            img = mi.util.convert_to_bitmap(img)
            out.paste(Image.fromarray(np.array(img)[:, :, :3]), (i * W, head))
            d.text((i * W + W // 2, head // 2), label, fill=(30, 34, 32), font=font(40), anchor="mm")
            print("rendered", label, flush=True)
    path = os.path.join(HERE, "images", "handheld-concept.png")
    out.save(path, optimize=True)
    b = (tilt(shell(M)) + rear_half() + grip() + lean(cap())).bounding_box()
    print("Wrote", path, "size %.0f wide x %.0f tall x %.0f deep" % (b[3] - b[0], b[4] - b[1], b[5] - b[2]))


if __name__ == "__main__":
    main()
