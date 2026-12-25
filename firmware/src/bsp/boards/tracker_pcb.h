#pragma once
// The tracker's own PCB (hardware/), an ESP32-S3-WROOM-1-N8. One radar port, for the LD2450.
#define BOARD_NAME "Tracker PCB rev A"

#define RADAR0_SERIAL Serial1
#define RADAR0_RX 4
#define RADAR0_TX 5

#define I2C_SDA 8
#define I2C_SCL 9

#define TFT_SCK 12
#define TFT_MOSI 11
#define TFT_CS 10
#define TFT_DC 13
#define TFT_RST 14

#define BUZZER_PIN 18

#define VIBRATOR_PIN 21

// Also wired, not used yet: motion sensor interrupt 7, touch T_DO 47, T_CS 48, T_IRQ 38
