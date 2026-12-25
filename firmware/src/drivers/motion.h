#pragma once
// Works out how the handheld unit itself is turning, from gyro and accelerometer
// samples. No Arduino dependency. The chip can be mounted in any orientation:
// gravity shows which way is up, and turning is measured around that axis.
#include <math.h>

class MotionEstimator {
 public:
  bool calibrated = false;  // false until the unit has rested for about a second
  bool swinging = false;    // turning too fast for the radar to be trusted
  float rateDps = 0;        // total turning speed

  // gyro in degrees/s, acc in g, dt in seconds. Returns the turn in degrees
  // around the vertical since the last sample; positive is to the left.
  float update(const float gyro[3], const float acc[3], float dt, float limitDps) {
    calibrate(gyro, acc, dt);
    if (!calibrated) return 0;

    float w[3];
    for (int i = 0; i < 3; i++) w[i] = gyro[i] - bias_[i];
    rateDps = sqrtf(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]);
    if (rateDps > limitDps) {
      swinging = true;
      calmS_ = 0;
    } else if (swinging && rateDps < limitDps / 2) {
      calmS_ += dt;
      if (calmS_ > 0.4f) swinging = false;  // gives the radar time to settle
    } else {
      calmS_ = 0;
    }

    // Carry "up" along with the rotation, then pull it slowly towards gravity.
    const float k = 0.01745329252f * dt;
    float u[3] = {up_[0] + k * (up_[1] * w[2] - up_[2] * w[1]),
                  up_[1] + k * (up_[2] * w[0] - up_[0] * w[2]),
                  up_[2] + k * (up_[0] * w[1] - up_[1] * w[0])};
    float g = norm(acc);
    if (g > 0.8f && g < 1.2f)
      for (int i = 0; i < 3; i++) u[i] += 0.02f * (acc[i] / g - u[i]);
    float n = norm(u);
    if (n > 0.1f)
      for (int i = 0; i < 3; i++) up_[i] = u[i] / n;
    return (w[0] * up_[0] + w[1] * up_[1] + w[2] * up_[2]) * dt;
  }

 private:
  float bias_[3] = {0}, up_[3] = {0, 0, 1};
  float calmS_ = 0;
  // One-second window used to notice that the unit is resting.
  float lo_[6], hi_[6], sum_[6], windowS_ = 0;
  int count_ = 0;

  static float norm(const float v[3]) {
    return sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
  }

  // Every gyro reads slightly off zero, so measure that whenever it is at rest.
  void calibrate(const float gyro[3], const float acc[3], float dt) {
    for (int i = 0; i < 6; i++) {
      float v = i < 3 ? gyro[i] : acc[i - 3];
      if (count_ == 0) lo_[i] = hi_[i] = v, sum_[i] = 0;
      lo_[i] = fminf(lo_[i], v);
      hi_[i] = fmaxf(hi_[i], v);
      sum_[i] += v;
    }
    count_++;
    windowS_ += dt;
    if (windowS_ < 1 || count_ < 20) return;
    bool resting = true;
    float mean[6];
    for (int i = 0; i < 6; i++) {
      mean[i] = sum_[i] / count_;
      if (hi_[i] - lo_[i] > (i < 3 ? 1.5f : 0.06f)) resting = false;
      if (i < 3 && fabsf(mean[i]) > 25) resting = false;
    }
    float g = norm(mean + 3);
    if (resting && g > 0.8f && g < 1.2f) {
      for (int i = 0; i < 3; i++) {
        bias_[i] = mean[i];
        if (!calibrated) up_[i] = mean[i + 3] / g;
      }
      calibrated = true;
    }
    count_ = 0;
    windowS_ = 0;
  }
};
