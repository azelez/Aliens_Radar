#pragma once
// Draws the tracker screen into a Canvas.
#include <stdio.h>

#include "app/fusion.h"
#include "common/canvas.h"

struct ViewState {
  const Tracker* tracker = nullptr;
  float rangeM = 6;         // distance at the edge of the fan
  float phase = 0;          // 0 to 1 through the current pulse
  float nearestM = -1;      // negative: no target
  const char* message = "";
  bool alert = false;       // message is a problem
  const char* network = "";
};

class RadarView {
 public:
  static constexpr uint8_t ALERT = 14;

  RadarView() {
    for (int i = 0; i <= STEPS; i++) {
      float a = (i * 2.0f / STEPS - 1) * 60 * DEG;
      sin_[i] = sinf(a);
      cos_[i] = cosf(a);
    }
    for (int i = 0; i < 14; i++) {  // dark green to near white
      float k = i / 13.0f, w = k > 0.75f ? (k - 0.75f) * 4 : 0;
      palette[i] = rgb(8 + 60 * k + 187 * w, 14 + 226 * k + 15 * w, 10 + 130 * k + 115 * w);
    }
    palette[0] = rgb(0, 6, 3);
    palette[ALERT] = rgb(255, 130, 90);
    palette[15] = rgb(255, 255, 255);
  }

  uint16_t palette[16];

  // Fits the layout to the canvas size.
  void begin(const Canvas& c) {
    scale_ = c.height() / 240.0f;
    cx_ = c.width() / 2;
    cy_ = c.height() - lroundf(44 * scale_);
    r_ = cy_ - 20;
    small_ = c.height() > 240 ? 2 : 1;
  }

  void draw(Canvas& c, const ViewState& v) const {
    c.clear();
    pulse(c, v.phase);
    grid(c, v.rangeM);
    for (const Track& t : v.tracker->tracks)
      if (Tracker::visible(t)) blob(c, t.d, v);
    for (const Track& t : v.tracker->tracks)
      if (Tracker::visible(t)) core(c, t.d, v.rangeM);

    c.text(4, 4, v.network, 6, small_);
    digits(c, 6, c.height() - lroundf(34 * scale_), v.nearestM);
    int size = small_ + 1;
    c.text(c.width() - 2 - Canvas::textWidth(v.message, size), c.height() - 24 * size / 2, v.message,
           v.alert ? ALERT : 11, size);
  }

 private:
  static constexpr int STEPS = 520;
  int cx_ = 160, cy_ = 196, r_ = 176, small_ = 1;
  float scale_ = 1;
  float sin_[STEPS + 1], cos_[STEPS + 1];

  static uint16_t rgb(float r, float g, float b) {
    return (uint16_t(r) >> 3) << 11 | (uint16_t(g) >> 2) << 5 | uint16_t(b) >> 3;
  }

  // Part of a circle; from and to count steps across the 120 degree fan.
  void arc(Canvas& c, float r, uint8_t color, int from = 0, int to = STEPS) const {
    if (from < 0) from = 0;
    if (to > STEPS) to = STEPS;
    for (int i = from; i <= to; i++)
      c.light(lroundf(cx_ + r * sin_[i]), lroundf(cy_ - r * cos_[i]), color);
  }

  void grid(Canvas& c, float rangeM) const {
    for (int k = 1; k <= 4; k++) {
      arc(c, r_ * k / 4.0f, 4);
      char label[12];
      snprintf(label, sizeof label, "%g", rangeM * k / 4);
      c.text(cx_ + 4, cy_ - r_ * k / 4 + 4, label, 7, small_);
    }
    for (int k = 0; k <= 8; k++) {
      int i = k * STEPS / 8;
      for (float r = r_ * 0.08f; r < r_; r++)
        c.light(lroundf(cx_ + r * sin_[i]), lroundf(cy_ - r * cos_[i]), 4);
    }
  }

