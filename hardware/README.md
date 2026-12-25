# Tracker PCB

[Back to the README](../README.md)

One board with everything except the display, radar and battery. The 3.2" display plugs onto the back.

**Rev A has not been built or tested.** It passes KiCad's electrical and board checks. Order the smallest quantity first, and do the checks below before you order.

| Front: parts | Back: display side |
|---|---|
| ![Front of the board](images/board-top.png) | ![Back of the board](images/board-back.png) |

*The pictures leave out the parts KiCad has no 3D model for: USB-C, motion sensor, piezo, buttons and motor.*

## What's on it

| Part | Job |
|---|---|
| ESP32-S3-WROOM-1-N8 | Processor and WiFi |
| USB-C | Power from the battery, and flashing. The slot in the board keeps the plug inside the case |
| 3.3 V regulator, 1 A | Powers everything except the radar and piezo, which use 5 V |
| MPU-6500 | Motion sensor, a newer version of the MPU6050 that the firmware already supports |
| Piezo speaker | Beeps, loudest near 4 kHz |
| Coin motor pads and switch | For your BestTong A000004 |
| J2, 4 pins | LD2450 radar |
| J3, 14-pin socket, on the back | 3.2" ILI9341 SPI display |

90 × 55 mm, 2 layers, 1.6 mm thick, with four M3 holes that line up with the display's.

## Files

| File | What it's for |
|---|---|
| [schematic.pdf](schematic.pdf) | The schematic |
| [BOM.csv](BOM.csv) | Every part, including those you add yourself |
| [jlcpcb/](jlcpcb/) | The three files to upload to JLCPCB |
| [kicad/](kicad/) | The KiCad 10 project |
| [tools/](tools/) | The scripts that make all of the above |

## Check before you order

1. **Display pins.** From the bottom up, seen from the back with the pins on the left, they must read: VCC, GND, CS, RESET, DC, SDI, SCK, LED, SDO, T_CLK, T_CS, T_DIN, T_DO, T_IRQ. The pins must point out of the back.
2. **Display size.** Screw holes 83.3 × 49.0 mm apart, centre to centre, and the pin row 1 mm nearer the edge than the holes. These come from LCDWiki's MSP3217/MSP3218 drawing, not from your DIANN display.
3. **Try it on paper.** Print the board outline at 100% from KiCad, and hold it against the display.
4. **Radar cable.** J2 is 5V, GND, TX, RX. Compare that with the labels on your radar and move the cable's wires if they differ. A wrong order can destroy the radar.

## Order from JLCPCB

1. Upload `jlcpcb/motion_tracker-gerbers.zip`. Keep 2 layers and 1.6 mm.
2. Turn on **PCB Assembly**, for the **top side** only.
3. Upload `motion_tracker-BOM.csv` and `motion_tracker-CPL.csv`.
4. In the placement preview, check that pin 1 of every chip sits on the board's pin 1 mark, and check the direction of the LED (D2) and diode (D1). The angles were corrected by comparing with JLCPCB's part library, but only the preview shows the real result.

All parts were in stock on 2026-12-23. The piezo is being discontinued: DigiKey lists March 2027 as the last chance to buy.

## Solder yourself

| Part | Where |
|---|---|
| J3, 1×14 female socket, 8.5 mm tall | On the **back**, soldered from the front |
| J2, 1×4 pin header | On the front |
| Coin motor | Stick it on the circle and solder its wires to the two pads, either way round |

Buy these from the LCSC numbers in the BOM, or use any 2.54 mm socket and header of the same size.

The display sits about 11 mm from the board. Use 11 mm M3 standoffs, or 10 mm plus a 1 mm washer. Keep metal away from the antenna end: use nylon there.

## Flash it

```sh
cd firmware
~/.platformio-venv/bin/pio run -e pcb-usb -t upload
```

If it doesn't connect, hold **BOOT**, press **RESET**, release both and try again. Later updates over WiFi use `pcb-ota`. This version starts with the LD2450 radar and the piezo speaker chosen.

**First power-up:** leave the display and radar unplugged. The red light should come on, with 3.3 V between VCC and GND on J3. Then unplug USB and add the display and radar.

## Still open

- The case must be changed to hold this board. It was designed for a loose ESP32 board.
- Touch is wired, but the firmware doesn't use it yet.

## Change the board

Edit `tools/design.py`, which lists every part, connection and position, then run `tools/build.sh`. It redraws the schematic, places and routes the board, runs KiCad's checks and exports the files. It stops if a check fails. It **overwrites** changes made in KiCad.

It needs KiCad 10. If it isn't in `/Volumes/Extreme SSD/Applications/KiCad`, set `KICAD_APP` to the path of `KiCad.app`.
