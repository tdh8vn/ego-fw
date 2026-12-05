"""Sinh PCB sync board rev C (KiCad 10, chạy bằng python.exe của KiCad).

  "C:/Users/tdh4v/AppData/Local/Programs/KiCad/10.0/bin/python.exe" gen_board.py

Board 80 x 25 mm, 4 lỗ M2 trùng lỗ camera (76,2 x 21,2 mm).
Mặt trên: Pico (hàn dán castellated), USB-C, hub FE1.1s, ESD, cầu chì, thạch anh.
Mặt dưới (quay về phía camera): J1 STROBE, J2 IMU, J3 USB camera, Q1 chuyển mức + điện trở/tụ.
Linh kiện chọn loại dễ mua ở VN. Netlist: docs/pcb.md (rev C).
"""
import os
import pcbnew

FP = "C:/Users/tdh4v/AppData/Local/Programs/KiCad/10.0/share/kicad/footprints/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sync_board.kicad_pcb")
OX, OY = 100.0, 100.0          # gốc board trên trang
W, H = 80.0, 25.0

board = pcbnew.BOARD()
nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


def place(ref, lib, name, value, x, y, rot=0, bottom=False, pads=None):
    fp = pcbnew.FootprintLoad(FP + lib + ".pretty", name)
    assert fp is not None, name
    fp.SetReference(ref)
    fp.SetValue(value)
    board.Add(fp)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    if bottom:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for p in fp.Pads():
        n = (pads or {}).get(p.GetNumber())
        if n:
            p.SetNet(net(n))
    return fp


# ---------------- viền board ----------------
for (x1, y1, x2, y2) in [(0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)]:
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1))
    s.SetEnd(P(x2, y2))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)

for i, (x, y) in enumerate([(1.9, 1.9), (78.1, 1.9), (1.9, 23.1), (78.1, 23.1)]):
    place(f"H{i + 1}", "MountingHole", "MountingHole_2.2mm_M2", "M2", x, y)

# ---------------- Pico ----------------
pico_pads = {"40": "+5V", "36": "+3V3", "27": "STROBE_N", "26": "IMU_INT1", "25": "IMU_SDI",
             "24": "IMU_SCLK", "22": "IMU_CS", "21": "IMU_SDO",
             "TP1": "GND", "TP2": "PICO_DM", "TP3": "PICO_DP"}
for g in ("3", "8", "13", "18", "23", "28", "33", "38"):
    pico_pads[g] = "GND"
U1 = place("U1", "Module", "RaspberryPi_Pico_SMD", "Raspberry Pi Pico", 29.0, 12.5, 90, pads=pico_pads)

# ---------------- USB-C vào + bảo vệ ----------------
usbc = {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "SH": "GND",
        "A4": "VBUS_IN", "B4": "VBUS_IN", "A9": "VBUS_IN", "B9": "VBUS_IN",
        "A5": "CC1", "B5": "CC2", "A6": "UP_DP", "B6": "UP_DP", "A7": "UP_DM", "B7": "UP_DM"}
