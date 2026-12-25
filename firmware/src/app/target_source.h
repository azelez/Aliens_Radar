#pragma once
// Gives the app positions, whichever radar is connected. To support a new radar:
// write a driver, add a TargetSource here, and extend SensorType and makeSource().
#include <memory>

#include "app/fusion.h"
#include "bsp/board.h"
#include "drivers/c4001_radar.h"
#include "drivers/ld2410_radar.h"
#include "drivers/ld2450_radar.h"

class TargetSource {
 public:
  virtual ~TargetSource() {}
  virtual const char* name() const = 0;
  virtual void begin() = 0;
  virtual void loop() = 0;
  virtual void end() = 0;
  virtual int detect(const Config& config, Detection out[MAX_TARGETS]) = 0;
  virtual int radarCount() const = 0;
  virtual const Radar& radar(int i) const = 0;
};

// Two distance-only radars of the same type, combined by fuse().
template <class Driver>
class PairSource : public TargetSource {
 public:
  PairSource(const char* name, const Board& b)
      : name_(name), left_(*b.radar[0]), right_(b.radar[1] ? new Driver(*b.radar[1]) : nullptr) {}

  const char* name() const override { return name_; }
  void begin() override { left_.begin(); if (right_) right_->begin(); }
  void loop() override { left_.loop(); if (right_) right_->loop(); }
  void end() override { left_.end(); if (right_) right_->end(); }
  int detect(const Config& config, Detection out[MAX_TARGETS]) override {
    float gate = right_ ? fmaxf(left_.gateCm, right_->gateCm) : left_.gateCm;
    return fuse(left_.reading(), right_ ? right_->reading() : nullptr, gate, config, out);
  }
  int radarCount() const override { return right_ ? 2 : 1; }
  const Radar& radar(int i) const override { return i ? *right_ : left_; }

 private:
  const char* name_;
  Driver left_;
  std::unique_ptr<Driver> right_;
};

// One LD2450, which reports positions itself.
class Ld2450Source : public TargetSource {
 public:
  explicit Ld2450Source(const Board& b) : radar_(*b.radar[0]) {}

  const char* name() const override { return "LD2450"; }
  void begin() override { radar_.begin(); }
  void loop() override { radar_.loop(); }
  void end() override { radar_.end(); }
  int detect(const Config& config, Detection out[MAX_TARGETS]) override {
    int n = 0;
    for (int i = 0; radar_.online() && i < LD2450_TARGETS; i++)
      if (radar_.target(i).present())
        out[n++] = fromLd2450(radar_.target(i), radar_.moving(i), config);
    return n;
  }
  int radarCount() const override { return 1; }
  const Radar& radar(int) const override { return radar_; }

 private:
  Ld2450Radar radar_;
};

inline std::unique_ptr<TargetSource> makeSource(int sensor, const Board& b) {
  switch (sensor) {
    case LD2450: return std::unique_ptr<TargetSource>(new Ld2450Source(b));
    case C4001: return std::unique_ptr<TargetSource>(new PairSource<C4001Radar>("C4001", b));
    default: return std::unique_ptr<TargetSource>(new PairSource<Ld2410Radar>("LD2410C", b));
  }
}
