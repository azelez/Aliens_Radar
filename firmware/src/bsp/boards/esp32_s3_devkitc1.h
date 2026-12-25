#pragma once
// ESP32-S3-DevKitC-1. Avoids the pins used for flash, PSRAM, USB and boot.
#define BOARD_NAME "ESP32-S3-DevKitC-1"

#define RADAR0_SERIAL Serial1
#define RADAR0_RX 4
#define RADAR0_TX 5

#define RADAR1_SERIAL Serial2
#define RADAR1_RX 6
#define RADAR1_TX 7

#define I2C_SDA 8
#define I2C_SCL 9

#define TFT_SCK 12
#define TFT_MOSI 11
#define TFT_CS 10
#define TFT_DC 13
#define TFT_RST 14

#define AUDIO_BCLK 15
#define AUDIO_LRC 16
#define AUDIO_DIN 17

#define BUZZER_PIN 18

#define VIBRATOR_PIN 21
