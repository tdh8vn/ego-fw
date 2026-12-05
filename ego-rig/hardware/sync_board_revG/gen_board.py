"""Sinh PCB sync board rev G (SIÊU ĐƠN GIẢN, 1 lớp): Pico cắm hàng rào + 1 điện trở + pad hàn dây. Không transistor,
không tụ, không đầu cắm. (KiCad 10, chạy bằng python.exe của KiCad, xong chạy route.py để đổ đồng GND.)

  "C:/Users/tdh4v/AppData/Local/Programs/KiCad/10.0/bin/python.exe" gen_board.py

Board 80 x 25 mm như rev E/F (vừa hộp, 3 lỗ M2 trùng lỗ camera). Đồng chỉ mặt dưới, không via, khe >= 0,5 mm.
STROBE camera (1,8 V) vào thẳng GP21 qua R1 1 kΩ (bảo vệ) -> firmware STROBE_INVERTED=0 (như mạch phíp lỗ đã test).
IMU: 7 dây hàn thẳng lên 7 pad ngay trên các chân Pico 21..26 (+3V3).
"""
import os
import pcbnew

FP = "C:/Users/tdh4v/AppData/Local/Programs/KiCad/10.0/share/kicad/footprints/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sync_board.kicad_pcb")
OX, OY = 100.0, 100.0
W, H = 80.0, 25.0
TW, TW_PWR = 0.6, 0.8          # dây to cho ủi mạch

board = pcbnew.BOARD()
nets = {}
mm = pcbnew.FromMM


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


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


def track(pts, netname, w=TW):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(P(x1, y1))
        tr.SetEnd(P(x2, y2))
        tr.SetWidth(mm(w))
        tr.SetLayer(pcbnew.B_Cu)
        tr.SetNet(net(netname))
        tr.SetLocked(True)
        board.Add(tr)


# ---------------- viền: như rev E/F (khoét góc dưới-phải cho đầu dây USB-C chữ L của Pico) ----------------
CUT_X, CUT_Y = 55.0, 4.5
outline = [(0, 0), (W, 0), (W, CUT_Y), (CUT_X, CUT_Y), (CUT_X, H), (0, H)]
for i in range(len(outline)):
    (x1, y1), (x2, y2) = outline[i], outline[(i + 1) % len(outline)]
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1))
    s.SetEnd(P(x2, y2))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    board.Add(s)
for i, (x, y) in enumerate([(1.9, 1.9), (78.1, 1.9), (1.9, 23.1)]):
    place(f"H{i + 1}", "MountingHole", "MountingHole_2.2mm_M2", "M2", x, y)

# ---------------- Pico trên hàng rào chân (vị trí như rev F) ----------------
pico_pads = {"36": "+3V3", "27": "STROBE", "26": "IMU_INT1", "25": "IMU_SDI",
             "24": "IMU_SCLK", "22": "IMU_CS", "21": "IMU_SDO", "TP1": "GND"}
for g in ("3", "8", "13", "18", "23", "28", "33", "38"):
    pico_pads[g] = "GND"
_ref = pcbnew.FootprintLoad(FP + "Module.pretty", "RaspberryPi_Pico_SMD")
_ref.SetPosition(P(29.5, 12.5))
_ref.SetOrientationDegrees(270)
_pin1 = [p for p in _ref.Pads() if p.GetNumber() == "1"][0].GetPosition()
U1 = place("U1", "Module", "RaspberryPi_Pico_Common_THT", "Raspberry Pi Pico (USB-C) on header", 0, 0, 270,
           pads=pico_pads)
U1.SetPosition(_pin1)
_c = [0, 0]
for _p in U1.Pads():
    _c[0] += _p.GetPosition().x / 40.0
    _c[1] += _p.GetPosition().y / 40.0
U1.Move(pcbnew.VECTOR2I(int(mm(OX + 29.5) - _c[0]), int(mm(OY + 12.5) - _c[1])))
for _p in U1.Pads():
    _d = 1.5 if _p.GetNumber() in ("1", "40") else 1.9
    _p.SetSize(pcbnew.VECTOR2I(mm(_d), mm(_d)))
for _z in U1.Zones():
    _z.SetDoNotAllowTracks(False)
    _z.SetDoNotAllowVias(False)
    _z.SetDoNotAllowPads(False)
    _z.SetDoNotAllowZoneFills(False)
    _z.SetDoNotAllowFootprints(False)


def pin_xy(num):
    p = [q for q in U1.Pads() if q.GetNumber() == num][0].GetPosition()
    return round(pcbnew.ToMM(p.x) - OX, 3), round(pcbnew.ToMM(p.y) - OY, 3)


x21, yrow = pin_xy("21")       # hàng chân 21..40 (phía dưới board)
PITCH = 2.54

# ---------------- pad hàn dây IMU: ngay phía trên chân Pico tương ứng (1,5 x 3 mm, bước 2,54) ----------------
WP = ("Connector_Wire", "SolderWirePad_1x01_SMD_1.5x3mm")
Y_WIRE = 16.5
imu = [("3V3", "+3V3", x21 - PITCH), ("SDO", "IMU_SDO", x21), ("CS", "IMU_CS", x21 + PITCH),
       ("GND", "GND", x21 + 2 * PITCH), ("SCLK", "IMU_SCLK", x21 + 3 * PITCH), ("SDI", "IMU_SDI", x21 + 4 * PITCH),
       ("INT1", "IMU_INT1", x21 + 5 * PITCH)]
