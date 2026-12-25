"""Writes the KiCad schematic, project and library tables from design.py."""
import copy, json, math, os, uuid

import design as D
from sexpr import Q, dump, find, findall, parse

ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, D.NAME))


def U(*k):
    return Q(uuid.uuid5(uuid.NAMESPACE_URL, D.NAME + "/" + "/".join(map(str, k))))


_libs = {}
FONT = ["font", ["size", 1.27, 1.27]]


def imu_symbol():
    """MPU-6500, pins from table 10 of its datasheet."""
    left = [(23, "SCL", "input"), (24, "SDA", "bidirectional"), (22, "~{CS}", "input"), (9, "AD0", "input"), (11, "FSYNC", "input"), (20, "RESV", "passive")]
    right = [(12, "INT", "output"), (10, "REGOUT", "passive"), (21, "AUX_DA", "bidirectional"), (7, "AUX_CL", "output"), (19, "RESV", "no_connect")]
    pins = [["pin", t, "line", ["at", -12.7, 7.62 - i * 2.54, 0], ["length", 2.54], ["name", Q(n), ["effects", FONT]], ["number", Q(p), ["effects", FONT]]] for i, (p, n, t) in enumerate(left)]
    pins += [["pin", t, "line", ["at", 12.7, 7.62 - i * 2.54, 180], ["length", 2.54], ["name", Q(n), ["effects", FONT]], ["number", Q(p), ["effects", FONT]]] for i, (p, n, t) in enumerate(right)]
    for p, n, x, y, a in ((8, "VDDIO", -2.54, 15.24, 270), (13, "VDD", 2.54, 15.24, 270), (18, "GND", 0, -15.24, 90)):
        pins.append(["pin", "power_in", "line", ["at", x, y, a], ["length", 2.54], ["name", Q(n), ["effects", FONT]], ["number", Q(p), ["effects", FONT]]])
    for i, p in enumerate((1, 2, 3, 4, 5, 6, 14, 15, 16, 17)):
        pins.append(["pin", "no_connect", "line", ["at", 12.7 if i > 4 else -12.7, -7.62 - (i % 5) * 0.0 - 2.54, 180 if i > 4 else 0], ["length", 2.54], ["hide", "yes"], ["name", Q("NC"), ["effects", FONT]], ["number", Q(p), ["effects", FONT]]])

    def prop(k, v, y, hide=False):
        return ["property", Q(k), Q(v), ["at", 0, y, 0], ["effects", FONT] + ([["hide", "yes"]] if hide else [])]
    return ["symbol", Q("MPU-6500"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], prop("Reference", "U", 17.78), prop("Value", "MPU-6500", -17.78),
            prop("Footprint", "Sensor_Motion:InvenSense_QFN-24_3x3mm_P0.4mm", 0, True), prop("Datasheet", "https://invensense.tdk.com/products/motion-tracking/6-axis/mpu-6500/", 0, True),
            prop("Description", "6-axis motion sensor, I2C", 0, True),
            ["symbol", Q("MPU-6500_0_1"), ["rectangle", ["start", -10.16, 12.7], ["end", 10.16, -12.7], ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", Q("MPU-6500_1_1")] + pins]


def libsym(lib, name):
    if lib == "Project":
        return imu_symbol()
    if lib not in _libs:
        _libs[lib] = parse(open(f"{D.KICAD}/SharedSupport/symbols/{lib}.kicad_sym").read())[0]
    s = copy.deepcopy(next(s for s in findall(_libs[lib], "symbol") if s[1] == name))
    ext = find(s, "extends")
    if ext:
        base = libsym(lib, ext[1])
        props = {p[1]: p for p in findall(s, "property")}
        for i, e in enumerate(base):
            if isinstance(e, list) and e[0] == "property" and e[1] in props:
                base[i] = props[e[1]]
            if isinstance(e, list) and e[0] == "symbol":
                e[1] = Q(e[1].replace(ext[1] + "_", name + "_", 1))
        have = {p[1] for p in findall(base, "property")}
        at = max(i for i, e in enumerate(base) if isinstance(e, list) and e[0] == "property") + 1
        base[at:at] = [p for k, p in props.items() if k not in have]
        s = base
    s[1] = Q(name)
    return s


def sym_pins(sdef):
    out = {}
    for sub in findall(sdef, "symbol"):
        for p in findall(sub, "pin"):
            at = find(p, "at")
            out.setdefault(str(find(p, "number")[1]), (float(at[1]), float(at[2]), float(at[3])))
    return out


def extent(sdef):
    ys = [p[1] for p in sym_pins(sdef).values()] or [2.54, -2.54]
    return max(ys), min(ys), max([abs(p[0]) for p in sym_pins(sdef).values()] or [2.54])


def xf(sx, sy, rot, px, py):
    a = math.radians(rot)
    return round(sx + px * math.cos(a) - py * math.sin(a), 2), round(sy - px * math.sin(a) - py * math.cos(a), 2)


def grid(v):
    return round(round(v / 1.27) * 1.27, 2)


items, libs = [], {}
STUB = 2.54
used_power = set()


def eff(hide=False, just=None, size=1.27):
    e = ["effects", ["font", ["size", size, size]]]
    if just:
        e.append(["justify"] + just)
    if hide:
        e.append(["hide", "yes"])
    return e


def lib(lib_id):
    if lib_id not in libs:
        s = libsym(*lib_id.split(":"))
        s[1] = Q(lib_id)
        libs[lib_id] = s
    return libs[lib_id]


def instance(ref, lib_id, value, x, y, rot, props, bom=True, board=True, hide_ref=False, rpos=None, vpos=None, just=None):
    s = ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot], ["unit", 1], ["exclude_from_sim", "no"], ["in_bom", "yes" if bom else "no"],
         ["on_board", "yes" if board else "no"], ["dnp", "no"], ["uuid", U("sym", ref)],
         ["property", Q("Reference"), Q(ref), ["at", *(rpos or (x, y)), rot % 180 if not hide_ref else 0], eff(hide_ref, just)],
         ["property", Q("Value"), Q(value), ["at", *(vpos or (x, y)), rot % 180 if not hide_ref else 0], eff(False, just)]]
    for k, v in props.items():
        s.append(["property", Q(k), Q(v), ["at", x, y, 0], eff(True)])
    for n in sym_pins(lib(lib_id)):
        s.append(["pin", Q(n), ["uuid", U("pin", ref, n)]])
    s.append(["instances", ["project", Q(D.NAME), ["path", Q("/" + ROOT), ["reference", Q(ref)], ["unit", 1]]]])
    items.append(s)


def power(net, x, y, out):
    """GND, +3V3 or +5V symbol, pointing away from the part."""
    rot = {270: 0, 0: 90, 90: 180, 180: 270}[out] if net == "GND" else {90: 0, 180: 90, 270: 180, 0: 270}[out]
    ref = "#PWR%03d" % (len([i for i in items if i[0] == "symbol"]) + 1)
    dx, dy = {0: (5.6, 0.4), 180: (-5.6, 0.4), 90: (0, -3.8), 270: (0, 4.2)}[out]
    instance(ref, "power:" + net, net, x, y, rot, {}, bom=False, board=False, hide_ref=True, vpos=(round(x + dx, 2), round(y + dy, 2)))


def place(p):
    ref, (x, y, rot) = p["ref"], p["sch"]
    x, y = grid(x), grid(y)
    sdef = lib(p["sym"])
    sp = sym_pins(sdef)
    top, bot, side = extent(sdef)
    small = p["sym"].startswith(("Device:R", "Device:C", "Device:D", "Device:LED", "Transistor", "Motor", "Switch", "Device:Buzzer"))
    if small and not (rot in (90, ) and p["sym"] == "Device:R"):
        dx = 3.2 if p["sym"][:8] in ("Device:R", "Device:C", "Device:D", "Device:L") else 6.4
        rpos, vpos, just = (x + dx, y - 1.27), (x + dx, y + 1.27), ["left"]
    elif small:
        rpos, vpos, just = (x, y - 3.2), (x, y + 3.2), None
    else:
        k = 10.16 if p["ref"] in ("U1", "U4", "J1") else 0
        rpos, vpos, just = (x + k, y - top - 5.08 + (2.54 if k else 0)), (x + k, y - top - 2.54 + (2.54 if k else 0)), (["left"] if k else None)
        if p["sym"].startswith("Regulator") or p["ref"] == "U2":
            rpos, vpos, just = (x + 5.08, y - 7.62), (x + 2.54, y + 7.62), ["left"]
        if p["ref"] == "J1":
            rpos, vpos = (x - 10.16, y - 22.0), (x - 10.16, y - 19.4)
        if p["ref"].startswith("H"):
            rpos, vpos = (x, y - 5.08), (x, y + 4.4)
    rpos, vpos = (tuple(round(v, 2) for v in q) for q in (rpos, vpos))
    instance(ref, p["sym"], p["value"], x, y, rot, {"Footprint": p["fp"], "Datasheet": "", "Description": p["desc"], "Manufacturer": p["mfr"], "MPN": p["mpn"], "LCSC": p["lcsc"]},
             bom=not p.get("nobom"), rpos=rpos, vpos=vpos, just=just)
    seen = set()
    for num, n in p["pins"].items():
        px, py, pa = sp[str(num)]
        at = xf(x, y, rot, px, py)
        if at in seen:
            continue
        seen.add(at)
        o = int((pa + rot + 180) % 360)
        stub = 12.7 if ref in ("J2", "J3") and n in D.POWER else STUB     # boxes clear of the names below them
        ex, ey = round(at[0] + math.cos(math.radians(o)) * stub, 2), round(at[1] - math.sin(math.radians(o)) * stub, 2)
        items.append(["wire", ["pts", ["xy", *at], ["xy", ex, ey]], ["stroke", ["width", 0], ["type", "default"]], ["uuid", U("w", ref, num)]])
        if n in D.POWER and o in (90, 270):      # sideways pins are too close together for symbols
            power(n, ex, ey, o)
        else:
            kind = ["global_label", Q(n), ["shape", "passive"]] if n in D.POWER else ["label", Q(n)]
            items.append(kind + [["at", ex, ey, o], eff(False, ["right" if o in (180, 270) else "left"] + ([] if n in D.POWER else ["bottom"])), ["uuid", U("l", ref, num)]])
    for num in p.get("nc", ()):
        at = xf(x, y, rot, *sp[str(num)][:2])
        if at not in seen and (p["ref"] != "U4" or num in (21, 7)):   # the rest are marked in the symbol
            items.append(["no_connect", ["at", *at], ["uuid", U("nc", ref, num)]])
        seen.add(at)


for p in D.PARTS:
    place(p)
for i, n in enumerate(("+5V", "GND")):      # tells the checker where power comes in
    x, y = grid(214 + i * 12), grid(104)
    instance("#FLG%02d" % (i + 1), "power:PWR_FLAG", "PWR_FLAG", x, y, 0, {}, bom=False, board=False, hide_ref=True, vpos=(x, round(y - 5.08, 2)))
    power(n, x, y, 270)


def box(title, note, x0, y0, x1, y1):
    items.append(["rectangle", ["start", x0, y0], ["end", x1, y1], ["stroke", ["width", 0.2], ["type", "dash"]], ["fill", ["type", "none"]], ["uuid", U("box", title)]])
    items.append(["text", Q(title), ["exclude_from_sim", "no"], ["at", x0 + 2, y0 + 5, 0], ["effects", ["font", ["size", 2.2, 2.2], ["bold", "yes"]], ["justify", "left", "bottom"]], ["uuid", U("t", title)]])
    if note:
        items.append(["text", Q(note), ["exclude_from_sim", "no"], ["at", x0 + 2, y0 + 9, 0], ["effects", ["font", ["size", 1.4, 1.4]], ["justify", "left", "bottom"]], ["uuid", U("n", title)]])


box("USB-C and power", "5 V from the power bank or a computer; the regulator makes 3.3 V", 15, 15, 208, 112)
box("Processor", "ESP32-S3. Flash it through the USB-C port", 15, 118, 208, 236)
box("Radar", "Cable to the LD2450. TX and RX are the radar's own names", 212, 15, 284, 92)
box("Motion sensor", "I2C address 0x68", 288, 15, 405, 112)
box("Display socket", "The 3.2 inch display plugs straight in. Pin 9 is not used", 212, 118, 284, 236)
box("Piezo speaker", "Q2 gives the piezo 5 V", 288, 118, 405, 196)
box("Vibration motor", "Coin motor, switched by Q1", 15, 240, 184, 284)
box("Screw holes", "", 188, 240, 284, 284)

title = ["title_block", ["title", Q("Motion tracker main board")], ["date", Q(D.DATE)], ["rev", Q(D.REV)], ["comment", 1, Q("Generated by hardware/tools/make_sch.py. Not built or tested yet")]]
sch = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")], ["uuid", Q(ROOT)], ["paper", Q("A3")], title,
       ["lib_symbols"] + list(libs.values())] + items + [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
os.makedirs(D.PRJ, exist_ok=True)
open(D.SCH, "w").write(dump(sch) + "\n")
open(f"{D.PRJ}/Project.kicad_sym", "w").write(dump(["kicad_symbol_lib", ["version", 20241209], ["generator", Q("kicad_symbol_editor")], ["generator_version", Q("9.0")], imu_symbol()]) + "\n")


def netclass(name, width, clearance, via, drill):
    return {"bus_width": 12, "clearance": clearance, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3,
            "microvia_drill": 0.1, "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647 if name == "Default" else 0, "schematic_color": "rgba(0, 0, 0, 0.000)",
            "track_width": width, "via_diameter": via, "via_drill": drill, "wire_width": 6}


pro = {"board": {"design_settings": {"rule_severities": {"silk_edge_clearance": "ignore"}, "rules": {
           "min_resolved_spokes": 1, "min_clearance": 0.13, "min_copper_edge_clearance": 0.3, "min_track_width": 0.15, "min_via_annular_width": 0.13, "min_via_diameter": 0.5,
           "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "solder_mask_to_copper_clearance": 0.0}}},
       "meta": {"filename": D.NAME + ".kicad_pro", "version": 3},
       "net_settings": {"classes": [netclass("Default", 0.2, 0.15, 0.6, 0.3), netclass("Power", 0.5, 0.15, 0.6, 0.3)], "meta": {"version": 4},
                        "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in ("+5V", "+3V3", "GND")]},
       "schematic": {}, "sheets": [[ROOT, "Root"]], "text_variables": {}}
json.dump(pro, open(f"{D.PRJ}/{D.NAME}.kicad_pro", "w"), indent=2)
open(f"{D.PRJ}/fp-lib-table", "w").write('(fp_lib_table\n  (version 7)\n  (lib (name "Project")(type "KiCad")(uri "${KIPRJMOD}/Project.pretty")(options "")(descr ""))\n)\n')
open(f"{D.PRJ}/sym-lib-table", "w").write('(sym_lib_table\n  (version 7)\n  (lib (name "Project")(type "KiCad")(uri "${KIPRJMOD}/Project.kicad_sym")(options "")(descr ""))\n)\n')
print("wrote", D.SCH)
