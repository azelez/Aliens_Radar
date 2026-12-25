#pragma once
// ESP32-WROOM-32 development board.
#define BOARD_NAME "ESP32-WROOM-32"

// "RX" is the ESP32 input, wired to the radar's TX. A single LD2450 uses RADAR0.
#define RADAR0_SERIAL Serial1
#define RADAR0_RX 26
#define RADAR0_TX 27

#define RADAR1_SERIAL Serial2  // leave out on a board with one free UART
#define RADAR1_RX 16
#define RADAR1_TX 17

#define I2C_SDA 21  // leave out on a board without I2C
#define I2C_SCL 22

// ILI9341 screen over SPI. Leave out on a board without one.
#define TFT_SCK 18
#define TFT_MOSI 23
#define TFT_CS 13
#define TFT_DC 4
#define TFT_RST 14

// MAX98357A amplifier over I2S. Leave out on a board without one.
#define AUDIO_BCLK 25
#define AUDIO_LRC 32
#define AUDIO_DIN 33

// Passive piezo buzzer. Leave out on a board without one.
#define BUZZER_PIN 19

// Vibration motor module. Leave out on a board without one. GPIO2 is low at
// startup, so the motor stays off. Many boards also have their blue LED on it.
#define VIBRATOR_PIN 2

// Reserved for touch later: T_DO on 34, T_CS on 5.