for ref, n, x in imu:
    place(ref, *WP, n, x, Y_WIRE, 0, bottom=True, pads={"1": n})
for ref, n, x in imu[1:]:                     # thẳng xuống chân Pico 21..26
    track([(x, Y_WIRE), (x, yrow)], n)
x36, _ = pin_xy("36")                         # 3V3: lên trên, chạy ngang, xuống chân 36
Y_PWR = 8.5
track([(imu[0][2], Y_WIRE), (imu[0][2], Y_PWR), (x36, Y_PWR), (x36, yrow)], "+3V3", TW_PWR)

# ---------------- STROBE: pad dây STB -> R1 1k -> chân 27 (GP21); pad GND_CAM nối GND ----------------
x27, _ = pin_xy("27")
Y_R = 13.0
R_SPAN = 10.16                                # trở cắm 1/4 W bẻ chân nằm (hoặc trở dán 1206 nối thêm bằng thiếc/dây)
r1 = pcbnew.FOOTPRINT(board)
r1.SetReference("R1")
r1.SetValue("1k")
r1.SetFPID(pcbnew.LIB_ID("ego", "R_LapSolder_10.16mm"))
board.Add(r1)
r1.SetPosition(P(x27 + R_SPAN / 2, Y_R))
for num, dx, n in (("1", 0.0, "STROBE"), ("2", R_SPAN, "STROBE_CAM")):
    pd = pcbnew.PAD(r1)
    pd.SetNumber(num)
    pd.SetShape(pcbnew.PAD_SHAPE_RECTANGLE)
    pd.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pd.SetSize(pcbnew.VECTOR2I(mm(2.0), mm(2.2)))
    ls = pcbnew.LSET()
    for L in (pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste):
        ls.AddLayer(L)
    pd.SetLayerSet(ls)
    pd.SetPosition(P(x27 + dx, Y_R))
    pd.SetNet(net(n))
    r1.Add(pd)
r1.SetLayer(pcbnew.B_Cu)
fab = pcbnew.PCB_SHAPE(r1)
fab.SetShape(pcbnew.SHAPE_T_RECT)
fab.SetStart(P(x27 + 1.9, Y_R - 1.2))
fab.SetEnd(P(x27 + R_SPAN - 1.9, Y_R + 1.2))
fab.SetLayer(pcbnew.B_Fab)
fab.SetWidth(mm(0.15))
r1.Add(fab)
r1.Reference().SetLayer(pcbnew.B_Fab)
r1.Reference().SetPosition(P(x27 + R_SPAN / 2, Y_R))
r1.Reference().SetMirrored(True)
r1.Value().SetVisible(False)
track([(x27, Y_R), (x27, yrow)], "STROBE")
X_STB = x27 + R_SPAN + 4.5
place("STB", *WP, "STROBE_CAM", X_STB, Y_R + 0.5, 0, bottom=True, pads={"1": "STROBE_CAM"})
track([(x27 + R_SPAN, Y_R), (X_STB, Y_R)], "STROBE_CAM")
place("GND_CAM", *WP, "GND", X_STB + PITCH, Y_R + 0.5, 0, bottom=True, pads={"1": "GND"})
x33, _ = pin_xy("33")
track([(X_STB + PITCH, Y_R + 0.5), (X_STB + PITCH, 17.5), (x33, 17.5), (x33, yrow)], "GND")

# pad GND hàn dây: nối thermal (không chìm vào mảng đồng -> dễ thấy, dễ hàn); nhãn nhỏ trên bản vẽ lắp
for ref in ("3V3", "SDO", "CS", "GND", "SCLK", "SDI", "INT1", "STB", "GND_CAM"):
    fp = board.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNetname() == "GND":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            p.SetLocalThermalSpokeWidthOverride(pcbnew.FromMM(0.6))
            p.SetThermalGap(pcbnew.FromMM(0.5))
    for gi in list(fp.GraphicalItems()):          # bỏ chữ ${REFERENCE} mặc định trên lớp Fab (to, chồng nhau)
        if gi.GetClass() == "PCB_TEXT" and "REFERENCE" in gi.GetText():
            fp.Remove(gi)
    t = fp.Reference()
    t.SetLayer(pcbnew.B_Fab)
    t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    t.SetTextThickness(mm(0.12))
    t.SetTextAngleDegrees(90)
    c = fp.GetPosition()
    t.SetPosition(pcbnew.VECTOR2I(c.x, c.y - mm(3.2)))
    fp.Value().SetVisible(False)

ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.15)
ds.m_MinClearance = mm(0.15)
board.SetCopperLayerCount(2)
pcbnew.SaveBoard(OUT, board)
print("saved", OUT)
for fp in board.GetFootprints():
    bb = fp.GetBoundingBox(False)
    print(f"{fp.GetReference():8s} x {pcbnew.ToMM(bb.GetLeft()) - OX:6.2f}..{pcbnew.ToMM(bb.GetRight()) - OX:6.2f}"
          f"  y {pcbnew.ToMM(bb.GetTop()) - OY:6.2f}..{pcbnew.ToMM(bb.GetBottom()) - OY:6.2f}  {'B' if fp.IsFlipped() else 'T'}")
print("pins 21/27/33/36:", pin_xy("21"), pin_xy("27"), pin_xy("33"), pin_xy("36"))
