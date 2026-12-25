# Printed case

[Back to the README](../README.md)

Made for a Bambu Lab A1 with PETG. The parts slide and clip together, with no screws. Nothing has been printed yet.

| Part | State |
|---|---|
| Top shell, which holds the screen | Ready for a first test print |
| Rear half, which holds the radar and the ESP32 | Ready for a first test print |
| Pistol grip and battery cap | Ready for a first test print |

![Exploded view of the handheld](images/handheld-exploded.png)

The `.3mf` and `.stl` files are generated, so they aren't stored in git. After a fresh download, make them with the commands under [Printing](#printing).

| File | Use |
|---|---|
| `MotionTracker_Top_28in_A1_PETG.3mf` | For the 2.8" screen: open in Bambu Studio |
| `MotionTracker_Top_32in_A1_PETG.3mf` | For the 3.2" screen: open in Bambu Studio |
| `MotionTracker_Top_35in_A1_PETG.3mf` | For the 3.5" screen: open in Bambu Studio |
| `MotionTracker_Body_A1_PETG.3mf` | Rear half, grip and battery cap, for the 3.2" screen |
| `*.stl` | The same parts as plain models |
| `top_shell.py` | The top shell's design, with every size at the top |
| `body_grip.py` | The design of the rear half, grip and battery cap |
| `radar_mount.py` | The radar holder, used by `body_grip.py` |
| `spec_*.json`, `build_bambu_project.py`, `blank_A1_PETG.3mf` | Used to build the `.3mf` files |
| `render_*.py` | Make the pictures of the whole handheld; they also need `mitsuba` and `pillow` |

## How the screen goes in

![Screen above the shell](images/insert.png)

1. Put the shell face down on something soft.
2. Hold the screen glass down, with its pins at the low, open end of the shell.
3. **Tuck the plain end** under the two fixed tabs.
4. **Push the pin end down** evenly, on the board near its long edges, not on the glass or parts. The two side clips should click over the board.

To take it out, push both clips outward with a flat plastic tool and lift the pin end.

![Cut through a clip](images/clip.png)

This is a cut through one clip. The hook is on a thin bar held at both ends, so it bends sideways, along the printed layers rather than across them. That makes it much less likely to snap.

## Which screen do you have?

Measure the long side of the circuit board: about **86 mm** is the 2.8", about **89 mm** is the 3.2", about **98 mm** is the 3.5".

The designs follow LCDWiki's drawings of three very common modules, [MSP2807](https://www.lcdwiki.com/res/MSP2807/MSP2807_Size.pdf), [MSP3217](https://www.lcdwiki.com/res/MSP3218/MSP3217_Size.pdf) and [MSP3520](https://www.lcdwiki.com/res/MSP3520/MSP3520_Size.pdf). Yours may differ, so check:

| Measure | 2.8" | 3.2" | 3.5" | Name in `top_shell.py` |
|---|---|---|---|---|
| Board length × width | 86 × 50 mm | 89.3 × 55 mm | 98 × 56.3 mm | `length`, `width` |
| Board thickness | 1.6 mm | 1.6 mm | 1.6 mm | `board_t` |
| Glass front to board front | 4.0 mm | 4.0 mm, estimated* | 4.2 mm | `glass_t` |
| Plain end of board to start and end of glass | 6.4 and 75.6 mm | 5.8 and 83.5 mm | 6.5 and 91.5 mm | `glass_x0`, `glass_x1` |
| Plain end of board to start and end of picture | 9.3 and 66.9 mm | 9.3 and 74.1 mm | 10.0 and 83.4 mm | `view_x0`, `view_x1` |
| Outside size of the shell | 97.5 × 64.2 mm | 100.8 × 69.2 mm | 109.5 × 70.5 mm | |

\* The 3.2" drawing is for the version without touch, which is 2.9 mm. Measure this one before printing: from the front of the glass to the front of the green or red circuit board.

## Printing

1. Open the `.3mf` for your screen. Plate 1 is the **fit test**, a lower version with the same window, clips and tabs. Print it first.
2. If the screen fits, print plate 2, the **top shell**.

Print both as placed, face down, with supports off. The clip bars bridge a 32 mm gap. A little sag under them is fine, but nothing should touch the face below. If it does, cut it free with a knife.

| If | Change |
|---|---|
| The board is too tight | Raise `GAP` by 0.1 |
| The screen rattles, or the clips don't close over the board | Measure the glass height again and correct `glass_t` |
| The clips are too stiff | Lower `CLIP_T` to 1.0 |

Then rebuild:

```sh
python3 -m venv ~/.case-venv
~/.case-venv/bin/pip install numpy manifold3d
cd case
~/.case-venv/bin/python top_shell.py && ~/.case-venv/bin/python build_bambu_project.py spec_28.json
~/.case-venv/bin/python build_bambu_project.py spec_32.json
~/.case-venv/bin/python build_bambu_project.py spec_35.json
~/.case-venv/bin/python body_grip.py && ~/.case-venv/bin/python build_bambu_project.py spec_body.json
```

The scripts also check that the parts fit, can be put together, and can't fall out.

## How the radar will clip in

![The radar clipping in](images/radar-clip.png)

The LD2450 tucks under two tabs at the top and clicks behind a spring clip at the bottom. The short ends stay open for the cable. There is about 6 mm of air and 1.6 mm of plastic in front of the antenna; both are starting points to test. Check that your board is 44 × 15 × 1.6 mm.

## Rear half, grip and battery

![The handheld from three sides](images/handheld-concept.png)

The whole handheld is about 101 mm wide, 178 mm tall and 67 mm deep. The grip is 34 × 39 mm.

**Battery and cable to use**

- Battery: the stick-shaped [Miady 5000 mAh](https://www.amazon.com/dp/B083VRD7CX) (model HYD001, sold as a pair)
- Cable: USB-A to USB-C, 20 to 30 cm, thin (under 4.5 mm), with a **right-angle USB-A plug** no taller than 19 mm. The USB-C plug must be straight and no longer than 23 mm

**Measure these before printing**

| Measure | Designed for | Name in `body_grip.py` |
|---|---|---|
| Battery length × width × thickness | 101.6 × 28 × 28 mm, from the listing | `BAT_L`, `BAT_W` |
| Battery ports | All on one end, an assumption | |
| ESP32-S3 SuperMini | 23.5 × 18 × 1.6 mm; sellers give 22.5 to 24 mm | `ESP_L`, `ESP_W`, `ESP_T` |

**Print order**

1. Plate 1, the fit tests. Try the radar and ESP32 in the clips, the battery in the short grip piece, and the cap in its end.
2. If they fit, print plate 2 (rear half), 3 (grip) and 4 (battery cap), all without supports.

**Put it together**

1. Clip in the radar and ESP32. Tuck the ESP32's USB end under the two tabs, then push the other end until it clicks. Solder wires to it rather than using header pins on its back: there is only 4 mm behind it.
2. Slide the grip into the rear half from the radar side.
3. Feed the USB-C end up through the empty grip, and plug it into the ESP32. Lay the cable in the groove at the front of the grip.
4. Connect the screen and push the top shell on until its four clips click.
5. Slide the battery in, ports down. It now locks the grip in place.
6. Plug in the battery and push the cap on.

**To switch off, charge or change the battery,** lever the cap off at the slot in the back of the grip. Then unplug the battery, and slide it out if you want to. To open the case, pull the top shell straight off.

The MPU6050, amplifier and speaker have no holders yet. There is room for them to the left of the battery, behind the sound slots; use foam tape.

Some power banks switch off when little current is drawn. The tracker should use enough to prevent that, but run it on this battery for 10 minutes before closing the case.
