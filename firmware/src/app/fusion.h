#pragma once
// Turns radar readings into positions: combines two distance-only radars, or
// converts the positions one LD2450 reports.
// No Arduino dependency, so it can be tested on a computer.
//
// Coordinates: centimetres, origin midway between the sensors,
// x to the right, y forward. Bearing 0 is straight ahead, positive is right.
#include <math.h>

#include "drivers/ld2410.h"
#include "drivers/ld2450.h"

// LD2410C and C4001 are used in pairs of the same type. LD2450 is used alone.
enum SensorType { LD2410C = 0, C4001 = 1, LD2450 = 2 };
constexpr int MAX_TARGETS = 3;

constexpr float DEG = 0.01745329252f;
constexpr float MAX_BEARING = 60;  // LD2410C sees about +/-60 degrees, C4001 +/-50

enum SoundType { AMPLIFIER = 0, BUZZER = 1 };

struct Config {
  // The tracker's own screen and speaker
  int screen = 1;        // ScreenType: 0 off, 1 is 2.8" ILI9341, 2 is 3.5" ILI9488
  bool flip = false;     // screen mounted upside down
  float rangeM = 6;      // shown on that screen
  int sound = AMPLIFIER;  // SoundType: what plays the sounds
  float volume = 50;     // 0 to 100, 0 is silent
  float vibration = 100;  // 0 to 100: strength for a very close target, 0 is off

  float turnLimitDps = 60;  // with an MPU6050: ignore the radar when turning faster
  // SPLAY: boards side by side, angled outward. Bearing comes from comparing
  //        echo strength. Coarse, but works in a handheld unit.
  // WIDE:  boards fixed apart. Bearing comes from the two distances.
  enum Mode { SPLAY = 0, WIDE = 1 };
  int sensor = LD2410C;
  int mode = SPLAY;
  float baselineCm = 10;  // distance between the boards
  float splayDeg = 30;    // each board's outward angle
  float gain = 1.5f;      // SPLAY: how far an energy difference swings the bearing
  float trimDeg = 0;      // added to every bearing
  bool swap = false;      // exchange the two boards, or mirror a single LD2450
};

struct Detection {
  float x = 0, y = 0;
  float errCm = 0;  // rough sideways uncertainty (+/-)
  bool moving = false;
};

inline float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

inline Detection polar(float r, float deg, float errCm, bool moving) {
  Detection d;
  d.x = r * sinf(deg * DEG);
  d.y = r * cosf(deg * DEG);
  d.errCm = errCm;
  d.moving = moving;
  return d;
}

// Strongest echo within one gate of the given range.
inline float energyAt(const Reading& r, float rangeCm, float gateCm, bool moving) {
  if (!r.engineering) {
    return r.detected() && fabsf(r.rangeCm() - rangeCm) < 1.5f * gateCm
               ? (r.moving() ? r.moveEnergy : r.stillEnergy)
               : 0;
  }
  const uint8_t* g = moving ? r.moveGate : r.stillGate;
  int c = int(rangeCm / gateCm);
  float best = 0;
  for (int i = c - 1; i <= c + 1; i++)
    if (i >= 0 && i < LD_GATES && g[i] > best) best = g[i];
  return best;
}

