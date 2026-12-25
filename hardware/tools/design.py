"""The tracker's PCB: every part, what each pin connects to, and where it goes.
The schematic and the board are both generated from this list.

The board is seen from the back of the handheld, with up at the top, like the back
of the display. It plugs onto the display's 14 pins and shares its four screw holes.

  pcb = (x, y, rotation, side)   mm from the top-left corner; F faces away from the display
  sch = (x, y, rotation)         mm on the A3 schematic page
"""
import os

KICAD = os.environ.get("KICAD_APP", "/Volumes/Extreme SSD/Applications/KiCad/KiCad.app") + "/Contents"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
NAME = "motion_tracker"
PRJ = os.path.join(OUT, "kicad")
PCB = os.path.join(PRJ, NAME + ".kicad_pcb")
SCH = os.path.join(PRJ, NAME + ".kicad_sch")
REV, DATE = "A", "2026-12-23"

BOARD_W, BOARD_H = 90.0, 55.0
# Slot for the USB-C plug, so a normal straight cable stays inside the case
SLOT_X0, SLOT_X1, SLOT_Y = 9.5, 25.5, 29.0
# No copper here: the ESP32's antenna
ANT_X, ANT_Y0, ANT_Y1 = 83.4, 9.0, 46.0

# LCDWiki MSP3217/MSP3218 drawing: pin row 2.0 mm and holes 3.0 mm from the board's
# edges, holes 83.30 x 49.04 mm apart, pin row centred.
J3_X, HOLE_DX, HOLE_DY = 2.54, 83.30, 49.04
CY = BOARD_H / 2
HX0, HX1 = J3_X + 1.0, J3_X + 1.0 + HOLE_DX

POWER = {"+5V", "+3V3", "GND"}

R = "Resistor_SMD:R_0603_1608Metric"
C6 = "Capacitor_SMD:C_0603_1608Metric"
C8 = "Capacitor_SMD:C_0805_2012Metric"


def r(ref, value, lcsc, mpn, a, b, sch, pcb, why):
    return dict(ref=ref, sym="Device:R", value=value, fp=R, mfr="UNI-ROYAL", mpn=mpn, lcsc=lcsc,
                desc=why, pins={1: a, 2: b}, sch=sch, pcb=pcb)


def c(ref, value, lcsc, mpn, a, sch, pcb, why, fp=C6, mfr="Samsung"):
    return dict(ref=ref, sym="Device:C", value=value, fp=fp, mfr=mfr, mpn=mpn, lcsc=lcsc,
                desc=why, pins={1: a, 2: "GND"}, sch=sch, pcb=pcb)


C100N = ("100nF", "C14663", "CC0603KRX7R9BB104")
C10U = ("10uF", "C15850", "CL21A106KAYNNNE")
C22U = ("22uF", "C98190", "CL21A226MOQNNNE")
R10K = ("10k", "C25804", "0603WAF1002T5E")
R1K = ("1k", "C21190", "0603WAF1001T5E")

