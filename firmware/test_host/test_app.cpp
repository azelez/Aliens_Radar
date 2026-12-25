// Runs the real app and drivers on a computer, with simulated hardware.
// Build command: see README.md.
#include <stdarg.h>
#include <stdio.h>

#include <deque>
#include <map>
#include <string>
#include <vector>

#include "app/tracker_app.h"

static int failures = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); failures++; } } while (0)

static uint32_t now_ = 0;
uint32_t hal::millis() { return now_; }
void hal::sleep(uint32_t ms) { now_ += ms; }
void hal::print(const char*, ...) {}

struct FakeUart : hal::Uart {
  std::deque<int> in;
  std::vector<std::string> sent;
  uint32_t baud = 0;
  void begin(uint32_t b) override { baud = b; in.clear(); }
  void end() override { baud = 0; }
  int read() override { if (in.empty()) return -1; int b = in.front(); in.pop_front(); return b; }
  void write(const uint8_t* d, size_t n) override { sent.push_back(std::string((const char*)d, n)); }
  void put(const std::vector<int>& v) { for (int b : v) in.push_back(b & 0xFF); }
  void put(const char* s) { while (*s) in.push_back(*s++); }
};
struct FakeI2c : hal::I2c {
  bool plugged = false;
  uint8_t mem[256] = {0};
  void begin() override {}
  bool write(uint8_t a, uint8_t r, uint8_t v) override { if (!plugged || a != 0x68) return false; mem[r] = v; return true; }
  bool read(uint8_t a, uint8_t r, uint8_t* o, size_t n) override {
    if (!plugged || a != 0x68) return false;
    memcpy(o, mem + r, n);
    return true;
  }
  void turn(float dps) { int16_t v = dps * 32.8f; mem[0x47] = v >> 8; mem[0x48] = v & 0xFF; }
};
struct FakeStore : hal::Store {
  std::map<std::string, float> data;
  void begin() override {}
  float get(const char* k, float f) override { return data.count(k) ? data[k] : f; }
  void put(const char* k, float v) override { data[k] = v; }
};
struct FakeLink : hal::Link {
  Handler handler = nullptr; void* context = nullptr; std::string last;
  void begin(Handler h, void* c) override { handler = h; context = c; }
  void loop() override {}
  bool hasClients() override { return true; }
  void send(const char* t, size_t n) override { last.assign(t, n); }
  int rssi() override { return -50; }
  const char* status() override { return "192.168.1.42"; }
  void say(const std::string& s) { handler(context, s.data(), s.size()); }
};

// Understands enough ILI9341 and ILI9488 to rebuild the picture.
struct FakeScreen : hal::DisplayBus {
  int resets = 0, frames = 0, x = 0, y = 0, w = 320, n = 0;
  long bytes = 0;
  uint8_t cmd = 0, flip = 0, part[3] = {0}, format = 0;
  std::vector<uint32_t> px = std::vector<uint32_t>(480 * 320, 0xFFFFFF);
  void begin() override { resets++; }
  void command(uint8_t c) override { cmd = c; x = n = 0; frames += c == 0x36; }
  void data(const uint8_t* d, size_t len) override {
    if (cmd == 0x36) flip = d[0];
    if (cmd == 0x3A) format = d[0];
    if (cmd == 0x2A) w = (d[2] << 8 | d[3]) + 1;
    if (cmd == 0x2B) y = d[0] << 8 | d[1];
    if (cmd != 0x2C) return;
    bytes += len;
    for (size_t i = 0; i < len; i++) {
      part[n++] = d[i];
      if (n < (format == 0x66 ? 3 : 2)) continue;
      n = 0;
      uint16_t c = part[0] << 8 | part[1];
      if (y < 320) px[y * 480 + x] = format == 0x66 ? part[0] << 16 | part[1] << 8 | part[2]
                                 : (c >> 11 << 3) << 16 | (c >> 5 & 63) << 10 | (c & 31) << 3;
      if (++x == w) { x = 0; y++; }
    }
  }
  int height() const { return w == 480 ? 320 : 240; }
  int count(uint32_t mask) const { int k = 0; for (int j = 0; j < height(); j++) for (int i = 0; i < w; i++) k += (px[j * 480 + i] & mask) == (0xC8C8C8 & mask) || (px[j * 480 + i] >> 8 & 255) > 200; return k; }
  void save(const std::string& path) const {
    FILE* f = fopen(path.c_str(), "wb");
    if (!f) return;
    fprintf(f, "P6 %d %d 255\n", w, height());
    for (int j = 0; j < height(); j++) for (int i = 0; i < w; i++) { uint32_t p = px[j * 480 + i]; uint8_t c[] = {uint8_t(p >> 16), uint8_t(p >> 8), uint8_t(p)}; fwrite(c, 1, 3, f); }
    fclose(f);
  }
};
struct FakeAudio : hal::Audio {
  Fill fill = nullptr; void* context = nullptr;
  void begin(uint32_t, Fill f, void* c) override { fill = f; context = c; }
  int peak() { int16_t b[22050]; int p = 0; if (fill) fill(context, b, 22050); else return 0; for (int16_t v : b) if (abs(v) > p) p = abs(v); return p; }
};

