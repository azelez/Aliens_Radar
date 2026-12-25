// Unit tests for the parsers and the position maths. Build command: see README.md.
#include <stdio.h>
#include <vector>
#include "drivers/c4001.h"
#include "app/fusion.h"
#include "drivers/motion.h"
#include "drivers/synth.h"

static int failures = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)
static bool near(float a, float b, float tol) { return fabsf(a - b) <= tol; }

static int feed(Ld2410Parser& p, const std::vector<uint8_t>& v, Ld2410Parser::Event want) {
  int n = 0;
  for (uint8_t b : v) n += p.feed(b) == want;
  return n;
}
static Reading at(float cm, int energy) {
  Reading r;
  r.state = 1; r.moveCm = cm; r.moveEnergy = energy; r.engineering = true;
  r.moveGate[int(cm / 75)] = energy;
  return r;
}

int main() {
  // Example frames from the vendor's document.
  const std::vector<uint8_t> basic = {0xF4,0xF3,0xF2,0xF1,0x0D,0,2,0xAA,2,0x51,0,0,0,0,0x3B,0,0,0x55,0,0xF8,0xF7,0xF6,0xF5};
  const std::vector<uint8_t> eng = {0xF4,0xF3,0xF2,0xF1,0x23,0,1,0xAA,3,0x1E,0,0x3C,0,0,0x39,0,0,8,8,0x3C,0x22,5,3,3,4,3,6,5,0,0,0x39,0x10,0x13,6,6,8,4,3,5,0x55,0,0xF8,0xF7,0xF6,0xF5};
  const std::vector<uint8_t> ack = {0xFD,0xFC,0xFB,0xFA,8,0,0xFF,1,0,0,1,0,0x40,0,4,3,2,1};
  Ld2410Parser p;
  CHECK(feed(p, basic, Ld2410Parser::REPORT) == 1);
  CHECK(p.reading.state == 2 && !p.reading.engineering && p.reading.stillEnergy == 0x3B);
  CHECK(feed(p, eng, Ld2410Parser::REPORT) == 1);
  CHECK(p.reading.engineering && p.reading.moveCm == 30 && p.reading.moveGate[0] == 0x3C);
  CHECK(p.reading.stillGate[2] == 0x39 && p.reading.stillGate[8] == 4);
  CHECK(feed(p, ack, Ld2410Parser::ACK) == 1 && p.payload[0] == 0xFF);
  // Resynchronises after noise and a truncated frame.
  feed(p, {0x00, 0xF4, 0xF4, 0xF3, 0x99}, Ld2410Parser::REPORT);
  CHECK(feed(p, eng, Ld2410Parser::REPORT) == 1);

  uint8_t buf[40]; const uint8_t one[] = {1, 0};
  const uint8_t want[] = {0xFD,0xFC,0xFB,0xFA,4,0,0xFF,0,1,0,4,3,2,1};
  CHECK(ldCommand(buf, 0xFF, one, 2) == sizeof want && !memcmp(buf, want, sizeof want));

  // SPLAY: equal echoes are ahead, a stronger right echo is to the right.
  Config c; Detection d[2];
  Reading a = at(300, 50), b = at(300, 50);
  CHECK(fuse(&a, &b, 75, c, d) == 1 && near(d[0].x, 0, 1) && near(d[0].y, 300, 1));
  b = at(300, 90);
  CHECK(fuse(&a, &b, 75, c, d) == 1 && d[0].x > 30);
  c.swap = true;
  CHECK(fuse(&a, &b, 75, c, d) == 1 && d[0].x < -30);
  c.swap = false;
  b = at(550, 60);
  CHECK(fuse(&a, &b, 75, c, d) == 2 && d[0].x < 0 && d[1].x > 0);
  CHECK(fuse(&a, nullptr, 75, c, d) == 1 && d[0].x < 0);
  CHECK(fuse(nullptr, nullptr, 75, c, d) == 0);

  // WIDE: recovers known positions from exact distances.
  c.mode = Config::WIDE; c.baselineCm = 200;
  const float pts[][2] = {{0, 300}, {120, 350}, {-200, 250}, {50, 500}};
  for (auto& q : pts) {
    a = at(hypotf(q[0] + 100, q[1]), 50);
    b = at(hypotf(q[0] - 100, q[1]), 50);
    CHECK(fuse(&a, &b, 75, c, d) == 1 && near(d[0].x, q[0], 3) && near(d[0].y, q[1], 3));
  }

  // Tracker: stable id, glitch filtering, timeout.
  Tracker t; Detection q = polar(300, 0, 50, true);
  t.update(&q, 1, 0);
  CHECK(!Tracker::visible(t.tracks[0]));
  for (int i = 1; i < 10; i++) { q.x += 5; t.update(&q, 1, i * 50); }
  CHECK(Tracker::visible(t.tracks[0]) && t.tracks[0].id == 1 && !t.tracks[1].active);
  t.update(nullptr, 0, 2000);
  CHECK(!t.tracks[0].active);

  // C4001 text output, including command replies, noise and cut-off lines.
  C4001Parser q4;
  auto text = [&](const char* m) {
    C4001Parser::Event last = C4001Parser::NONE;
    for (; *m; m++) { C4001Parser::Event e = q4.feed(*m); if (e != C4001Parser::NONE) last = e; }
    return last;
  };
  CHECK(text("$DFDMD,1,1,2.530,-0.400,1834, , *\r\n") == C4001Parser::TARGET);
  CHECK(near(q4.rangeM, 2.53, 0.001) && near(q4.speed, -0.4, 0.001) && near(q4.energy, 1834, 0.1));
  CHECK(text("$DFDMD,0, , , , , , *\r\n") == C4001Parser::NO_TARGET);
  CHECK(text("$DFHPD,1, , , *\r\n") == C4001Parser::PRESENCE);
  CHECK(text("Done\r\n") == C4001Parser::TEXT);
  CHECK(text("\x80\xff\x01") == C4001Parser::NONE);
  CHECK(text("$DFDMD,1,1,2.$DFDMD,1,1,4.000,0.1,900, , *") == C4001Parser::TARGET && near(q4.rangeM, 4, 0.001));
  CHECK(text("$DFDMD,1,1*") == C4001Parser::NONE);
  // Large energies without gates still steer the bearing.
  c = Config(); c.sensor = C4001;
  a = Reading(); a.state = 1; a.moveCm = 800; a.moveEnergy = 1000;
  b = a; b.moveEnergy = 3000;
  CHECK(fuse(&a, &b, 50, c, d) == 1 && d[0].x > 100);

  // LD2450 report: one target at x -782 mm, y 1713 mm, speed -16 cm/s.
  std::vector<uint8_t> f = {0xAA,0xFF,3,0, 0x0E,3,0xB1,0x86,0x10,0,0x40,1, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0x55,0xCC};
  Ld2450Parser q5;
  auto reports = [&](const std::vector<uint8_t>& v) { int n = 0; for (uint8_t x : v) n += q5.feed(x); return n; };
  CHECK(reports({0xAA, 0xAA, 0xFF, 0x00}) == 0);
  CHECK(reports(f) == 1 && q5.targets[0].xMm == -782 && q5.targets[0].yMm == 1713 && q5.targets[0].speedCms == -16);
  CHECK(q5.targets[0].present() && !q5.targets[1].present());
  f[28] = 0;
  CHECK(reports(f) == 0);
  c = Config();
  Detection e = fromLd2450(q5.targets[0], true, c);
  CHECK(near(e.x, -78.2f, 0.1f) && near(e.y, 171.3f, 0.1f));
  c.swap = true;
  CHECK(near(fromLd2450(q5.targets[0], true, c).x, 78.2f, 0.1f));

  // Three people keep separate tracks.
  Tracker t3;
  Detection three[3] = {polar(200, -40, 20, true), polar(350, 0, 20, true), polar(300, 45, 20, true)};
  for (int i = 0; i < 5; i++) t3.update(three, 3, i * 50);
  CHECK(Tracker::visible(t3.tracks[0]) && Tracker::visible(t3.tracks[1]) && Tracker::visible(t3.tracks[2]));
  CHECK(t3.tracks[2].id == 3);

  // Motion: learns the gyro's offset at rest, then measures turns around the
  // vertical whichever way up the chip is mounted.
  for (int axis = 0; axis < 3; axis++)
    for (int sign = -1; sign <= 1; sign += 2) {
      MotionEstimator m;
      float off[3] = {3, -2, 5}, acc[3] = {0, 0, 0};
      acc[axis] = sign;
      float total = 0;
      for (int i = 0; i < 150; i++) total += m.update(off, acc, 0.01f, 60);
      CHECK(m.calibrated && !m.swinging && near(total, 0, 0.1f));
      float g[3] = {off[0], off[1], off[2]};
      g[axis] += sign * 30;  // slow turn to the left, 30 degrees/s for 1 s
      for (int i = 0; i < 100; i++) total += m.update(g, acc, 0.01f, 60);
      CHECK(near(total, 30, 0.5f) && !m.swinging);
      g[axis] += sign * 70;
      for (int i = 0; i < 20; i++) m.update(g, acc, 0.01f, 60);
      CHECK(m.swinging);
      for (int i = 0; i < 30; i++) m.update(off, acc, 0.01f, 60);
      CHECK(m.swinging);
      for (int i = 0; i < 20; i++) m.update(off, acc, 0.01f, 60);
      CHECK(!m.swinging);
    }
  {  // Never at rest: stays uncalibrated and has no effect.
    MotionEstimator m;
    float total = 0;
    for (int i = 0; i < 500; i++) {
      float g[3] = {0, 0, i % 2 ? 200.0f : 0.0f}, acc[3] = {0, 0, 1};
      total += m.update(g, acc, 0.01f, 60);
    }
    CHECK(!m.calibrated && !m.swinging && total == 0);
  }
  {  // Turning left moves a target ahead to the right; holding keeps it alive.
    Tracker k;
    Detection h = polar(300, 0, 20, true);
    for (int i = 0; i < 5; i++) k.update(&h, 1, i * 50);
    k.turned(30);
    CHECK(near(k.tracks[0].d.x, 150, 1) && near(k.tracks[0].d.y, 259.8f, 1));
    k.hold(1000);
    k.update(nullptr, 0, 1500);
    CHECK(k.tracks[0].active);
    k.turned(50);
    CHECK(!k.tracks[0].active);
  }

  {  // Sound: silent until asked, audible, never clipped, fades out.
    Synth y;
    int16_t pcm[Synth::RATE / 2];
    auto peak = [&] { y.fill(pcm, Synth::RATE / 2); int p = 0; for (int16_t v : pcm) if (abs(v) > p) p = abs(v); return p; };
    CHECK(peak() == 0);
    y.play(1000, 0.25f, 0.7f);
    y.play(110, 0.05f, 0.6f, true);
    int p = peak();
    CHECK(p > 15000 && p < 32000);
    CHECK(peak() == 0);
    for (int i = 0; i < 50; i++) y.play(500, 0.1f, 0.2f);  // too many: dropped
    peak();
    CHECK(peak() == 0);
  }

  printf(failures ? "%d FAILED\n" : "all tests passed\n", failures);
  return failures != 0;
}
