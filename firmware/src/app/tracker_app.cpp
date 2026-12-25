#include "app/tracker_app.h"

static const char* FW_VERSION = "0.9.0";
constexpr uint32_t FUSE_MS = 50, SEND_MS = 100, LOG_MS = 5000, MAX_HOLD_MS = 2000;

void TrackerApp::begin() {
  hal::print("\nMotion tracker %s on %s\n", FW_VERSION, board_.name);
  board_.store->begin();
  loadConfig();
  startSource();
  ui_.begin(board_);
  imu_.begin(board_.i2c);
  if (!imu_.enabled) hal::print("No MPU6050: motion compensation disabled\n");
  board_.link->begin(
      [](void* self, const char* data, size_t n) {
        static_cast<TrackerApp*>(self)->onMessage(data, n);
      },
      this);
}

void TrackerApp::loop() {
  board_.link->loop();
  source_->loop();
  float turn = imu_.loop(config_.turnLimitDps);
  if (turn != 0) tracker_.turned(turn);

  uint32_t now = hal::millis();
  if (now - fusedMs_ >= FUSE_MS) track(now);
  if (now - sentMs_ >= SEND_MS) {
    sentMs_ = now;
    if (board_.link->hasClients()) sendState();
  }
  char text[32];
  ui_.loop(now, config_, viewState(text, sizeof text));
  if (now - loggedMs_ >= LOG_MS) {
    loggedMs_ = now;
    logStatus();
  }
}

void TrackerApp::track(uint32_t now) {
  uint32_t elapsed = now - fusedMs_;
  fusedMs_ = now;
  Detection found[MAX_TARGETS];
  int n = 0;
  if (!imu_.swinging()) {
    heldMs_ = 0;
    n = source_->detect(config_, found);
  } else if (heldMs_ < MAX_HOLD_MS) {
    heldMs_ += elapsed;
    tracker_.hold(elapsed);
  }
  tracker_.update(found, n, now);
}

// What the tracker's own screen shows. `text` holds any message built here.
ViewState TrackerApp::viewState(char* text, size_t size) const {
  ViewState v;
  v.tracker = &tracker_;
  v.rangeM = config_.rangeM;
  v.network = board_.link->status();
  int contacts = 0;
  bool moving = false;
  for (const Track& t : tracker_.tracks) {
    if (!Tracker::visible(t)) continue;
    contacts++;
    moving |= t.d.moving;
    float m = hypotf(t.d.x, t.d.y) / 100;
    if (v.nearestM < 0 || m < v.nearestM) v.nearestM = m;
  }
  int offline = 0, which = 0;
  for (int i = 0; i < source_->radarCount(); i++)
    if (!source_->radar(i).online()) offline++, which = i;
  v.message = text;
  v.alert = offline > 0;
  if (offline == source_->radarCount()) snprintf(text, size, "NO RADAR");
  else if (offline) snprintf(text, size, which ? "NO RIGHT RADAR" : "NO LEFT RADAR");
  else if (imu_.swinging()) snprintf(text, size, "HOLD STEADY");
  else if (!contacts) snprintf(text, size, "CLEAR");
  else if (contacts > 1) snprintf(text, size, "%d CONTACTS", contacts);
  else snprintf(text, size, moving ? "MOVEMENT" : "CONTACT");
  return v;
}

void TrackerApp::startSource() {
  if (source_) source_->end();
  source_ = makeSource(config_.sensor, board_);
  source_->begin();
  tracker_ = Tracker();
}

// ---------- settings ----------

static void sanitize(Config& c) {
  if (c.sensor < LD2410C || c.sensor > LD2450) c.sensor = LD2410C;
  c.mode = c.mode == Config::WIDE ? Config::WIDE : Config::SPLAY;
  c.baselineCm = clampf(c.baselineCm, 1, 1000);
  c.splayDeg = clampf(c.splayDeg, 0, 60);
  c.gain = clampf(c.gain, 0.1f, 10);
  c.trimDeg = clampf(c.trimDeg, -45, 45);
  c.turnLimitDps = clampf(c.turnLimitDps, 10, 500);
  c.rangeM = clampf(c.rangeM, 1, 25);
  if (c.screen < SCREEN_OFF || c.screen > ILI9488) c.screen = ILI9341;
  if (c.sound != BUZZER) c.sound = AMPLIFIER;
  c.volume = clampf(c.volume, 0, 100);
  c.vibration = clampf(c.vibration, 0, 100);
}

void TrackerApp::loadConfig() {
  hal::Store& s = *board_.store;
  // Start with what the board has
  if (!board_.radar[1]) config_.sensor = LD2450;
  if (!board_.audio && board_.buzzer) config_.sound = BUZZER;
  config_.sensor = s.get("sensor", config_.sensor);
  config_.mode = s.get("mode", config_.mode);
  config_.baselineCm = s.get("baseline", config_.baselineCm);
  config_.splayDeg = s.get("splay", config_.splayDeg);
  config_.gain = s.get("gain", config_.gain);
  config_.trimDeg = s.get("trim", config_.trimDeg);
  config_.turnLimitDps = s.get("turnLimit", config_.turnLimitDps);
  config_.screen = s.get("screen", config_.screen);
  config_.flip = s.get("flip", config_.flip) != 0;
  config_.rangeM = s.get("range", config_.rangeM);
  config_.sound = s.get("sound", config_.sound);
  config_.volume = s.get("volume", config_.volume);
  config_.vibration = s.get("vibration", config_.vibration);
  config_.swap = s.get("swap", config_.swap) != 0;
  sanitize(config_);
}

