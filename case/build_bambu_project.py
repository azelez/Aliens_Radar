#!/usr/bin/env python3
"""Build a Bambu Studio project (.3mf) from STL files, on top of a blank project saved by
Bambu Studio itself (which carries the complete printer/process/filament settings).

Usage:
    python3 build_bambu_project.py spec.json

spec.json:
{
  "template": "../assets/blank_A1_PETG.3mf",      # blank project saved by Bambu Studio
  "output": "My_Project.3mf",
  "title": "My project",
  "description": "optional",
  "plates": {"1": "Shade", "2": "Base"},           # optional plate names
  "parts": [
    {"stl": "shade.stl", "name": "Shade", "plate": 1,
     "settings": {"layer_height": "0.12", "wall_loops": "10", "sparse_infill_density": "100%",
                  "brim_type": "outer_only", "brim_width": "6"}},
    {"stl": "base.stl", "name": "Base", "plate": 2,
     "settings": {"layer_height": "0.2", "wall_loops": "3", "sparse_infill_density": "15%"}}
  ]
}
Paths in the spec are relative to the spec file. Parts are centred in XY, dropped to z=0 and
laid out left-to-right on their plate. Values in "settings" are Bambu Studio per-object
options (same keys as in project_settings.config), all given as strings.
"""
import json, os, re, struct, sys, uuid, zipfile
import numpy as np
from xml.sax.saxutils import quoteattr, escape

NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06"')
PLATE_GAP = 1.0 / 5.0          # Bambu Studio: plates are laid out bed_width * 1.2 apart
SPACING = 8.0                  # mm between parts on one plate


def load_stl(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[80:84])[0] if len(raw) >= 84 else 0
    if len(raw) == 84 + 50 * n:      # binary
        d = np.frombuffer(raw[84:], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n)
        tri = d["v"].reshape(-1, 3).astype(np.float64)
    else:                             # ASCII
        nums = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", raw)
        tri = np.array(nums, dtype=np.float64)
    q = np.round(tri * 1e4).astype(np.int64)
    _, idx, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    verts, faces = tri[idx], inv.reshape(-1, 3)
    ok = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    return verts, faces[ok]


def mesh_xml(v, f):
    vs = "\n".join(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in v)
    ts = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    return f"    <mesh>\n     <vertices>\n{vs}\n     </vertices>\n     <triangles>\n{ts}\n     </triangles>\n    </mesh>"


