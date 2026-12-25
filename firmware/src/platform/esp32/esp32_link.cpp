#include "esp32_link.h"

#include <ArduinoOTA.h>
#include <WiFi.h>

#include "secrets.h"

static const char* HOSTNAME = "motion-tracker";
constexpr uint32_t WIFI_TIMEOUT_MS = 20000, WIFI_RETRY_MS = 120000;

void Esp32Link::begin(Handler onMessage, void* context) {
  handler_ = onMessage;
  context_ = context;
  WiFi.setHostname(HOSTNAME);
  joinWifi();
}

void Esp32Link::loop() {
  wifiLoop();
  if (!servicesUp_) return;
  ArduinoOTA.handle();
  ws_.loop();
}

int Esp32Link::rssi() { return WiFi.RSSI(); }

void Esp32Link::joinWifi() {
  apMode_ = false;
  strcpy(status_, "CONNECTING");
  wifiSinceMs_ = millis();
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // lower latency
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void Esp32Link::startServices() {
  if (servicesUp_) return;
  servicesUp_ = true;
  ArduinoOTA.setHostname(HOSTNAME);
  ArduinoOTA.setPassword(OTA_PASSWORD);
  ArduinoOTA.onStart([this] { ws_.disconnect(); });
  ArduinoOTA.onEnd([] { hal::print("OTA done, rebooting\n"); });
  ArduinoOTA.onError([](ota_error_t e) { hal::print("OTA error %u\n", unsigned(e)); });
  ArduinoOTA.begin();
  ws_.begin();
  ws_.onEvent([this](uint8_t, WStype_t type, uint8_t* data, size_t n) {
    if (type == WStype_TEXT && handler_) handler_(context_, reinterpret_cast<char*>(data), n);
  });
  ws_.enableHeartbeat(5000, 3000, 2);
}

// Joins your WiFi. If that fails, opens its own hotspot, so the tracker
// (including OTA) stays reachable, and retries your WiFi when nobody is using it.
void Esp32Link::wifiLoop() {
  uint32_t now = millis();
  if (apMode_) {
    if (WiFi.softAPgetStationNum() > 0) wifiSinceMs_ = now;
    else if (now - wifiSinceMs_ > WIFI_RETRY_MS) joinWifi();
    return;
  }
  bool connected = WiFi.status() == WL_CONNECTED;
  if (connected) {
    wifiSinceMs_ = now;
    if (!wasConnected_) {
      snprintf(status_, sizeof status_, "%s", WiFi.localIP().toString().c_str());
      hal::print("WiFi connected: %s\n", WiFi.localIP().toString().c_str());
      startServices();
    }
  } else if (now - wifiSinceMs_ > WIFI_TIMEOUT_MS) {
    apMode_ = true;
    wifiSinceMs_ = now;
    WiFi.disconnect();
    WiFi.mode(WIFI_AP);
    WiFi.softAP(HOSTNAME, AP_PASSWORD);
    snprintf(status_, sizeof status_, "HOTSPOT %s", WiFi.softAPIP().toString().c_str());
    hal::print("No WiFi. Hotspot '%s' at %s\n", HOSTNAME, WiFi.softAPIP().toString().c_str());
    startServices();
  }
  if (wasConnected_ && !connected) strcpy(status_, "WIFI LOST");
  wasConnected_ = connected;
}
