"""Sinh PCB sync board rev E (dùng cổng USB-C có sẵn của Pico; không hub, không J4) (KiCad 10, chạy bằng python.exe của KiCad).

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


# ---------------- viền board: khoét góc dưới-phải cho đầu dây USB-C chữ L của Pico ----------------
CUT_X, CUT_Y = 55.0, 4.5
outline = [(0, 0), (W, 0), (W, CUT_Y), (CUT_X, CUT_Y), (CUT_X, H), (0, H)]
for i in range(len(outline)):
    (x1, y1), (x2, y2) = outline[i], outline[(i + 1) % len(outline)]
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1))
    s.SetEnd(P(x2, y2))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)

for i, (x, y) in enumerate([(1.9, 1.9), (78.1, 1.9), (1.9, 23.1)]):
    place(f"H{i + 1}", "MountingHole", "MountingHole_2.2mm_M2", "M2", x, y)

# ---------------- Pico (cổng USB-C của Pico quay sang phải, thò vào chỗ khoét) ----------------
pico_pads = {"36": "+3V3", "27": "STROBE_N", "26": "IMU_INT1", "25": "IMU_SDI",
             "24": "IMU_SCLK", "22": "IMU_CS", "21": "IMU_SDO", "TP1": "GND"}
for g in ("3", "8", "13", "18", "23", "28", "33", "38"):
    pico_pads[g] = "GND"
U1 = place("U1", "Module", "RaspberryPi_Pico_SMD", "Raspberry Pi Pico (USB-C)", 29.5, 12.5, 270, pads=pico_pads)
for _p in U1.Pads():   # USB đi qua cổng USB-C của Pico -> pad TP2/TP3 (D-/D+) không dùng, thu nhỏ cho xa mép khoét
    if _p.GetNumber() in ("TP2", "TP3"):
        _p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.6), pcbnew.FromMM(0.6)))

# ---------------- mặt dưới: đầu cắm (miệng quay VÀO TRONG, phích nằm trong khe camera–board) ----------------
place("J1", "Connector_Molex", "Molex_PicoBlade_53261-0271_1x02-1MP_P1.25mm_Horizontal", "STROBE 1.25mm 2P",
      30.0, 4.2, 0, bottom=True, pads={"1": "STROBE_CAM", "2": "GND"})
place("J2", "Connector_Molex", "Molex_PicoBlade_53261-0771_1x07-1MP_P1.25mm_Horizontal", "IMU 1.25mm 7P",
      46.5, 4.2, 0, bottom=True,
      pads={"1": "IMU_INT1", "2": "IMU_SDI", "3": "IMU_SCLK", "4": "IMU_CS", "5": "IMU_SDO", "6": "+3V3", "7": "GND"})
place("Q1", "Package_TO_SOT_SMD", "SOT-23", "MMBT3904", 20.5, 6.0, 0, bottom=True,
      pads={"1": "Q_BASE", "2": "GND", "3": "STROBE_N"})
place("R1", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 16.5, 6.0, 90, bottom=True, pads={"1": "STROBE_CAM", "2": "Q_BASE"})
place("R4", "Resistor_SMD", "R_0603_1608Metric", "47k", 18.5, 10.5, 0, bottom=True, pads={"1": "Q_BASE", "2": "GND"})
place("R2", "Resistor_SMD", "R_0603_1608Metric", "4.7k", 24.0, 6.0, 90, bottom=True, pads={"1": "STROBE_N", "2": "+3V3"})
place("C1", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 10.0, 6.0, 90, bottom=True, pads={"1": "+3V3", "2": "GND"})
place("C2", "Capacitor_SMD", "C_0603_1608Metric", "100nF", 12.5, 6.0, 90, bottom=True, pads={"1": "+3V3", "2": "GND"})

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