struct FakeBuzzer : hal::Buzzer {
  uint32_t hz = 0, top = 0; int calls = 0, starts = 0;
  void tone(uint32_t h, float volume) override { CHECK(volume >= 0 && volume <= 1); starts += h && !hz; hz = h; calls++; if (h > top) top = h; }
  void clear() { top = 0; calls = starts = 0; }
};

struct FakeVibrator : hal::Vibrator {
  float power = -1; int starts = 0;
  void set(float p) override { CHECK(p >= 0 && p <= 1); starts += p > 0 && power <= 0; power = p; }
};

// A simulated radar module on one UART.
struct FakeRadar {
  enum Kind { LD2410, C4, LD2450K } kind;
  FakeUart* u;
  bool plugged = true, config = false, engineering = false, running = false, multi = false;
  bool person = true, silent = false;
  int energy = 50, saves = 0;
  size_t seen = 0;
  FakeRadar(Kind k, FakeUart& uart) : kind(k), u(&uart), seen(uart.sent.size()) {}

  void step() {
    for (; seen < u->sent.size(); seen++) if (plugged) command(u->sent[seen]);
    if (!plugged || now_ % 100) return;
    if (kind == LD2450K && !config) {
      std::vector<int> f(30, 0);
      f[0] = 0xAA; f[1] = 0xFF; f[2] = 3; f[28] = 0x55; f[29] = 0xCC;
      if (person) { int t[] = {0x0E, 3, 0xB1, 0x86, 0x10, 0, 0x40, 1}; for (int i = 0; i < 8; i++) f[4 + i] = t[i]; }
      u->put(f);
    } else if (kind == LD2410 && !config) {
      std::vector<int> p = {engineering ? 1 : 2, 0xAA, person, 0x2C, 1, energy, 0, 0, 0, 0x2C, 1};  // 300 cm
      if (engineering) { p.push_back(8); p.push_back(8); for (int i = 0; i < 18; i++) p.push_back(i == 4 && person ? energy : 0); p.push_back(0); p.push_back(0); }
      p.push_back(0x55); p.push_back(0);
      std::vector<int> f = {0xF4, 0xF3, 0xF2, 0xF1, (int)p.size(), 0};
      f.insert(f.end(), p.begin(), p.end());
      for (int b : {0xF8, 0xF7, 0xF6, 0xF5}) f.push_back(b);
      u->put(f);
    } else if (kind == C4 && running && !(silent && !person)) {
      u->put(person ? "$DFDMD,1,1,3.2,0.5,900, , *\r\n" : "$DFDMD,0, , , , , , *\r\n");
    }
  }
  void command(const std::string& c) {
    if (kind == C4) {
      if (c == "sensorStart") running = true;
      if (c == "sensorStop") running = false;
      saves += c == "saveConfig";
      u->put("Done\r\n");
      return;
    }
    int cmd = (uint8_t)c[6];
    std::vector<int> v = {cmd, 1, 0, 0};
    if (cmd == 0xFF) config = true;
    if (cmd == 0xFE) config = false;
    if (cmd == 0x62) engineering = true;
    if (cmd == 0x90) multi = true;
    if (cmd == 0x91) { v.push_back(multi ? 2 : 1); v.push_back(0); }
    if (cmd == 0xAB) { v.push_back(0); v.push_back(0); }
    std::vector<int> f = {0xFD, 0xFC, 0xFB, 0xFA, (int)v.size(), 0};
    f.insert(f.end(), v.begin(), v.end());
    for (int b : {4, 3, 2, 1}) f.push_back(b);
    u->put(f);
  }
};

