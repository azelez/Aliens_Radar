// Implements the adaptation layer with the Arduino core for ESP32.
#include <Arduino.h>
#include <Preferences.h>
#include <SPI.h>
#include <Wire.h>
#include <driver/i2s.h>
#include <stdarg.h>

#include "bsp/board.h"
#include "bsp/boards/selected.h"
#include "esp32_link.h"

uint32_t hal::millis() { return ::millis(); }
void hal::sleep(uint32_t ms) { delay(ms); }

void hal::print(const char* format, ...) {
  char line[160];
  va_list args;
  va_start(args, format);
  vsnprintf(line, sizeof line, format, args);
  va_end(args);
  Serial.print(line);
}

namespace {

class Esp32Uart : public hal::Uart {
 public:
  Esp32Uart(HardwareSerial& serial, int rx, int tx) : serial_(serial), rx_(rx), tx_(tx) {}
  void begin(uint32_t baud) override {
    serial_.setRxBufferSize(1024);
    serial_.begin(baud, SERIAL_8N1, rx_, tx_);
  }
  void end() override { serial_.end(); }
  int read() override { return serial_.read(); }
  void write(const uint8_t* data, size_t n) override { serial_.write(data, n); }

 private:
  HardwareSerial& serial_;
  int rx_, tx_;
};

#ifdef I2C_SDA
class Esp32I2c : public hal::I2c {
 public:
  void begin() override {
    Wire.begin(I2C_SDA, I2C_SCL, 400000);
    Wire.setTimeOut(10);
  }
  bool write(uint8_t address, uint8_t reg, uint8_t value) override {
    Wire.beginTransmission(address);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
  }
  bool read(uint8_t address, uint8_t reg, uint8_t* out, size_t n) override {
    Wire.beginTransmission(address);
    Wire.write(reg);
    if (Wire.endTransmission() != 0) return false;
    if (Wire.requestFrom(address, uint8_t(n)) != n) return false;
    for (size_t i = 0; i < n; i++) out[i] = Wire.read();
    return true;
  }
};
Esp32I2c i2c;
#endif

#ifdef TFT_SCK
class Esp32DisplayBus : public hal::DisplayBus {
 public:
  void begin() override {
    pinMode(TFT_CS, OUTPUT);
    pinMode(TFT_DC, OUTPUT);
    pinMode(TFT_RST, OUTPUT);
    digitalWrite(TFT_CS, HIGH);
    SPI.begin(TFT_SCK, -1, TFT_MOSI, -1);
    digitalWrite(TFT_RST, LOW);
    delay(20);
    digitalWrite(TFT_RST, HIGH);
    delay(150);
  }
  void command(uint8_t c) override { send(&c, 1, LOW); }
  void data(const uint8_t* bytes, size_t n) override { send(bytes, n, HIGH); }

 private:
  void send(const uint8_t* bytes, size_t n, int dc) {
    // 27 MHz leaves some margin for jumper wires.
    SPI.beginTransaction(SPISettings(27000000, MSBFIRST, SPI_MODE0));
    digitalWrite(TFT_DC, dc);
    digitalWrite(TFT_CS, LOW);
    SPI.writeBytes(bytes, n);
    digitalWrite(TFT_CS, HIGH);
    SPI.endTransaction();
  }
};
Esp32DisplayBus displayBus;
#endif

#ifdef AUDIO_BCLK
class Esp32Audio : public hal::Audio {
 public:
  void begin(uint32_t sampleRate, Fill fill, void* context) override {
    fill_ = fill;
    context_ = context;
    i2s_config_t config = {};
    config.mode = i2s_mode_t(I2S_MODE_MASTER | I2S_MODE_TX);
    config.sample_rate = sampleRate;
    config.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    config.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
    config.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    config.dma_buf_count = 4;
    config.dma_buf_len = SAMPLES;
    config.tx_desc_auto_clear = true;  // silence if samples run out
    i2s_pin_config_t pins = {};
    pins.mck_io_num = I2S_PIN_NO_CHANGE;
    pins.bck_io_num = AUDIO_BCLK;
    pins.ws_io_num = AUDIO_LRC;
    pins.data_out_num = AUDIO_DIN;
    pins.data_in_num = I2S_PIN_NO_CHANGE;
    if (i2s_driver_install(I2S_NUM_0, &config, 0, nullptr) != ESP_OK ||
        i2s_set_pin(I2S_NUM_0, &pins) != ESP_OK) {
      hal::print("Sound could not be started\n");
      return;
    }
    xTaskCreate(run, "audio", 4096, this, 3, nullptr);
  }

