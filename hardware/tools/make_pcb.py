"""Places every part from design.py on the board. Run with KiCad's Python."""
import math, os, uuid

import pcbnew
import design as D
from sexpr import dump, find, findall, parse

mm = pcbnew.FromMM
OX = OY = 50.0       # where the board sits on the drawing page


def U(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, D.NAME + "/" + "/".join(map(str, k))))


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


MOTOR = '''(footprint "CoinMotor_10mm" (version 20240108) (generator "tracker") (layer "F.Cu")
  (descr "10 mm coin vibration motor: glue it on the circle, solder its wires to the pads")
  (attr through_hole)
  (fp_text reference "REF**" (at 0 -6.4) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_text value "CoinMotor_10mm" (at 0 6.4) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_circle (center 0 0) (end 5.1 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS"))
  (fp_circle (center 0 0) (end 5 0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
  (fp_rect (start -8.6 -5.4) (end 5.4 5.4) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
  (pad "1" thru_hole rect (at -7.2 -1.6) (size 2 2) (drill 0.9) (layers "*.Cu" "*.Mask"))
  (pad "2" thru_hole circle (at -7.2 1.6) (size 2 2) (drill 0.9) (layers "*.Cu" "*.Mask")))
'''
lib = os.path.join(D.PRJ, "Project.pretty")
os.makedirs(lib, exist_ok=True)
open(lib + "/CoinMotor_10mm.kicad_mod", "w").write(MOTOR)

# KiCad's ESP32 footprint reserves 15 mm around the antenna. Keep that free of copper,
# but allow the two screw holes there, and use holes every factory can drill.
esp = parse(open(f"{D.KICAD}/SharedSupport/footprints/RF_Module.pretty/ESP32-S3-WROOM-1.kicad_mod").read())[0]
esp = [e for e in esp if not (isinstance(e, list) and e[0] == "fp_line" and find(e, "layer")[1] == "F.CrtYd")]
for z in findall(esp, "zone"):
    for rule in find(z, "keepout")[1:]:
        if rule[0] in ("pads", "footprints"):
            rule[1] = "allowed"
for pad in findall(esp, "pad"):
    if find(pad, "drill") and float(find(pad, "drill")[1]) < 0.3:
        find(pad, "drill")[1] = "0.3"
        find(pad, "size")[1:] = ["0.6", "0.6"]
esp.append(parse('(fp_rect (start -9.75 -12.75) (end 9.75 13.45) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))')[0])
open(lib + "/ESP32-S3-WROOM-1.kicad_mod", "w").write(dump(esp) + "\n")

if os.path.exists(D.PCB):
    os.remove(D.PCB)
board = pcbnew.NewBoard(D.PCB)
board.SetCopperLayerCount(2)
nets = {}


