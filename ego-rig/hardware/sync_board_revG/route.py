"""Đi dây sync board: xuất DSN -> Freerouting -> nạp SES -> đổ đồng GND -> lưu.

  python.exe (KiCad) route.py
"""
import os
import subprocess
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "sync_board.kicad_pcb")
DSN = os.path.join(HERE, "sync_board.dsn")
SES = os.path.join(HERE, "sync_board.ses")
FR = r"C:\Users\tdh4v\tools\freerouting\freerouting-cli.exe"
OX, OY, W, H = 100.0, 100.0, 80.0, 25.0

board = pcbnew.LoadBoard(PCB)

# luật: dây mặc định 0,25 mm, khe 0,2 mm, via 0,6/0,3; nguồn 0,5 mm
ns = board.GetDesignSettings().m_NetSettings
dc = ns.GetDefaultNetclass()
dc.SetTrackWidth(pcbnew.FromMM(0.4))     # rev F 1 lớp: dây to, khe rộng cho phay CNC / ủi mạch
dc.SetClearance(pcbnew.FromMM(0.55))     # đi dây với khe +0,05, sau đó hạ về 0,5 (bù sai số của Freerouting)
dc.SetViaDiameter(pcbnew.FromMM(0.6))
dc.SetViaDrill(pcbnew.FromMM(0.3))
pwr = pcbnew.NETCLASS("Power")
pwr.SetTrackWidth(pcbnew.FromMM(0.8))
pwr.SetClearance(pcbnew.FromMM(0.55))
pwr.SetViaDiameter(pcbnew.FromMM(0.8))
pwr.SetViaDrill(pcbnew.FromMM(0.4))
ns.SetNetclass("Power", pwr)
for n in ("+3V3",):
    ns.SetNetclassPatternAssignment(n, "Power")
usb = pcbnew.NETCLASS("USB_PICO")
usb.SetTrackWidth(pcbnew.FromMM(0.25))
usb.SetClearance(pcbnew.FromMM(0.21))
usb.SetViaDiameter(pcbnew.FromMM(0.6))
usb.SetViaDrill(pcbnew.FromMM(0.3))
ns.SetNetclass("USB_PICO", usb)
for n in ("PICO_DP", "PICO_DM"):
    ns.SetNetclassPatternAssignment(n, "USB_PICO")
board.SynchronizeNetsAndNetClasses(True)

for fp in board.GetFootprints():
    fp.Value().SetVisible(False)
    if fp.GetReference().startswith("H"):
        fp.Reference().SetVisible(False)

# dải cấm đi dây 0,7 mm quanh mép (Freerouting không biết luật cách mép 0,5 mm của KiCad)
def edge_keepout(m=0.7):
    for (x1, y1, x2, y2) in [(0, 0, W, m), (0, H - m, W, H), (0, 0, m, H), (W - m, 0, W, H)]:
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(False)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]:
            ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
        board.Add(z)


edge_keepout()
SINGLE_LAYER = True   # rev F: cấm đồng/via ở lớp trên -> Freerouting chỉ đi dây mặt dưới
if SINGLE_LAYER:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(True)
    z.SetLayer(pcbnew.F_Cu)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(-1, -1), (W + 1, -1), (W + 1, H + 1), (-1, H + 1)]:
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    board.Add(z)
AUTOROUTE = False     # rev G: mọi đường đã đi tay trong gen_board.py, GND nối bằng đồng đổ -> không chạy Freerouting
if AUTOROUTE:
    assert pcbnew.ExportSpecctraDSN(board, DSN)
    r = subprocess.run([FR, "-de", DSN, "-do", SES, "-mp", "60"], capture_output=True, text=True, timeout=900)
    print(r.stdout[-1500:], r.stderr[-800:])
    assert os.path.exists(SES), "Freerouting không tạo SES"
    assert pcbnew.ImportSpecctraSES(board, SES)
if SINGLE_LAYER:
    dc.SetClearance(pcbnew.FromMM(0.5))
    pwr.SetClearance(pcbnew.FromMM(0.5))
for tr in board.GetTracks():   # Freerouting đôi khi thắt dây < 0,2 mm sát pad
    if tr.GetClass() == "PCB_TRACK" and tr.GetWidth() < pcbnew.FromMM(0.2):
        tr.SetWidth(pcbnew.FromMM(0.2))


def zone(layer, name="GND"):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(name))
    z.SetLocalClearance(pcbnew.FromMM(0.5))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    ol = z.Outline()
    ol.NewOutline()
    m = 0.3
    for x, y in [(m, m), (W - m, m), (W - m, H - m), (m, H - m)]:
        ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    board.Add(z)


if not SINGLE_LAYER:
    zone(pcbnew.F_Cu)
zone(pcbnew.B_Cu)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print("routed + zones saved")
