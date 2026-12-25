# Motion tracker

A handheld human detector inspired by the one in *Alien*. A small radar finds people nearby, and an ESP32 shows their distance and direction on its own screen and in a web app.

![The handheld from your side, and from the front with the radar showing inside](case/images/handheld-inside.png)

*Planned design, computer-generated. So far, only the shell around the screen can be printed. The radar clip is designed; the rest may change.*

| Web app (demo) | Tracker screen (simulated) |
|---|---|
| <img src="docs/images/web-app.png" width="420" alt="Web app showing a target"> | <img src="docs/images/tracker-screen.png" width="320" alt="Tracker screen showing a target"> |

**Status:** tested on an ESP32-WROOM-32 with the LD2450 radar, the web app and the vibration motor. The screen, sound, motion sensor, WiFi updates, case and circuit board are not tested yet.

## Features

- **Finds people nearby** and shows their distance and position: up to 3 with one LD2450
- **Web app** with a live radar view, sound, settings and a demo mode
- **Optional screen** on the tracker: 2.8", 3.2" or 3.5"
- **Optional sound** from a speaker or a piezo buzzer
- **Optional vibration** that gets stronger as a target gets closer
- **Optional motion sensor** that keeps targets in place while you turn
- **Updates over WiFi**, and its own hotspot when there is no WiFi
- **Three boards:** ESP32-WROOM-32, ESP32-S3-DevKitC-1 and ESP32-S3 SuperMini
- **Its own circuit board**, designed but not built yet, that the 3.2" screen plugs into
- **Three radar types:** LD2450, LD2410C and C4001
- **Screwless 3D-printed case**, in progress: the top shell is ready for a first test print

## Guides

| Document | What's in it |
|---|---|
| [Release notes](CHANGELOG.md) | What each release contains |
| [To-do list](TODO.md) | What to buy and do next, in order |
| [Hardware guide](docs/hardware.md) | Which parts to choose, wiring, mounting, calibration |
| [How the radar works](docs/how-radar-works.md) | The theory, with diagrams |
| [Printed case](case/README.md) | 3D-printed parts, and how the screen and radar clip in |
| [Tracker PCB](hardware/README.md) | Schematic, circuit board, parts list and how to order it |
| [Wiring page](docs/wiring.html) | Interactive wiring diagram; open it in a browser |

## How it works

![Block diagram of the project](docs/images/system.svg)

1. **The radar** sends a radio wave that climbs in pitch and compares each echo with what it is sending. The difference gives **distance**.
2. **Changes between sweeps** show **movement**, which separates people from walls.
3. **Two antennas** receive each echo at slightly different moments, which gives **direction**. Only the LD2450 does this; the other supported radars need two boards and give a rough direction.
4. **The ESP32** turns that into positions, smooths them, and corrects for how you turn the tracker.
5. **The screen, speaker or buzzer, and web app** show the result as a glowing blob with a ping.

[How the radar works](docs/how-radar-works.md) explains each step, including why two distance-only radars can't give a good position in a handheld.

## Try it without hardware

From the project folder:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open <http://localhost:8000/?demo>.

## Run it

### 1. Install the build tool (once)

```sh
python3 -m venv ~/.platformio-venv
~/.platformio-venv/bin/pip install platformio
```

### 2. Wire it

Follow the [hardware guide](docs/hardware.md), with USB unplugged.

### 3. Set your passwords

Copy `firmware/include/secrets.example.h` to `firmware/include/secrets.h`, if it isn't there yet, and fill it in:

| Setting | Use |
|---|---|
| `WIFI_SSID`, `WIFI_PASSWORD` | Your WiFi, which must be 2.4 GHz |
| `OTA_PASSWORD` | Protects updates over WiFi |
| `AP_PASSWORD` | Password of the tracker's own hotspot, at least 8 characters |

Git ignores this file, so your passwords aren't committed.

### 4. Flash it

Use the USB method the first time. The commands below are for the ESP32-WROOM-32. For another board, replace the name after `-e`:

| Board | USB | Over WiFi |
|---|---|---|
| ESP32-WROOM-32 | `usb` | `ota` |
| ESP32-S3-DevKitC-1 | `s3-usb` | `s3-ota` |
| ESP32-S3 SuperMini | `s3mini-usb` | `s3mini-ota` |
| Tracker PCB | `pcb-usb` | `pcb-ota` |

