"""Sinh PCB sync board rev F (MẠCH 1 LỚP: đồng chỉ mặt dưới, Pico cắm hàng rào; dùng cổng USB-C của Pico) (KiCad 10, chạy bằng python.exe của KiCad).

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
# rev F (mạch 1 lớp): Pico cắm qua hàng rào chân xuyên lỗ, hàn ở mặt đồng (mặt dưới). Giữ đúng vị trí chân như rev E:
# lấy vị trí chân 1 của footprint SMD đặt ở (29.5, 12.5, 270°) rồi đặt footprint THT (gốc = chân 1) vào đó.
_ref = pcbnew.FootprintLoad(FP + "Module.pretty", "RaspberryPi_Pico_SMD")
_ref.SetPosition(P(29.5, 12.5))
_ref.SetOrientationDegrees(270)
_pin1 = [p for p in _ref.Pads() if p.GetNumber() == "1"][0].GetPosition()
U1 = place("U1", "Module", "RaspberryPi_Pico_Common_THT", "Raspberry Pi Pico (USB-C) on header", 0, 0, 270,
           pads=pico_pads)
U1.SetPosition(_pin1)
_c = [0, 0]                    # canh tâm cụm chân THT về đúng tâm Pico (29.5, 12.5)
for _p in U1.Pads():
    _c[0] += _p.GetPosition().x / 40.0
    _c[1] += _p.GetPosition().y / 40.0
U1.Move(pcbnew.VECTOR2I(int(pcbnew.FromMM(OX + 29.5) - _c[0]), int(pcbnew.FromMM(OY + 12.5) - _c[1])))
for _p in U1.Pads():          # pad to hơn, dễ khắc/ủi; chân 1/40 (không dùng) sát mép khoét -> nhỏ lại
    _d = 1.5 if _p.GetNumber() in ("1", "40") else 1.9
    _p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(_d), pcbnew.FromMM(_d)))
for _z in U1.Zones():         # Pico thường (không W) không có anten -> bỏ vùng cấm đồng "Antenna" của footprint
    _z.SetDoNotAllowTracks(False)
    _z.SetDoNotAllowVias(False)
    _z.SetDoNotAllowPads(False)
    _z.SetDoNotAllowZoneFills(False)
    _z.SetDoNotAllowFootprints(False)

# ---------------- mặt dưới: đầu cắm (miệng quay VÀO TRONG, phích nằm trong khe camera–board) ----------------
place("J1", "Connector_Molex", "Molex_PicoBlade_53261-0271_1x02-1MP_P1.25mm_Horizontal", "STROBE 1.25mm 2P",
      38.0, 15.5, 180, bottom=True, pads={"1": "STROBE_CAM", "2": "GND"})
place("J2", "Connector_Molex", "Molex_PicoBlade_53261-0771_1x07-1MP_P1.25mm_Horizontal", "IMU 1.25mm 7P",
      11.7, 14.2, 180, bottom=True,
      pads={"1": "IMU_SDO", "2": "IMU_CS", "3": "GND", "4": "IMU_SCLK", "5": "IMU_SDI", "6": "+3V3", "7": "IMU_INT1"})   # rev F: khớp thứ tự hàng chân Pico 21..26
place("Q1", "Package_TO_SOT_SMD", "SOT-23", "MMBT3904", 26.0, 8.5, 0, bottom=True,
      pads={"1": "Q_BASE", "2": "GND", "3": "STROBE_N"})
place("R1", "Resistor_SMD", "R_0805_2012Metric", "4.7k", 30.0, 8.5, 90, bottom=True, pads={"1": "STROBE_CAM", "2": "Q_BASE"})
place("R4", "Resistor_SMD", "R_0805_2012Metric", "47k", 26.0, 12.5, 0, bottom=True, pads={"1": "Q_BASE", "2": "GND"})
place("R2", "Resistor_SMD", "R_0805_2012Metric", "4.7k", 22.5, 8.5, 90, bottom=True, pads={"1": "STROBE_N", "2": "+3V3"})
place("C1", "Capacitor_SMD", "C_0805_2012Metric", "10uF", 46.5, 15.5, 90, bottom=True, pads={"1": "+3V3", "2": "GND"})
place("C2", "Capacitor_SMD", "C_0805_2012Metric", "100nF", 49.5, 15.5, 90, bottom=True, pads={"1": "+3V3", "2": "GND"})

for _r in ("J1", "J2"):        # khe 0,5 mm cho ủi mạch: pad tín hiệu 0,8 -> 0,7 mm (khe giữa pad 0,55 mm)
    for _p in board.FindFootprintByReference(_r).Pads():
        if _p.GetNumber() != "MP":
            _p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.7), pcbnew.FromMM(1.6)))

# ---------------- rev F: đi tay 6 đường J2 -> chân Pico (chỗ rẽ quá chật cho Freerouting), khóa lại ----------------
def _pad(ref, num):
    return [q for q in board.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0].GetPosition()


def _track(pts, netname, w=0.4):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(int(x1), int(y1)))
        tr.SetEnd(pcbnew.VECTOR2I(int(x2), int(y2)))
        tr.SetWidth(pcbnew.FromMM(w))
        tr.SetLayer(pcbnew.B_Cu)
        tr.SetNet(net(netname))
        tr.SetLocked(True)
        board.Add(tr)


_mm = pcbnew.FromMM
_fan = [("1", "21", "IMU_SDO", 1.2, 3.0), ("2", "22", "IMU_CS", 2.0, 3.3), ("4", "24", "IMU_SCLK", 2.0, 3.3),
        ("5", "25", "IMU_SDI", 1.0, 3.0), ("7", "26", "IMU_INT1", 0.8, 3.2)]
for jn, pn, nn, d1, d2 in _fan:
    a_, b_ = _pad("J2", jn), _pad("U1", pn)
    _track([(a_.x, a_.y), (a_.x, a_.y + _mm(d1)), (b_.x, a_.y + _mm(d2)), (b_.x, b_.y)], nn)
_a, _b = _pad("J2", "3"), _pad("U1", "23")
_track([(_a.x, _a.y), (_b.x, _b.y)], "GND")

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
