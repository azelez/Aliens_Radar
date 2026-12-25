#pragma once
// HLK-LD2450 report parser. No Arduino dependency.
// Report: AA FF 03 00, then 3 targets of 8 bytes (x mm, y mm, speed cm/s,
// resolution mm, little-endian), then 55 CC. An empty slot is all zeros.
// Command replies use the LD2410 framing, so Ld2410Parser reads those.
#include <stddef.h>
#include <stdint.h>
#include <string.h>

constexpr int LD2450_TARGETS = 3;

struct Ld2450Target {
  int16_t xMm = 0, yMm = 0, speedCms = 0;
  bool present() const { return xMm != 0 || yMm != 0; }
};

class Ld2450Parser {
 public:
  Ld2450Target targets[LD2450_TARGETS];

  // Returns true when a complete report has been read.
  bool feed(uint8_t b) {
    static const uint8_t HEAD[4] = {0xAA, 0xFF, 0x03, 0x00};
    if (n_ < 4 && b != HEAD[n_]) {
      n_ = b == HEAD[0];
      buf_[0] = b;
      return false;
    }
    buf_[n_++] = b;
    if (n_ < sizeof buf_) return false;
    n_ = 0;
    if (buf_[28] != 0x55 || buf_[29] != 0xCC) return false;
    for (int i = 0; i < LD2450_TARGETS; i++) {
      const uint8_t* p = buf_ + 4 + i * 8;
      targets[i].xMm = value(p);
      targets[i].yMm = value(p + 2);
      targets[i].speedCms = value(p + 4);
    }
    return true;
  }

 private:
  uint8_t buf_[30];
  size_t n_ = 0;

  // Not two's complement: the top bit set means positive.
  static int16_t value(const uint8_t* p) {
    int16_t v = p[0] | ((p[1] & 0x7F) << 8);
    return (p[1] & 0x80) ? v : -v;
  }
};