  void pulse(Canvas& c, float phase) const {
    float strength = 6 * (1 - phase);
    const int width = lroundf(24 * scale_);
    for (int k = 0; k < width; k++) {
      float r = phase * r_ - k;
      int color = lroundf(strength * (1 - float(k) / width));
      if (r > 1 && color > 0) arc(c, r, color);
    }
  }

  bool place(const Detection& d, float rangeM, float& r, float& deg) const {
    r = hypotf(d.x, d.y) / 100 / rangeM * r_;
    deg = atan2f(d.x, d.y) / DEG;
    return r <= r_ && fabsf(deg) <= 60;
  }

  // A glowing arc: range is fairly good, bearing is approximate.
  void blob(Canvas& c, const Detection& d, const ViewState& v) const {
    float r, deg;
    if (!place(d, v.rangeM, r, deg)) return;
    float since = v.phase - r / r_;  // flares as the pulse passes, then fades
    if (since < 0) since += 1;
    float glow = (0.45f + 0.55f * expf(-3 * since)) * (d.moving ? 1 : 0.6f);
    float spread = fminf(atan2f(d.errCm, fmaxf(hypotf(d.x, d.y), 10)) / DEG, 35);
    float mid = (deg + 60) / 120 * STEPS, half = spread / 120 * STEPS + 10;
    const int thick = lroundf(8 * scale_);
    for (int dr = -thick; dr <= thick; dr++)
      for (int i = int(mid - half); i <= int(mid + half); i++) {
        if (i < 0 || i > STEPS || r + dr < 1) continue;
        float a = (i - mid) / half, b = dr / (thick + 0.5f), q = 1 - a * a - b * b;
        if (q > 0)
          c.light(lroundf(cx_ + (r + dr) * sin_[i]), lroundf(cy_ - (r + dr) * cos_[i]),
                  lroundf(12 * glow * q));
      }
  }

  void core(Canvas& c, const Detection& d, float rangeM) const {
    float r, deg;
    if (!place(d, rangeM, r, deg)) return;
    int x = lroundf(cx_ + r * sinf(deg * DEG)), y = lroundf(cy_ - r * cosf(deg * DEG));
    const int size = lroundf(4 * scale_);
    for (int j = -size; j <= size; j++)
      for (int i = -size; i <= size; i++)
        if (i * i + j * j <= size * size + 1) c.light(x + i, y + j, d.moving ? 13 : 9);
  }

  // Seven-segment distance, such as 04.1 m.
  void digits(Canvas& c, int x, int y, float metres) const {
    static const uint8_t SEG[] = {0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F};
    int tenths = metres < 0 ? -1 : int(fminf(lroundf(metres * 10), 999));
    const int W = lroundf(14 * scale_), H = lroundf(28 * scale_), T = lroundf(4 * scale_);
    for (int k = 0; k < 3; k++) {
      int value = tenths < 0 ? -1 : k == 0 ? tenths / 100 : k == 1 ? tenths / 10 % 10 : tenths % 10;
      uint8_t s = value < 0 ? 0x40 : SEG[value];
      uint8_t on = tenths < 0 ? 6 : 13;
      auto seg = [&](int bit, int dx, int dy, int w, int h) {
        c.rect(x + dx, y + dy, w, h, s >> bit & 1 ? on : 1);
      };
      seg(0, 2, 0, W - 4, T);
      seg(1, W - T, 2, T, H / 2 - 3);
      seg(2, W - T, H / 2 + 1, T, H / 2 - 3);
      seg(3, 2, H - T, W - 4, T);
      seg(4, 0, H / 2 + 1, T, H / 2 - 3);
      seg(5, 0, 2, T, H / 2 - 3);
      seg(6, 2, H / 2 - T / 2, W - 4, T);
      x += W + 5;
      if (k == 1) {
        c.rect(x - 1, y + H - T, T, T, on);
        x += 7;
      }
    }
    c.text(x + 2, y + H - 7 * (small_ + 1), "M", 9, small_ + 1);
  }
};
