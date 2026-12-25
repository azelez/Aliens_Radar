#pragma once
// LD2450 driver. Never blocks.
#include <math.h>

#include "ld2450.h"
#include "radar.h"

// LD2450: reports up to three positions by itself, so only one board is needed.
class Ld2450Radar : public Radar {
 public:
  using Radar::Radar;

  void begin() override {
    parser_ = Ld2450Parser();
    acks_ = Ld2410Parser();
    reading_ = Reading();
    memset(fastMs_, 0, sizeof fastMs_);
    open(256000);
    step_ = IDLE;
    triesLeft_ = 3;
    sentMs_ = hal::millis();
  }

  bool online() const override { return frames && hal::millis() - lastFrameMs_ < 1000; }
  const Reading& latest() const override { return reading_; }  // nearest target
  const Ld2450Target& target(int i) const { return parser_.targets[i]; }
  // Speed is only measured towards or away, so remember movement briefly.
  bool moving(int i) const { return fastMs_[i] && hal::millis() - fastMs_[i] < 1000; }

  void loop() override {
    for (int b; (b = port_.read()) >= 0;) {
      if (parser_.feed(b)) onReport();
      if (acks_.feed(b) == Ld2410Parser::ACK) onAck();
    }
    uint32_t now = hal::millis();
    if (frames && now - lastFrameMs_ > 5000) triesLeft_ = 3;  // check again after an outage
    if (step_ == IDLE) {
      if (triesLeft_ && online() && now - sentMs_ > 2000) {
        triesLeft_--;
        go(ENABLE);
      }
    } else if (now - sentMs_ > 300) {
      go(step_ == END ? IDLE : END);  // no reply: always leave config mode
    }
  }

 private:
  // Makes sure it tracks several people. Written only if needed, to spare its flash.
  enum Step { IDLE, ENABLE, READ_MODE, SET_MULTI, END };

  Ld2450Parser parser_;
  Ld2410Parser acks_;
  Reading reading_;
  Step step_ = IDLE;
  int triesLeft_ = 0;
  uint32_t sentMs_ = 0, lastFrameMs_ = 0;
  uint32_t fastMs_[LD2450_TARGETS] = {0};

  void go(Step s) {
    static const uint16_t CMD[] = {0, 0xFF, 0x91, 0x90, 0xFE};
    const uint8_t one[] = {1, 0};
    uint8_t buf[16];
    step_ = s;
    sentMs_ = hal::millis();
    if (s != IDLE) port_.write(buf, ldCommand(buf, CMD[s], one, s == ENABLE ? 2 : 0));
  }

  void onAck() {
    static const uint8_t CMD[] = {0, 0xFF, 0x91, 0x90, 0xFE};
    if (step_ == IDLE || acks_.length < 4 || acks_.payload[0] != CMD[step_]) return;
    bool ok = acks_.u16(2) == 0;
    switch (step_) {
      case ENABLE: go(ok ? READ_MODE : END); break;
      case READ_MODE:
        if (ok && acks_.length >= 6 && acks_.u16(4) == 2) {
          triesLeft_ = 0;
          go(END);
        } else {
          go(SET_MULTI);
        }
        break;
      case SET_MULTI:
        if (ok) triesLeft_ = 0;
        go(END);
        break;
      default: go(IDLE); break;
    }
  }

  void onReport() {
    lastFrameMs_ = hal::millis();
    frames++;
    reading_ = Reading();
    float nearest = 1e9f;
    for (int i = 0; i < LD2450_TARGETS; i++) {
      const Ld2450Target& t = parser_.targets[i];
      if (!t.present()) {
        fastMs_[i] = 0;
        continue;
      }
      if (t.speedCms != 0) fastMs_[i] = lastFrameMs_;
      float cm = hypotf(t.xMm, t.yMm) / 10;
      if (cm >= nearest) continue;
      nearest = cm;
      reading_ = Reading();
      reading_.state = moving(i) ? 1 : 2;
      (moving(i) ? reading_.moveCm : reading_.stillCm) = lroundf(cm);
    }
  }
};
