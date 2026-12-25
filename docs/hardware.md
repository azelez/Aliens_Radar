# Hardware guide

[Back to the README](../README.md) · [How the radar works](how-radar-works.md)

What each part does, which to choose, and how to wire it. Only the LD2450 and the vibration motor, on an ESP32-WROOM-32, have been tested on real hardware.

## Parts for the recommended handheld

| Part | Needed? | Job |
|---|---|---|
| ESP32 board: see [Boards](#boards) | yes | Runs everything |
| HLK-LD2450 radar, with its cable | yes | Finds people: position of up to 3 |
| 5 V supply, such as a USB power bank | yes | Power. The case fits the stick-shaped [Miady 5000 mAh](https://www.amazon.com/dp/B083VRD7CX) |
| SPI screen: 2.8" or 3.2" ILI9341 (320×240), or 3.5" ILI9488 (480×320) | optional | Shows the radar view |
| MAX98357A amplifier and a 4 or 8 ohm, 2 to 3 W speaker | optional | Plays the ping |
| Passive piezo buzzer, 3.3 V, under 20 mA | optional | Simpler beeps, instead of the amplifier and speaker |
| 3 V coin vibration motor, with a TIP120 transistor (or any NPN, such as 2N2222 or S8050), a diode (1N4148, 1N4001 or 1N5819) and a 470 ohm resistor | optional | Vibrates, harder as a target gets closer |
| MPU6050 | optional | Senses how you turn the tracker |

The planned handheld uses the LD2450 and a 3.2" ILI9341 screen.

## Choosing a radar

| | HLK-LD2450 | HLK-LD2410C | DFRobot C4001 |
|---|---|---|---|
| Boards needed | 1 | 2 | 2 |
| Reports | x, y and speed, up to 3 people | Distance and echo strength per zone | Distance, speed and strength of 1 target |
| Measures angle | **yes** | no | no |
| Position quality | Good | Rough left, centre or right | Rough left, centre or right |
| Range | about 6 m | about 5 m | set to 12 m here (12 m and 25 m versions exist) |
| View to each side | 60° | 60° | 50° |
| Power | 5 V | 5 V | 3.3 V or 5 V |
| Best for | **the handheld** | trying things out, presence | longer range, distance only |

**Why one LD2450 beats two of the others:** it has two receiving antennas a few millimetres apart and compares them to find the angle. Separate distance-only boards can only do that if they are metres apart. See [finding direction](how-radar-works.md#5-finding-direction).

Choose the type in the app under **Settings > Sensor type**. Only one type runs at a time.

## Boards

| Board | Build names | Notes |
|---|---|---|
| ESP32-WROOM-32 | `usb`, `ota` | The default, and easy to wire on a breadboard |
| ESP32-S3-DevKitC-1 | `s3-usb`, `s3-ota` | Newer and faster, about the same size |
| ESP32-S3 SuperMini (chip marked `ESP32-S3FH4R2`) | `s3mini-usb`, `s3mini-ota` | Very small, good for the handheld. WiFi range may be short |
| [Tracker PCB](../hardware/README.md) | `pcb-usb`, `pcb-ota` | Everything on one board, no wiring. Not built yet |

The SuperMini is made by many factories. Before wiring, check that its edge pins read 1 to 13, TX, RX, 5V, GND and 3V3. It can charge a small battery, but the radar needs 5 V, so a USB power bank is simpler.

## Wiring

For a labelled drawing of any combination, open [wiring.html](wiring.html) in a browser (download it first if you are reading this on a website). Unplug USB while wiring.

**One LD2450 with everything connected, including the vibration motor, on an ESP32-WROOM-32:**

![Wiring for one LD2450 on an ESP32-WROOM-32, with the vibration motor circuit](images/wiring-ld2450.png)

**The same on an ESP32-S3 SuperMini:**

![Wiring for one LD2450 on an ESP32-S3 SuperMini](images/wiring-s3mini.png)

<details><summary>Two LD2410C boards</summary>

![Wiring for two LD2410C boards](images/wiring-ld2410.png)
</details>

<details><summary>Two C4001 boards</summary>

![Wiring for two C4001 boards](images/wiring-c4001.png)
</details>

### Pins for each board

The numbers are GPIO numbers. Power and ground are in the sections below.

| Part and pin | WROOM-32 | S3-DevKitC-1 | S3 SuperMini |
|---|---|---|---|
| LD2450 or left radar: TX | 26 | 4 | 4 |
| LD2450 or left radar: RX | 27 | 5 | 5 |
| Right radar: TX | 16 | 6 | 44, marked RX |
| Right radar: RX | 17 | 7 | 43, marked TX |
| MPU6050: SDA | 21 | 8 | 8 |
| MPU6050: SCL | 22 | 9 | 9 |
| Screen: CS | 13 | 10 | 10 |
| Screen: RESET | 14 | 14 | 7 |
| Screen: DC | 4 | 13 | 13 |
| Screen: SDI (MOSI) | 23 | 11 | 11 |
| Screen: SCK | 18 | 12 | 12 |
| Amplifier: BCLK | 25 | 15 | 1 |
| Amplifier: LRC | 32 | 16 | 2 |
| Amplifier: DIN | 33 | 17 | 6 |
| Buzzer: + | 19 | 18 | 3 |
| Vibration: signal | 2 | 21 | 3, shared with the buzzer |

The [tracker PCB](../hardware/README.md) uses the S3-DevKitC-1 numbers, without the right radar and the amplifier.

## The LD2450 radar

Connect 5V to 5V / VIN, GND to GND, and TX and RX as in the table. Follow the labels on the radar, because the order on its plug differs from the drawing. Don't use the 3.3V pin on its other connector.

It faces straight ahead, with no angling. In the app, set **Sensor type** to HLK-LD2450 and press **Save to tracker**. If left and right are reversed, tick **Swap left and right**.

## Two LD2410C boards instead

Connect VCC to 5V / VIN, GND to GND, and TX and RX as in the table. OUT is not used.

Each board needs a 5 V supply good for at least 200 mA. If the ESP32 resets or a radar drops out, use a stronger 5 V supply and join all grounds.

## Optional: MPU6050 motion sensor

Connect VCC to 3V3, GND to GND, and SDA and SCL as in the [pin table](#pins-for-each-board).

It ignores the radar while you swing the tracker and keeps targets in place as you turn. Fix it firmly in the case, any way round. After switching on, rest the tracker on a table for about 2 seconds to calibrate it; until then it has no effect.

Without one, it is marked disabled and everything else works as normal. The tracker looks for it every 5 seconds. If "Hold steady" shows too often, raise **Pause when turning faster than**.

## Optional: screen, sound and vibration

All are on by default and can stay disconnected. Set them under **Settings > Tracker screen, sound and vibration**. Signal pins are in the [pin table](#pins-for-each-board).

| Part | Power pins |
|---|---|
| Screen | VCC and LED to 3V3, GND to GND |
| MAX98357A amplifier | VIN to 5V / VIN, GND to GND |
| Buzzer | other leg to GND |
| Vibration motor | 3V3 and GND, through the [circuit below](#vibration) |

### Screen

All these screens use the same pins. Choose yours under **Settings > Tracker screen, sound and vibration > Screen**; the tracker can't detect it. The 3.5" one updates more slowly, because it needs about three times as much data. A different chip, such as ST7796 or ILI9486, would need its own setup code.

Touch is not supported yet, so leave the T_ pins unconnected. The screen's top left corner shows the tracker's network address.

### Sound

**Amplifier and speaker:** connect a 4 or 8 ohm speaker to the amplifier's + and - outputs only, never straight to the ESP32.

**Piezo buzzer:** if a leg is marked +, it goes to the signal pin. A 100 to 220 ohm resistor in the signal wire is recommended to protect the pin. Choose a *passive* piezo; an active one plays its own fixed tone and may sound wrong.

Choose one under **Sound comes from**. You can wire both and switch between them. Volume 0 mutes either.

### Vibration

The motor pulses with each ping while there is a target: gently at 6 m or more, and harder the closer the nearest one is. **Vibration strength** sets how hard it gets; 0 switches it off.

**Coin motor with two wires** (the planned BestTong A000004, 3 V). It draws too much for an ESP32 pin, so never connect it directly. A transistor switches it:

| From | To |
|---|---|
| 3V3 | one motor wire, and the **striped** end of the diode |
| Other motor wire | transistor collector (C), and the plain end of the diode |
| Transistor emitter (E) | GND |
| Signal pin | 470 ohm resistor, then transistor base (B) |

- Use 3V3, not 5V: the motor is made for 3 V. Its wires can go either way round.
- TIP120 (the one used here): printed side facing you, legs down, the legs are B, C, E from left to right, and the metal tab is also C. It loses about 0.8 V, so the motor gets about 2.5 V: slightly weaker, still fine. Other transistors' leg order differs, so look yours up.
- Step-by-step drawing: the motor switch section of `docs/wiring.html` (choose Vibration: Coin motor + TIP120).
- The diode absorbs the voltage spike when the motor switches off. Backwards, it shorts the supply.
- The motor's wires are very thin. Tape or glue them down so they don't tear off.

**Module with three pins** instead: VCC to 5V / VIN (3V3 if it is for 3.3 V only), GND to GND, and IN, SIG or S to the signal pin. It has the transistor built in.

For both:

- **On the S3 SuperMini** it uses the buzzer's pin, so connect one or the other. It works alongside the amplifier, and is off while **Sound comes from** is set to Piezo buzzer.
- On the WROOM-32, disconnect the signal wire if flashing by USB fails, because that pin is also read at startup. The board's blue LED may flash with the motor.
- Mount it away from the radar and the MPU6050, with something soft around it. Shaking the radar could look like movement. If targets appear by themselves, lower the strength.

## Using C4001 boards instead

Use two boards of the same type at a time. The C4001 (SEN0609 or SEN0610) uses the same signal pins as the left and right radars:

- Set the switch on the back of each board to **UART**.
- On the SEN0610, `D/T` is TX and `C/R` is RX.
- Power them from the ESP32's **3V3** pin, with GND to GND: they accept 3.3 V or 5 V, and 3.3 V keeps their signals at a level the ESP32 accepts. If the ESP32 resets, use a separate 3.3 V supply with a shared ground.
- In the app, open **Settings**, set **Sensor type** to DFRobot C4001, and press **Save to tracker**. The choice is remembered.

Unplug power before swapping boards. Range is set to 12 m. The C4001 sees about 50° to each side.

## Mounting

**LD2450:** facing straight ahead, upright, with only thin plastic and no metal in front. The [case guide](../case/README.md#how-the-radar-will-clip-in) shows the planned clip.

**Pairs (LD2410C, C4001):** side by side, about 10 cm apart, each turned 30° outward. Left and right are as seen from behind the unit, facing the same way as the radars. Keep metal away from the front.

## Calibration

1. Walk left to right at about 2 m. If the blob goes the wrong way, tick **Swap left and right**.
2. **Pairs only:** if it barely moves sideways, raise **Left/right sensitivity**; if it jumps to the edges, lower it.
3. If straight ahead shows off-centre, use **Aim correction**.