PARTS = [
    # ---- USB-C and power
    dict(ref="J1", sym="Connector:USB_C_Receptacle_USB2.0_16P", value="USB-C",
         fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", mfr="Korean Hroparts", mpn="TYPE-C-31-M-12",
         lcsc="C165948", desc="USB-C: power from the battery, and flashing",
         pins={**{p: "GND" for p in ("A1", "A12", "B1", "B12", "SH")}, **{p: "+5V" for p in ("A4", "A9", "B4", "B9")},
               "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM"},
         nc=["A8", "B8"], sch=(48, 66, 0), pcb=(17.5, 25.6, 0, "F")),
    r("R1", "5.1k", "C23186", "0603WAF5101T5E", "CC1", "GND", (86, 82, 0), (12.6, 17.6, 90, "F"), "Asks a USB-C source for 5 V"),
    r("R2", "5.1k", "C23186", "0603WAF5101T5E", "CC2", "GND", (100, 82, 0), (22.6, 17.6, 90, "F"), "Asks a USB-C source for 5 V"),
    dict(ref="U2", sym="Power_Protection:USBLC6-2SC6", value="USBLC6-2SC6", fp="Package_TO_SOT_SMD:SOT-23-6",
         mfr="STMicroelectronics", mpn="USBLC6-2SC6", lcsc="C7519", desc="Static protection for USB",
         pins={1: "USB_DP", 2: "GND", 3: "USB_DM", 4: "USB_DM", 5: "+5V", 6: "USB_DP"},
         sch=(96, 52, 0), pcb=(17.5, 16.6, 90, "F")),
    dict(ref="U3", sym="Regulator_Linear:TLV1117-33", value="TLV1117LV33", fp="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
         mfr="Texas Instruments", mpn="TLV1117LV33DCYR", lcsc="C15578", desc="3.3 V regulator, 1 A, low dropout",
         pins={1: "GND", 2: "+3V3", 3: "+5V"}, sch=(156, 52, 0), pcb=(35.5, 22.0, 0, "F")),
    c("C1", *C10U, "+5V", (134, 62, 0), (28.6, 24.3, 90, "F"), "Regulator input", C8),
    c("C2", *C22U, "+3V3", (178, 62, 0), (42.0, 22.0, 90, "F"), "Regulator output", C8),
    dict(ref="D2", sym="Device:LED", value="Red", fp="LED_SMD:LED_0603_1608Metric", mfr="Hubei KENTO", mpn="KT-0603R",
         lcsc="C2286", desc="Power light", pins={1: "GND", 2: "LED_A"}, sch=(196, 90, 90), pcb=(33.6, 5.0, 180, "F")),
    r("R11", *R1K, "+3V3", "LED_A", (196, 62, 0), (37.6, 5.0, 180, "F"), "Power light current"),
    # ---- ESP32
    dict(ref="U1", sym="RF_Module:ESP32-S3-WROOM-1", value="ESP32-S3-WROOM-1-N8", fp="Project:ESP32-S3-WROOM-1",
         mfr="Espressif", mpn="ESP32-S3-WROOM-1-N8", lcsc="C2913198", desc="Processor with WiFi, 8 MB flash",
         pins={1: "GND", 40: "GND", 41: "GND", 2: "+3V3", 3: "EN", 27: "BOOT", 13: "USB_DM", 14: "USB_DP",
               4: "RADAR_TX", 5: "RADAR_RX", 7: "IMU_INT", 12: "SDA", 17: "SCL", 18: "TFT_CS", 19: "TFT_MOSI",
               20: "TFT_SCK", 21: "TFT_DC", 22: "TFT_RST", 11: "BUZZER", 23: "MOTOR", 24: "T_DO", 25: "T_CS", 31: "T_IRQ"},
         nc=[6, 8, 9, 10, 15, 16, 26, 28, 29, 30, 32, 33, 34, 35, 36, 37, 38, 39], sch=(132, 178, 0), pcb=(77.25, 27.5, 270, "F")),
    c("C3", *C22U, "+3V3", (178, 146, 0), (81.0, 13.2, 90, "F"), "ESP32 supply, for WiFi peaks", C8),
    c("C4", *C100N, "+3V3", (192, 146, 0), (78.6, 13.9, 90, "F"), "ESP32 supply", C6, "Yageo"),
    r("R3", *R10K, "+3V3", "EN", (56, 140, 0), (76.6, 13.9, 270, "F"), "Keeps the ESP32 running"),
    c("C5", "1uF", "C15849", "CL10A105KB8NNNC", "EN", (70, 158, 0), (74.6, 13.9, 270, "F"), "Clean start after power-up"),
    dict(ref="SW2", sym="Switch:SW_Push", value="RESET", fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", mfr="XKB",
         mpn="TS-1187A-B-A-B", lcsc="C318884", desc="Restarts the tracker", pins={1: "EN", 2: "GND"},
         sch=(56, 178, 270), pcb=(78.4, 6.4, 180, "F")),
    r("R4", *R10K, "+3V3", "BOOT", (40, 200, 0), (66.0, 40.4, 90, "F"), "Normal start unless BOOT is held"),
    dict(ref="SW1", sym="Switch:SW_Push", value="BOOT", fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", mfr="XKB",
         mpn="TS-1187A-B-A-B", lcsc="C318884", desc="Hold while pressing RESET to flash by USB", pins={1: "BOOT", 2: "GND"},
         sch=(56, 214, 270), pcb=(55.0, 40.0, 0, "F")),
    # ---- display socket
    dict(ref="J3", sym="Connector_Generic:Conn_01x14", value='Display 3.2" ILI9341 SPI',
         fp="Connector_PinSocket_2.54mm:PinSocket_1x14_P2.54mm_Vertical", mfr="Kinghelm", mpn="KH-2.54FH-1X14P-H8.5",
         lcsc="C2905420", desc="1x14 female socket, 8.5 mm tall, on the BACK of the board", hand=True,
         pins={1: "+3V3", 2: "GND", 3: "TFT_CS", 4: "TFT_RST", 5: "TFT_DC", 6: "TFT_MOSI", 7: "TFT_SCK", 8: "+3V3",
               10: "TFT_SCK", 11: "T_CS", 12: "TFT_MOSI", 13: "T_DO", 14: "T_IRQ"}, nc=[9],
         sch=(236, 176, 0), pcb=(J3_X, CY + 6.5 * 2.54, 0, "B")),
    r("R12", *R10K, "+3V3", "T_CS", (262, 158, 0), (8.8, 8.4, 0, "F"), "Keeps the unused touch chip quiet"),
    # ---- radar
    dict(ref="J2", sym="Connector_Generic:Conn_01x04", value="LD2450 radar",
         fp="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", mfr="Ckmtw", mpn="B-2100S04P-A110",
         lcsc="C124378", desc="1x4 pin header for the radar's cable", hand=True,
         pins={1: "+5V", 2: "GND", 3: "RADAR_TX", 4: "RADAR_RX"}, sch=(236, 62, 0), pcb=(13.7, 5.0, 90, "F")),
    c("C6", *C10U, "+5V", (262, 66, 0), (25.4, 5.2, 90, "F"), "Radar supply", C8),
    # ---- motion sensor
    dict(ref="U4", sym="Project:MPU-6500", value="MPU-6500", fp="Sensor_Motion:InvenSense_QFN-24_3x3mm_P0.4mm",
         mfr="TDK InvenSense", mpn="MPU-6500", lcsc="C50278", desc="Motion sensor, newer version of the MPU6050",
         pins={8: "+3V3", 9: "GND", 10: "IMU_REG", 11: "GND", 12: "IMU_INT", 13: "+3V3", 18: "GND", 20: "GND",
               22: "+3V3", 23: "SCL", 24: "SDA"},
         nc=[1, 2, 3, 4, 5, 6, 7, 14, 15, 16, 17, 19, 21], sch=(346, 62, 0), pcb=(48.0, 13.0, 0, "F")),
    c("C7", *C100N, "+3V3", (300, 88, 0), (51.6, 16.6, 0, "F"), "Motion sensor supply", C6, "Yageo"),
    c("C8", *C100N, "+3V3", (314, 88, 0), (44.6, 17.4, 180, "F"), "Motion sensor I/O supply", C6, "Yageo"),
    c("C9", *C100N, "IMU_REG", (376, 88, 0), (48.0, 18.6, 270, "F"), "Motion sensor's internal regulator", C6, "Yageo"),
    r("R5", "4.7k", "C23162", "0603WAF4701T5E", "+3V3", "SDA", (300, 44, 0), (45.0, 8.0, 0, "F"), "I2C pull-up"),
    r("R6", "4.7k", "C23162", "0603WAF4701T5E", "+3V3", "SCL", (314, 44, 0), (45.0, 6.0, 0, "F"), "I2C pull-up"),
    # ---- piezo speaker
    dict(ref="LS1", sym="Device:Buzzer", value="Piezo", fp="Buzzer_Beeper:Buzzer_Murata_PKLCS1212E", mfr="Murata",
         mpn="PKLCS1212E4001-R1", lcsc="C113159", desc="Passive piezo speaker, 12 x 12 mm, loudest at 4 kHz",
         pins={1: "+5V", 2: "PIEZO_N"}, sch=(358, 150, 0), pcb=(65.6, 8.6, 180, "F")),
    dict(ref="Q2", sym="Transistor_BJT:MMBT3904", value="MMBT3904", fp="Package_TO_SOT_SMD:SOT-23", mfr="JCET",
         mpn="MMBT3904", lcsc="C20526", desc="Piezo switch, so it gets 5 V", pins={1: "Q2_B", 2: "GND", 3: "PIEZO_N"},
         sch=(350, 178, 0), pcb=(54.8, 8.4, 180, "F")),
    r("R9", *R1K, "BUZZER", "Q2_B", (316, 178, 90), (54.8, 12.2, 180, "F"), "Limits the switch's input current"),
    r("R10", *R1K, "+5V", "PIEZO_N", (326, 150, 0), (54.8, 4.4, 180, "F"), "Discharges the piezo between waves"),
    # ---- vibration motor
    dict(ref="M1", sym="Motor:Motor_DC", value="Coin motor 3 V", fp="Project:CoinMotor_10mm", mfr="BestTong", mpn="A000004",
         lcsc="", desc="Your coin motor: stick it on the circle, solder its two wires", hand=True,
         pins={1: "+3V3", 2: "MOTOR_N"}, sch=(120, 262, 0), pcb=(73.6, 48.2, 0, "F")),
    dict(ref="Q1", sym="Transistor_FET:AO3400A", value="AO3400A", fp="Package_TO_SOT_SMD:SOT-23", mfr="AOS", mpn="AO3400A",
         lcsc="C20917", desc="Motor switch, replaces the TIP120", pins={1: "Q1_G", 2: "GND", 3: "MOTOR_N"},
         sch=(88, 262, 0), pcb=(59.0, 51.2, 0, "F")),
    dict(ref="D1", sym="Device:D_Schottky", value="B5819W", fp="Diode_SMD:D_SOD-123", mfr="CJ", mpn="B5819W",
         lcsc="C8598", desc="Absorbs the motor's voltage spike", pins={1: "+3V3", 2: "MOTOR_N"}, sch=(144, 262, 270), pcb=(62.2, 45.6, 90, "F")),
    r("R7", "100", "C22775", "0603WAF1000T5E", "MOTOR", "Q1_G", (56, 262, 90), (54.6, 48.4, 0, "F"), "Softens the switch's edges"),
    r("R8", "100k", "C25803", "0603WAF1003T5E", "Q1_G", "GND", (72, 268, 0), (54.6, 50.6, 0, "F"), "Keeps the motor off at start-up"),
    c("C10", *C10U, "+3V3", (166, 262, 0), (57.6, 45.2, 90, "F"), "Motor supply", C8),
    # ---- screw holes, matching the display's
    *[dict(ref="H%d" % (i + 1), sym="Mechanical:MountingHole", value="M3", fp="MountingHole:MountingHole_3.2mm_M3", mfr="", mpn="",
           lcsc="", desc="Screw hole, lines up with the display's", pins={}, nobom=True, sch=(200 + i * 14, 262, 0), pcb=(x, y, 0, "F"))
      for i, (x, y) in enumerate(((HX0, CY - HOLE_DY / 2), (HX0, CY + HOLE_DY / 2), (HX1, CY - HOLE_DY / 2), (HX1, CY + HOLE_DY / 2)))],
]

