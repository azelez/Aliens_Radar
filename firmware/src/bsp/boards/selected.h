#pragma once
// platformio.ini picks the board with a build flag.
#if defined(BOARD_ESP32_WROOM32)
#include "esp32_wroom32.h"
#elif defined(BOARD_ESP32_S3_DEVKITC1)
#include "esp32_s3_devkitc1.h"
#elif defined(BOARD_ESP32_S3_SUPERMINI)
#include "esp32_s3_supermini.h"
#elif defined(BOARD_TRACKER_PCB)
#include "tracker_pcb.h"
#else
#error "No board selected: set -DBOARD_... in platformio.ini"
#endif