 private:
  static constexpr int SAMPLES = 256;
  Fill fill_ = nullptr;
  void* context_ = nullptr;

  static void run(void* self) {
    Esp32Audio& a = *static_cast<Esp32Audio*>(self);
    static int16_t mono[SAMPLES], stereo[SAMPLES * 2];
    for (;;) {
      a.fill_(a.context_, mono, SAMPLES);
      for (int i = 0; i < SAMPLES; i++) stereo[i * 2] = stereo[i * 2 + 1] = mono[i];
      size_t written;
      i2s_write(I2S_NUM_0, stereo, sizeof stereo, &written, portMAX_DELAY);  // sets the pace
    }
  }
};
Esp32Audio audio;
#endif

#ifdef BUZZER_PIN
class Esp32Buzzer : public hal::Buzzer {
 public:
  void tone(uint32_t hz, float volume) override {
    if (hz && hz != hz_) {
      ledcSetup(CHANNEL, hz, BITS);
      ledcAttachPin(BUZZER_PIN, CHANNEL);  // the vibration motor may have had the pin
      hz_ = hz;
    }
    // Loudest at half on, half off; narrower pulses are quieter.
    if (hz_) ledcWrite(CHANNEL, hz ? uint32_t(volume * (1 << (BITS - 1))) : 0);
    if (!hz) hz_ = 0;
  }

 private:
  static constexpr int CHANNEL = 0, BITS = 10;
  uint32_t hz_ = 0;
};
Esp32Buzzer buzzer;
#endif

#ifdef VIBRATOR_PIN
class Esp32Vibrator : public hal::Vibrator {
 public:
  void set(float power) override {
    if (power == power_) return;
    if (power_ <= 0) {  // starting, or first use
      ledcSetup(CHANNEL, 1000, BITS);
      ledcAttachPin(VIBRATOR_PIN, CHANNEL);  // the buzzer may have had the pin
    }
    ledcWrite(CHANNEL, uint32_t(power * ((1 << BITS) - 1)));
    power_ = power;
  }

 private:
  static constexpr int CHANNEL = 2, BITS = 10;  // channels 0 and 1 share the buzzer's timer
  float power_ = -1;
};
Esp32Vibrator vibrator;
#endif

class Esp32Store : public hal::Store {
 public:
  void begin() override { prefs_.begin("tracker"); }
  float get(const char* key, float fallback) override { return prefs_.getFloat(key, fallback); }
  void put(const char* key, float value) override {
    if (prefs_.getFloat(key, NAN) != value) prefs_.putFloat(key, value);
  }

 private:
  Preferences prefs_;
};

Esp32Uart radar0(RADAR0_SERIAL, RADAR0_RX, RADAR0_TX);
#ifdef RADAR1_SERIAL
Esp32Uart radar1(RADAR1_SERIAL, RADAR1_RX, RADAR1_TX);
#endif
Esp32Store store;
Esp32Link wifiLink;

}  // namespace

Board& board() {
  static Board b = {
      BOARD_NAME,
      {&radar0,
#ifdef RADAR1_SERIAL
       &radar1
#else
       nullptr
#endif
      },
#ifdef I2C_SDA
      &i2c,
#else
      nullptr,
#endif
      &store,
      &wifiLink,
#ifdef TFT_SCK
      &displayBus,
#else
      nullptr,
#endif
#ifdef AUDIO_BCLK
      &audio,
#else
      nullptr,
#endif
#ifdef BUZZER_PIN
      &buzzer,
#else
      nullptr,
#endif
#ifdef VIBRATOR_PIN
      &vibrator,
#else
      nullptr,
#endif
#if defined(VIBRATOR_PIN) && defined(BUZZER_PIN)
      VIBRATOR_PIN == BUZZER_PIN,
#else
      false,
#endif
  };
  return b;
}
