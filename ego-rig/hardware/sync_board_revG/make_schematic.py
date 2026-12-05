"""Sơ đồ nguyên lý sync board rev G (siêu đơn giản) ra PDF/PNG (matplotlib). Netlist gốc: gen_board.py."""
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


def wire(pts, col, lw=1.6):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=col, lw=lw, solid_capstyle="round")


def gnd(x, y):
    for i, w in enumerate((6, 4, 2)):
        ax.plot([x - w / 2, x + w / 2], [y - i * 1.6, y - i * 1.6], color=C["gnd"], lw=1.4)


def pad(x, y, name, col):
    ax.add_patch(Rectangle((x - 3, y - 3), 6, 6, fc="white", ec=col, lw=1.4))
    ax.text(x + 6, y, name, va="center", fontsize=10, weight="bold", color=col)


ax.text(10, 285, "EGO-RIG SYNC BOARD rev G (SIÊU ĐƠN GIẢN, 1 LỚP) — SƠ ĐỒ NGUYÊN LÝ", fontsize=18, weight="bold")
ax.text(10, 277, "Chỉ có: Raspberry Pi Pico (USB-C, cắm hàng rào chân) + 1 điện trở 1 kΩ + pad hàn dây. "
                 "Không transistor, không tụ, không đầu cắm.", fontsize=10, color="#444441")

px, py, pw, ph = 40, 40, 100, 200
blk(px, py, pw, ph, "U1  Raspberry Pi Pico (USB-C)", "RP2040 — nguồn + USB qua cổng USB-C của Pico")
pins = [("36 3V3(OUT)", 225, "+3V3"), ("27 GP21", 190, "STR"), ("21 GP16 (SPI0 RX)", 150, "SDO"),
        ("22 GP17 (CS)", 135, "CS"), ("23 GND", 120, "GND"), ("24 GP18 (SCK)", 105, "SCLK"),
        ("25 GP19 (SPI0 TX)", 90, "SDI"), ("26 GP20", 75, "INT1"), ("28 / 33 GND", 55, "GND2")]
X0 = px + pw
for lab, y, _ in pins:
    ax.text(X0 - 2, y, lab, ha="right", va="center", fontsize=9)

# STROBE: pad STB -> R1 1k -> GP21
wire([(X0, 190), (215, 190)], C["str"])
ax.add_patch(Rectangle((215, 187.5), 18, 5, fc="white", ec=C["str"], lw=1.4))
ax.text(224, 196, "R1 1 kΩ (trở cắm 1/4 W)", ha="center", fontsize=9, color=C["str"])
wire([(233, 190), (330, 190)], C["str"])
blk(330, 170, 80, 34, "Dây camera (STROBE)", "", fc="#E1F5EE", ec=C["str"])
pad(338, 195, "STB → chân Strobe camera", C["str"])
pad(338, 179, "GND_CAM → GND camera", C["gnd"])
wire([(335, 179), (300, 179), (300, 172)], C["gnd"]); gnd(300, 172)
ax.text(150, 240, "STROBE 1,8 V vào thẳng GP21 (input, không kéo trở) — firmware STROBE_INVERTED=0", fontsize=8.5,
        color=C["str"])

# IMU pads
blk(330, 60, 80, 100, "Dây IMU (7 pad hàn)", "", fc="#EEEDFE", ec=C["imu"])
imu = [("3V3", 150, "+3V3", C["pwr"]), ("SDO", 138, "SDO", C["imu"]), ("CS", 126, "CS", C["imu"]),
       ("GND", 114, "GND", C["gnd"]), ("SCLK", 102, "SCLK", C["imu"]), ("SDI", 90, "SDI", C["imu"]),
       ("INT1", 78, "INT1", C["imu"])]
src = {s: y for _, y, s in pins}
for name, y, s, col in imu:
    pad(338, y, name, col)
    if s == "+3V3":
        wire([(X0, 225), (305, 225), (305, y), (335, y)], col)
    elif s == "GND":
        wire([(335, y), (312, y), (312, 110)], col); gnd(312, 110)
    else:
        wire([(X0, src[s]), (250 + (150 - y) * 0.4, src[s]), (250 + (150 - y) * 0.4, y), (335, y)], col)
for y in (120, 55):
    wire([(X0, y), (X0 + 8, y), (X0 + 8, y - 4)], C["gnd"]); gnd(X0 + 8, y - 4)

ax.text(10, 18, "Pad hàn dây ở mặt đồng (mặt dưới). Thứ tự pad IMU (bắt đầu từ đầu gần lỗ vít, về phía R1): "
               "3V3, SDO, CS, GND, SCLK, SDI, INT1 — mỗi pad nằm ngay trên chân Pico tương ứng.", fontsize=9)
ax.text(10, 10, "Không nối: chân 30 RUN, 39 VSYS, 40 VBUS. Pico tự có tụ lọc 3,3 V; module IMU thường có sẵn tụ.",
        fontsize=9)
ax.text(10, 3, "Layout: sync_board.kicad_pcb (KiCad 10). Netlist: netlist.csv.", fontsize=9)
for ext in ("pdf", "png"):
    fig.savefig(f"{out}.{ext}", dpi=150 if ext == "png" else None, bbox_inches="tight")
print("saved", out)
