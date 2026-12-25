#pragma once
// SPI colour screens, used in landscape. Frames are sent a strip at a time so
// the radars and motion sensor keep being read, and unchanged rows are skipped.
#include "common/canvas.h"
#include "hal/hal.h"

#include <initializer_list>

enum ScreenType { SCREEN_OFF = 0, ILI9341 = 1, ILI9488 = 2 };

class TftPanel {
 public:
  // 2.8" ILI9341 is 320x240, 3.5" ILI9488 is 480x320.
  static int width(int type) { return type == ILI9488 ? 480 : 320; }
  static int height(int type) { return type == ILI9488 ? 320 : 240; }

  void begin(hal::DisplayBus* bus, int type) {
    bus_ = bus;
    type_ = type;
    h_ = height(type);
    bus_->begin();  // also resets the panel
    cmd(0x01);
    hal::sleep(150);
    if (type == ILI9488) {
      cmd(0xE0, {0x00, 0x03, 0x09, 0x08, 0x16, 0x0A, 0x3F, 0x78, 0x4C, 0x09, 0x0A, 0x08, 0x16, 0x1A, 0x0F});
      cmd(0xE1, {0x00, 0x16, 0x19, 0x03, 0x0F, 0x05, 0x32, 0x45, 0x46, 0x04, 0x0E, 0x0D, 0x35, 0x37, 0x0F});
      cmd(0xC0, {0x17, 0x15});
      cmd(0xC1, {0x41});
      cmd(0xC5, {0x00, 0x12, 0x80});
      cmd(0x3A, {0x66});  // 18-bit colour: this chip has no 16-bit mode over SPI
      cmd(0xB0, {0x00});
      cmd(0xB1, {0xA0});
      cmd(0xB4, {0x02});
      cmd(0xB6, {0x02, 0x02, 0x3B});
      cmd(0xB7, {0xC6});
      cmd(0xF7, {0xA9, 0x51, 0x2C, 0x82});
    } else {
      cmd(0xC0, {0x23});
      cmd(0xC1, {0x10});
      cmd(0xC5, {0x3E, 0x28});
      cmd(0xC7, {0x86});
      cmd(0x3A, {0x55});  // 16-bit colour
      cmd(0xB1, {0x00, 0x18});
      cmd(0xB6, {0x08, 0x82, 0x27});
      cmd(0x26, {0x01});
      cmd(0xE0, {0x0F, 0x31, 0x2B, 0x0C, 0x0E, 0x08, 0x4E, 0xF1, 0x37, 0x07, 0x10, 0x03, 0x0E, 0x09, 0x00});
      cmd(0xE1, {0x00, 0x0E, 0x14, 0x03, 0x11, 0x07, 0x31, 0xC1, 0x48, 0x08, 0x0F, 0x0C, 0x31, 0x36, 0x0F});
    }
    cmd(0x11);  // wake
    hal::sleep(150);
    cmd(0x29);  // on
    row_ = h_;
    frame_ = 0;
  }

  bool busy() const { return row_ < h_; }

  void startFrame(bool upsideDown) {
    uint8_t direction = upsideDown ? 0xE8 : 0x28;
    // Now and then send everything, in case interference damaged the picture.
    all_ = frame_++ % 50 == 0 || direction != direction_;
    direction_ = direction;
    cmd(0x36, {direction});
    row_ = 0;
  }

  // Sends the next strip of the frame.
  void sendStrip(const Canvas& canvas, const uint16_t palette[16]) {
    const int w = canvas.width(), bytes = type_ == ILI9488 ? 3 : 2;
    uint8_t line[480 * 3];
    bool open = false;
    for (int k = 0; k < 8 && row_ < h_; k++, row_++) {
      uint32_t sum = canvas.rowSum(row_);
      if (!all_ && sum == sums_[row_]) {
        open = false;
        continue;
      }
      sums_[row_] = sum;
      if (!open) {  // address from here down, then rows follow on
        cmd(0x2A, {0, 0, uint8_t((w - 1) >> 8), uint8_t((w - 1) & 0xFF)});
        cmd(0x2B, {uint8_t(row_ >> 8), uint8_t(row_ & 0xFF), uint8_t((h_ - 1) >> 8), uint8_t((h_ - 1) & 0xFF)});
        cmd(0x2C);
        open = true;
      }
      uint8_t* p = line;
      for (int x = 0; x < w; x++) {
        uint16_t c = palette[canvas.get(x, row_)];
        if (bytes == 3) {
          *p++ = (c >> 11) << 3;
          *p++ = (c >> 5 & 63) << 2;
          *p++ = (c & 31) << 3;
        } else {
          *p++ = c >> 8;
          *p++ = c & 0xFF;
        }
      }
      bus_->data(line, w * bytes);
    }
  }

 private:
  hal::DisplayBus* bus_ = nullptr;
  int type_ = ILI9341, h_ = 0, row_ = 0;
  uint32_t frame_ = 0, sums_[320] = {0};
  uint8_t direction_ = 0;
  bool all_ = true;

  void cmd(uint8_t c) { bus_->command(c); }
  void cmd(uint8_t c, std::initializer_list<uint8_t> d) {
    bus_->command(c);
    bus_->data(d.begin(), d.size());
  }
};
