#pragma once
// Hardware adaptation layer: everything the drivers and the app may ask of the
// hardware. No Arduino or ESP32 headers here. Implementations are in platform/.
#include <stddef.h>
#include <stdint.h>

namespace hal {

uint32_t millis();
void sleep(uint32_t ms);
void print(const char* format, ...) __attribute__((format(printf, 1, 2)));

class Uart {
 public:
  virtual ~Uart() {}
  virtual void begin(uint32_t baud) = 0;
  virtual void end() = 0;
  virtual int read() = 0;  // next byte, or -1 if there is none
  virtual void write(const uint8_t* data, size_t n) = 0;
};

class I2c {
 public:
  virtual ~I2c() {}
  virtual void begin() = 0;
  // Both return false if the device doesn't answer.
  virtual bool write(uint8_t address, uint8_t reg, uint8_t value) = 0;
  virtual bool read(uint8_t address, uint8_t reg, uint8_t* out, size_t n) = 0;
};

// Bus to a screen that takes commands and data, such as the ILI9341.
class DisplayBus {
 public:
  virtual ~DisplayBus() {}
  virtual void begin() = 0;  // also resets the screen
  virtual void command(uint8_t c) = 0;
  virtual void data(const uint8_t* bytes, size_t n) = 0;
};

// Plays mono samples, asking for them from a separate task.
class Audio {
 public:
  typedef void (*Fill)(void* context, int16_t* out, size_t n);
  virtual ~Audio() {}
  virtual void begin(uint32_t sampleRate, Fill fill, void* context) = 0;
};

// Passive piezo buzzer on one pin. Keeps sounding until the next call.
class Buzzer {
 public:
  virtual ~Buzzer() {}
  virtual void tone(uint32_t hz, float volume) = 0;  // volume 0 to 1; hz 0 is silent
};

// Vibration motor, through a driver. Keeps its power until the next call.
class Vibrator {
 public:
  virtual ~Vibrator() {}
  virtual void set(float power) = 0;  // 0 to 1; 0 is off
};

// Settings that survive a restart. Keys are at most 15 characters.
class Store {
 public:
  virtual ~Store() {}
  virtual void begin() = 0;
  virtual float get(const char* key, float fallback) = 0;
  virtual void put(const char* key, float value) = 0;
};

// Connection to the web app. Firmware updates are handled behind it.
class Link {
 public:
  typedef void (*Handler)(void* context, const char* data, size_t n);
  virtual ~Link() {}
  virtual void begin(Handler onMessage, void* context) = 0;
  virtual void loop() = 0;
  virtual bool hasClients() = 0;
  virtual void send(const char* text, size_t n) = 0;
  virtual int rssi() = 0;
  virtual const char* status() = 0;  // short text for the screen, such as the address
};

}  // namespace hal
