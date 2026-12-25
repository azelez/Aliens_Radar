#pragma once
// LD2410C driver. Never blocks.
#include "radar.h"

class Ld2410Radar : public Radar {
 public:
  Ld2410Parser parser;

  using Radar::Radar;

  void begin() override {
    parser = Ld2410Parser();
    open(256000);
    step_ = IDLE;
    nextTryMs_ = hal::millis() + 1000;  // let the module boot
  }

  bool online() const override { return frames && hal::millis() - lastFrameMs_ < 1000; }
  const Reading& latest() const override { return parser.reading; }

  void loop() override {
    for (int b; (b = port_.read()) >= 0;) {
      Ld2410Parser::Event e = parser.feed(b);
      if (e == Ld2410Parser::REPORT) {
        lastFrameMs_ = hal::millis();
        frames++;
      } else if (e == Ld2410Parser::ACK) {
        onAck();
      }
    }
    uint32_t now = hal::millis();
    if (step_ == IDLE) {
      // Covers startup and a sensor that lost power: engineering mode isn't saved.
      bool ready = online() && parser.reading.engineering;
      if (!ready && int32_t(now - nextTryMs_) >= 0) go(ENABLE);
    } else if (now - sentMs_ > 300) {
      if (step_ == END) finish();
      else go(END);  // no reply: always leave config mode, then retry later
    }
  }

 private:
  enum Step { IDLE, ENABLE, READ_PARAMS, SET_PARAMS, READ_RESOLUTION, ENGINEERING, END };

  Step step_ = IDLE;
  uint32_t sentMs_ = 0, nextTryMs_ = 0, lastFrameMs_ = 0;

  void finish() {
    step_ = IDLE;
    nextTryMs_ = hal::millis() + 3000;
  }

  void send(uint16_t cmd, const uint8_t* value = nullptr, size_t n = 0) {
    uint8_t buf[40];
    port_.write(buf, ldCommand(buf, cmd, value, n));
  }

  void go(Step s) {
    step_ = s;
    sentMs_ = hal::millis();
    switch (s) {
      case ENABLE: { const uint8_t v[] = {1, 0}; send(0xFF, v, 2); break; }
      case READ_PARAMS: send(0x61); break;
      case SET_PARAMS: {
        // Farthest gate 8 for both target types, 0 s hold so targets clear promptly.
        const uint8_t v[] = {0, 0, 8, 0, 0, 0, 1, 0, 8, 0, 0, 0, 2, 0, 0, 0, 0, 0};
        send(0x60, v, sizeof v);
        break;
      }
      case READ_RESOLUTION: send(0xAB); break;
      case ENGINEERING: send(0x62); break;
      case END: send(0xFE); break;
      case IDLE: break;
    }
  }

  void onAck() {
    static const uint8_t CMD[] = {0, 0xFF, 0x61, 0x60, 0xAB, 0x62, 0xFE};
    if (step_ == IDLE || parser.length < 4 || parser.payload[0] != CMD[step_]) return;
    bool ok = parser.u16(2) == 0;
    const uint8_t* p = parser.payload;
    switch (step_) {
      case ENABLE: go(ok ? READ_PARAMS : END); break;
      case READ_PARAMS: {
        // Written only when different, to spare the module's flash.
        bool same = ok && parser.length >= 28 && p[6] == 8 && p[7] == 8 && parser.u16(26) == 0;
        go(same ? READ_RESOLUTION : SET_PARAMS);
        break;
      }
      case SET_PARAMS: go(READ_RESOLUTION); break;
      case READ_RESOLUTION:
        if (ok && parser.length >= 6) gateCm = parser.u16(4) == 1 ? 20 : 75;
        go(ENGINEERING);
        break;
      case ENGINEERING: go(END); break;
      case END: finish(); break;
      case IDLE: break;
    }
  }
};
