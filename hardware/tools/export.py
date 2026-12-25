"""Writes the parts lists and JLCPCB's placement file. Run with KiCad's Python."""
import collections, csv, math, os

import pcbnew
import design as D

FAB = os.path.join(D.OUT, "jlcpcb")
os.makedirs(FAB, exist_ok=True)
board = pcbnew.LoadBoard(D.PCB)


def write(path, head, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


groups = collections.OrderedDict()
for p in D.PARTS:
    if not p.get("nobom"):
        groups.setdefault((p["mpn"], p["value"]), []).append(p)

write(f"{FAB}/{D.NAME}-BOM.csv", ["Comment", "Designator", "Footprint", "LCSC Part #"],
      [[g[0]["value"], ",".join(p["ref"] for p in g), g[0]["fp"].split(":")[1], g[0]["lcsc"]]
       for g in groups.values() if not g[0].get("hand")])

rows = []
for p in D.PARTS:
    if p.get("nobom") or p.get("hand"):
        continue
    f = board.FindFootprintByReference(p["ref"])
    turn, dx, dy = D.JLC.get(p["ref"], (0, 0, 0))
    a = math.radians(f.GetOrientationDegrees())
    x = pcbnew.ToMM(f.GetPosition().x) - 50 + dx * math.cos(a) + dy * math.sin(a)
    y = pcbnew.ToMM(f.GetPosition().y) - 50 - dx * math.sin(a) + dy * math.cos(a)
    rows.append([p["ref"], "%.3fmm" % x, "%.3fmm" % (D.BOARD_H - y), "Top", "%d" % round((f.GetOrientationDegrees() + turn) % 360)])
write(f"{FAB}/{D.NAME}-CPL.csv", ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], rows)

bom = [[len(g), " ".join(p["ref"] for p in g), g[0]["value"], g[0]["desc"] if len(g) == 1 else "; ".join(dict.fromkeys(p["desc"] for p in g)),
        g[0]["mfr"], g[0]["mpn"], g[0]["lcsc"], g[0]["fp"].split(":")[1], "You" if g[0].get("hand") else "JLCPCB"] for g in groups.values()]
bom += [[q, "", v, d, m, n, "", "", "You, not on the board"] for q, v, d, m, n in D.EXTRAS]
write(f"{D.OUT}/BOM.csv", ["Qty", "Designator", "Value", "What it does", "Manufacturer", "Part number", "LCSC", "Footprint", "Fitted by"], bom)
print(len(rows), "parts placed by JLCPCB,", len(bom), "BOM lines")