def main(spec_path):
    base = os.path.dirname(os.path.abspath(spec_path))
    spec = json.load(open(spec_path))
    rp = lambda p: p if os.path.isabs(p) else os.path.join(base, p)

    tpl = zipfile.ZipFile(rp(spec["template"]))
    cfg = json.loads(tpl.read("Metadata/project_settings.config"))
    area = np.array([[float(c) for c in p.split("x")] for p in cfg["printable_area"]])
    bed_w, bed_d = area[:, 0].max() - area[:, 0].min(), area[:, 1].max() - area[:, 1].min()
    stride = bed_w * (1 + PLATE_GAP)
    app_line = re.search(r'<metadata name="Application">[^<]*</metadata>',
                         tpl.read("3D/3dmodel.model").decode()).group(0)
    plate_meta = re.findall(r'    <metadata key="filament_map_mode"[^>]*/>',
                            tpl.read("Metadata/model_settings.config").decode())

    # load + centre meshes, group by plate
    parts = []
    for i, p in enumerate(spec["parts"]):
        v, f = load_stl(rp(p["stl"]))
        lo, hi = v.min(0), v.max(0)
        v = v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
        parts.append(dict(p, verts=v, faces=f, size=hi - lo, idx=i))
    by_plate = {}
    for p in parts:
        by_plate.setdefault(int(p.get("plate", 1)), []).append(p)
    nplates = max(by_plate)
    cols = int(np.ceil(np.sqrt(nplates)))
    for pl, group in by_plate.items():
        row_w = sum(p["size"][0] for p in group) + SPACING * (len(group) - 1)
        if row_w > bed_w or max(p["size"][1] for p in group) > bed_d:
            print(f"WARNING: plate {pl} parts ({row_w:.0f} mm wide) may not fit the {bed_w:.0f} mm bed")
        col, row = (pl - 1) % cols, (pl - 1) // cols
        ox, oy = col * stride, -row * bed_d * (1 + PLATE_GAP)
        x = ox + (bed_w - row_w) / 2
        for p in group:
            p["pos"] = (x + p["size"][0] / 2, oy + bed_d / 2)
            x += p["size"][0] + SPACING
        hmax = max(p["size"][2] for p in group)
        if hmax > float(cfg.get("printable_height", 250)):
            print(f"WARNING: plate {pl} part is {hmax:.0f} mm tall, above printable height")

    out = zipfile.ZipFile(rp(spec["output"]), "w", zipfile.ZIP_DEFLATED, compresslevel=6)
    keep_out = {"3D/3dmodel.model", "Metadata/model_settings.config", "_rels/.rels"}
    for n in tpl.namelist():
        # keep settings; drop the blank project's thumbnails (they would show an empty plate)
        if n in keep_out or (n.startswith("Metadata/") and n.endswith(".png")):
            continue
        out.writestr(n, tpl.read(n))
    out.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>')

    res, build, rels, objs, asm = [], [], [], [], []
    plates = {n: [] for n in range(1, nplates + 1)}
    for p in parts:
        # IMPORTANT: every mesh object needs a UNIQUE id across all files, or Bambu Studio
        # resolves every component to the first mesh (the same part shows up twice).
        sub_id, top_id = 2 * p["idx"] + 1, 2 * p["idx"] + 2
        path = f"/3D/Objects/object_{sub_id}.model"
        out.writestr(path[1:], f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS} requiredextensions="p">\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n  <object id="{sub_id}" p:UUID="{uuid.uuid4()}" type="model">\n{mesh_xml(p["verts"], p["faces"])}\n  </object>\n </resources>\n <build/>\n</model>')
        rels.append(f' <Relationship Target="{path}" Id="rel-{sub_id}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        res.append(f'  <object id="{top_id}" p:UUID="{uuid.uuid4()}" type="model">\n   <components>\n    <component p:path="{path}" objectid="{sub_id}" p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>')
        tr = f'1 0 0 0 1 0 0 0 1 {p["pos"][0]:.4f} {p["pos"][1]:.4f} 0'
        build.append(f'  <item objectid="{top_id}" p:UUID="{uuid.uuid4()}" transform="{tr}" printable="1"/>')
        name = p.get("name", os.path.splitext(os.path.basename(p["stl"]))[0])
        meta = "".join(f'\n    <metadata key="{k}" value={quoteattr(str(v))}/>' for k, v in p.get("settings", {}).items())
        objs.append(f'  <object id="{top_id}">\n    <metadata key="name" value={quoteattr(name)}/>\n    <metadata key="extruder" value="{p.get("extruder", 1)}"/>{meta}\n    <part id="{sub_id}" subtype="normal_part">\n      <metadata key="name" value={quoteattr(name)}/>\n      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n      <metadata key="source_file" value={quoteattr(os.path.basename(p["stl"]))}/>\n      <metadata key="extruder" value="{p.get("extruder", 1)}"/>\n      <mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n    </part>\n  </object>')
        plates[int(p.get("plate", 1))].append(f'    <model_instance>\n      <metadata key="object_id" value="{top_id}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{100 + p["idx"]}"/>\n    </model_instance>')
        asm.append(f'   <assemble_item object_id="{top_id}" instance_id="0" transform="{tr}" offset="0 0 0" />')
        print(f'{name}: plate {p.get("plate", 1)}, {len(p["faces"])} triangles, size {np.round(p["size"], 1).tolist()} mm')

    names = spec.get("plates", {})
    plate_xml = "\n".join(
        f'  <plate>\n    <metadata key="plater_id" value="{n}"/>\n    <metadata key="plater_name" value={quoteattr(names.get(str(n), ""))}/>\n    <metadata key="locked" value="false"/>\n' + "\n".join(plate_meta) + ("\n" if plate_meta else "") + "\n".join(plates[n]) + "\n  </plate>"
        for n in plates)
    out.writestr("3D/_rels/3dmodel.model.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + "\n".join(rels) + "\n</Relationships>")
    out.writestr("3D/3dmodel.model", f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS} requiredextensions="p">\n {app_line}\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n <metadata name="Title">{escape(spec.get("title", ""))}</metadata>\n <metadata name="Description">{escape(spec.get("description", ""))}</metadata>\n <resources>\n' + "\n".join(res) + f'\n </resources>\n <build p:UUID="{uuid.uuid4()}">\n' + "\n".join(build) + "\n </build>\n</model>")
    out.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(objs) + "\n" + plate_xml + "\n  <assemble>\n" + "\n".join(asm) + "\n  </assemble>\n</config>")
    out.close()
    print("Wrote", rp(spec["output"]), "-", app_line.split(">")[1].split("<")[0],
          "| printer:", cfg.get("printer_settings_id"), "| filament:", cfg.get("filament_settings_id", ["?"])[0])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