PIN_NAMES = ["VCC", "GND", "CS", "RESET", "DC", "SDI", "SCK", "LED", "SDO", "T_CLK", "T_CS", "T_DIN", "T_DO", "T_IRQ"]


def net(n):
    """Name of a net on the board: KiCad puts / before names that come from labels."""
    return n if n in POWER else "/" + n


# Copper joined to the regulator, to spread its heat
COOLING = [(37.2, 16.6), (44.0, 16.6), (44.0, 27.6), (37.2, 27.6)]

# JLCPCB's library draws some parts at another angle, or around another centre, than KiCad.
# Measured by comparing the pads (EasyEDA footprint of each LCSC number, 2026-12-23):
# degrees to add, then the centre's offset in mm. D2 is by function: its pins are numbered the other way.
JLC = {"U2": (270, 0, 0), "U3": (180, 0, 0), "U4": (270, 0, 0), "Q1": (180, 0, 0), "Q2": (180, 0, 0),
       "J1": (0, 0, -1.57), "U1": (0, 0, 3.65), "D2": (0, 0, 0)}

# Needed for a tracker, but not on the board: quantity, name, note, maker, part number
EXTRAS = [
    (1, '3.2" display', "ILI9341, 320x240, SPI, 14 pins; plugs into J3", "DIANN", ""),
    (1, "LD2450 radar", "With its 4-wire cable, for J2", "Hi-Link", "HLK-LD2450"),
    (1, "USB battery", "Stick, 4 x 1.1 x 1.1 in", "Miady", "HYD001"),
    (1, "USB-C cable", "USB-A to USB-C, thin, 20 to 30 cm", "", ""),
    (4, "M3 standoff, 11 mm", "Between display and board: 10 mm plus a 1 mm washer also works", "", ""),
    (8, "M3 x 6 screw", "Leave out where the case holds the display", "", ""),
]
