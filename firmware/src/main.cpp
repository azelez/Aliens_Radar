#include <Arduino.h>

#include "app/tracker_app.h"
#include "bsp/board.h"

static TrackerApp app(board());

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);  // built-in USB: don't wait when no computer is reading the log
#endif
  app.begin();
}

void loop() {
  app.loop();
  delay(1);
}
