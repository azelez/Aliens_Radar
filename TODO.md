# To do

[Back to the README](README.md)

## 1. Buy

- [x] **Radar:** 1 × HLK-LD2450 (chosen: Amazon B0GV3YGSZ6, 44 × 15 mm), with its cable (the plug is small: 1.5 mm pitch, 4 pins)
- [ ] **Screen:** DIANN 3.2" ILI9341 **SPI** touch display (chosen). Check that it has **one row of 14 pins**. The case expects a board of 89.3 × 55 mm
- [x] **ESP32 board:** the WROOM-32 for testing. For the handheld, an ESP32-S3 Mini with the chip marked `ESP32-S3FH4R2`. Check that its edge pins read 1 to 13, TX, RX, 5V, GND and 3V3
- [x] Breadboard and jumper wires
- [ ] Optional: MPU6050 motion sensor
- [ ] Optional: MAX98357A amplifier and a 4 or 8 ohm, 2 to 3 W speaker, about 28 mm
- [x] Optional, instead of or as well as the amplifier: passive piezo buzzer (3.3 V, under 20 mA) and a 100 to 220 ohm resistor
- [x] Optional: vibration motor, BestTong A000004 coin type, 3 V, two wires
- [x] For the vibration motor: TIP120 transistor (have it), diode (1N4148, 1N4001 or 1N5819) and a 470 ohm resistor. It must not be connected straight to the ESP32
- [ ] **Battery:** Miady 5000 mAh stick, model HYD001 (Amazon B083VRD7CX, chosen for its size)
- [ ] **Battery cable:** USB-A to USB-C, 20 to 30 cm, thin, with a right-angle USB-A plug

## 2. Do now, while waiting

- [x] Put your WiFi name and passwords in `firmware/include/secrets.h`
- [x] Flash the ESP32 by USB ([steps](README.md#4-flash-it))
- [x] Open the web app and check it connects
- [ ] Do one update over WiFi, to prove it works
- [ ] Optional: wire the two LD2410C boards and check both report ([wiring](docs/hardware.md#wiring))

## 3. When the radar arrives

- [x] Unplug USB, disconnect the LD2410C boards, wire the LD2450
- [x] App: **Settings > Sensor type > HLK-LD2450**, then **Save to tracker**
- [ ] Walk left and right. If it is mirrored, tick **Swap left and right**
- [ ] Measure the board, including its thickness, and compare it with `case/radar_mount.py` (44 × 15 × 1.6 mm)
- [ ] Check the distance with a tape measure at 1, 2 and 4 m

## 4. When the screen arrives

- [ ] Measure the board and the glass height, and compare them with the [case guide](case/README.md#which-screen-do-you-have)
- [ ] Wire it using `docs/wiring.html`
- [ ] App: set **Tracker screen, sound and vibration > Screen** to **2.8" or 3.2" ILI9341**
- [ ] Print plate 1 of `MotionTracker_Top_32in_A1_PETG.3mf`, the fit test, and clip the screen in
- [ ] If it fits, print plate 2, the top shell

## 5. Optional parts, one at a time

- [ ] MPU6050: wire it, rest the tracker for 2 seconds, then turn and check targets stay in place
- [ ] Amplifier and speaker: wire them, set **Sound comes from** to **Amplifier and speaker**, then set the volume
- [ ] Buzzer: wire it, then set **Sound comes from** to **Piezo buzzer**
- [x] Vibration: wire it and check it runs (works, 2026-12-23)
- [ ] Vibration: walk towards the tracker and check it gets stronger. Then leave the room and check the shaking doesn't create false targets

## 6. Handheld case

- [ ] Measure the battery and ESP32 board, and compare them with the [case guide](case/README.md#rear-half-grip-and-battery)
- [ ] Run the tracker from the battery for 10 minutes, to check it doesn't switch itself off
- [ ] Test the WiFi range of the S3 Mini boards and pick the best one
- [ ] Check you like the 25° screen tilt in the pictures
- [ ] Print plate 1 of `MotionTracker_Body_A1_PETG.3mf`, the fit tests
- [ ] If they fit, print plates 2 to 4: rear half, grip and battery cap
- [ ] Print, assemble, and test a WiFi update before closing it
- [ ] Final calibration in the hand

## 7. Circuit board

- [ ] Do the four [checks before you order](hardware/README.md#check-before-you-order), with the screen and radar in hand
- [ ] Order the smallest quantity from JLCPCB, and check the placement preview
- [ ] Solder the display socket, radar header and motor
- [ ] First power-up without the screen and radar, then flash `pcb-usb`
- [ ] Change the case to hold the board, before printing plates 2 to 4 in step 6
