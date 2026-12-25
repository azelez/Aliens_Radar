#pragma once
// ESP32-S3 SuperMini (ESP32-S3FH4R2). Uses only the pins on the board's edges.
#define BOARD_NAME "ESP32-S3 SuperMini"

#define RADAR0_SERIAL Serial1
#define RADAR0_RX 4
#define RADAR0_TX 5

// Marked RX and TX on the board. Logs use the built-in USB instead.
#define RADAR1_SERIAL Serial2
#define RADAR1_RX 44
#define RADAR1_TX 43

#define I2C_SDA 8
#define I2C_SCL 9

#define TFT_SCK 12
#define TFT_MOSI 11
#define TFT_CS 10
#define TFT_DC 13
#define TFT_RST 7

#define AUDIO_BCLK 1
#define AUDIO_LRC 2
#define AUDIO_DIN 6

// GPIO3 can be read at startup to choose the debug port, which is harmless here.
#define BUZZER_PIN 3

// No edge pin is left, so connect either the buzzer or the vibration motor.
#define VIBRATOR_PIN 3
