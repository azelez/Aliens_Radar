#pragma once
// WiFi, fallback hotspot, over-the-air updates and the WebSocket server.
#include <WebSocketsServer.h>

#include "hal/hal.h"

class Esp32Link : public hal::Link {
 public:
  Esp32Link() : ws_(81) {}
  void begin(Handler onMessage, void* context) override;
  void loop() override;
  bool hasClients() override { return servicesUp_ && ws_.connectedClients() > 0; }
  void send(const char* text, size_t n) override { ws_.broadcastTXT(text, n); }
  int rssi() override;
  const char* status() override { return status_; }

 private:
  WebSocketsServer ws_;
  Handler handler_ = nullptr;
  void* context_ = nullptr;
  bool servicesUp_ = false, apMode_ = false, wasConnected_ = false;
  uint32_t wifiSinceMs_ = 0;
  char status_[32] = "CONNECTING";

  void joinWifi();
  void startServices();
  void wifiLoop();
};
