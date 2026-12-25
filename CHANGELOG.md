# Release notes

## Release 0.3 (2026-12-25)

Adds a circuit board design, a vibration motor and the rest of the printable case. Contains firmware 0.9.0.

**Partly tested.** On an ESP32-WROOM-32, the LD2450 radar, the web app and the vibration motor work. The screen, sound, motion sensor, WiFi updates, case and circuit board are not tested yet.

### New

- Tracker PCB, rev A: schematic, circuit board, parts list and JLCPCB files. The 3.2" screen plugs into it. Not built
- Firmware builds for that board: `pcb-usb` and `pcb-ota`. A board with one radar port now starts with the LD2450, and one without an amplifier starts with the buzzer
- Optional vibration motor that gets stronger as the nearest target gets closer, with a strength setting in the app
- Rear half, pistol grip and battery cap are now printable parts, for the 3.2" screen. The battery comes out from below, and the ESP32 and radar clip in. Not printed yet

### Changed

- Guides brought up to date: pins for every board, the S3 SuperMini, the 3.2" screen, sound options and the radar clip

## Release 0.2 (2026-12-18)

Fits the design to the chosen parts: a 3.2" ILI9341 touch screen and an HLK-LD2450 radar. The firmware is unchanged (0.8.0).

**Still not tested on real hardware, and nothing has been printed.**

### New

- Case top shell for the 3.2" screen, with a fit test to print first
- The app's screen setting now names the 3.2" screen

### Changed

- The LD2450 holder grips the long edges of the board, so the cable can plug in at the end
- Pictures show the 3.2" screen and the real radar layout

### Check before printing

- The 3.2" case expects a board of 89.3 × 55 mm. Other sizes exist, so measure yours
- The glass height of the touch version, 4.0 mm, is an estimate
- The radar board's thickness, 1.6 mm, is assumed

### Known limits

- The rear half and grip are still concepts, so the radar holder can't be printed on its own yet
- Touch doesn't work yet

## Release 0.1 (2026-12-18)

First release. Contains firmware 0.8.0; the firmware has its own version number, shown in the web app.

**Not tested on real hardware yet.** The firmware compiles for all three boards and passes its tests against simulated sensors. No case parts have been printed.

### Features

**Detection**
- Shows the distance and position of people nearby, on a radar view
- HLK-LD2450: up to 3 people with one board (recommended)
- HLK-LD2410C or DFRobot C4001: two boards, with a rough direction
- Optional MPU6050 keeps targets in place while you turn the tracker; everything else works without it

**Display and sound**
- Web app with a live radar view, sound, settings and a demo mode that needs no hardware
- Optional screen on the tracker: 2.8" or 3.2" ILI9341, or 3.5" ILI9488
- Optional sound: MAX98357A amplifier and speaker, or a passive piezo buzzer, chosen in the app

**Boards and connection**
- ESP32-WROOM-32, ESP32-S3-DevKitC-1 and ESP32-S3 SuperMini
- Firmware updates over WiFi, protected by a password
- The tracker makes its own hotspot when it can't reach your WiFi
- Settings are saved on the tracker

**Case (in progress)**
- Top shell with a screwless, push-in screen holder, for 2.8" and 3.5" screens
- Screwless clip holder designed for the LD2450
- Concept pictures of the complete pistol-grip handheld

**Guides**
- Interactive wiring diagram, hardware guide, radar theory and a to-do list

### Known limits

- The pin layout of the ESP32-S3 SuperMini varies between makers: check the labels before wiring
- The rear half and grip of the case are concepts, not printable parts
- There is no case for the 3.2" screen yet
- Touch screens work as displays only
- Screens and sound parts can't be detected, so choose them in the settings

### Install

Build it yourself by following the [README](https://github.com/azelez/Aliens_Radar#readme). No ready-made firmware is attached, because your WiFi details are built into it.
