#pragma once
// Vibration pulses that get stronger as the nearest target gets closer.
#include <math.h>
#include <stdint.h>

#include "hal/hal.h"

class Haptic {
 public:
  // nearestM below 0 means no target: no vibration. strength is 0 to 1.
  void pulse(hal::Vibrator* motor, uint32_t now, float nearestM, float strength) {
    if (nearestM < 0 || strength <= 0) return;
    motor_ = motor;
    startMs_ = now;
    float closeness = fminf(1, fmaxf(0, 1 - nearestM / FAR_M));
    power_ = MIN_POWER + (1 - MIN_POWER) * closeness * fminf(1, strength);
    active_ = true;
    loop(now);
  }

  void loop(uint32_t now) {
    if (!active_) return;
    uint32_t t = now - startMs_;
    if (t >= PULSE_MS) stop();
    else motor_->set(t < KICK_MS ? 1 : power_);  // full power briefly, to get it spinning
  }

  void stop() {
    if (active_) motor_->set(0);
    active_ = false;
  }

 private:
  static constexpr uint32_t KICK_MS = 20, PULSE_MS = 250;
  static constexpr float FAR_M = 6;         // weakest from here outwards
  static constexpr float MIN_POWER = 0.4f;  // small motors stall below about this
  hal::Vibrator* motor_ = nullptr;
  uint32_t startMs_ = 0;
  float power_ = 0;
  bool active_ = false;
};
