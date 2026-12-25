"""Draws the SVG figures used in the documentation. Run: python3 make_figures.py

The plots are simulated from the radar equations, not measured. Needs only Python.
"""
import cmath
import math
import os

INK, MUTED, GRID = "#191919", "#666666", "#dddddd"
BLUE, ORANGE = "#257de0", "#f47230"
BLUE_BG, ORANGE_BG, GRAY_BG = "#e8f1fc", "#fdeee6", "#f3f3f3"
C0, FREQ, BAND = 3e8, 24.125e9, 250e6
LAMBDA = C0 / FREQ


class Svg:
    def __init__(self, name, w, h, alt):
        self.name, self.w, self.h, self.alt, self.o = name, w, h, alt, []

    def add(self, s):
        self.o.append(s)

    def text(self, x, y, s, size=16, color=INK, anchor="start", bold=False):
        weight = ' font-weight="600"' if bold else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{weight}>{s}</text>')

    def line(self, x1, y1, x2, y2, color=INK, w=2, dash="", arrow=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#a{color[1:]})"' if arrow else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{w}"{d}{m}/>')

    def path(self, pts, color, w=2, fill="none", close=False):
        d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + ("Z" if close else "")
        self.add(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{w}" stroke-linejoin="round"/>')

    def rect(self, x, y, w, h, fill, stroke="none", r=0, sw=1.5):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def circle(self, x, y, r, fill, stroke="none", sw=2):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def box(self, x, y, w, h, title, lines=(), fill=GRAY_BG, stroke="#999999"):
        self.rect(x, y, w, h, fill, stroke, 10)
        top = y + h / 2 - (len(lines) * 20) / 2 + 6
        self.text(x + w / 2, top, title, 17, INK, "middle", True)
        for i, l in enumerate(lines):
            self.text(x + w / 2, top + 21 * (i + 1), l, 14, MUTED, "middle")

    def person(self, x, y, color=ORANGE, s=1.0):
        self.circle(x, y - 34 * s, 11 * s, color)
        self.rect(x - 13 * s, y - 20 * s, 26 * s, 44 * s, color, r=10 * s)

    def save(self):
        marks = "".join(
            f'<marker id="a{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
            for c in (INK, MUTED, BLUE, ORANGE))
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), self.name)
        with open(path, "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" aria-label="{self.alt}" font-family="system-ui, Helvetica, Arial, sans-serif"><defs>{marks}</defs><rect width="100%" height="100%" fill="#ffffff"/>')
            f.write("\n".join(self.o) + "</svg>\n")


def system():
    s = Svg("system.svg", 940, 500, "Block diagram: radar, motion sensor, ESP32 layers, screen, sound and web app")
    s.box(20, 60, 190, 90, "Radar", ["LD2450, or a pair of", "LD2410C or C4001"], ORANGE_BG, ORANGE)
    s.box(20, 250, 190, 90, "MPU6050", ["how the tracker turns", "(optional)"], ORANGE_BG, ORANGE)
    s.rect(290, 20, 360, 440, "#fafafa", "#999999", 14)
    s.text(470, 48, "ESP32", 20, INK, "middle", True)
    s.box(310, 65, 320, 62, "Drivers", ["decode each sensor's messages"], BLUE_BG, BLUE)
    s.box(310, 160, 320, 62, "Position", ["distance and angle to x, y"], BLUE_BG, BLUE)
    s.box(310, 255, 320, 62, "Tracking", ["smooth, follow, ignore fast swings"], BLUE_BG, BLUE)
    s.box(310, 350, 320, 62, "Output", ["draw, make sounds, send data"], BLUE_BG, BLUE)
    for y in (127, 222, 317):
        s.line(470, y, 470, y + 31, INK, 2, arrow=True)
    s.text(470, 443, "WiFi updates (OTA) run alongside", 14, MUTED, "middle")
    s.line(210, 100, 308, 100, INK, 2, arrow=True); s.text(250, 90, "UART", 14, MUTED, "middle")
    s.line(210, 286, 308, 286, INK, 2, arrow=True); s.text(250, 276, "I2C", 14, MUTED, "middle")
    s.box(740, 190, 180, 76, "Screen", ["2.8, 3.2 or 3.5 inch", "(optional)"])
    s.box(740, 290, 180, 76, "Sound (optional)", ["amplifier + speaker,", "or piezo buzzer"])
    s.box(740, 390, 180, 76, "Web app", ["phone or computer"])
    for y, l in ((228, "SPI"), (328, "pins"), (428, "WiFi")):
        s.path([(630, 381), (690, 381), (690, y)], INK)
        s.line(690, y, 738, y, INK, 2, arrow=True)
        s.text(712, y - 9, l, 14, MUTED, "middle")
    s.save()


def echo():
    s = Svg("echo.svg", 900, 270, "A radar sends a wave to a person and receives a weaker, later echo")
    s.box(30, 80, 130, 110, "Radar", ["sends and", "listens"], BLUE_BG, BLUE)
    s.person(800, 140, ORANGE, 1.7)
    for y, amp, col in ((105, 17, BLUE), (170, 8, ORANGE)):
        s.path([(185 + i, y + amp * math.sin(i / 7.5)) for i in range(0, 530, 2)], col)
    s.line(715, 105, 745, 105, BLUE, 2, arrow=True)
    s.line(185, 170, 166, 170, ORANGE, 2, arrow=True)
    s.text(450, 72, "transmitted wave", 16, INK, "middle")
    s.text(450, 205, "echo: much weaker, and slightly later", 16, INK, "middle")
    s.line(165, 240, 770, 240, MUTED, 1.5, arrow=True)
    s.line(770, 240, 165, 240, MUTED, 1.5, arrow=True)
    s.rect(330, 226, 260, 28, "#ffffff")
    s.text(460, 246, "3 m: the round trip takes 20 ns", 16, INK, "middle")
    s.save()


def chirp():
    s = Svg("chirp.svg", 900, 400, "Frequency against time for the transmitted chirp and its delayed echo; the gap between them is the beat frequency")
    x0, y0, y1 = 90, 320, 90
    s.line(x0, y0, 870, y0, MUTED, 1.5, arrow=True); s.line(x0, y0, x0, 50, MUTED, 1.5, arrow=True)
    s.text(870, 346, "time", 15, MUTED, "end"); s.text(x0 + 10, 58, "frequency", 15, MUTED)
    s.text(x0 - 8, y0 + 5, "24.00", 14, MUTED, "end"); s.text(x0 - 8, y1 + 5, "24.25", 14, MUTED, "end"); s.text(x0 - 8, y1 + 23, "GHz", 14, MUTED, "end")
    T, D = 230, 42
    for k in range(3):
        a = x0 + 10 + k * (T + 15)
        s.path([(a, y0), (a + T, y1)], BLUE, 3)
        s.path([(a + D, y0), (a + T, y1 + (y0 - y1) * D / T)], ORANGE, 3)
    a = x0 + 10 + T + 15
    x = a + 150; yt = y0 - (y0 - y1) * 150 / T; yr = y0 - (y0 - y1) * (150 - D) / T
    s.line(x, yt + 3, x, yr - 3, INK, 2, arrow=True); s.line(x, yr - 3, x, yt + 3, INK, 2, arrow=True)
    s.text(x + 12, yr + 4, "beat", 16, INK, "start", True)
    a = x0 + 10; yy = y0 - 45; off = 45 / (y0 - y1) * T
    s.line(a + off, yy, a + off + D, yy, INK, 2, arrow=True)
    s.text(a + off + D + 8, yy + 5, "delay", 16, INK, "start", True)
    s.line(300, 378, 330, 378, BLUE, 3); s.text(338, 383, "transmitted chirp", 15)
    s.line(500, 378, 530, 378, ORANGE, 3); s.text(538, 383, "echo (delay exaggerated)", 15)
    s.save()


def spectrum(targets, ranges, n=256):
    """Windowed spectrum of the beat signal for (range, strength) targets."""
    sig = []
    for i in range(n):
        u = i / n
        v = sum(a * cmath.exp(2j * math.pi * (2 * r * BAND / C0 * u + 2 * r / LAMBDA)) for r, a in targets)
        sig.append(v * (0.5 - 0.5 * math.cos(2 * math.pi * u)))
    return [abs(sum(v * cmath.exp(-2j * math.pi * 2 * r * BAND / C0 * i / n) for i, v in enumerate(sig))) / n * 2 for r in ranges]


def range_plot():
    s = Svg("range.svg", 900, 360, "Simulated echo strength against distance: people 2 metres apart give two peaks, people 0.4 metres apart give one")
    rs = [i * 0.04 for i in range(176)]
    for k, (title, tg) in enumerate((("2 m apart: two peaks", [(2, 1), (4, 0.7)]), ("0.4 m apart: they merge", [(2.8, 0.85), (3.2, 0.85)]))):
        x0, y0, w, h = 50 + k * 440, 290, 390, 200
        s.text(x0, 40, title, 18, INK, "start", True)
        s.text(x0, 64, "echo strength", 14, MUTED)
        v = spectrum(tg, rs); top = max(v)
        for m in range(0, 8):
            x = x0 + m / 7 * w
            s.line(x, y0, x, y0 + 5, MUTED, 1); s.text(x, y0 + 23, str(m), 14, MUTED, "middle")
        pts = [(x0 + r / 7 * w, y0 - a / top * h) for r, a in zip(rs, v)]
        s.path([(x0, y0)] + pts + [(x0 + w, y0)], "none", 0, BLUE_BG, True)
        s.path(pts, BLUE, 2)
        for r, _ in tg:
            x = x0 + r / 7 * w
            s.line(x, y0, x, y0 - h - 6, ORANGE, 2, "5 5")
        s.line(x0, y0, x0 + w, y0, MUTED, 1)
        s.text(x0 + w / 2, y0 + 45, "distance (m)", 14, MUTED, "middle")
    s.line(250, 350, 280, 350, ORANGE, 2, "5 5"); s.text(288, 355, "true positions. Simulated, 250 MHz sweep", 14)
    s.save()


def doppler():
    s = Svg("doppler.svg", 900, 430, "Simulated map of distance and speed: a still wall at zero speed and a person walking closer at 1 metre per second")
    N, T = 32, 1.5e-3
    targets = [(4.2, 0.0, 1.0), (2.4, -1.0, 0.75)]
    rs = [i * 0.2 for i in range(31)]
    vmax = LAMBDA / (4 * T)
    vs = [(-1 + 2 * (j + 0.5) / 33) * vmax for j in range(33)]
    grid = []
    for v in vs:
        row = []
        for r in rs:
            t = 0
            for tr, tv, a in targets:
                win = [0.5 - 0.5 * math.cos(2 * math.pi * (i + 0.5) / N) for i in range(N)]
                d = abs(sum(wi * cmath.exp(4j * math.pi * (tv - v) * i * T / LAMBDA) for i, wi in enumerate(win))) / sum(win)
                x = 2 * BAND / C0 * (r - tr)
                rr = 1.0 if abs(x) < 1e-6 else (0.5 if abs(abs(x) - 1) < 1e-6 else abs(math.sin(math.pi * x) / (math.pi * x) / (1 - x * x)))
                t += a * d * rr
            row.append(t)
        grid.append(row)
    x0, y0, w, h = 110, 350, 560, 290
    cw, ch = w / len(rs), h / len(vs)
    for j, row in enumerate(grid):
        for i, a in enumerate(row):
            a = min(a, 1)
            mix = [round(c0 + (c1 - c0) * a) for c0, c1 in zip((244, 248, 253), (13, 64, 130))]
            s.rect(x0 + i * cw, y0 - (j + 1) * ch, cw + 0.4, ch + 0.4, "#%02x%02x%02x" % tuple(mix))
    for m in range(0, 7):
        s.text(x0 + (m / 0.2 + 0.5) * cw, y0 + 22, str(m), 14, MUTED, "middle") if m / 0.2 <= 30 else None
    for v in (-2, -1, 0, 1, 2):
        s.text(x0 - 10, y0 - (v / vmax + 1) / 2 * h + 5, f"{v:+d}" if v else "0", 14, MUTED, "end")
    s.text(x0 + w / 2, y0 + 46, "distance (m)", 14, MUTED, "middle")
    s.text(x0 - 60, 40, "speed (m/s)", 14, MUTED)
    def note(r, v, title, sub):
        y = y0 - (v / vmax + 1) / 2 * h
        s.line(690, y, x0 + (r / 0.2 + 3.5) * cw, y, INK, 1.5, arrow=True)
        s.text(698, y, title, 16, INK, "start", True); s.text(698, y + 20, sub, 14, MUTED)
    note(4.2, 0, "Wall", "speed 0: ignored")
    note(2.4, -1, "Person", "1 m/s closer: kept")
    for i in range(60):
        a = i / 59
        mix = [round(c0 + (c1 - c0) * a) for c0, c1 in zip((244, 248, 253), (13, 64, 130))]
        s.rect(698 + i * 2, 60, 2.4, 12, "#%02x%02x%02x" % tuple(mix))
    s.text(698, 50, "echo strength", 14, MUTED); s.text(698, 92, "weak", 14, MUTED); s.text(818, 92, "strong", 14, MUTED, "end")
    s.text(x0 + w / 2, 420, "Simulated", 14, MUTED, "middle")
    s.save()


def angle():
    s = Svg("angle.svg", 900, 400, "An echo arriving at an angle travels further to reach one antenna than the other")
    ax, bx, y = 330, 530, 320
    th = math.radians(30)
    ux, uy = math.sin(th), -math.cos(th)
    s.rect(270, y + 10, 320, 22, "#dddddd", "#999999", 5)
    for x, n in ((ax, "antenna 1"), (bx, "antenna 2")):
        s.circle(x, y, 10, BLUE); s.text(x, y + 56, n, 16, INK, "middle")
    L = 290
    proj = (bx - ax) * math.sin(th)
    px, py = ax + ux * proj, y + uy * proj
    s.line(bx + ux * (L - 20), y + uy * (L - 20), bx + ux * 14, y + uy * 14, ORANGE, 3, arrow=True)
    s.line(ax + ux * (L + proj - 20), y + uy * (L + proj - 20), ax + ux * 14, y + uy * 14, ORANGE, 3, arrow=True)
    s.line(ax + ux * 14, y + uy * 14, px, py, INK, 6)
    s.line(bx, y, px, py, MUTED, 2, "6 5")
    s.text(px - 62, py + 22, "extra path", 17, INK, "end", True)
    s.text(px - 62, py + 44, "d × sin(angle)", 15, MUTED, "end")
    s.line(bx, y - 14, bx, 60, MUTED, 1.5, "4 5"); s.text(bx + 7, 72, "straight ahead", 14, MUTED)
    arc = [(bx + 130 * math.sin(th * i / 12), y - 130 * math.cos(th * i / 12)) for i in range(13)]
    s.path(arc, INK, 2); s.text(bx + 32, y - 138, "angle", 16)
    s.line(ax + 14, y, bx - 14, y, MUTED, 1.5, "3 4"); s.text((ax + bx) / 2 + 10, y - 8, "d", 17, INK, "middle", True)
    s.text(705, 80, "echo from the person", 16)
    s.save()


def baseline():
    s = Svg("baseline.svg", 900, 450, "Possible positions from two distance readings: a wide arc when the boards are 10 centimetres apart, a small patch when they are 2 metres apart")
    sc = 66
    for k, (title, b) in enumerate((("Boards 10 cm apart", 0.1), ("Boards 2 m apart", 2.0))):
        cx, y0 = 230 + k * 440, 380
        s.text(cx, 34, title, 18, INK, "middle", True)
        st = 0.025; R = math.hypot(b / 2, 3)
        rows = int(4 / st)
        for j in range(rows):
            y = (j + 0.5) * st; run = None
            for i in range(-140, 142):
                x = (i + 0.5) * st
                ok = i < 141 and abs(math.hypot(x + b / 2, y) - R) < 0.3 and abs(math.hypot(x - b / 2, y) - R) < 0.3 and abs(math.atan2(x, y)) < math.radians(60)
                if ok and run is None: run = x - st / 2
                if not ok and run is not None:
                    s.rect(cx + run * sc, y0 - (y + st / 2) * sc, (x - st / 2 - run) * sc, st * sc + 0.5, "#a9cdf6"); run = None
        for sx in (-b / 2, b / 2):
            lim = math.radians(62)
            s.path([(cx + (sx + R * math.sin(a)) * sc, y0 - R * math.cos(a) * sc) for a in [lim * (i / 30 - 1) for i in range(61)]], BLUE, 1.5)
            s.rect(cx + sx * sc - 4, y0 - 5, 8, 12, BLUE, r=2)
        s.circle(cx, y0 - 3 * sc, 8, ORANGE, "#ffffff")
        s.text(cx, y0 + 30, "radars", 14, MUTED, "middle")
    s.rect(160, 424, 16, 14, "#a9cdf6"); s.text(184, 437, "where the person could be (readings off by up to 30 cm)", 15)
    s.circle(640, 431, 7, ORANGE); s.text(654, 437, "person, 3 m away", 15)
    s.save()


def pipeline():
    s = Svg("pipeline.svg", 940, 270, "Steps from radio echo to a dot on the screen")
    steps = [("Mix", ["echo with", "outgoing chirp"]), ("Distance", ["split beat into", "frequencies"]), ("Speed", ["compare many", "chirps"]),
             ("Detect", ["keep what", "stands out"]), ("Angle", ["compare the", "antennas"])]
    s.text(20, 32, "Inside the LD2450", 16, INK, "start", True)
    for i, (t, l) in enumerate(steps):
        s.box(20 + i * 184, 46, 150, 80, t, l, ORANGE_BG, ORANGE)
        if i: s.line(20 + i * 184 - 34, 86, 20 + i * 184 - 2, 86, INK, 2, arrow=True)
    s.text(20, 172, "In our ESP32 firmware", 16, INK, "start", True)
    ours = [("Position", ["x, y from the", "radar message"]), ("Steady", ["undo the", "tracker's turning"]), ("Track", ["smooth, drop", "glitches"]), ("Show", ["blob, distance,", "ping"])]
    s.path([(831, 126), (831, 148), (279, 148)], INK); s.line(279, 148, 279, 184, INK, 2, arrow=True)
    for i, (t, l) in enumerate(ours):
        x = 204 + i * 184
        s.box(x, 186, 150, 78, t, l, BLUE_BG, BLUE)
        if i: s.line(x - 34, 225, x - 2, 225, INK, 2, arrow=True)
    s.save()


for f in (system, echo, chirp, range_plot, doppler, angle, baseline, pipeline):
    f()
