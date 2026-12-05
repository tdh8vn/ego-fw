"""Vẽ sơ đồ nguyên lý sync board rev E ra PDF/PNG (matplotlib). Netlist gốc: gen_board.py."""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

out = sys.argv[1] if len(sys.argv) > 1 else "so_do_nguyen_ly"
fig, ax = plt.subplots(figsize=(16.5, 11.7))   # A3 ngang
ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.axis("off")
C = {"str": "#0F6E56", "imu": "#534AB7", "pwr": "#BA7517", "gnd": "#5F5E5A", "k": "#2C2C2A"}


def blk(x, y, w, h, title, sub="", fc="#F1EFE8", ec="#5F5E5A"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=3", fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h + 3, title, ha="center", va="bottom", fontsize=12, weight="bold", color=C["k"])
    if sub:
        ax.text(x + w / 2, y + h + 9, sub, ha="center", va="bottom", fontsize=9, color="#5F5E5A")


def pin(x, y, label, side="r", fs=9):
    ax.text(x + (-2 if side == "r" else 2), y, label, ha="right" if side == "r" else "left", va="center", fontsize=fs)


def wire(pts, col, lw=1.6):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=col, lw=lw, solid_capstyle="round")


def dot(x, y, col):
    ax.plot([x], [y], "o", color=col, ms=5)


def res(x, y, label, vertical=False, col=C["k"]):
    if vertical:
        ax.add_patch(Rectangle((x - 2.5, y - 7), 5, 14, fc="white", ec=col, lw=1.4))
        ax.text(x + 5, y, label, va="center", fontsize=9)
    else:
        ax.add_patch(Rectangle((x - 7, y - 2.5), 14, 5, fc="white", ec=col, lw=1.4))
        ax.text(x, y + 5, label, ha="center", fontsize=9)


def gnd(x, y):
    for i, w in enumerate((6, 4, 2)):
        ax.plot([x - w / 2, x + w / 2], [y - i * 1.6, y - i * 1.6], color=C["gnd"], lw=1.4)


ax.text(10, 285, "EGO-RIG SYNC BOARD rev F (MẠCH 1 LỚP) — SƠ ĐỒ NGUYÊN LÝ", fontsize=18, weight="bold")
ax.text(10, 277, "Raspberry Pi Pico (bản USB-C, cắm hàng rào chân xuyên lỗ) + chuyển mức STROBE camera + đầu cắm IMU. "
                 "Nguồn và USB qua cổng USB-C có sẵn của Pico.", fontsize=10, color="#444441")

# Pico
px, py, pw, ph = 40, 40, 90, 200
blk(px, py, pw, ph, "U1  Raspberry Pi Pico (USB-C)", "RP2040, chỉ dùng các chân dưới")
pico = {"36 3V3(OUT)": 220, "38 GND": 205, "28 GND": 190, "27 GP21": 160, "26 GP20": 106, "25 GP19": 94,
        "24 GP18": 82, "22 GP17": 70, "21 GP16": 58, "3/8/13/18/23/33 GND": 46}
for lab, y in pico.items():
    pin(px + pw, y, lab)
    wire([(px + pw, y), (px + pw + 6, y)], C["k"], 1)
ax.text(px + 5, py + ph - 12, "USB-C của Pico → dây USB-C chữ L → TV box", fontsize=9, color="#185FA5")