// Returns the number of detections written to out (0 to 2).
// Pass nullptr for a sensor that is offline.
inline int fuse(const Reading* left, const Reading* right, float gateCm, const Config& c,
                Detection out[2]) {
  const Reading* s[2] = {c.swap ? right : left, c.swap ? left : right};
  const float heading[2] = {-c.splayDeg, c.splayDeg};
  bool hit[2];
  for (int i = 0; i < 2; i++) hit[i] = s[i] && s[i]->detected();
  if (!hit[0] && !hit[1]) return 0;

  auto bearing = [&](float deg) { return clampf(deg + c.trimDeg, -MAX_BEARING, MAX_BEARING); };
  auto single = [&](int i) {
    float r = s[i]->rangeCm();
    return polar(r, bearing(heading[i]), r * 0.5f, s[i]->moving());
  };
  auto byEnergy = [&](float r, bool moving) {
    float e0 = energyAt(*s[0], r, gateCm, moving), e1 = energyAt(*s[1], r, gateCm, moving);
    float ratio = e0 + e1 > 0 ? (e1 - e0) / (e0 + e1) : 0;
    float deg = c.splayDeg * clampf(c.gain * ratio, -1.5f, 1.5f);
    return polar(r, bearing(deg), r * 0.35f, moving);
  };

  if (hit[0] && hit[1]) {
    float r0 = s[0]->rangeCm(), r1 = s[1]->rangeCm();
    bool moving = s[0]->moving() || s[1]->moving();
    bool wide = c.mode == Config::WIDE && c.baselineCm > 0;
    // Ranges that differ by more than geometry plus noise are two people.
    if (fabsf(r0 - r1) > (wide ? c.baselineCm : 0) + 1.2f * gateCm) {
      out[0] = single(0);
      out[1] = single(1);
      return 2;
    }
    if (!wide) {
      out[0] = byEnergy((r0 + r1) / 2, moving);
      return 1;
    }
    float b = c.baselineCm;
    float r = sqrtf(fmaxf((r0 * r0 + r1 * r1) / 2 - b * b / 4, 100.0f));
    float sine = clampf((r0 * r0 - r1 * r1) / (2 * b * r), -1, 1);
    float deg = bearing(asinf(sine) / DEG);
    float err = 30 * r / (b * cosf(deg * DEG));  // assumes ~30 cm of range noise
    out[0] = polar(r, deg, fminf(err, r), moving);
    return 1;
  }

  int i = hit[0] ? 0 : 1;
  // The other board may hold an echo too weak to count as a detection by itself.
  if (c.mode == Config::SPLAY && s[0] && s[1])
    out[0] = byEnergy(s[i]->rangeCm(), s[i]->moving());
  else
    out[0] = single(i);
  return 1;
}

// Position from one LD2450 target.
inline Detection fromLd2450(const Ld2450Target& t, bool moving, const Config& c) {
  float x = (c.swap ? -t.xMm : t.xMm) / 10.0f, y = t.yMm / 10.0f;
  float r = hypotf(x, y);
  return polar(r, atan2f(x, y) / DEG + c.trimDeg, r * 0.1f, moving);
}

struct Track {
  bool active = false;
  uint32_t id = 0, seenMs = 0, hits = 0;
  Detection d;
};

// Smooths detections over time and keeps a stable id for each target.
class Tracker {
 public:
  static constexpr int N = MAX_TARGETS;
  Track tracks[N];

  void update(const Detection* det, int n, uint32_t now) {
    bool used[N] = {false};
    for (int k = 0; k < n; k++) {
      int best = -1;
      float bestDist = 200;  // cm; a bigger jump starts a new track
      for (int i = 0; i < N; i++) {
        if (!tracks[i].active || used[i]) continue;
        float dist = hypotf(tracks[i].d.x - det[k].x, tracks[i].d.y - det[k].y);
        if (dist < bestDist) bestDist = dist, best = i;
      }
      if (best >= 0) {
        Detection& d = tracks[best].d;
        d.x += ALPHA * (det[k].x - d.x);
        d.y += ALPHA * (det[k].y - d.y);
        d.errCm += ALPHA * (det[k].errCm - d.errCm);
        d.moving = det[k].moving;
      } else {
        for (int i = 0; i < N && best < 0; i++)
          if (!tracks[i].active) best = i;
        for (int i = 0; i < N && best < 0; i++)
          if (!used[i]) best = i;
        if (best < 0) continue;
        tracks[best] = Track();
        tracks[best].active = true;
        tracks[best].id = ++lastId_;
        tracks[best].d = det[k];
      }
      used[best] = true;
      tracks[best].seenMs = now;
      tracks[best].hits++;
    }
    for (Track& t : tracks)
      if (t.active && now - t.seenMs > HOLD_MS) t.active = false;
  }

  // The unit turned left by this many degrees, so targets shift to the right.
  void turned(float leftDeg) {
    float c = cosf(leftDeg * DEG), s = sinf(leftDeg * DEG);
    for (Track& t : tracks) {
      if (!t.active) continue;
      float x = t.d.x * c + t.d.y * s, y = t.d.y * c - t.d.x * s;
      t.d.x = x;
      t.d.y = y;
      if (fabsf(atan2f(x, y)) > 75 * DEG) t.active = false;  // out of view
    }
  }

  // Keeps targets alive while the radar is being ignored.
  void hold(uint32_t elapsedMs) {
    for (Track& t : tracks) t.seenMs += elapsedMs;
  }

  // Requiring a few hits filters out single-frame glitches.
  static bool visible(const Track& t) { return t.active && t.hits >= 3; }

 private:
  static constexpr float ALPHA = 0.3f;
  static constexpr uint32_t HOLD_MS = 700;
  uint32_t lastId_ = 0;
};
