"""Sinh PCB sync board rev H (1 lớp): Pico trên hàng rào chân như rev G + module IMU ICM-45686 ở MẶT ĐỒNG (giữa 2 hàng
chân Pico, kê cao ~1,5 mm) + chuyển mức STROBE bằng NPN + tụ lọc 3V3. Không còn dây IMU. (KiCad 10, chạy bằng python.exe của KiCad, xong chạy route.py để đổ đồng GND.)

  "C:/Users/tdh4v/AppData/Local/Programs/KiCad/10.0/bin/python.exe" gen_board.py

Board 80 x 25 mm như rev E/F (vừa hộp, 3 lỗ M2 trùng lỗ camera). Đồng chỉ mặt dưới, không via, khe >= 0,5 mm.
STROBE camera (1,8 V) -> R1 10k -> NPN Q1 (R2 10k base-GND, R3 10k kéo lên 3V3) -> GP21: tín hiệu ĐẢO, firmware tự xử lý.
IMU: SPI0 phần cứng GP0..GP4 + 3V3. Chân 10 (GP7) nối GND để firmware nhận ra board rev H.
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
    place(f"H{i + 1}", "MountingHole", "MountingHole_2.7mm_M2.5", "M2.5", x, y)

# ---------------- Pico trên hàng rào chân (vị trí như rev F) ----------------
pico_pads = {"36": "+3V3", "27": "STROBE", "1": "IMU_INT1", "2": "IMU_CS", "4": "IMU_SCLK", "5": "IMU_SDI",
             "6": "IMU_SDO", "10": "GND", "TP1": "GND"}   # chân 10 (GP7) nối GND = dấu nhận board rev H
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
x1, ytop = pin_xy("1")         # hàng chân 1..20 (phía trên board), chân 1 sát đầu USB
PITCH = 2.54
DIR = -1 if pin_xy("2")[0] < x1 else 1   # chiều tăng số chân ở hàng trên

# ---------------- module IMU ICM-45686 V1.3 ở MẶT ĐỒNG (mặt hướng camera), giữa 2 hàng chân Pico ----------------
# Module 18 x 15,1 mm, hàng 7 chân dọc cạnh 18 mm: INT1 CS SCLK MOSI MISO GND VCC (VCC pad vuông).
# Mặt IN CHỮ quay vào phíp, mặt CHIP quay ra camera; module kê cách phíp ~1,5 mm trên 7 chân đực (hàn chân vào pad đồng
# trước, luồn module vào sau). Hàng chân sát hàng chân 1..20 của Pico, lệch nửa bước -> mỗi chân nối chéo ~3 mm, không
# bắt chéo, dùng SPI0 PHẦN CỨNG: INT1 -> chân 1 (GP0), CS -> 2 (GP1), SCLK -> 4 (GP2), MOSI -> 5 (GP3), MISO -> 6 (GP4).
# GND đổ đồng; VCC -> trục 3V3 (chân 36) chạy dưới gầm module (module kê cao nên không chạm).
IMU_LEN, IMU_WID = 18.0, 15.1
IMU_PAD_EDGE = 1.27            # tâm hàng chân cách mép module
IMU_HOLE_EDGE, IMU_HOLE_SPAN = 2.1, 13.95
IMU_CLR_TOP = 1.3              # mép module cách tâm hàng chân Pico (mối hàn chân Pico ~Ø1,9)
Y_IMU = ytop + IMU_CLR_TOP + IMU_PAD_EDGE                 # tâm hàng chân module
imu_names = ["INT1", "CS", "SCLK", "MOSI", "MISO", "GND", "VCC"]
imu_nets = ["IMU_INT1", "IMU_CS", "IMU_SCLK", "IMU_SDI", "IMU_SDO", "GND", "+3V3"]
imu_to_pin = {"IMU_INT1": "1", "IMU_CS": "2", "IMU_SCLK": "4", "IMU_SDI": "5", "IMU_SDO": "6"}
x2p, _ = pin_xy("2")
imu_x = [(x1 + x2p) / 2 + DIR * i * PITCH for i in range(7)]     # INT1 giữa chân 1-2, rồi lùi dần xa đầu USB
U2 = pcbnew.FOOTPRINT(board)
U2.SetReference("U2")
U2.SetValue("ICM-45686 module V1.3")
U2.SetFPID(pcbnew.LIB_ID("ego", "ICM45686_V1.3_bottom"))
board.Add(U2)
xc = sum(imu_x) / 7
U2.SetPosition(P(xc, Y_IMU + IMU_WID / 2 - IMU_PAD_EDGE))
for i, (nm, n) in enumerate(zip(imu_names, imu_nets)):
    pd = pcbnew.PAD(U2)
    pd.SetNumber(str(i + 1))
    pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    pd.SetShape(pcbnew.PAD_SHAPE_RECTANGLE if nm == "VCC" else pcbnew.PAD_SHAPE_CIRCLE)
    pd.SetSize(pcbnew.VECTOR2I(mm(1.8), mm(1.8)))
    pd.SetDrillSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
    pd.SetLayerSet(pcbnew.PAD.PTHMask())
    pd.SetPosition(P(imu_x[i], Y_IMU))
    pd.SetNet(net(n))
    U2.Add(pd)
y_hole = Y_IMU - IMU_PAD_EDGE + IMU_WID - IMU_HOLE_EDGE
imu_holes = [(xc - IMU_HOLE_SPAN / 2, y_hole), (xc + IMU_HOLE_SPAN / 2, y_hole)]
for k, (hx, hy) in enumerate(imu_holes):           # lỗ tùy chọn: vít nylon M2 + ống đệm giữ module
    pd = pcbnew.PAD(U2)
    pd.SetNumber("")
    pd.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pd.SetSize(pcbnew.VECTOR2I(mm(2.6), mm(2.6)))
    pd.SetDrillSize(pcbnew.VECTOR2I(mm(2.6), mm(2.6)))
    pd.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    pd.SetPosition(P(hx, hy))
    U2.Add(pd)
x0m, y0m = xc - IMU_LEN / 2, Y_IMU - IMU_PAD_EDGE
for L in (pcbnew.B_Fab, pcbnew.B_SilkS):
    r = pcbnew.PCB_SHAPE(U2)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(P(x0m, y0m))
    r.SetEnd(P(x0m + IMU_LEN, y0m + IMU_WID))
    r.SetLayer(L)
    r.SetWidth(mm(0.12))
    U2.Add(r)
U2.Reference().SetLayer(pcbnew.B_Fab)
U2.Reference().SetMirrored(True)
U2.Reference().SetPosition(P(xc, y0m + IMU_WID / 2))
U2.Value().SetVisible(False)
for i, n in enumerate(imu_nets[:5]):              # chéo thẳng từ pad module lên chân Pico kề bên
    xp, _ = pin_xy(imu_to_pin[n])
    track([(imu_x[i], Y_IMU), (xp, ytop)], n)


def pad_xy(fp, num):
    q = [p for p in fp.Pads() if p.GetNumber() == num][0].GetPosition()
    return round(pcbnew.ToMM(q.x) - OX, 3), round(pcbnew.ToMM(q.y) - OY, 3)


SMD = {"R": ("Resistor_SMD", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder"),
       "C": ("Capacitor_SMD", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"),
       "Q": ("Package_TO_SOT_SMD", "SOT-23_Handsoldering")}

# ---------------- nguồn 3V3: chân 36 -> trục y = 15 -> VCC module, C1 10 µF, C2 100 nF, R3 kéo lên ----------------
x36, _ = pin_xy("36")
Y_3V3 = 15.0
x_vcc = imu_x[6]
X_R3 = 23.5
track([(x36, yrow), (x36, Y_3V3), (X_R3, Y_3V3)], "+3V3", TW_PWR)
track([(x_vcc, Y_IMU), (x_vcc, Y_3V3)], "+3V3", TW_PWR)
for ref, val, xcap in (("C1", "10uF", 28.5), ("C2", "100nF", 32.0)):     # tụ đứng: dưới 3V3, trên GND (đổ đồng)
    c = place(ref, *SMD["C"], val, xcap, Y_3V3 - 2.6, 90, bottom=True)
    for p in c.Pads():
        p.SetNet(net("+3V3"))
    pv = sorted(c.Pads(), key=lambda q: q.GetPosition().y)
    pv[0].SetNet(net("GND"))
    track([pad_xy(c, pv[1].GetNumber()), (xcap, Y_3V3)], "+3V3", TW_PWR)

# ---------------- STROBE 1,8 V -> 3,3 V: NPN đảo (Q1), R1 10k vào base, R2 10k base-GND, R3 10k kéo lên 3V3 ----------
# Camera STROBE cao (1,8 V) -> Q1 dẫn -> GP21 xuống 0 V. Firmware rev H bắt sườn XUỐNG làm đầu xung.
WP = ("Connector_Wire", "SolderWirePad_1x01_SMD_1.5x3mm")
x27, _ = pin_xy("27")
Y_B = 11.95
place("STB", *WP, "STROBE_CAM", 4.0, Y_B, 0, bottom=True, pads={"1": "STROBE_CAM"})
place("GND_CAM", *WP, "GND", 4.0, 16.6, 0, bottom=True, pads={"1": "GND"})
r1 = place("R1", *SMD["R"], "10k", 11.0, Y_B, 0, bottom=True)
q1 = place("Q1", *SMD["Q"], "MMBT3904 / S8050 (SOT-23)", 16.5, 11.0, 180, bottom=True,
           pads={"1": "Q_B", "2": "GND", "3": "STROBE"})
r1p = sorted(r1.Pads(), key=lambda q: q.GetPosition().x)
r1p[0].SetNet(net("STROBE_CAM")); r1p[1].SetNet(net("Q_B"))
xb, yb = pad_xy(q1, "1")
xe, ye = pad_xy(q1, "2")
xcq, ycq = pad_xy(q1, "3")
print("Q1 B/E/C:", (xb, yb), (xe, ye), (xcq, ycq), "R1:", pad_xy(r1, r1p[0].GetNumber()), pad_xy(r1, r1p[1].GetNumber()))
track([(4.0, Y_B), pad_xy(r1, r1p[0].GetNumber())], "STROBE_CAM")
track([pad_xy(r1, r1p[1].GetNumber()), (xb, yb)], "Q_B")
r2 = place("R2", *SMD["R"], "10k", xb, yb + 3.4, 90, bottom=True)
r2p = sorted(r2.Pads(), key=lambda q: q.GetPosition().y)
r2p[0].SetNet(net("Q_B")); r2p[1].SetNet(net("GND"))
track([(xb, yb), pad_xy(r2, r2p[0].GetNumber())], "Q_B")
r3 = place("R3", *SMD["R"], "10k", X_R3, Y_3V3 - 2.0, 90, bottom=True)
r3p = sorted(r3.Pads(), key=lambda q: q.GetPosition().y)
r3p[0].SetNet(net("STROBE")); r3p[1].SetNet(net("+3V3"))
track([pad_xy(r3, r3p[1].GetNumber()), (X_R3, Y_3V3)], "+3V3", TW_PWR)
track([(xcq, ycq), (x27, ycq), (x27, yrow)], "STROBE")
track([(x27, ycq), (X_R3, ycq), pad_xy(r3, r3p[0].GetNumber())], "STROBE")

# pad GND hàn dây: nối thermal (không chìm vào mảng đồng -> dễ thấy, dễ hàn); nhãn nhỏ trên bản vẽ lắp
for ref in ("STB", "GND_CAM"):  # noqa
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
print("pins 1/9/21/23/27/36:", pin_xy("1"), pin_xy("9"), pin_xy("21"), pin_xy("23"), pin_xy("27"), pin_xy("36"))
print("IMU pads x:", [round(v, 2) for v in imu_x], "y", round(Y_IMU, 2), "module y", round(y0m, 2), "..", round(y0m + IMU_WID, 2), "holes", imu_holes)
