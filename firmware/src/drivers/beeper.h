#pragma once
// Beeps for a passive piezo buzzer: one tone at a time, so the tick and the
// ping follow each other. Pitches are kept where small piezos are loudest.
#include <math.h>
#include <stdint.h>

#include "hal/hal.h"

class Beeper {
 public:
  // nearestM below 0 means no target: tick only. volume is 0 to 1.
  void pulse(hal::Buzzer* buzzer, uint32_t now, float nearestM, float volume) {
    buzzer_ = buzzer;
    startMs_ = now;
    volume_ = volume;
    pingHz_ = nearestM < 0 ? 0 : uint32_t(2000 + 2000 * fmaxf(0, 1 - nearestM / 6));
    active_ = true;
    loop(now);
  }

  void loop(uint32_t now) {
    if (!active_) return;
    uint32_t t = now - startMs_;
    if (t < TICK_MS) {
      buzzer_->tone(1000, 0.4f * volume_);
    } else if (pingHz_ && t >= PING_AT_MS && t < PING_AT_MS + PING_MS) {
      buzzer_->tone(pingHz_, volume_ * (1 - float(t - PING_AT_MS) / PING_MS));  // fades out
    } else {
      buzzer_->tone(0, 0);
      active_ = pingHz_ && t < PING_AT_MS;
    }
  }

  void stop() {
    if (active_) buzzer_->tone(0, 0);
    active_ = false;
  }

 private:
  static constexpr uint32_t TICK_MS = 15, PING_AT_MS = 60, PING_MS = 160;
  hal::Buzzer* buzzer_ = nullptr;
  uint32_t startMs_ = 0, pingHz_ = 0;
  float volume_ = 0;
  bool active_ = false;
};
