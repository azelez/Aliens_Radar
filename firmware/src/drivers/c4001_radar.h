#pragma once
// C4001 driver. Never blocks.
#include "c4001.h"
#include "radar.h"

// C4001 in ranging mode over UART. One target per board, no per-gate energies.
// Commands have no line ending and rely on pauses, as in DFRobot's library.
class C4001Radar : public Radar {
 public:
  using Radar::Radar;

  void begin() override {
    parser_ = C4001Parser();
    reading_ = Reading();
    gateCm = 50;
    open(9600);
    configured_ = heard_ = false;
    step_ = -1;
    waitMs_ = 1000;
    sentMs_ = hal::millis();
  }

  bool online() const override { return heard_ && hal::millis() - heardMs_ < 5000; }
  const Reading& latest() const override { return reading_; }

  void loop() override {
    for (int b; (b = port_.read()) >= 0;) onEvent(parser_.feed(char(b)));
    uint32_t now = hal::millis();
    // Single frames without a target are common, so a target is held for a second.
    if (reading_.state && now - targetMs_ > 1000) reading_ = Reading();

    if (now - sentMs_ < waitMs_) return;
    if (step_ >= 0) {
      nextStep();
    } else if (!configured_ || !online()) {
      configured_ = false;
      step_ = 0;
      nextStep();
    } else if (now - heardMs_ > 2000) {
      // Possibly just an empty room. A harmless command shows whether it is still there.
      send("sensorStart", 1000);
    }
  }

 private:
  C4001Parser parser_;
  Reading reading_;
  bool configured_ = false;
  bool heard_ = false;
  int step_ = -1;  // next configuration command, or -1 when idle
  uint32_t sentMs_ = 0, waitMs_ = 0, heardMs_ = 0, startedMs_ = 0;
  uint32_t targetMs_ = 0, fastMs_ = 0;

  void send(const char* cmd, uint32_t waitMs) {
    port_.write(reinterpret_cast<const uint8_t*>(cmd), strlen(cmd));
    sentMs_ = hal::millis();
    waitMs_ = waitMs;
  }

  void nextStep() {
    static const struct { const char* cmd; uint32_t waitMs; } STEPS[] = {
        {"sensorStop", 1000},  {"sensorStop", 400},   {"setRunApp 1", 200},
        {"setRange 0.3 12.0", 200}, {"setMicroMotion 1", 200},
        {"saveConfig", 800},   {"sensorStart", 1500},
    };
    constexpr int COUNT = sizeof STEPS / sizeof STEPS[0];
    if (step_ == 0) startedMs_ = hal::millis();
    if (step_ < COUNT) {
      send(STEPS[step_].cmd, STEPS[step_].waitMs);
      step_++;
      return;
    }
    step_ = -1;
    configured_ = heard_ && int32_t(heardMs_ - startedMs_) > 0;
    sentMs_ = hal::millis();
    waitMs_ = configured_ ? 0 : 3000;
  }

  void onEvent(C4001Parser::Event e) {
    if (e == C4001Parser::NONE) return;
    uint32_t now = hal::millis();
    heard_ = true;
    heardMs_ = now;
    if (e == C4001Parser::TEXT) return;
    frames++;
    if (e == C4001Parser::PRESENCE && step_ < 0) configured_ = false;  // wrong mode
    if (e != C4001Parser::TARGET) return;
    if (fabsf(parser_.speed) >= 0.1f) fastMs_ = now;
    // Speed is only measured towards or away, so remember movement briefly.
    bool moving = fastMs_ && now - fastMs_ < 2000;
    Reading r;
    r.state = moving ? 1 : 2;
    (moving ? r.moveCm : r.stillCm) = lroundf(parser_.rangeM * 100);
    (moving ? r.moveEnergy : r.stillEnergy) = parser_.energy;
    reading_ = r;
    targetMs_ = now;
  }
};