void TrackerApp::applyConfig(JsonObjectConst j) {
  Config c = config_;
  c.sensor = j["sensor"] | c.sensor;
  c.mode = j["mode"] | c.mode;
  c.baselineCm = j["baseline"] | c.baselineCm;
  c.splayDeg = j["splay"] | c.splayDeg;
  c.gain = j["gain"] | c.gain;
  c.trimDeg = j["trim"] | c.trimDeg;
  c.turnLimitDps = j["turnLimit"] | c.turnLimitDps;
  c.screen = j["screen"] | c.screen;
  c.flip = j["flip"] | c.flip;
  c.rangeM = j["range"] | c.rangeM;
  c.sound = j["sound"] | c.sound;
  c.volume = j["volume"] | c.volume;
  c.vibration = j["vibration"] | c.vibration;
  c.swap = j["swap"] | c.swap;
  sanitize(c);
  bool newSensor = c.sensor != config_.sensor;
  config_ = c;

  hal::Store& s = *board_.store;
  s.put("sensor", c.sensor);
  s.put("mode", c.mode);
  s.put("baseline", c.baselineCm);
  s.put("splay", c.splayDeg);
  s.put("gain", c.gain);
  s.put("trim", c.trimDeg);
  s.put("turnLimit", c.turnLimitDps);
  s.put("screen", c.screen);
  s.put("flip", c.flip);
  s.put("range", c.rangeM);
  s.put("sound", c.sound);
  s.put("volume", c.volume);
  s.put("vibration", c.vibration);
  s.put("swap", c.swap);
  if (newSensor) startSource();
}

// ---------- web app messages ----------

void TrackerApp::onMessage(const char* data, size_t n) {
  JsonDocument doc;
  if (deserializeJson(doc, data, n)) return;
  if (doc["config"].is<JsonObjectConst>()) applyConfig(doc["config"]);
}

static void addSensor(JsonArray list, const Radar& radar) {
  JsonObject o = list.add<JsonObject>();
  const Reading* r = radar.reading();
  o["ok"] = r != nullptr;
  if (!r) return;
  o["state"] = r->state;
  o["move"] = r->moveCm;
  o["still"] = r->stillCm;
  o["energy"] = r->moving() ? r->moveEnergy : r->stillEnergy;
  if (!r->engineering) return;
  JsonArray mg = o["mg"].to<JsonArray>(), sg = o["sg"].to<JsonArray>();
  for (int i = 0; i < LD_GATES; i++) {
    mg.add(r->moveGate[i]);
    sg.add(r->stillGate[i]);
  }
}

void TrackerApp::sendState() {
  JsonDocument doc;
  doc["fw"] = FW_VERSION;
  doc["board"] = board_.name;
  doc["t"] = hal::millis();
  doc["rssi"] = board_.link->rssi();
  JsonObject c = doc["config"].to<JsonObject>();
  c["sensor"] = config_.sensor;
  c["mode"] = config_.mode;
  c["baseline"] = config_.baselineCm;
  c["splay"] = config_.splayDeg;
  c["gain"] = config_.gain;
  c["trim"] = config_.trimDeg;
  c["turnLimit"] = config_.turnLimitDps;
  c["screen"] = config_.screen;
  c["flip"] = config_.flip;
  c["range"] = config_.rangeM;
  c["sound"] = config_.sound;
  c["volume"] = config_.volume;
  c["vibration"] = config_.vibration;
  c["swap"] = config_.swap;
  JsonObject m = doc["imu"].to<JsonObject>();
  m["enabled"] = imu_.enabled;
  m["ready"] = imu_.ready();
  m["swinging"] = imu_.swinging();
  m["rate"] = lroundf(imu_.motion.rateDps);
  JsonArray sensors = doc["sensors"].to<JsonArray>();  // left then right, or one LD2450
  for (int i = 0; i < source_->radarCount(); i++) addSensor(sensors, source_->radar(i));
  JsonArray targets = doc["targets"].to<JsonArray>();
  for (const Track& t : tracker_.tracks) {
    if (!Tracker::visible(t)) continue;
    JsonObject o = targets.add<JsonObject>();
    o["id"] = t.id;
    o["x"] = lroundf(t.d.x);
    o["y"] = lroundf(t.d.y);
    o["err"] = lroundf(t.d.errCm);
    o["moving"] = t.d.moving;
  }
  static char text[2048];
  if (measureJson(doc) >= sizeof text) return;
  size_t n = serializeJson(doc, text, sizeof text);
  board_.link->send(text, n);
}

void TrackerApp::logStatus() {
  hal::print("%s:", source_->name());
  for (int i = 0; i < source_->radarCount(); i++) {
    const Radar& r = source_->radar(i);
    hal::print(" radar %d %s (%u frames)", i, r.online() ? "ok" : "OFFLINE", unsigned(r.frames));
  }
  hal::print("  MPU6050 %s\n", !imu_.enabled ? "disabled" : imu_.ready() ? "ok" : "calibrating");
}
