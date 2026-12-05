"""Sinh PCB sync board rev D (không hub; camera cắm dây USB riêng) (KiCad 10, chạy bằng python.exe của KiCad).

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

# ---------------- USB-C vào (chỉ cho Pico — rev D không còn hub) ----------------
usbc = {"A1": "GND", "B1": "GND", "A12": "GND", "B12": "GND", "SH": "GND",
        "A4": "VBUS_IN", "B4": "VBUS_IN", "A9": "VBUS_IN", "B9": "VBUS_IN",
        "A5": "CC1", "B5": "CC2", "A6": "PICO_DP", "B6": "PICO_DP", "A7": "PICO_DM", "B7": "PICO_DM"}
J4 = place("J4", "Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "USB-C 16P", 76.0, 12.5, 90, pads=usbc)
for _p in J4.Pads():          # pad USB-C bước 0,5 mm chỉ cách nhau 0,2 mm theo footprint
    _p.SetLocalClearance(pcbnew.FromMM(0.2))
place("F1", "Fuse", "Fuse_1206_3216Metric", "PTC 0.5A", 63.0, 4.0, 0, pads={"1": "VBUS_IN", "2": "+5V"})
place("C3", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 63.0, 7.5, 0, pads={"1": "+5V", "2": "GND"})
place("U3", "Package_TO_SOT_SMD", "SOT-23-6", "USBLC6-2SC6", 66.5, 12.5, 90,
      pads={"1": "PICO_DP", "6": "PICO_DP", "3": "PICO_DM", "4": "PICO_DM", "2": "GND", "5": "VBUS_IN"})
place("R5", "Resistor_SMD", "R_0603_1608Metric", "5.1k", 73.5, 5.3, 0, pads={"1": "CC1", "2": "GND"})
place("R6", "Resistor_SMD", "R_0603_1608Metric", "5.1k", 73.5, 19.7, 0, pads={"1": "CC2", "2": "GND"})

# ---------------- mặt dưới: đầu cắm (miệng quay VÀO TRONG, phích nằm trong khe camera–board) ----------------
# vùng phích cắm (không đặt linh kiện): J1 x 26–35, J2 x 40–55, y ~7–16 mặt dưới
place("J1", "Connector_Molex", "Molex_PicoBlade_53261-0271_1x02-1MP_P1.25mm_Horizontal", "STROBE 1.25mm 2P",
      30.5, 4.2, 0, bottom=True, pads={"1": "STROBE_CAM", "2": "GND"})
place("J2", "Connector_Molex", "Molex_PicoBlade_53261-0771_1x07-1MP_P1.25mm_Horizontal", "IMU 1.25mm 7P",
      47.5, 4.2, 0, bottom=True,
      pads={"1": "IMU_INT1", "2": "IMU_SDI", "3": "IMU_SCLK", "4": "IMU_CS", "5": "IMU_SDO", "6": "+3V3", "7": "GND"})
place("Q1", "Package_TO_SOT_SMD", "SOT-23", "MMBT3904", 21.0, 6.0, 0, bottom=True,
      pads={"1": "Q_BASE", "2": "GND", "3": "STROBE_N"})
place("R1", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 17.0, 6.0, 90, bottom=True, pads={"1": "STROBE_CAM", "2": "Q_BASE"})
place("R4", "Resistor_SMD", "R_0603_1608Metric", "47k", 19.0, 10.5, 0, bottom=True, pads={"1": "Q_BASE", "2": "GND"})
place("R2", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 24.5, 6.0, 90, bottom=True, pads={"1": "STROBE_N", "2": "+3V3"})
place("C1", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 59.0, 4.0, 0, bottom=True, pads={"1": "+3V3", "2": "GND"})
place("C2", "Capacitor_SMD", "C_0603_1608Metric", "100nF", 59.0, 7.0, 0, bottom=True, pads={"1": "+3V3", "2": "GND"})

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