struct Rig {
  FakeUart u0, u1; FakeI2c i2c; FakeStore store; FakeLink link; FakeScreen screen; FakeAudio audio; FakeBuzzer buzzer; FakeVibrator motor;
  Board b;
  std::vector<FakeRadar> radars;
  std::unique_ptr<TrackerApp> app;
  explicit Rig(bool full = true) : b{"fake", {&u0, full ? &u1 : nullptr}, full ? &i2c : nullptr, &store, &link, full ? &screen : nullptr, full ? &audio : nullptr, full ? &buzzer : nullptr, full ? &motor : nullptr, false} { reboot(); }
  void reboot() { app.reset(new TrackerApp(b)); app->begin(); }
  void run(int ms) { for (int i = 0; i < ms; i++) { now_++; for (auto& r : radars) r.step(); app->loop(); } }
  JsonDocument state() { JsonDocument d; CHECK(!deserializeJson(d, link.last)); return d; }
  int targets() { return state()["targets"].size(); }
};

int main(int argc, char** argv) {
  std::string shots = argc > 1 ? argv[1] : "";  // optional folder for screen pictures
  {  // LD2410C pair, no MPU6050
    Rig r;
    r.radars = {FakeRadar(FakeRadar::LD2410, r.u0), FakeRadar(FakeRadar::LD2410, r.u1)};
    r.radars[1].energy = 80;
    r.run(6000);
    JsonDocument s = r.state();
    CHECK(r.u0.baud == 256000 && s["sensors"].size() == 2 && s["sensors"][0]["mg"].size() == 9);
    CHECK(s["targets"].size() == 1 && s["targets"][0]["x"].as<int>() > 20);
    CHECK(s["imu"]["enabled"] == false);
    r.radars[1].plugged = false;
    r.run(2500);
    if (!shots.empty()) r.screen.save(shots + "/offline.ppm");
    r.run(2000);
    CHECK(r.state()["sensors"][1]["ok"] == false && r.targets() == 1);
    for (auto& f : r.radars) f.person = false;
    r.run(2000);
    CHECK(r.targets() == 0);

    // Switch to LD2450 while running; the choice survives a restart.
    r.link.say("{\"config\":{\"sensor\":2,\"gain\":99}}");
    r.radars = {FakeRadar(FakeRadar::LD2450K, r.u0)};
    r.run(5000);
    s = r.state();
    CHECK(s["config"]["sensor"] == 2 && s["config"]["gain"] == 10 && s["sensors"].size() == 1);
    CHECK(s["targets"].size() == 1 && s["targets"][0]["x"] == -78 && s["targets"][0]["y"] == 171);
    CHECK(r.radars[0].multi && r.u1.baud == 0);

    // The tracker's own screen and speaker
    CHECK(r.screen.resets == 1 && r.screen.frames > 20 && r.screen.flip == 0x28);
    CHECK(r.screen.count(0xFFFFFF) > 50 && r.screen.w == 320 && r.screen.format == 0x55);
    if (!shots.empty()) r.screen.save(shots + "/movement.ppm");
    r.audio.peak();
    r.run(1200);
    CHECK(r.audio.peak() > 2000);
    r.link.say("{\"config\":{\"volume\":0,\"screen\":0,\"flip\":true}}");
    r.run(300);
    r.audio.peak();
    r.run(2000);
    CHECK(r.audio.peak() == 0 && r.screen.flip == 0xE8);
    int f = r.screen.frames;
    bool same = true;
    for (int j = 0; j < 240; j++) for (int i = 0; i < 320; i++) same &= r.screen.px[j * 480 + i] == r.screen.px[0];
    r.run(500);
    CHECK(same && r.screen.frames == f);  // black, and no longer updated
    r.link.say("{\"config\":{\"screen\":1,\"flip\":false,\"volume\":50,\"range\":4}}");
    r.run(500);
    CHECK(r.screen.frames > f && r.screen.resets == 1);

    // Sound from the buzzer instead, chosen while running
    CHECK(r.buzzer.calls == 0);
    r.link.say("{\"config\":{\"sound\":1}}");
    r.run(400);
    r.audio.peak();
    r.buzzer.clear();
    r.run(2200);  // two pulses, each a tick and a ping
    CHECK(r.audio.peak() == 0 && r.buzzer.starts == 4 && r.buzzer.top > 2500 && r.buzzer.top <= 4000);
    CHECK(r.state()["config"]["sound"] == 1);
    r.run(1000);
    for (int i = 0; i < 1200 && !r.buzzer.hz; i++) r.run(1);
    CHECK(r.buzzer.hz);
    r.link.say("{\"config\":{\"volume\":0}}");  // muted in the middle of a beep
    r.run(2);
    r.buzzer.clear();
    r.run(2500);
    CHECK(r.buzzer.hz == 0 && r.buzzer.calls == 0);
    r.link.say("{\"config\":{\"volume\":50}}");
    r.reboot();  // the choice survives a restart
    r.run(3000);
    CHECK(r.state()["config"]["sound"] == 1 && r.buzzer.starts > 0);
    r.link.say("{\"config\":{\"sound\":0}}");
    r.audio.peak();
    r.run(50);
    r.buzzer.clear();
    r.run(1200);
    CHECK(r.audio.peak() > 2000 && r.buzzer.calls == 0 && r.buzzer.hz == 0);
    r.screen.resets = 1;

    // The larger screen, chosen while running
    r.link.say("{\"config\":{\"screen\":2,\"range\":6}}");
    r.run(3000);
    CHECK(r.screen.resets == 2 && r.screen.w == 480 && r.screen.format == 0x66 && r.screen.count(0xFFFFFF) > 100);
    if (!shots.empty()) r.screen.save(shots + "/large.ppm");
    f = r.screen.frames;
    long sent = r.screen.bytes;
    r.run(5000);
    CHECK(r.screen.bytes - sent < (r.screen.frames - f) * 480L * 320 * 3);  // unchanged rows are skipped
    if (!shots.empty()) printf("3.5 inch: %.0f%% of rows sent\n", 100.0 * (r.screen.bytes - sent) / ((r.screen.frames - f) * 480.0 * 320 * 3));
    r.link.say("{\"config\":{\"screen\":9}}");
    r.run(2000);
    CHECK(r.state()["config"]["screen"] == 1 && r.screen.w == 320);
    r.reboot();
    r.run(1000);
    CHECK(r.state()["config"]["sensor"] == 2);
    r.link.say("not json");
    r.link.say("{\"config\":{\"sensor\":7}}");
    r.run(200);
    CHECK(r.state()["config"]["sensor"] == 0);

    // MPU6050 connected later, used, then removed.
    r.link.say("{\"config\":{\"sensor\":2}}");
    r.radars = {FakeRadar(FakeRadar::LD2450K, r.u0)};
    r.i2c.mem[0x75] = 0x68;
    r.i2c.mem[0x3F] = 0x20;
    r.i2c.plugged = true;
    r.run(8000);
    CHECK(r.state()["imu"]["enabled"] == true && r.state()["imu"]["ready"] == true);
    r.i2c.turn(120);
    r.run(300);
    CHECK(r.state()["imu"]["swinging"] == true);
    CHECK(r.targets() == 1 && r.state()["targets"][0]["x"].as<int>() > -50);  // moved right
    r.i2c.turn(0);
    r.i2c.plugged = false;
    r.run(1000);
    CHECK(r.state()["imu"]["enabled"] == false && r.targets() == 1);
  }
  {  // C4001 pair, including an unplugged sensor and an empty room
    Rig r;
    r.link.say("{\"config\":{\"sensor\":1}}");
    r.radars = {FakeRadar(FakeRadar::C4, r.u0), FakeRadar(FakeRadar::C4, r.u1)};
    r.run(8000);
    CHECK(r.u0.baud == 9600 && r.targets() == 1);
    for (auto& f : r.radars) { f.person = false; f.silent = true; f.saves = 0; }
    r.run(60000);
    CHECK(r.targets() == 0 && r.state()["sensors"][0]["ok"] == true);
    CHECK(r.radars[0].saves == 0);  // no needless writes to the sensor's flash
    r.radars[0].plugged = false;
    r.run(10000);
    CHECK(r.state()["sensors"][0]["ok"] == false);
    r.radars[0].plugged = true;
    r.radars[0].person = true;
    r.run(12000);
    CHECK(r.state()["sensors"][0]["ok"] == true && r.targets() == 1);
  }
  {  // Vibration: stronger when closer, off with no target or at 0
    Haptic h;
    FakeVibrator m;
    float last = 0;
    for (float d : {9.0f, 5.0f, 3.0f, 1.0f, 0.0f}) {
      h.pulse(&m, 0, d, 1);
      CHECK(m.power == 1);  // starting kick
      h.loop(100);
      CHECK(m.power > last && m.power >= 0.4f);
      last = m.power;
      h.loop(300);
      CHECK(m.power == 0);
    }
    CHECK(last == 1);
    h.pulse(&m, 0, 0, 0.5f);
    h.loop(100);
    CHECK(m.power > 0.6f && m.power < 0.8f);

    Rig r;
    CHECK(r.motor.power == 0);  // off from the start
    r.link.say("{\"config\":{\"sensor\":2}}");
    r.radars = {FakeRadar(FakeRadar::LD2450K, r.u0)};
    r.run(5000);
    CHECK(r.state()["config"]["vibration"] == 100);
    r.motor.starts = 0;
    r.run(2200);
    CHECK(r.motor.starts == 2);
    for (int i = 0; i < 1200 && r.motor.power <= 0; i++) r.run(1);
    CHECK(r.motor.power > 0);
    r.link.say("{\"config\":{\"vibration\":0}}");  // switched off in the middle of a pulse
    r.run(2);
    CHECK(r.motor.power == 0);
    r.motor.starts = 0;
    r.run(2500);
    CHECK(r.motor.starts == 0);
    r.reboot();
    r.run(2000);
    CHECK(r.state()["config"]["vibration"] == 0);
    r.link.say("{\"config\":{\"vibration\":500,\"sound\":1}}");
    r.run(2500);
    CHECK(r.state()["config"]["vibration"] == 100 && r.motor.starts > 0);
    r.b.vibratorOnBuzzerPin = true;  // the buzzer wins a shared pin
    r.run(2);
    r.motor.starts = 0;
    r.buzzer.clear();
    r.run(2500);
    CHECK(r.motor.starts == 0 && r.motor.power == 0 && r.buzzer.starts > 0);
    r.link.say("{\"config\":{\"sound\":0}}");
    r.run(2500);
    CHECK(r.motor.starts > 0);
    r.radars[0].person = false;
    r.run(4000);
    r.motor.starts = 0;
    r.run(2500);
    CHECK(r.targets() == 0 && r.motor.starts == 0);
  }
  {  // A smaller board: one radar port and no I2C
    Rig r(false);
    CHECK(r.u0.baud == 256000);
    r.radars = {FakeRadar(FakeRadar::LD2410, r.u0)};
    r.run(500);
    CHECK(r.state()["config"]["sensor"] == 2);  // a single port starts with the LD2450
    r.link.say("{\"config\":{\"sensor\":0}}");
    r.run(6000);
    CHECK(r.state()["sensors"].size() == 1 && r.targets() == 1);
    CHECK(r.state()["imu"]["enabled"] == false);
  }
  {  // The tracker's own PCB: one radar port, a buzzer and no amplifier
    Rig r;
    r.b.radar[1] = nullptr;
    r.b.audio = nullptr;
    r.reboot();
    r.radars = {FakeRadar(FakeRadar::LD2450K, r.u0)};
    r.run(6000);
    CHECK(r.state()["config"]["sensor"] == 2 && r.state()["config"]["sound"] == 1);
    CHECK(r.targets() == 1 && r.buzzer.starts > 0 && r.motor.starts > 0);
  }
  printf(failures ? "%d FAILED\n" : "app tests passed\n", failures);
  return failures != 0;
}