place("J4", "Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "USB-C 16P", 76.0, 12.5, 90, pads=usbc)
place("F1", "Fuse", "Fuse_1206_3216Metric", "PTC 0.75A", 69.0, 2.5, 0, pads={"1": "VBUS_IN", "2": "+5V"})
place("U3", "Package_TO_SOT_SMD", "SOT-23-6", "USBLC6-2SC6", 68.5, 20.5, 0,
      pads={"1": "UP_DP", "6": "UP_DP", "3": "UP_DM", "4": "UP_DM", "2": "GND", "5": "VBUS_IN"})
place("R5", "Resistor_SMD", "R_0603_1608Metric", "5.1k", 73.5, 5.3, 0, pads={"1": "CC1", "2": "GND"})
place("R6", "Resistor_SMD", "R_0603_1608Metric", "5.1k", 73.5, 19.7, 0, pads={"1": "CC2", "2": "GND"})

# ---------------- Hub FE1.1s (SSOP-28) ----------------
hub = {"1": "GND", "2": "XOUT", "3": "XIN", "8": "PICO_DM", "9": "PICO_DP", "10": "CAM_DM", "11": "CAM_DP",
       "14": "REXT", "15": "UP_DM", "16": "UP_DP", "17": "XRST", "18": "VBUSM", "19": "GND",
       "20": "+5V", "21": "HUB_3V3", "26": "OVCJ"}
place("U4", "Package_SO", "SSOP-28_3.9x9.9mm_P0.635mm", "FE1.1s", 62.0, 11.0, 0, pads=hub)
place("Y1", "Crystal", "Crystal_SMD_5032-2Pin_5.0x3.2mm", "12MHz", 59.5, 2.6, 0, pads={"1": "XIN", "2": "XOUT"})
place("R7", "Resistor_SMD", "R_0603_1608Metric", "2.7k 1%", 58.5, 18.0, 0, pads={"1": "REXT", "2": "GND"})
place("R9", "Resistor_SMD", "R_0603_1608Metric", "10k", 66.9, 6.6, 90, pads={"1": "OVCJ", "2": "HUB_3V3"})
place("C7", "Capacitor_SMD", "C_0603_1608Metric", "100nF", 66.9, 9.6, 90, pads={"1": "HUB_3V3", "2": "GND"})
place("C5", "Capacitor_SMD", "C_0603_1608Metric", "100nF", 66.9, 12.6, 90, pads={"1": "+5V", "2": "GND"})
place("R8", "Resistor_SMD", "R_0603_1608Metric", "10k", 66.9, 15.6, 90, pads={"1": "XRST", "2": "HUB_3V3"})
place("R10", "Resistor_SMD", "R_0603_1608Metric", "10k", 63.5, 18.5, 0, pads={"1": "+5V", "2": "VBUSM"})
place("C6", "Capacitor_SMD", "C_0603_1608Metric", "10uF", 69.2, 7.6, 90, pads={"1": "HUB_3V3", "2": "GND"})
place("C4", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 69.2, 11.2, 90, pads={"1": "+5V", "2": "GND"})

# ---------------- mặt dưới: đầu cắm + chuyển mức STROBE ----------------
# J3 -> camera: dây mềm sang đầu đực USB-C hàn dây cắm vào camera (5V, D-, D+, GND, CC)
place("J3", "Connector_Molex", "Molex_PicoBlade_53261-0571_1x05-1MP_P1.25mm_Horizontal", "CAM USB 1.25mm 5P",
      40.0, 20.5, 0, bottom=True, pads={"1": "+5V", "2": "CAM_DM", "3": "CAM_DP", "4": "GND", "5": "CAM_CC"})
place("R11", "Resistor_SMD", "R_0603_1608Metric", "56k", 48.3, 16.8, 0, bottom=True, pads={"1": "+5V", "2": "CAM_CC"})
place("C8", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 49.5, 20.5, 90, bottom=True, pads={"1": "+5V", "2": "GND"})
place("J1", "Connector_Molex", "Molex_PicoBlade_53261-0271_1x02-1MP_P1.25mm_Horizontal", "STROBE 1.25mm 2P",
      30.5, 4.5, 180, bottom=True, pads={"1": "STROBE_CAM", "2": "GND"})
place("Q1", "Package_TO_SOT_SMD", "SOT-23", "MMBT3904", 36.5, 10.5, 0, bottom=True,
      pads={"1": "Q_BASE", "2": "GND", "3": "STROBE_N"})
place("R1", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 32.0, 10.5, 90, bottom=True, pads={"1": "STROBE_CAM", "2": "Q_BASE"})
place("R4", "Resistor_SMD", "R_0603_1608Metric", "47k", 33.8, 13.5, 0, bottom=True, pads={"1": "Q_BASE", "2": "GND"})
place("R2", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 39.5, 12.0, 90, bottom=True, pads={"1": "STROBE_N", "2": "+3V3"})
place("J2", "Connector_Molex", "Molex_PicoBlade_53261-0771_1x07-1MP_P1.25mm_Horizontal", "IMU 1.25mm 7P",
      47.5, 4.5, 180, bottom=True,
      pads={"1": "IMU_INT1", "2": "IMU_SDI", "3": "IMU_SCLK", "4": "IMU_CS", "5": "IMU_SDO", "6": "+3V3", "7": "GND"})
place("C1", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 44.0, 10.5, 0, bottom=True, pads={"1": "+3V3", "2": "GND"})
place("C2", "Capacitor_SMD", "C_0603_1608Metric", "100nF", 44.0, 12.8, 0, bottom=True, pads={"1": "+3V3", "2": "GND"})
# ---------------- luật thiết kế (JLC/xưởng phổ thông) ----------------
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
ds.m_MinClearance = pcbnew.FromMM(0.15)
ds.m_ViasMinSize = pcbnew.FromMM(0.6)
ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
board.SetCopperLayerCount(2)

pcbnew.SaveBoard(OUT, board)
print("saved", OUT, "nets", len(nets))
for fp in board.GetFootprints():
    bb = fp.GetBoundingBox(False)
    print(f"{fp.GetReference():4s} x {pcbnew.ToMM(bb.GetLeft()) - OX:6.2f}..{pcbnew.ToMM(bb.GetRight()) - OX:6.2f}"
          f"  y {pcbnew.ToMM(bb.GetTop()) - OY:6.2f}..{pcbnew.ToMM(bb.GetBottom()) - OY:6.2f}  {'B' if fp.IsFlipped() else 'T'}")
for n in ("27", "40", "36", "TP2", "TP3", "21", "26"):
    for p in U1.Pads():
        if p.GetNumber() == n:
            print("Pico", n, round(pcbnew.ToMM(p.GetPosition().x) - OX, 2), round(pcbnew.ToMM(p.GetPosition().y) - OY, 2))
            break
