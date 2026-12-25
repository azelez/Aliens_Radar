"""Routes the board with router.cpp, then pours the ground areas. Run with KiCad's Python."""
import os, subprocess, sys, tempfile

import pcbnew
import design as D

mm, FM = pcbnew.ToMM, pcbnew.FromMM
O = 50.0
CLR, VIA, DRILL = 0.15, 0.6, 0.3
WIDTH = {"+5V": 0.6, "+3V3": 0.5, "/MOTOR_N": 0.4}
FIRST = ["/USB_DP", "/USB_DM", "+5V", "+3V3"]

board = pcbnew.LoadBoard(D.PCB)
for t in list(board.GetTracks()):
    board.Remove(t)
for z in list(board.Zones()):
    board.Remove(z)

# In a fixed order: KiCad's own changes from run to run
pads = sorted(((f, p) for f in board.GetFootprints() for p in f.Pads()),
              key=lambda k: (k[0].GetReference(), k[1].GetNumber(), k[1].GetPosition().x, k[1].GetPosition().y))
count = {}
for _, p in pads:
    if p.GetNetname() and not p.GetNetname().startswith("unconnected"):
        count[p.GetNetname()] = count.get(p.GetNetname(), 0) + 1
names = [n for n in FIRST if n in count] + sorted(n for n in count if n not in FIRST and n != "GND" and count[n] > 1) + ["GND"]
idx = {n: i for i, n in enumerate(names)}

lines = [f"grid 0.1 {D.BOARD_W} {D.BOARD_H} {CLR} {VIA}"]
lines += [f"net {n} {WIDTH.get(n, 0.3 if n == 'GND' else 0.2)} {1 if n == 'GND' else 0}" for n in names]
# The slot, the antenna area, and a little room around the screw heads
e = 0.32
lines.append(f"shape -1 3 0 {D.SLOT_X0} {D.SLOT_Y} {D.SLOT_X1} {D.BOARD_H + 1} {e}")
lines.append(f"shape -1 3 0 84.0 3.5 91 51.5 0.1")
for p in D.PARTS:
    if p["ref"][0] == "H":
        lines.append(f"shape -1 3 1 {p['pcb'][0]} {p['pcb'][1]} 2.9 0 0")
for f in board.GetFootprints():           # areas a footprint keeps free, such as under the motion sensor
    for z in f.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and f.GetReference() != "U1":
            bb = z.GetBoundingBox()
            ll = (1 if z.IsOnLayer(pcbnew.F_Cu) else 0) | (2 if z.IsOnLayer(pcbnew.B_Cu) else 0)
            lines.append("shape -1 %d 0 %.4f %.4f %.4f %.4f 0" % (ll, mm(bb.GetLeft()) - O, mm(bb.GetTop()) - O, mm(bb.GetRight()) - O, mm(bb.GetBottom()) - O))
seen = set()
for f, p in pads:
    n = idx.get(p.GetNetname(), -1)
    bb = p.GetBoundingBox()
    x0, y0, x1, y1 = (round(mm(v) - O, 4) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    layers = (1 if p.IsOnLayer(pcbnew.F_Cu) else 0) | (2 if p.IsOnLayer(pcbnew.B_Cu) else 0)
    drill = mm(p.GetDrillSize().x)
    if layers:
        lines.append(f"shape {n} {layers} 0 {x0} {y0} {x1} {y1} 0")
    elif drill and f.GetReference()[0] != "H":
        c = p.GetPosition()
        lines.append(f"shape -1 3 1 {mm(c.x) - O} {mm(c.y) - O} {drill / 2} 0 0.2")
    if n >= 0 and layers and not (p.GetNetname() == "GND" and (drill or p.GetNumber() == "41")):
        w = min(x1 - x0, y1 - y0)
        if p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL):
            k = 0.15 * w                    # stay off the corners a round pad doesn't have
            x0, y0, x1, y1 = x0 + k, y0 + k, x1 - k, y1 - k
        if (n, x0, y0) in seen:             # the USB socket has pairs of pads in the same place
            continue
        seen.add((n, x0, y0))
        fine = f.GetReference() == "U4" or (f.GetReference() == "J1" and w < 0.5)
        lines.append(f"pin {n} {layers} {x0} {y0} {x1} {y1} {0.2 if fine else max(0.2, min(w, 1))}")

tmp = tempfile.mkdtemp()
exe = os.path.join(tmp, "router")
subprocess.run(["clang++", "-O3", "-std=c++17", "-o", exe, os.path.join(D.HERE, "router.cpp")], check=True)
res = subprocess.run([exe], input="\n".join(lines) + "\n", capture_output=True, text=True)
print(res.stderr.strip())
P = lambda x, y: pcbnew.VECTOR2I(FM(O + float(x)), FM(O + float(y)))
nt = nv = 0


def via(net, x, y):
    global nv
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y)); v.SetWidth(FM(VIA)); v.SetDrill(FM(DRILL)); v.SetNet(net)
    board.Add(v)
    nv += 1


for line in res.stdout.split("\n"):
    a = line.split()
    if a and a[0] == "seg":
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(a[3], a[4])); t.SetEnd(P(a[5], a[6])); t.SetWidth(FM(float(a[7])))
        t.SetLayer(pcbnew.B_Cu if a[2] == "1" else pcbnew.F_Cu); t.SetNet(board.FindNet(names[int(a[1])]))
        board.Add(t)
        nt += 1
    elif a:
        via(board.FindNet(names[int(a[1])]), a[2], a[3])


def zone(net, layer, pts, priority=0, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(board.FindNet(net)); z.SetZoneName(net.strip("+") + "_" + ("B" if layer == pcbnew.B_Cu else "F") + str(priority))
    z.SetLocalClearance(FM(0.2)); z.SetMinThickness(FM(0.2)); z.SetAssignedPriority(priority)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(FM(0.25)); z.SetThermalReliefSpokeWidth(FM(0.35))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(P(x, y))
    board.Add(z)


W, H = D.BOARD_W, D.BOARD_H
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    zone("GND", layer, [(0.4, 0.4), (W - 0.4, 0.4), (W - 0.4, H - 0.4), (0.4, H - 0.4)])
zone("+3V3", pcbnew.F_Cu, D.COOLING, 1, solid=True)     # spreads the regulator's heat
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

# Extra ground vias wherever both layers have ground, about every 6 mm
fills = [z for z in board.Zones() if z.GetNetname() == "GND"]
taken = [(mm(t.GetPosition().x) - O, mm(t.GetPosition().y) - O) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
taken += [(mm(p.GetPosition().x) - O, mm(p.GetPosition().y) - O) for _, p in pads if p.GetDrillSize().x]
y = 2.0
while y < H - 1.5:
    x = 2.0
    while x < 83:
        ok = all((x - a) ** 2 + (y - b) ** 2 > 9 for a, b in taken)
        for z in fills:
            poly = z.GetFilledPolysList(z.GetLayer())
            ok = ok and all(poly.Contains(P(x + dx, y + dy)) for dx in (-0.45, 0, 0.45) for dy in (-0.45, 0, 0.45))
        if ok:
            via(board.FindNet("GND"), x, y)
            taken.append((x, y))
        x += 1.5
    y += 1.5
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(D.PCB, board)
print(nt, "tracks,", nv, "vias")
sys.exit(res.returncode)