**With a USB cable (first time, or to recover):**

```sh
cd firmware
~/.platformio-venv/bin/pio run -e usb -t upload
~/.platformio-venv/bin/pio device monitor
```

The monitor should show the tracker's IP address. Once a radar is wired and chosen in the app, it also shows `radar 0 ok`, plus `radar 1 ok` with two boards. Press Ctrl+C to leave it.

**Over WiFi (OTA), every time after that:**

```sh
cd firmware
~/.platformio-venv/bin/pio run -e ota -t upload
```

The computer and tracker must be on the same network. The tracker restarts with the new version when it's done.

### 5. Open the app

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open <http://localhost:8000>. Under **Settings**, choose your **Sensor type**, and the **Screen** and **Sound comes from** options if you have those parts. Then press **Save to tracker** and follow the [calibration steps](docs/hardware.md#calibration).

**Away from home:** after 20 seconds without your WiFi, the tracker opens a hotspot named `motion-tracker`. Join it with your `AP_PASSWORD` and set the tracker address in the app to `192.168.4.1`.

## Troubleshooting

| Problem | Try |
|---|---|
| USB upload stops at "Connecting..." | Hold the BOOT button until it starts. On an S3 SuperMini, hold it while plugging in the cable. Use a data cable, not a charge-only one. |
| `radar 0 OFFLINE` or `NO RADAR` | Check power, check TX and RX are crossed, and check the sensor type in the app. |
| The ESP32 keeps restarting | The power supply is too weak. Use a stronger 5 V one. |
| OTA can't find `motion-tracker.local` | Add `--upload-port` and the IP address shown on the tracker's screen. On its hotspot, use `192.168.4.1`. |
| OTA finds it but fails | Allow Python through your computer's firewall: the tracker connects back to it. |
| OTA fails after changing `OTA_PASSWORD` | Flash once by USB. The tracker still expects the old password. |
| The S3 SuperMini has weak WiFi | Keep wires, metal and the battery away from its antenna, or try another board: they vary. |
| The tracker's screen stays blank | Check the wiring, and the **Screen** setting in the app. |
| No vibration | It needs a target. Check **Vibration strength**, and on the S3 SuperMini that **Sound comes from** is not Piezo buzzer. |
| No sound from the tracker | Check **Sound comes from** and the volume in the app. |
| The app says "Searching" | Enter the IP address instead of the `.local` name. Open the app with `http`, not `https`. |

## Privacy

The live data and settings have no password, so anyone on the same network can see and change them. Updates over WiFi do need the password.

## Code layers

| Layer | Folder in `firmware/src` | What it does |
|---|---|---|
| App logic | `app/` | Positions, tracking, settings, messages |
| Drivers | `drivers/` | Radars, MPU6050, screen, sounds |
| Adaptation layer | `hal/` | Plain interfaces: UART, I2C, screen bus, audio, buzzer, vibration, storage, link, clock |
| Platform | `platform/esp32/` | Those interfaces on the ESP32, plus WiFi and OTA |
| Board support | `bsp/` | Pins and ports for each board |

The app, drivers and adaptation layer contain no Arduino or ESP32 code.

**Add an ESP32-family board:** copy a file in `src/bsp/boards/`, change the pins, add it to `selected.h`, and add its environments to `platformio.ini`. Leave out `RADAR1_*`, `I2C_*`, `TFT_*`, `AUDIO_*`, `BUZZER_PIN` or `VIBRATOR_PIN` if the board lacks them.

**Add another chip family:** write a new folder in `src/platform/` that implements `hal/hal.h` and `board()`.

**Add a radar:** write a driver, then extend `SensorType` and `makeSource()` in `src/app/`.

## Tests

These run on your computer. Build the firmware once first, to download ArduinoJson.

```sh
cd firmware
c++ -std=c++11 -Isrc test_host/test.cpp -o test_host/run_tests && test_host/run_tests
c++ -std=c++11 -Isrc -I.pio/libdeps/usb/ArduinoJson/src test_host/test_app.cpp src/app/tracker_app.cpp -o test_host/run_app_tests && test_host/run_app_tests
```

Give `run_app_tests` a folder name to save pictures of the tracker's screen there.
