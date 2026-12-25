#pragma once
// The tracker's own screen, sound and vibration. All are optional.
#include "app/radar_view.h"
#include "bsp/board.h"
#include "drivers/beeper.h"
#include "drivers/haptic.h"
#include "drivers/tft_panel.h"
#include "drivers/synth.h"

class DeviceUi {
 public:
  static constexpr uint32_t PULSE_MS = 1100;

  void begin(Board& board) {
    board_ = &board;
    if (board.vibrator) board.vibrator->set(0);
  }

  // Does a small piece of work per call. `v.phase` is filled in here.
  void loop(uint32_t now, const Config& config, ViewState v) {
    if (now - pulseMs_ >= PULSE_MS) {
      pulseMs_ = now;
      pulseSound(now, config, v.nearestM);
      if (canVibrate(config)) haptic_.pulse(board_->vibrator, now, v.nearestM, config.vibration / 100);
    }
    // Before the beeper, which may take over the same pin.
    if (canVibrate(config)) haptic_.loop(now);
    else haptic_.stop();
    if (config.sound == BUZZER && config.volume > 0) beeper_.loop(now);
    else beeper_.stop();
    v.phase = float(now - pulseMs_) / PULSE_MS;
    screen(config, v);
  }

 private:
  Board* board_ = nullptr;
  TftPanel panel_;
  RadarView view_;
  Canvas canvas_;
  Synth synth_;
  Beeper beeper_;
  Haptic haptic_;
  int type_ = SCREEN_OFF;    // screen that has been set up
  bool failed_ = false, showing_ = false, audioReady_ = false;
  uint32_t pulseMs_ = 0;

  bool canVibrate(const Config& config) const {
    return board_->vibrator && config.vibration > 0 &&
           !(board_->vibratorOnBuzzerPin && config.sound == BUZZER);
  }

  void screen(const Config& config, const ViewState& v) {
    if (!board_->display || (config.screen == SCREEN_OFF && !showing_)) return;
    if (config.screen != SCREEN_OFF && config.screen != type_) {
      type_ = config.screen;
      failed_ = !canvas_.begin(TftPanel::width(type_), TftPanel::height(type_));
      if (failed_) {
        hal::print("Not enough memory for the screen\n");
        return;
      }
      view_.begin(canvas_);
      panel_.begin(board_->display, type_);
    }
    if (failed_) return;
    if (panel_.busy()) {
      panel_.sendStrip(canvas_, view_.palette);
      return;
    }
    showing_ = config.screen != SCREEN_OFF;
    if (showing_) {
      view_.draw(canvas_, v);
      panel_.startFrame(config.flip);
    } else {  // just switched off: leave it black
      canvas_.clear();
      panel_.startFrame(config.flip);
      while (panel_.busy()) panel_.sendStrip(canvas_, view_.palette);
    }
  }

  // A dull tick every pulse, plus a ping that rises as the target gets closer.
  void pulseSound(uint32_t now, const Config& config, float nearestM) {
    if (config.volume <= 0) return;
    float volume = config.volume / 100.0f;
    volume *= volume;  // closer to how loudness is heard
    if (config.sound == BUZZER) {
      if (board_->buzzer) beeper_.pulse(board_->buzzer, now, nearestM, volume);
      return;
    }
    if (!board_->audio) return;
    if (!audioReady_) {
      board_->audio->begin(
          Synth::RATE,
          [](void* s, int16_t* out, size_t n) { static_cast<Synth*>(s)->fill(out, n); }, &synth_);
      audioReady_ = true;
    }
    synth_.play(110, 0.05f, 0.6f * volume, true);
    if (nearestM >= 0)
      synth_.play(600 + 1100 * fmaxf(0, 1 - nearestM / 6), 0.25f, 0.7f * volume);
  }
};
