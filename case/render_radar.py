"""Close-up of the radar clip holder, seen from inside the case.

Run: python3 render_radar.py [samples]
"""
import os
import sys
import tempfile

import mitsuba as mi
import numpy as np
from PIL import Image, ImageDraw

import radar_mount as rm
from body_grip import CX
from render_concept import HERE, RADAR_LOOK, area, font, plastic, ply

SPP = int(sys.argv[1]) if len(sys.argv) > 1 else 100
W, H, HEAD = 1100, 820, 130


def render(tmp, lift, tilt):
    def pose(m):
        return rm.tilted(m, tilt).translate([0, 0, -lift])

    parts = [(rm.wall(), plastic([0.24, 0.28, 0.22])), (rm.holder(), plastic([0.75, 0.25, 0.03]))]
    parts += [(pose(m), RADAR_LOOK[kind]) for kind, m in rm.pieces()]
    T = mi.ScalarTransform4f
    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 6},
         "sensor": {"type": "perspective", "fov": 17, "fov_axis": "y",
                    "to_world": T().look_at(origin=[-75, -205, -105], target=[0, -4, 2], up=[0, 0, 1]),
                    "film": {"type": "hdrfilm", "width": W, "height": H, "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": SPP}},
         "sky": {"type": "constant", "radiance": {"type": "rgb", "value": [0.72, 0.74, 0.76]}},
         "key": area([-160, -150, 120], [0, 0, 0], 60, [5.5, 5.2, 4.8])}
    for i, (m, bsdf) in enumerate(parts):
        path = os.path.join(tmp, f"{lift}_{i}.ply")
        ply(m.translate([CX, 0, 0]), path)
        s[f"p{i}"] = {"type": "ply", "filename": path, "face_normals": True, "bsdf": bsdf}
    return Image.fromarray(np.array(mi.util.convert_to_bitmap(mi.render(mi.load_dict(s))))[:, :, :3])


def main():
    out = Image.new("RGB", (W * 2, H + HEAD), (255, 255, 255))
    d = ImageDraw.Draw(out)
    steps = [("1. Tuck the top edge under the two tabs", "the bottom edge still sticks out", 0.6, 14),
             ("2. Push the bottom edge until it clicks", "the clip springs back; the cable plugs in at the left", 0, 0)]
    with tempfile.TemporaryDirectory() as tmp:
        for i, (title, note, lift, tilt) in enumerate(steps):
            out.paste(render(tmp, lift, tilt), (i * W, HEAD))
            d.text((i * W + W // 2, 46), title, fill=(28, 33, 31), font=font(40), anchor="mm")
            d.text((i * W + W // 2, 94), note, fill=(84, 92, 89), font=font(28), anchor="mm")
    path = os.path.join(HERE, "images", "radar-clip.png")
    out.save(path, optimize=True)
    print("Wrote", path)


if __name__ == "__main__":
    main()