def netitem(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    return nets[name]


def pin_names(sym):
    lib_file, name = sym.split(":")
    path = f"{D.PRJ}/Project.kicad_sym" if lib_file == "Project" else f"{D.KICAD}/SharedSupport/symbols/{lib_file}.kicad_sym"
    s = next(s for s in findall(parse(open(path).read())[0], "symbol") if s[1] == name)
    if find(s, "extends"):
        return pin_names(lib_file + ":" + find(s, "extends")[1])
    return {str(find(q, "number")[1]): str(find(q, "name")[1]) for u in findall(s, "symbol") for q in findall(u, "pin")}


for p in D.PARTS:
    folder, name = p["fp"].split(":")
    path = lib if folder == "Project" else f"{D.KICAD}/SharedSupport/footprints/{folder}.pretty"
    f = pcbnew.FootprintLoad(path, name)
    f.SetFPID(pcbnew.LIB_ID(folder, name))
    f.SetReference(p["ref"])
    f.SetValue(p["value"])
    for k, v in (("Manufacturer", p["mfr"]), ("MPN", p["mpn"]), ("LCSC", p["lcsc"]), ("Description", p["desc"])):
        f.SetField(k, v)
        f.GetField(k).SetVisible(False)
    f.SetPath(pcbnew.KIID_PATH("/" + U("sym", p["ref"])))
    board.Add(f)
    x, y, rot, side = p["pcb"]
    if side == "B":
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    f.SetOrientationDegrees(rot + (0 if side == "F" else 0))
    f.SetPosition(P(x, y))
    if p.get("nobom"):
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    if p.get("hand"):
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    names = pin_names(p["sym"]) if p["pins"] else {}
    for pad in f.Pads():
        n = pad.GetNumber()
        key = int(n) if n.isdigit() else n
        if key in p["pins"]:
            pad.SetNet(netitem(D.net(p["pins"][key])))
        if (p["ref"], n) in (("J1", "SH"), ("J1", "A1"), ("J1", "B12"), ("J1", "A12"), ("J1", "B1"), ("U2", "2")):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if key not in p["pins"] and n in names:          # KiCad's own naming for pins left open
            pad.SetNet(netitem("unconnected-(%s-%s-Pad%s)" % (p["ref"], names[n], n)))


def draw(shape, layer, width, **k):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(shape)
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    if "mid" in k:
        s.SetArcGeometry(P(*k["a"]), P(*k["mid"]), P(*k["b"]))
    else:
        s.SetStart(P(*k["a"])); s.SetEnd(P(*k["b"]))
    board.Add(s)


def outline(points):
    """points: (x, y, corner radius), clockwise."""
    n, ends = len(points), []
    for i, (x, y, rad) in enumerate(points):
        a, b = points[i - 1], points[(i + 1) % n]
        ua = [(a[0] - x), (a[1] - y)]; ub = [(b[0] - x), (b[1] - y)]
        la, lb = math.hypot(*ua), math.hypot(*ub)
        ua, ub = [v / la for v in ua], [v / lb for v in ub]
        p0, p1 = (x + ua[0] * rad, y + ua[1] * rad), (x + ub[0] * rad, y + ub[1] * rad)
        k = rad * (1 - math.sqrt(0.5))
        mid = (x + (ua[0] + ub[0]) * k, y + (ua[1] + ub[1]) * k)
        draw(pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts, 0.1, a=p0, mid=mid, b=p1)
        ends.append((p0, p1))
    for i in range(n):
        draw(pcbnew.SHAPE_T_SEGMENT, pcbnew.Edge_Cuts, 0.1, a=ends[i][1], b=ends[(i + 1) % n][0])


W, H = D.BOARD_W, D.BOARD_H
outline([(0, 0, 2), (W, 0, 2), (W, H, 2), (D.SLOT_X1, H, 1.5), (D.SLOT_X1, D.SLOT_Y, 1), (D.SLOT_X0, D.SLOT_Y, 1), (D.SLOT_X0, H, 1.5), (0, H, 2)])


def text(t, x, y, layer=pcbnew.F_SilkS, size=0.9, left=False, rot=0, bold=False):
    s = pcbnew.PCB_TEXT(board)
    s.SetText(t); s.SetLayer(layer)
    s.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); s.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
    s.SetMirrored(layer == pcbnew.B_SilkS)
    if left:
        s.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT if layer == pcbnew.B_SilkS else pcbnew.GR_TEXT_H_ALIGN_LEFT)
    s.SetTextAngleDegrees(rot)
    s.SetPosition(P(x, y))
    board.Add(s)


# Names of the display's pins, on both sides
for i, n in enumerate(D.PIN_NAMES):
    y = D.CY + (6.5 - i) * 2.54
    for layer in (pcbnew.B_SilkS,) + (pcbnew.F_SilkS,):
        text(n, 4.7, y, layer, 0.8, left=True)
for i, n in enumerate(("5V", "GND", "TX", "RX")):
    text(n, 13.7 + i * 2.54, 7.3, size=0.8)
text("RADAR LD2450", 17.5, 2.2, size=0.9)
text("+", 66.4, 44.4, size=1.2, bold=True)
text("MOTOR", 73.6, 48.2, size=1.2)
text("RESET", 78.4, 10.2, size=0.8)
text("BOOT", 55.0, 43.9, size=0.8)
text("POWER", 35.6, 3.3, size=0.8)
text("MOTION TRACKER", 38.5, 31.0, size=1.6, bold=True)
text("main board  rev " + D.REV, 38.5, 33.4, size=1.0)
text("Display side: plug its 14 pins in here", 45, 24.0, pcbnew.B_SilkS, 1.2)
text("MOTION TRACKER  rev " + D.REV + "  " + D.DATE, 45, 27.0, pcbnew.B_SilkS, 1.2, bold=True)

# Small parts keep their names on the assembly drawing only, to leave the board readable
for f in board.GetFootprints():
    f.Reference().SetVisible(f.GetReference() in ("U3", "U4"))
    f.Value().SetVisible(False)
    f.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); f.Reference().SetTextThickness(mm(0.12))
board.GetDesignSettings().SetAuxOrigin(P(0, H))
pcbnew.SaveBoard(D.PCB, board)
print("placed", len(D.PARTS), "parts")
