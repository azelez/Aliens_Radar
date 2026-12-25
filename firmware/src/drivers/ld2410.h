#pragma once
// LD2410C frame parser. No Arduino dependency, so it can be tested on a computer.
// Reference: HLK-LD2410C Serial Communication Protocol v1.00.
#include <stddef.h>
#include <stdint.h>
#include <string.h>

constexpr int LD_GATES = 9;

struct Reading {
  uint8_t state = 0;  // bit 0: moving target, bit 1: stationary target
  uint16_t moveCm = 0, stillCm = 0;
  float moveEnergy = 0, stillEnergy = 0;  // scale differs between sensor types
  bool engineering = false;  // per-gate energies below are valid
  uint8_t moveGate[LD_GATES] = {0};
  uint8_t stillGate[LD_GATES] = {0};

  bool moving() const { return (state & 1) && moveCm > 0; }
  bool still() const { return (state & 2) && stillCm > 0; }
  bool detected() const { return moving() || still(); }
  float rangeCm() const { return moving() ? moveCm : stillCm; }
};

class Ld2410Parser {
 public:
  enum Event { NONE, REPORT, ACK };

  Reading reading;       // latest report
  uint8_t payload[64];   // latest payload; for an ACK, starts with the command word
  uint16_t length = 0;

  Event feed(uint8_t b) {
    static const uint8_t HEAD[2][4] = {{0xF4, 0xF3, 0xF2, 0xF1}, {0xFD, 0xFC, 0xFB, 0xFA}};
    static const uint8_t TAIL[2][4] = {{0xF8, 0xF7, 0xF6, 0xF5}, {0x04, 0x03, 0x02, 0x01}};
    if (pos_ < 4) {
      if (pos_ > 0 && b == HEAD[kind_][pos_]) {
        pos_++;
      } else if (b == HEAD[0][0] || b == HEAD[1][0]) {
        kind_ = b == HEAD[1][0];
        pos_ = 1;
      } else {
        pos_ = 0;
      }
      return NONE;
    }
    if (pos_ == 4) {
      length = b;
      pos_++;
      return NONE;
    }
    if (pos_ == 5) {
      length |= uint16_t(b) << 8;
      pos_ = (length == 0 || length > sizeof(payload)) ? 0 : 6;
      return NONE;
    }
    uint16_t i = pos_ - 6;
    pos_++;
    if (i < length) {
      payload[i] = b;
      return NONE;
    }
    i -= length;
    if (b != TAIL[kind_][i]) {
      pos_ = 0;
      return NONE;
    }
    if (i < 3) return NONE;
    pos_ = 0;
    if (kind_ == 1) return ACK;
    return decodeReport() ? REPORT : NONE;
  }

  uint16_t u16(size_t i) const { return payload[i] | (uint16_t(payload[i + 1]) << 8); }

 private:
  int pos_ = 0;
  int kind_ = 0;

  bool decodeReport() {
    if (length < 13 || payload[1] != 0xAA || payload[length - 2] != 0x55) return false;
    Reading r;
    r.state = payload[2] & 3;
    r.moveCm = u16(3);
    r.moveEnergy = payload[5];
    r.stillCm = u16(6);
    r.stillEnergy = payload[8];
    if (payload[0] == 0x01 && length >= 33 && payload[11] == 8 && payload[12] == 8) {
      r.engineering = true;
      memcpy(r.moveGate, payload + 13, LD_GATES);
      memcpy(r.stillGate, payload + 22, LD_GATES);
    }
    reading = r;
    return true;
  }
};

// Builds a command frame and returns its size. out needs n + 12 bytes.
inline size_t ldCommand(uint8_t* out, uint16_t cmd, const uint8_t* value = nullptr, size_t n = 0) {
  const uint8_t head[4] = {0xFD, 0xFC, 0xFB, 0xFA}, tail[4] = {0x04, 0x03, 0x02, 0x01};
  memcpy(out, head, 4);
  out[4] = uint8_t(n + 2);
  out[5] = 0;
  out[6] = cmd & 0xFF;
  out[7] = cmd >> 8;
  if (n) memcpy(out + 8, value, n);
  memcpy(out + 8 + n, tail, 4);
  return n + 12;
}