# STROBE
sx = px + pw + 6
wire([(sx, 160), (215, 160)], C["str"])
dot(215, 160, C["str"])
res(215, 185, "R2 4,7 kΩ", True, C["str"])
wire([(215, 160), (215, 178)], C["str"]); wire([(215, 192), (215, 220), (sx, 220)], C["pwr"])
# Q1
qx, qy = 235, 150
ax.add_patch(plt.Circle((qx, qy), 9, fc="white", ec=C["k"], lw=1.4))
ax.text(qx, qy - 15, "Q1 MMBT3904", ha="center", fontsize=9)
wire([(215, 160), (qx + 3, 160), (qx + 3, qy + 6)], C["str"])          # C
wire([(qx + 3, qy - 6), (qx + 3, 128)], C["gnd"]); gnd(qx + 3, 128)    # E
ax.text(qx + 6, qy + 6, "C", fontsize=8); ax.text(qx + 6, qy - 8, "E", fontsize=8); ax.text(qx - 14, qy + 1, "B", fontsize=8)
wire([(qx - 9, qy), (265, qy)], C["str"])
dot(265, qy, C["str"])
res(283, qy, "R1 4,7 kΩ", False, C["str"])
wire([(265, qy), (276, qy)], C["str"]); wire([(290, qy), (330, qy)], C["str"])
res(265, 130, "R4 47 kΩ", True, C["str"]); wire([(265, qy), (265, 137)], C["str"]); wire([(265, 123), (265, 118)], C["gnd"]); gnd(265, 118)
blk(330, 130, 55, 30, "J1  STROBE", "1,25 mm 2P → header Strobe/GND camera", fc="#E1F5EE", ec=C["str"])
pin(334, 150, "1 STROBE", "l"); pin(334, 138, "2 GND", "l")
wire([(330, 138), (325, 138), (325, 132)], C["gnd"]); gnd(325, 132)
ax.text(185, 170, "STROBE đảo pha tại GP21 (firmware: STROBE_INVERTED=1)", fontsize=8.5, color=C["str"])

# IMU J2
blk(330, 26, 60, 88, "J2  IMU", "", fc="#EEEDFE", ec=C["imu"])
ax.text(392, 70, "1,25 mm 7P (PicoBlade)", rotation=90, ha="left", va="center", fontsize=8, color="#5F5E5A")
j2 = [("7 INT1", "26 GP20", 106), ("5 SDI", "25 GP19", 94), ("4 SCLK", "24 GP18", 82), ("2 CS", "22 GP17", 70),
      ("1 SDO", "21 GP16", 58), ("6 3V3", None, 44), ("3 GND", None, 32)]
for lab, src, y in j2:
    pin(334, y, lab, "l")
for lab, src, y in j2[:5]:
    wire([(sx, pico[src]), (330, y)], C["imu"])
wire([(215, 220), (318, 220), (318, 44), (330, 44)], C["pwr"]); dot(215, 220, C["pwr"])
wire([(330, 32), (322, 32), (322, 27)], C["gnd"]); gnd(322, 27)
# C1 C2
for cx, lab in ((270, "C1 10 µF"), (295, "C2 100 nF")):
    wire([(cx, 220), (cx, 212)], C["pwr"]); dot(cx, 220, C["pwr"])
    ax.plot([cx - 4, cx + 4], [212, 212], color=C["k"], lw=1.6); ax.plot([cx - 4, cx + 4], [209, 209], color=C["k"], lw=1.6)
    wire([(cx, 209), (cx, 202)], C["gnd"]); gnd(cx, 202); ax.text(cx + (-5 if cx < 290 else 5), 211, lab, fontsize=8, ha="right" if cx < 290 else "left")
for y in (205, 190, 46):
    wire([(sx, y), (sx + 6, y)], C["gnd"]); gnd(sx + 6, y - 1)

ax.text(10, 10, "Ghi chú: mạch 1 lớp (đồng mặt dưới). J1/J2 mặt dưới, giữa 2 hàng chân Pico, miệng quay lên. R/C 0805. J2 xếp theo thứ tự chân Pico. "
               "Không nối chân 30 (RUN), 39 VSYS, 40 VBUS. Chân không ghi là để trống.", fontsize=9)
ax.text(10, 3, "Netlist đầy đủ: netlist.csv. Layout: sync_board.kicad_pcb (KiCad 10), Gerber trong thư mục gerber/.",
        fontsize=9)
for ext in ("pdf", "png"):
    fig.savefig(f"{out}.{ext}", dpi=150 if ext == "png" else None, bbox_inches="tight")
print("saved", out)
