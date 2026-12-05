"""Bản vẽ 3 hình chiếu có kích thước cho hộp (A3 ngang, PDF + PNG). Dùng hình học từ gen_enclosure.py.

  python make_drawings.py <thư_mục_ra>
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

import gen_enclosure as G

out_dir = sys.argv[1] if len(sys.argv) > 1 else G.HERE
tb, tl = G.to_trimesh(G.body), G.to_trimesh(G.lid)
import trimesh
asm = trimesh.util.concatenate([tb, tl])


def draw(ax, mesh, u, v, depth, toward, ox=0.0, oy=0.0, col=(0.62, 0.72, 0.82)):
    """Chiếu vuông góc: trục ngang u, dọc v; nhìn theo hướng 'toward' (vector đơn vị), vẽ theo thứ tự xa→gần."""
    tri = mesh.vertices[mesh.faces]
    n = mesh.face_normals
    vis = n @ (-np.asarray(toward)) > 1e-6
    tri, n = tri[vis], n[vis]
    order = np.argsort(tri[:, :, depth].mean(1) * (1 if toward[depth] > 0 else -1))[::-1]
    tri, n = tri[order], n[order]
    light = np.array([0.35, 0.55, -0.75]); light /= np.linalg.norm(light)
    sh = 0.45 + 0.55 * np.clip(np.abs(n @ light), 0, 1)
    pts = np.stack([tri[:, :, u] + ox, tri[:, :, v] + oy], -1)
    ax.add_collection(PolyCollection(pts, facecolors=np.outer(sh, col), edgecolors="none"))


def dim(ax, p0, p1, off, text, horiz=True, fs=8):
    (x0, y0), (x1, y1) = p0, p1
    kw = dict(arrowprops=dict(arrowstyle="<->", lw=0.7, color="#185FA5"))
    if horiz:
        y = y0 + off
        ax.plot([x0, x0], [y0, y], lw=0.4, color="#185FA5"); ax.plot([x1, x1], [y1, y], lw=0.4, color="#185FA5")
        ax.annotate("", (x0, y), (x1, y), **kw)
        ax.text((x0 + x1) / 2, y + (1.2 if off > 0 else -1.2), text, ha="center", va="bottom" if off > 0 else "top",
                fontsize=fs, color="#0C447C")
    else:
        x = x0 + off
        ax.plot([x0, x], [y0, y0], lw=0.4, color="#185FA5"); ax.plot([x1, x], [y1, y1], lw=0.4, color="#185FA5")
        ax.annotate("", (x, y0), (x, y1), **kw)
        ax.text(x + (1.2 if off > 0 else -1.2), (y0 + y1) / 2, text, ha="left" if off > 0 else "right", va="center",
                fontsize=fs, color="#0C447C", rotation=90)


W, H, D, BZ, LO = G.W, G.H, G.D, G.BOSS_Z, G.LENS_OUT
fig = plt.figure(figsize=(16.5, 11.7))
fig.text(0.03, 0.96, "EGO-RIG — HỘP IN 3D (rev H, 2026-12-05) — BẢN VẼ KÍCH THƯỚC", fontsize=18, weight="bold")
fig.text(0.03, 0.935, "Đơn vị mm. Hình chiếu vuông góc thân + nắp đã lắp. File in: enclosure_body.stl (mặt trước phẳng, in ÚP MẶT TRƯỚC xuống bàn, "
         "không support), vong_bao_ve_mat_x2.stl (2 vòng mắt in rời, dán), enclosure_lid.stl.", fontsize=10, color="#444441")

# 1) nhìn từ trước (x ngang, y dọc)
ax = fig.add_axes([0.04, 0.50, 0.46, 0.40]); ax.set_aspect("equal"); ax.axis("off")
draw(ax, asm, 0, 1, 2, (0, 0, 1))
ax.set_xlim(-14, W + 14); ax.set_ylim(-14, H + 16)
ax.set_title("Nhìn từ trước", fontsize=12)
from matplotlib.patches import Circle, Rectangle
for s in (-1, 1):
    ax.add_patch(Circle((G.CX + s * G.LENS_DX, G.CY), G.BEZEL_D / 2, fill=False, ec="#2C2C2A", lw=1.0))
    ax.add_patch(Circle((G.CX + s * G.LENS_DX, G.CY), G.LENS_HOLE_D / 2, fc="#2C2C2A", ec="#2C2C2A", lw=1.0))
    ax.add_patch(Circle((G.CX + s * G.LENS_DX, G.CY), 5.0, fc="#2c4a7a", ec="none"))
if G.IMU_ON_FRONT:
    ax.add_patch(Rectangle((G.CX - G.IMU_W / 2, G.IMU_CY - G.IMU_H / 2), G.IMU_W, G.IMU_H, fill=False, ec="#534AB7", lw=0.9, ls="--"))
    ax.add_patch(Circle((G.IMU_XA, G.IMU_HOLE_Y), G.IMU_BOSS_R, fill=False, ec="#534AB7", lw=0.9, ls="--"))
    from matplotlib.patches import FancyBboxPatch
    _xb0, _xb1 = G.IMU_XB
    ax.add_patch(FancyBboxPatch((_xb0 - G.IMU_BOSS_R, G.IMU_HOLE_Y - G.IMU_BOSS_R), _xb1 - _xb0 + 2 * G.IMU_BOSS_R, 2 * G.IMU_BOSS_R,
                                boxstyle="round,pad=0,rounding_size=2.2", fill=False, ec="#534AB7", lw=0.9, ls="--"))
    dim(ax, (0, H), (W, H), 8, f"{W:.1f}")
    dim(ax, (0, 0), (0, H), -6, f"{H:.1f}", horiz=False)
    dim(ax, (G.CX - G.LENS_DX, G.CY), (G.CX + G.LENS_DX, G.CY), -G.CY - 6, f"2 mắt cách {2 * G.LENS_DX:.0f}")
    ax.text(G.CX - G.LENS_DX, G.CY + 11.5, f"lỗ Ø{G.LENS_HOLE_D}, vòng rời Ø{G.BEZEL_D:.0f} cao {G.BEZEL_H}", ha="center",
            fontsize=7.5, color="#0C447C")
    ax.text(G.CX, G.IMU_CY + G.IMU_H / 2 + 2.5, f"IMU (nét đứt): trụ M2.5 tròn + rãnh, lỗ cách {G.IMU_HOLE_SPAN[0]}–{G.IMU_HOLE_SPAN[1]}", ha="center", va="bottom",
            fontsize=7.5, color="#3C3489")

# 2) nhìn từ trên (x ngang, z dọc: mặt trước ở dưới)
ax = fig.add_axes([0.04, 0.06, 0.46, 0.40]); ax.set_aspect("equal"); ax.axis("off")
draw(ax, asm, 0, 2, 1, (0, -1, 0))
ax.set_xlim(-14, W + 14); ax.set_ylim(-LO - 14, BZ + 10); ax.invert_yaxis()
ax.set_title("Nhìn từ trên (mặt trước ở trên)", fontsize=12)
dim(ax, (W, 0), (W, D), 7, f"thân + nắp {D:.1f}", horiz=False)
dim(ax, (0, -LO), (0, BZ), -7, f"tổng {BZ + LO:.1f}", horiz=False)
dim(ax, (G.CX - G.LENS_DX, -LO), (G.CX - G.LENS_DX, 0), 0, "", horiz=False)
ax.text(G.CX - G.LENS_DX + 9, -LO - 2, f"mắt nhô {LO:.1f}", fontsize=7.5, color="#0C447C")
ax.text(G.BX, BZ + 3, f"trụ Ø{G.BOSS_D:.0f}, nhô {BZ - D:.1f}", ha="center", fontsize=7.5, color="#0C447C")

# 3) nhìn từ phải (z ngang, y dọc)
ax = fig.add_axes([0.53, 0.50, 0.44, 0.40]); ax.set_aspect("equal"); ax.axis("off")
draw(ax, asm, 2, 1, 0, (-1, 0, 0))
ax.set_xlim(-LO - 14, BZ + 14); ax.set_ylim(-14, H + 14)
ax.set_title("Nhìn từ phải (mặt trước bên trái) — lỗ ra 2 dây USB", fontsize=12)
ey = G.CABLE_Y
from matplotlib.patches import Rectangle as _R
ax.add_patch(_R((G.EXIT_Z0, ey - (G.CABLE_D + 0.4) / 2), G.D_BODY - G.EXIT_Z0, G.CABLE_D + 0.4, fc="#993C1D", ec="#993C1D"))
ax.annotate(f"lỗ ra chung 2 dây USB: rộng {G.CABLE_D + 0.4:.1f}, dài {G.D_BODY - G.EXIT_Z0:.1f}, cách mặt trước {G.EXIT_Z0}",
            (G.EXIT_Z0 + 3, ey), (-LO - 10, H + 8), fontsize=8, color="#993C1D",
            arrowprops=dict(arrowstyle="->", color="#993C1D", lw=0.8))
dim(ax, (G.D_BODY, 0), (D, 0), -12, f"nắp {G.LID_T}")
dim(ax, (0, 0), (G.D_BODY, 0), -7, f"thân {G.D_BODY:.1f}")

# 4) nhìn từ sau (lõm ốc)
ax = fig.add_axes([0.53, 0.20, 0.25, 0.26]); ax.set_aspect("equal"); ax.axis("off")
draw(ax, asm, 0, 1, 2, (0, 0, -1))
ax.set_xlim(W + 8, -8); ax.set_ylim(-8, H + 8)
ax.set_title("Nhìn từ sau", fontsize=12)
ax.text(G.BX, G.BY - 12, f"lõm Ø{G.RECESS_D:.0f} sâu {G.RECESS_DEPTH:.0f}\n(ở tâm mặt sau)", ha="center", fontsize=7.5,
        color="#0C447C")

notes = [
    "VẬT LIỆU / IN",
    "  PETG (hoặc PLA), lớp 0,2 mm, 3 vòng, infill ≥ 40 %",
    "  Thân: MẶT TRƯỚC (phẳng) úp xuống bàn, miệng",
    "    hở ngửa lên; không cần support",
    "  Nắp: mặt trong xuống bàn, support chạm bàn",
    "LẮP RÁP",
    "  4 đế chữ nhật + cột đặc Ø1,7 liền thân",
    "  Camera xỏ cột -> ống 6 mm -> sync board",
    "    -> ống 10 mm; góc khoét: ống 17,6 mm",
    "  Nắp: gờ 3 mm cắm khít, ép chặt cả chồng",
    "    + 3 vít M2.5 tự taro khóa nắp: 1 trụ dài",
    "    (vít 8-10) + 2 trụ ngắn trên (vít 6)",
    "  IMU: hàn ở mặt đồng sync board (rev H),",
    "    giữa sync board và camera",
    "  2 dây USB-C chữ L đặt vào lỗ ra chung",
    "    ở thành phải trước khi đóng nắp",
    f"TỔNG: {W:.1f} × {H:.1f} × {BZ + LO:.1f} mm",
    "  (kể cả mắt nhô và trụ sau)",
]
fig.text(0.80, 0.46, "\n".join(notes), fontsize=8.5, va="top", ha="left",
         bbox=dict(boxstyle="round,pad=0.6", fc="#F1EFE8", ec="#B4B2A9"), linespacing=1.5)
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(out_dir, f"ban_ve_hop_kich_thuoc.{ext}"), dpi=130 if ext == "png" else None)
print("saved")
