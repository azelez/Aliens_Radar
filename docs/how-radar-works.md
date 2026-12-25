# How the radar works

[Back to the README](../README.md) · [Hardware guide](hardware.md)

**In short:** the tracker sends out a radio wave that keeps changing pitch, and compares each echo with what it is sending at that moment. The difference gives distance. Small changes from one sweep to the next give speed. Comparing two antennas gives direction.

This paper explains each step, what limits it, and how it shaped this project. The plots are simulated from the equations shown, not measured with our hardware. Settings the manufacturer doesn't publish, such as sweep time, are typical values and are marked as examples.

## 1. Echoes

![A radar sends a wave and receives a weaker echo](images/echo.svg)

A radio wave travels at the speed of light, *c*, about 300,000 km per second. If an echo returns after a time *t*, the distance is:

> **R = c · t / 2**

Someone 3 m away returns an echo after 20 billionths of a second. Timing that directly needs fast, costly electronics, so small radars measure it indirectly.

These sensors use the 24 GHz band, where one wavelength is about **12.4 mm**. That is short enough for tiny antennas and for noticing millimetre movements. It also passes through thin plastic, so the radar can sit inside a case. Metal blocks it.

## 2. Finding distance

The trick is called **FMCW**: frequency-modulated continuous wave. The radar transmits a *chirp*, a tone that climbs steadily in frequency.

![Transmitted chirp, delayed echo, and the beat between them](images/chirp.svg)

By the time an echo returns, the transmitter has moved on to a higher frequency. Mixing the two produces a low **beat** frequency equal to the gap. A longer delay means a bigger gap, so:

> **beat = 2 · R · B / (c · T)**

*B* is how far the chirp climbs and *T* how long it takes. For example, with B = 250 MHz and T = 1 ms, a person at 3 m gives a 5 kHz beat, which a cheap chip can easily sample.

Several objects give several beats at once. A Fourier transform separates them, like picking out the notes in a chord. Each note is a distance.

### What limits it

Two objects can only be told apart if their distances differ by more than about:

> **ΔR = c / (2 · B)**, which is **0.6 m** for 250 MHz

![Two people 2 m apart show as two peaks, 0.4 m apart as one](images/range.svg)

- A wider sweep would give finer detail, but the 24 GHz band is only 250 MHz wide.
- This is the limit for *separating* people. The position of a single peak can be found more precisely than that.
- It explains the LD2410C's distance zones, which are 0.75 m deep by default.

## 3. Finding movement

A room is full of echoes from walls and furniture, usually stronger than a person's. Movement is what tells them apart.

If a target moves by a distance *d* between two chirps, the echo's phase (its position within the wave cycle) shifts by:

> **phase shift = 4π · d / wavelength**

A movement of just 3 mm shifts it by about 174°, almost half a cycle. That makes the radar very sensitive to small movements.

Repeating chirps and tracking that shift gives speed. Each distance then splits into separate speeds:

![Map of distance and speed with a still wall and a moving person](images/doppler.svg)

The wall sits at zero speed and can be ignored, while the walking person stands out. This is why:

- **The tracker picks up movement best**, as in the film.
- **Someone sitting still can still show up**, because breathing moves the chest by millimetres. It is a weak signal and easily lost.
- **Moving sideways is harder to see.** Only movement towards or away from the radar changes the phase this way. The firmware therefore remembers movement briefly instead of dropping it at once.
- **Moving the tracker makes the room appear to move.** See section 6.

## 4. Deciding what is a person

The radar looks for echoes that stand out from the background at each distance and speed. Setting that threshold is a compromise: too low gives false alarms, too high misses people.

It detects *moving things that reflect radio waves*, not people as such. A pet, a fan or a swaying curtain can also appear. Echoes can bounce off a wall first and create a ghost in the wrong place.

## 5. Finding direction

### Two antennas on one chip: the LD2450

![An angled echo travels further to one antenna](images/angle.svg)

An echo from one side reaches one antenna slightly before the other. The extra path shows up as a phase difference:

> **phase difference = 2π · d · sin(angle) / wavelength**

With antennas half a wavelength apart (about 6 mm, the usual choice), someone 30° to the side gives a difference of 90°, which is easy to measure. The LD2450 has one transmitting and two receiving antennas for this purpose.

With only two receivers, people at the same distance and speed are hard to separate by angle. In practice it distinguishes them by distance and movement as well.

### Two distance-only boards: LD2410C or C4001

These report no angle and don't share their wave timing, so the phase method can't be used between them. What's left is comparing distances:

![Possible positions with boards 10 cm and 2 m apart](images/baseline.svg)

With boards 10 cm apart, someone 3 m away could be anywhere along a wide arc. The sideways error is roughly:

> **sideways error ≈ distance error · R / spacing**

For a 30 cm distance error at 3 m, that is 9 m at 10 cm spacing, but 45 cm at 2 m spacing. So in a handheld, the firmware instead angles the boards 30° outward and compares **echo strength**: stronger on the right means further right. That gives a rough direction only, because strength also depends on posture, clothing and reflections.

## 6. Keeping the picture steady

The radar can't tell whether the person moved or you did. The optional MPU6050 measures the tracker's own rotation.

- **Slow turns:** if you turn 30° left, every target is moved 30° right on screen, so it stays in its true place.
- **Fast swings:** above 60° per second by default, radar data is ignored for a moment and the last targets are held.

It finds which way is up from gravity, so it can be mounted at any angle. It can't measure walking, because small errors in acceleration grow quickly into large errors in position.

## 7. From echo to blob

![Steps from echo to screen](images/pipeline.svg)

The radar does the signal processing and sends short messages. The LD2450's processing is not published, so the top row shows the standard method for this type of radar. Our firmware then:

1. **Converts** each message to x and y.
2. **Corrects** for the tracker turning.
3. **Tracks** each target, smoothing its path. It needs 3 matches in a row before showing, which hides brief glitches, and stays for 0.7 s if the signal drops.
4. **Shows** a blurred arc instead of a sharp dot, because distance is known better than direction.

## 8. What to expect

| Situation | Expect |
|---|---|
| One person walking, open room, within 6 m | The best case |
| Person standing still | May fade in and out |
| Two people side by side | May merge into one |
| Through a thin interior wall | Sometimes, at reduced range |
| Through brick, concrete or metal | Little or nothing |
| While walking with the tracker | False movement; stop to scan |

## Sources

- [Hi-Link LD2450 product page](https://www.hlktech.net/index.php?id=1157): FMCW, 24 GHz ISM band, one transmitter and two receivers, 6 m, ±60°
- [LD2410C serial protocol](https://www.sudo.is/docs/esphome/components/ld2410/HLK-LD2410C_Serial_communication_protocol_v1.00.pdf): distance zones, message format
- [DFRobot C4001 documentation](https://wiki.dfrobot.com/sen0610) and [library](https://github.com/DFRobot/DFRobot_C4001): range, speed and energy output
- The 250 MHz sweep comes from retailer listings and matches the width of the 24.00 to 24.25 GHz band.
- The equations are standard FMCW radar theory.
- The figures are made by [make_figures.py](images/make_figures.py).
