#pragma once
// Makes fading tones. play() runs in the main loop and fill() in the audio task;
// a small ring buffer passes requests between them without locks.
#include <math.h>
#include <stdint.h>

#include <atomic>

class Synth {
 public:
  static constexpr uint32_t RATE = 22050;

  // volume is 0 to 1. Dropped if too many tones are waiting.
  void play(float hz, float seconds, float volume, bool square = false) {
    uint32_t h = head_.load(std::memory_order_relaxed);
    if (h - tail_.load(std::memory_order_acquire) >= QUEUE) return;
    Tone& t = queue_[h % QUEUE];
    t.step = hz / RATE;
    t.left = uint32_t(seconds * RATE);
    t.level = volume;
    t.decay = t.left ? expf(-6.0f / t.left) : 0;
    t.phase = 0;
    t.square = square;
    head_.store(h + 1, std::memory_order_release);
  }

  void fill(int16_t* out, size_t n) {
    uint32_t k = tail_.load(std::memory_order_relaxed);
    while (k != head_.load(std::memory_order_acquire)) {
      for (Tone& v : voices_)
        if (!v.left) { v = queue_[k % QUEUE]; break; }
      tail_.store(++k, std::memory_order_release);
    }
    for (size_t i = 0; i < n; i++) {
      float sum = 0;
      for (Tone& v : voices_) {
        if (!v.left) continue;
        sum += v.level * (v.square ? (v.phase < 0.5f ? 0.5f : -0.5f) : sinf(v.phase * 6.2831853f));
        v.phase += v.step;
        if (v.phase >= 1) v.phase -= 1;
        v.level *= v.decay;
        v.left--;
      }
      out[i] = int16_t(32000 * (sum > 1 ? 1 : sum < -1 ? -1 : sum));
    }
  }

 private:
  struct Tone {
    float step = 0, phase = 0, level = 0, decay = 0;
    uint32_t left = 0;
    bool square = false;
  };
  static constexpr uint32_t QUEUE = 8;
  Tone queue_[QUEUE], voices_[4];
  std::atomic<uint32_t> head_{0}, tail_{0};
};
