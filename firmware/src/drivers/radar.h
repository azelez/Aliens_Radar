#pragma once
// Base class for a radar on a UART.
#include "hal/hal.h"
#include "ld2410.h"

class Radar {
 public:
  float gateCm = 75;  // range granularity
  uint32_t frames = 0;

  explicit Radar(hal::Uart& port) : port_(port) {}
  virtual ~Radar() {}
  virtual void begin() = 0;
  virtual void loop() = 0;
  virtual bool online() const = 0;
  virtual const Reading& latest() const = 0;

  void end() { port_.end(); }
  const Reading* reading() const { return online() ? &latest() : nullptr; }

 protected:
  hal::Uart& port_;

  void open(uint32_t baud) {
    frames = 0;
    port_.begin(baud);
  }
};
