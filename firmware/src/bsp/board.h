#pragma once
// What a board offers the app. Pins and ports for each board are in boards/.
#include "hal/hal.h"

struct Board {
  const char* name;
  hal::Uart* radar[2];  // [1] is null on a board with a single radar port
  hal::I2c* i2c;        // null if the board has none
  hal::Store* store;
  hal::Link* link;
  hal::DisplayBus* display;  // null if the board has no pins for a screen
  hal::Audio* audio;         // null if it has none for a speaker
  hal::Buzzer* buzzer;       // null if it has no pin for a buzzer
  hal::Vibrator* vibrator;   // null if it has no pin for a vibration motor
  bool vibratorOnBuzzerPin;  // only one of the two can be used
};

Board& board();
