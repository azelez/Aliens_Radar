#pragma once
// Optional MPU6050 on I2C. If it is missing or stops answering, `enabled` is
// false and everything else carries on. It is looked for again every 5 seconds.
#include "drivers/motion.h"
#include "hal/hal.h"

class Mpu6050 {
 public:
  bool enabled = false;
  MotionEstimator motion;

  // Pass null on a board without I2C.
  void begin(hal::I2c* bus) {
    bus_ = bus;
    if (!bus_) return;
    bus_->begin();
    probe();
  }

  bool ready() const { return enabled && motion.calibrated; }
  bool swinging() const { return ready() && motion.swinging; }

  // Returns degrees turned to the left since the last call (0 when disabled).
  float loop(float limitDps) {
    uint32_t now = hal::millis();
    if (!enabled) {
      if (bus_ && now - probedMs_ > 5000) probe();
      return 0;
    }
    if (now - sampledMs_ < 10) return 0;
    float dt = fminf((now - sampledMs_) / 1000.0f, 0.1f);
    sampledMs_ = now;
    float gyro[3], acc[3];
    if (!read(gyro, acc)) {
      if (++failures_ >= 5) {
        enabled = false;
        probedMs_ = now;
        hal::print("MPU6050 stopped answering: disabled\n");
      }
      return 0;
    }
    failures_ = 0;
    return motion.update(gyro, acc, dt, limitDps);
  }

 private:
  hal::I2c* bus_ = nullptr;
  uint8_t address_ = 0x68;
  int failures_ = 0;
  uint32_t probedMs_ = 0, sampledMs_ = 0;

  bool write(uint8_t reg, uint8_t value) { return bus_->write(address_, reg, value); }

  void probe() {
    probedMs_ = hal::millis();
    for (uint8_t a : {0x68, 0x69}) {  // 0x69 if the AD0 pin is high
      address_ = a;
      uint8_t id = 0;
      if (!bus_->read(a, 0x75, &id, 1)) continue;
      // Boards sold as MPU6050 often carry a compatible MPU6500/9250 family chip.
      if (id != 0x68 && id != 0x70 && id != 0x71 && id != 0x72 && id != 0x98) continue;
      bool ok = write(0x6B, 0x01)      // wake up
                && write(0x1A, 0x03)   // ~44 Hz low-pass
                && write(0x1B, 0x10)   // +/-1000 degrees/s
                && write(0x1C, 0x08);  // +/-4 g
      if (!ok) continue;
      motion = MotionEstimator();
      failures_ = 0;
      sampledMs_ = hal::millis();
      enabled = true;
      hal::print("MPU6050 found at 0x%02X\n", a);
      return;
    }
  }

  bool read(float gyro[3], float acc[3]) {
    uint8_t b[14];
    if (!bus_->read(address_, 0x3B, b, sizeof b)) return false;
    bool any = false;
    for (uint8_t v : b) any |= v != 0;
    if (!any) return false;  // asleep after a power glitch
    for (int i = 0; i < 3; i++) {
      acc[i] = int16_t(b[i * 2] << 8 | b[i * 2 + 1]) / 8192.0f;
      gyro[i] = int16_t(b[8 + i * 2] << 8 | b[9 + i * 2]) / 32.8f;
    }
    return true;
  }
};
