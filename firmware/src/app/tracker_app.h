#pragma once
// The tracker itself: sensors in, targets out. Knows nothing about the board.
#include <ArduinoJson.h>  // portable despite its name

#include "app/device_ui.h"
#include "app/fusion.h"
#include "app/target_source.h"
#include "bsp/board.h"
#include "drivers/mpu6050.h"

class TrackerApp {
 public:
  explicit TrackerApp(Board& board) : board_(board) {}

  void begin();
  void loop();

 private:
  Board& board_;
  Config config_;
  Tracker tracker_;
  Mpu6050 imu_;
  DeviceUi ui_;
  std::unique_ptr<TargetSource> source_;
  uint32_t fusedMs_ = 0, sentMs_ = 0, loggedMs_ = 0, heldMs_ = 0;

  void startSource();
  void loadConfig();
  void applyConfig(JsonObjectConst j);
  void onMessage(const char* data, size_t n);
  void track(uint32_t now);
  ViewState viewState(char* text, size_t size) const;
  void sendState();
  void logStatus();
};
