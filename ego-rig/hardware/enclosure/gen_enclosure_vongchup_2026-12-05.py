"""Hộp in 3D cho rig: camera stereo TYVCAM-F2439GS-2 + sync board rev F (1 lớp, Pico cắm hàng rào) chồng phía sau.

  python gen_enclosure.py   -> enclosure_body.stl (viền mắt liền thân), enclosure_lid.stl, enclosure_preview.png

Trục: x = ngang (trái→phải nhìn từ trước), y = cao (dưới→trên), z = sâu (mặt trước hộp z=0 → sau).
Mọi số đo mm. Sửa tham số ở đầu file rồi chạy lại.

Rev E: mắt camera nhô ra trước (có viền gờ in rời), IMU gắn mặt trong mặt trước, Pico cắm dây USB-C chữ L ngay trong
hộp (sync board khoét góc), 2 dây USB (camera + Pico) cùng ra 1 lỗ ở thành phải sát đáy.
"""
import os

import numpy as np
import trimesh
from manifold3d import Manifold

HERE = os.path.dirname(os.path.abspath(__file__))
SEG = 96

# ---------------- tham số ----------------
T = 1.6                 # thành bên / trên / dưới
TF = 2.0                # mặt trước
LID_T = 2.5             # nắp sau
ROUND = 4.0             # bán kính bo tròn cạnh ngoài (cạnh trong = ROUND - T)
FB_CHAMFER = 6.0        # vát 45° cạnh dưới-trước (2026-12-03: phần dưới đỡ vuông)
CAM_W, CAM_H, PCB_T = 80.0, 25.0, 1.6
CLR = 7.5               # khe hở mỗi bên quanh camera/board (0.5 -> 2.5: hộp dài thêm 4 mm, 2026-12-03; 2,5 -> 7,5 2026-12-05: anh muốn hộp rộng thêm 5 mm mỗi bên)
TOP_GAP = 4.0           # (+2 mm, 2026-12-03: hộp in bị cấn; 2026-12-04 giữ 4: trụ vít trên nhỏ lại, nằm ngay trên Pico) trên camera: dây mảnh STROBE/IMU vòng qua mép trên (phích J1/J2 nằm trong khe)
BOT_GAP = 14.0          # (+7 mm, 2026-12-03) dưới camera: đầu USB-C chữ L của camera + 2 dây USB chạy tới lỗ ra
LENS_DX = 30.0          # 2 ống kính cách nhau 60 mm
LENS_H = 22.2           # từ mặt PCB camera tới đỉnh ống kính
LENS_OUT = 8.0          # đỉnh ống kính NHÔ RA trước mặt hộp (3 -> 8, 2026-12-04: đế đỡ camera thấp 5 mm, camera ra trước)
LENS_HOLE_D = 19.0      # lỗ mắt (17 -> 19, anh yêu cầu 2026-12-04)
BEZEL_D, BEZEL_H = 23.0, 2.5         # viền gờ quanh mắt LIỀN THÂN (2026-12-05: về lại 2,5; phần cao thêm in rời, xem RING_*)
RING_CLR, RING_WALL, RING_H = 0.2, 1.6, 4.5   # (2026-12-05) vòng bảo vệ mắt IN RỜI: ống chụp ngoài viền liền thân
                                     # (lỗ Ø23,4, dày 1,6), cao 4,5 tính từ mặt trước -> nhô hơn viền 2 mm; dán keo/ép khít
CAM_HOLE_DX, CAM_HOLE_DY = 76.2 / 2, 21.2 / 2
HOLDER_W, HOLDER_H = 17.0, 5.0   # đế giữ ống kính (bản vẽ hãng: vuông 17 x 17, cao 5 mm từ mặt PCB)
PIN_D = 1.7            # (1,5 -> 1,8 2026-12-04f; 1,8 -> 1,7 2026-12-05 anh chốt; lỗ mạch Ø2 hở 0,15/bên)
METAL_PIN_D = 1.5      # bản dự phòng: que thép Ø1,5
# (2,4 -> 1,5 2026-12-04: xỏ lỗ Ø2 trên mạch) (2026-12-04) cột ĐẶC in liền thay lỗ taro: xỏ camera -> ống 6 -> sync board -> ống 10 -> nắp ép
PIN_TOP_CLR = 0.8      # đầu cột thấp hơn mép thân (mặt trong nắp) 0,8 mm
PAD_W, PAD_H = 7.0, 6.0   # đế chữ nhật dưới camera (rộng x cao), tâm = lỗ camera, bị xén chừa đế ống kính
HOLE_PCB_R = 1.0       # lỗ camera / sync board Ø2 (anh đo 2026-12-04) để kiểm tra va chạm với cột
TUBE_OD, TUBE_ID = 5.5, 2.4   # ống đệm in 3D xỏ cột Ø1,8 (lỗ 2,2 -> 2,4, 2026-12-04f)
# Khóa nắp (2026-12-04): 2 vít M2.5 tự taro từ mặt sau, ăn vào 2 trụ ở khe dưới camera (khe 14 mm, phía trái lỗ ra dây)
LOCK_X = (6.0,)         # (2026-12-04f: bỏ trụ x=46, vướng thực tế) trụ khóa DƯỚI (khe 14 mm dưới camera), tâm tính từ mép trái camera (x0)
LOCK_X_TOP = (14.0, 71.0)   # (2026-12-05: bỏ trụ x0+59, anh khoanh đỏ trên ảnh) (2026-12-04h: thêm lại trụ x0+14 trên Pico, tự ngắn lại) (2026-12-04g: trụ trái 14 -> 59 ra khỏi Pico, trụ phải 66 -> 71 cho cách nhau; vùng trống x0+56..x0+72) # trụ khóa TRÊN (khe 7,5 mm trên camera), tránh khe thoát nhiệt và ống đệm ở góc
LOCK_R, LOCK_LEN = 3.2, 9.0   # bán kính trụ, dài trụ tính từ mép thân vào trong
LOCK_R_TOP = 2.8        # trụ trên nhỏ hơn, tâm lấn vào thành, nằm gọn trong khe 4 mm, cách mép Pico ~0,8 mm (sau sync board)
LOCK_TAP_DEPTH = 8.0    # sâu lỗ taro tối đa (trụ ngắn hơn: lỗ = dài trụ - 0,6)
LOCK_XY_MARGIN = 1.0    # (2026-12-04f) trụ khóa: coi linh kiện to thêm 1 mm mỗi phía (lắp/in lệch)
LOCK_MAXLEN = {(1, 71.0): 4.3}   # (2026-12-05) cắt ngắn trụ x0+71 còn 4,3 mm (anh khoanh xanh), bằng trụ trên Pico
LOCK_EXTRA = {(1, 14.0): 1.0}   # (2026-12-04i) dài thêm cho từng trụ (phía, x tính từ x0): trụ trên Pico +1 mm
LOCK_Z_CLR = 1.0        # đầu trụ khóa cách linh kiện cao nhất bên dưới nó 1 mm
LIP_H, LIP_W, LIP_CLR = 3.0, 1.2, 0.35   # gờ nắp cắm vào miệng thân; khe 0,35 mm mỗi bên (máy in kém, 2026-12-04)
HOLDER_CLR = 0.5       # khe hở quanh đế: trụ camera bị xén phần lấn vào đế (2026-12-04: cấn chân cam 5 mm)
STANDOFF = 6.0          # trụ đồng M2 giữa camera và sync board
PICO_HDR = 2.5          # Pico cắm hàng rào chân, nhựa hàng rào cao 2,5 mm (rev F/G/H)
IMU_ON_FRONT = True     # (2026-12-04: tạm thời GIỮ 2 lỗ lắp IMU ở mặt trước như rev G, anh yêu cầu) rev H: IMU trên sync board, bỏ trụ IMU ở mặt trước (rev G: True)
IMU_MOD_H = 4.3         # rev H: module IMU ở mặt đồng sync board (hướng camera): kê 1,5 + PCB 1,6 + chip ~1,0 + chân 0,2
IMU_BX, IMU_BY = (35.68, 53.80), (4.85, 20.07)   # vị trí module trên sync board (tọa độ board, gen_board.py)
PICO_T = 1.0            # PCB Pico
PICO_USB_H = 3.2        # cổng USB-C trên Pico
SB_TOP_PARTS = PICO_HDR + PICO_T + PICO_USB_H
BACK_CLR = 0.5
SPACER = 10.0            # trụ đệm nylon M2 trên sync board, nắp bắt vít vào đây
PLUG_W, PLUG_T = 12.35, 6.5          # vỏ nhựa đầu đực USB-C tối đa theo chuẩn
L_HEAD_LEN = 12.0       # đầu chữ L: phần cứng tính từ mặt cổng tới chỗ dây ra
L_HEAD_DROP = 6.0       # đầu chữ L bẻ xuống: nhô thêm theo hướng dây ra
CABLE_D = 4.2           # đường kính dây USB
EXIT_Z0_REL = 5.3       # lỗ ra chung cho 2 dây (thành phải, sát đáy): từ CAM_Z + 5,3 tới mép sau thân
# Module ICM-45686 thật (V1.3, đo từ ảnh có thước, 2026-12-01): 15,1 x 18,0 mm, 2 lỗ M2 cùng 1 cạnh, tâm cách
# nhau ~13,5 mm (±0,5), tâm lỗ cách mép ~2,3 mm. Gắn XOAY NGANG: cạnh có 2 lỗ ở DƯỚI, hàng chân VCC..INT1 ở TRÊN
# (dây đi lên khe trên camera). Lỗ trái tròn (định vị), lỗ phải là RÃNH nhận khoảng cách 12,7–14,4 mm.
IMU_W, IMU_H, IMU_T = 18.0, 15.1, 1.6        # theo phương ngang hộp (x) / đứng (y)
IMU_HOLE_EDGE = 2.1     # tâm lỗ cách mép dưới module
IMU_HOLE_SPAN = (13.2, 14.7)                 # khoảng cách tâm 2 lỗ nhận được (rãnh)
IMU_HOLE_NOM = 13.95      # đo lại từ ảnh mặt sau (lấy bước chân 2,54 mm làm thước)
IMU_SO = 5.0            # trụ đỡ IMU từ mặt trong mặt trước (5 mm, anh chốt 2026-12-03)
IMU_DY = 3.0            # nâng cả IMU + 2 lỗ vít lên trên so với tâm 2 mắt (2026-12-03)
RECESS_D, RECESS_DEPTH = 8.0, 8.0   # lõm gắn ốc, nằm trong trụ LỒI RA phía sau
RECESS_FLOOR = 1.6
BOSS_D = 14.0
PICO_PARTS = 2.2       # linh kiện cao nhất trên mặt Pico ngay sau tâm nắp (nút BOOTSEL)
BOSS_IN_CLR = 0.5      # khe giữa đầu trụ (phía trong) và linh kiện Pico
CUT_X = 55.0            # sync board rev E: khoét góc dưới-phải từ x=55 (tọa độ board)
CUT_STRIP = 4.5         # dải board còn lại ở mép trên phía phải
# Vít M2.5 (2026-12-03): lỗ tự taro trong nhựa Ø2.2, lỗ lọt qua nắp Ø2.8, đầu vít bằng Ø5
SCREW_TAP_R = 1.1
SCREW_CLR_R = 1.4
SCREW_HEAD_R = 2.6
POST_R = 2.9           # trụ camera (cũ 2.5 cho M2)
IMU_BOSS_R = 2.6       # trụ IMU (cũ 2.2)
IMU_HOLES_TOP = False  # cạnh 2 lỗ ở DƯỚI, cùng phía khe ra dây USB-C (anh xác nhận 2026-12-03)

# ---------------- kích thước suy ra ----------------
W_IN = CAM_W + 2 * CLR
H_IN = TOP_GAP + CAM_H + BOT_GAP
W, H = W_IN + 2 * T, H_IN + 2 * T
CX = W / 2
CY = T + BOT_GAP + CAM_H / 2
CAM_Z = -LENS_OUT + LENS_H               # mặt trước PCB camera
EXIT_Z0 = CAM_Z + EXIT_Z0_REL
SB_BOT = CAM_Z + PCB_T + STANDOFF
SB_TOP = SB_BOT + PCB_T
PICO_BASE = SB_TOP + PICO_HDR              # mặt dưới PCB Pico
USBP_Z = PICO_BASE + PICO_T + PICO_USB_H / 2   # trục cổng USB-C của Pico
D_BODY = max(SB_TOP + max(SB_TOP_PARTS + BACK_CLR, SPACER), USBP_Z + PLUG_T / 2 + BACK_CLR)
SPACER_USED = D_BODY - SB_TOP              # chiều dài trụ đệm nylon thực tế
D = D_BODY + LID_T
BOSS_TIP = PICO_BASE + PICO_T + PICO_PARTS + BOSS_IN_CLR   # trụ thụt vào trong tới đây
BOSS_Z = max(BOSS_TIP + RECESS_FLOOR + RECESS_DEPTH, D + 1.0)   # mặt đầu trụ phía ngoài
BX, BY = W / 2, H / 2
x0, x1 = CX - CAM_W / 2, CX + CAM_W / 2
y0, y1 = CY - CAM_H / 2, CY + CAM_H / 2
PICO_FACE_X = x0 + CUT_X + 1.3          # mặt cổng USB-C Pico (thò 1,3 mm khỏi mép Pico)
CABLE_Y = T + 0.4 + CABLE_D / 2         # 2 dây chạy sát đáy


def box(xa, ya, za, xb, yb, zb):
    return Manifold.cube([xb - xa, yb - ya, zb - za]).translate([xa, ya, za])


def rbox(xa, ya, za, xb, yb, zb, r, ch=0.0):
    """Hộp bo tròn mọi cạnh bán kính r (bao lồi của các hình cầu); ch > 0: vát 45° cạnh dưới-trước (y=ya, z=za)."""
    s = Manifold.sphere(r, 48)
    pts = []
    for x in (xa + r, xb - r):
        for y in (ya + r, yb - r):
            for z in (za + r, zb - r):
                if ch and y == ya + r and z == za + r:
                    pts += [(x, y + ch, z), (x, y, z + ch)]
                else:
                    pts.append((x, y, z))
    return Manifold.batch_hull([s.translate(p) for p in pts])


def cyl_z(x, y, za, zb, r0, r1=None):
    return Manifold.cylinder(zb - za, r0, r0 if r1 is None else r1, SEG).translate([x, y, za])


RI = ROUND - T
outer = rbox(0, 0, 0, W, H, D, ROUND, FB_CHAMFER)
cam_posts = [(CX + sx * CAM_HOLE_DX, CY + sy * CAM_HOLE_DY) for sx in (-1, 1) for sy in (-1, 1)]
lid_screws = [p for p in cam_posts if not (p[0] > CX and p[1] < CY)]   # góc dưới-phải board đã khoét
locks = ([(x0 + lx, T + LOCK_R + 0.2, -1) for lx in LOCK_X]              # (x, y, phía: -1 dưới / +1 trên)
         + [(x0 + lx, H - T - 2.4, 1) for lx in LOCK_X_TOP])     # tâm sát thành: trụ cách Pico ~0,8 mm
IMU_CY = CY + IMU_DY
IMU_HOLE_Y = IMU_CY + IMU_H / 2 - IMU_HOLE_EDGE if IMU_HOLES_TOP else IMU_CY - IMU_H / 2 + IMU_HOLE_EDGE
IMU_XA = CX - IMU_HOLE_NOM / 2                       # lỗ tròn (trái)
IMU_XB = (IMU_XA + IMU_HOLE_SPAN[0], IMU_XA + IMU_HOLE_SPAN[1])   # rãnh (phải)

# ---------------- mô hình linh kiện để kiểm tra va chạm ----------------
cr = CABLE_D / 2
parts = {
    "PCB camera": box(x0, y0, CAM_Z, x1, y1, CAM_Z + PCB_T),
    "ống kính trái": cyl_z(CX - LENS_DX, CY, CAM_Z - LENS_H, CAM_Z, 7.0),
    "ống kính phải": cyl_z(CX + LENS_DX, CY, CAM_Z - LENS_H, CAM_Z, 7.0),
    "đế ống kính trái": box(CX - LENS_DX - HOLDER_W / 2, CY - HOLDER_W / 2, CAM_Z - HOLDER_H, CX - LENS_DX + HOLDER_W / 2, CY + HOLDER_W / 2, CAM_Z),
    "đế ống kính phải": box(CX + LENS_DX - HOLDER_W / 2, CY - HOLDER_W / 2, CAM_Z - HOLDER_H, CX + LENS_DX + HOLDER_W / 2, CY + HOLDER_W / 2, CAM_Z),
    "USB-C camera (mặt trước, mép dưới)": box(CX - 4.5, y0, CAM_Z - 3.2, CX + 4.5, y0 + 7.3, CAM_Z),
    "đầu USB-C chữ L cắm camera": box(CX - 5.0, y0 - 6.5, CAM_Z - 5.0, CX + 9.0, y0, CAM_Z + 1.8),
    "dây camera → lỗ ra": box(CX + 9.0, CABLE_Y - cr, CAM_Z - 3.6, W - T - 6, CABLE_Y + cr, CAM_Z + 0.4)
                         + box(W - T - 8, CABLE_Y - cr, CAM_Z - 3.6, W - T - 2.6, CABLE_Y + cr, EXIT_Z0 + 4.5)
                         + box(W - T - 8, CABLE_Y - cr, EXIT_Z0 + 0.2, W, CABLE_Y + cr, EXIT_Z0 + 4.5),
    "dây camera + R1..R3, Q1, C1, C2 mặt đồng sync board (rev H)": box(x0 + 1.5, y1 - 19.0, SB_BOT - 3.0, x0 + 34.0,
                                                                       y1 - 9.0, SB_BOT),
    "module IMU mặt đồng sync board (rev H)": box(x0 + IMU_BX[0], y1 - IMU_BY[1], SB_BOT - IMU_MOD_H, x0 + IMU_BX[1],
                                                  y1 - IMU_BY[0], SB_BOT),
    "chân hàng rào Pico thò dưới board": box(x0 + 3.5, y0 + 2.5, SB_BOT - 2.5, x0 + CUT_X, y0 + 4.5, SB_BOT)
                                         + box(x0 + 3.5, y1 - 4.6, SB_BOT - 2.5, x0 + CUT_X, y1 - 2.6, SB_BOT),
    "sync board (khoét góc)": box(x0, y0, SB_BOT, x0 + CUT_X, y1, SB_TOP)
                              + box(x0 + CUT_X, y1 - CUT_STRIP, SB_BOT, x1, y1, SB_TOP),
    "Pico + hàng rào + linh kiện": box(x0 + 3.5, y0 + 2, SB_TOP, x0 + CUT_X, y1 - 2, PICO_BASE + PICO_T + PICO_PARTS),
    "USB-C trên Pico": box(x0 + CUT_X - 6.0, CY - 4.5, PICO_BASE + PICO_T, PICO_FACE_X, CY + 4.5,
                           PICO_BASE + PICO_T + PICO_USB_H),
    "đầu USB-C chữ L cắm Pico": box(PICO_FACE_X + 0.1, CY - PLUG_W / 2 - L_HEAD_DROP, USBP_Z - PLUG_T / 2,
                                    PICO_FACE_X + L_HEAD_LEN, CY + PLUG_W / 2, USBP_Z + PLUG_T / 2),
    "dây Pico → lỗ ra": box(PICO_FACE_X + 4, CABLE_Y - cr, USBP_Z - cr, PICO_FACE_X + 4 + CABLE_D,
                            CY - PLUG_W / 2 - L_HEAD_DROP, USBP_Z + cr)
                        + box(PICO_FACE_X + 4, CABLE_Y - cr, USBP_Z - cr, W - T, CABLE_Y + cr, USBP_Z + cr),
}

if IMU_ON_FRONT:
    parts["module IMU mặt trước + mối hàn/dây (+0,5 mm dư)"] = box(
        CX - IMU_W / 2 - 0.5, IMU_CY - IMU_H / 2 - 0.5, TF + IMU_SO, CX + IMU_W / 2 + 0.5, IMU_CY + IMU_H / 2 + 0.5,
        TF + IMU_SO + IMU_T + 3.0)
# ---------------- thân hộp ----------------
body = (outer ^ box(-1, -1, -1, W + 1, H + 1, D_BODY)) - rbox(T, T, TF, W - T, H - T, D_BODY + 10, RI, FB_CHAMFER)
for sx in (-1, 1):                                   # lỗ ống kính (chụp Ø14 xuyên qua, nhô ra ngoài)
    body -= cyl_z(CX + sx * LENS_DX, CY, -1, TF + 1, LENS_HOLE_D / 2)
for (x, y) in cam_posts:                             # đế chữ nhật đỡ camera + cột đặc Ø2,4 (không còn lỗ nhỏ phải in)
    body += box(x - PAD_W / 2, y - PAD_H / 2, TF - 0.1, x + PAD_W / 2, y + PAD_H / 2, CAM_Z)
for sx in (-1, 1):                                   # chừa chỗ cho đế ống kính 17x17x5: xén trụ (thành hình chữ D)
    lx, hw = CX + sx * LENS_DX, HOLDER_W / 2 + HOLDER_CLR
    body -= box(lx - hw, CY - hw, CAM_Z - HOLDER_H - HOLDER_CLR, lx + hw, CY + hw, CAM_Z + 1)
for (x, y) in cam_posts:                             # cột thêm SAU khi xén đế (cột ở ngoài vùng đế ống kính)
    body += cyl_z(x, y, CAM_Z - 0.5, D_BODY - PIN_TOP_CLR - 0.4, PIN_D / 2)
    body += cyl_z(x, y, D_BODY - PIN_TOP_CLR - 0.4, D_BODY - PIN_TOP_CLR, PIN_D / 2, PIN_D / 2 - 0.4)   # vát đầu cột
# trụ gắn IMU vào mặt trước (giữa 2 mắt): trái tròn, phải dạng rãnh (vít M2.5 tự taro ăn vào 2 thành rãnh)
if IMU_ON_FRONT:
  body += cyl_z(IMU_XA, IMU_HOLE_Y, TF - 0.1, TF + IMU_SO, IMU_BOSS_R)
  body -= cyl_z(IMU_XA, IMU_HOLE_Y, TF + 0.6, TF + IMU_SO + 1, SCREW_TAP_R)
  body += Manifold.batch_hull([cyl_z(x, IMU_HOLE_Y, TF - 0.1, TF + IMU_SO, IMU_BOSS_R) for x in IMU_XB])
  body -= Manifold.batch_hull([cyl_z(x, IMU_HOLE_Y, TF + 0.6, TF + IMU_SO + 1, SCREW_TAP_R) for x in IMU_XB])
# LỖ RA CHUNG cho 2 dây USB: thành phải, sát đáy, hở về mép sau (luồn dây rồi đóng nắp)
body -= box(W - T - 3, CABLE_Y - (CABLE_D + 0.4) / 2, EXIT_Z0, W + 1, CABLE_Y + (CABLE_D + 0.4) / 2, D_BODY + 1)
# khe thoát nhiệt mặt trên
for z in np.arange(SB_BOT - 4, D_BODY - 3, 4.0):
    for xs in (12.0, W - 12.0 - 22.0):
        body -= box(xs, H - T - 1, z, xs + 22.0, H + 1, z + 2.0)

# trụ khóa nắp (3 vít M2.5 tự taro: 1 dưới + 2 trên, 2026-12-05): dính thành, từ mép thân vào trong LOCK_LEN
# (in miệng úp xuống: trụ mọc thẳng từ bàn). Thêm SAU khe thoát nhiệt để trụ trên không bị khe cắt.
# (2026-12-04f) chiều dài mỗi trụ tự tính: trụ dừng LOCK_Z_CLR trước linh kiện cao nhất nằm dưới nó (camera, sync
# board, Pico + hàng rào + linh kiện, đầu USB, dây...), linh kiện nới thêm LOCK_XY_MARGIN theo x/y.
lock_z = {}
for (x, y, sd) in locks:
    wall, r = (T - 0.1, LOCK_R) if sd < 0 else (H - T + 0.1, LOCK_R_TOP)
    foot = cyl_z(x, y, -50, D_BODY, r + LOCK_XY_MARGIN) + box(x - r - LOCK_XY_MARGIN, min(wall, y), -50,
                                                             x + r + LOCK_XY_MARGIN, max(wall, y), D_BODY)
    ztop = D_BODY - LOCK_LEN
    for pm in parts.values():
        hit = foot ^ pm
        if not hit.is_empty():
            ztop = max(ztop, hit.bounding_box()[5] + LOCK_Z_CLR)
    ztop = max(D_BODY - LOCK_LEN, ztop - LOCK_EXTRA.get((sd, round(x - x0, 1)), 0.0))
    ztop = max(ztop, D_BODY - LOCK_MAXLEN.get((sd, round(x - x0, 1)), LOCK_LEN))
    lock_z[(x, y)] = ztop
    tap = min(LOCK_TAP_DEPTH, D_BODY - ztop - 0.6)
    body += cyl_z(x, y, ztop, D_BODY, r) + box(x - r, min(wall, y), ztop, x + r, max(wall, y), D_BODY)
    body -= cyl_z(x, y, D_BODY - tap, D_BODY + 1, SCREW_TAP_R)
    body -= cyl_z(x, y, D_BODY - 0.6, D_BODY + 1, SCREW_TAP_R, SCREW_TAP_R + 0.6)   # vát miệng lỗ

# ---------------- viền gờ quanh mắt: LIỀN THÂN (nhô BEZEL_H khỏi mặt trước, vát 0,8 mm ở mép ngoài) ----------------
# In thân: miệng hở úp xuống bàn, mặt trước ngửa lên -> viền + mặt ngoài sạch; support chỉ trong lòng hộp.
for sx in (-1, 1):
    x = CX + sx * LENS_DX
    body += cyl_z(x, CY, -BEZEL_H + 0.8, TF, BEZEL_D / 2) + cyl_z(x, CY, -BEZEL_H, -BEZEL_H + 0.8, BEZEL_D / 2 - 0.8,
                                                                  BEZEL_D / 2)
    body -= cyl_z(x, CY, -BEZEL_H - 1, TF + 1, LENS_HOLE_D / 2)

# ---------------- vòng bảo vệ mắt IN RỜI (2026-12-05): chụp ngoài viền liền thân, đáy tựa mặt trước ----------------
RING_RI = BEZEL_D / 2 + RING_CLR
RING_RO = RING_RI + RING_WALL
ring = cyl_z(0, 0, 0, RING_H - 0.6, RING_RO) + cyl_z(0, 0, RING_H - 0.6, RING_H, RING_RO, RING_RO - 0.6)   # vát mép ngoài
ring -= cyl_z(0, 0, -1, RING_H + 1, RING_RI)
ring -= cyl_z(0, 0, -0.01, 0.5, RING_RI + 0.4, RING_RI)   # vát miệng trong phía đáy cho dễ chụp vào
rings_asm = None
for sx in (-1, 1):   # vị trí lắp (đáy vòng nằm trên mặt trước z=0, hướng ra trước = z âm)
    r_ = ring.mirror((0, 0, 1)).translate((CX + sx * LENS_DX, CY, 0))
    rings_asm = r_ if rings_asm is None else rings_asm + r_

# Bản dự phòng: bỏ cột nhựa, khoan sẵn lỗ Ø1,6 (que thép METAL_PIN_D) trong đế để cắm que/đinh thép Ø1,5 (dán keo) nếu cột Ø1,5 in bị gãy
body_metal_pin = body
for (x, y) in cam_posts:
    body_metal_pin -= cyl_z(x, y, CAM_Z - 0.01, D_BODY + 1, PIN_D / 2 + 0.05)
    body_metal_pin -= cyl_z(x, y, TF + 0.8, CAM_Z + 0.1, 0.8)

# ---------------- nắp sau ----------------
lid = outer ^ box(-1, -1, D_BODY, W + 1, H + 1, D + 1)
lid += cyl_z(BX, BY, BOSS_TIP, BOSS_Z - 1.0, BOSS_D / 2)                     # trụ: thụt vào trong + lồi ra sau
lid += cyl_z(BX, BY, BOSS_Z - 1.0, BOSS_Z, BOSS_D / 2, BOSS_D / 2 - 1.0)    # vát mép trụ
lid -= cyl_z(BX, BY, BOSS_Z - RECESS_DEPTH, BOSS_Z + 1, RECESS_D / 2)      # lõm Ø8 sâu 8
# gờ cắm khít vào miệng thân (thay 3 vít nắp); xẻ chỗ khe ra dây
c = LIP_CLR
lip = rbox(T + c, T + c, D_BODY - LIP_H, W - T - c, H - T - c, D_BODY + 5, RI - c) -       rbox(T + c + LIP_W, T + c + LIP_W, D_BODY - LIP_H - 1, W - T - c - LIP_W, H - T - c - LIP_W, D_BODY + 6,
           max(RI - c - LIP_W, 0.3))
lip = lip ^ box(-1, -1, D_BODY - LIP_H - 1, W + 1, H + 1, D_BODY + 0.5)
lip -= box(W - T - 12, -1, EXIT_Z0 - 1, W + 1, CABLE_Y + (CABLE_D + 0.4) / 2 + 1.0, D_BODY + 1)
for (x, y, sd) in locks:                               # gờ chừa chỗ trụ khóa
    r = LOCK_R if sd < 0 else LOCK_R_TOP
    lip -= cyl_z(x, y, D_BODY - LIP_H - 2, D_BODY + 0.4, r + 0.6) + box(
        x - r - 0.6, -1 if sd < 0 else y, D_BODY - LIP_H - 2, x + r + 0.6, y if sd < 0 else H + 1, D_BODY + 0.4)
lid += lip
for (x, y, _) in locks:                                # lỗ lọt vít + lõm đầu vít ở mặt ngoài nắp
    lid -= cyl_z(x, y, D_BODY - 1, D + 1, SCREW_CLR_R)
    lid -= cyl_z(x, y, D - 1.0, D + 1, SCREW_HEAD_R + 0.3)

for (x, y) in cam_posts:                             # lỗ trên 2 PCB cho cột đi qua + ống đệm (OD 5,5) giữa các tầng
    hole = cyl_z(x, y, CAM_Z - 1, D + 1, HOLE_PCB_R)
    parts["PCB camera"] -= hole
    parts["sync board (khoét góc)"] -= hole
parts["ống đệm (OD 5,5)"] = sum(
    (cyl_z(x, y, CAM_Z + PCB_T, D_BODY, TUBE_OD / 2) - cyl_z(x, y, CAM_Z, D_BODY + 1, TUBE_ID / 2) for (x, y) in cam_posts),
    Manifold())
parts["vít M2.5 khóa nắp (lõi, phần ren ăn vào nhựa)"] = sum((cyl_z(x, y, D_BODY - min(LOCK_TAP_DEPTH, D_BODY - lock_z[(x, y)] - 0.6) + 0.5, D, SCREW_TAP_R - 0.05) for (x, y, _) in locks), Manifold())

def vol(m):
    return m.volume() if hasattr(m, "volume") else m.get_volume()


def to_trimesh(m):
    mm = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.asarray(mm.vert_properties)[:, :3], faces=np.asarray(mm.tri_verts))
    t.merge_vertices()
    return t


if __name__ == "__main__":
    print(f"Hộp ngoài: {W:.1f} (rộng) x {H:.1f} (cao) x {D:.1f} (sâu) mm; mắt nhô {LENS_OUT} mm, trụ lồi sau "
          f"{BOSS_Z - D:.1f} mm (thụt vào trong {D_BODY - BOSS_TIP:.1f} mm); thân sâu {D_BODY:.1f}, nắp {LID_T}")
    print(f"PCB camera z={CAM_Z:.1f}; sync board z={SB_BOT:.1f}..{SB_TOP:.1f}; trục USB-C Pico z={USBP_Z:.1f}; trụ nylon {SPACER_USED:.1f} mm; "
          f"lỗ ra dây z={EXIT_Z0}..{D_BODY:.1f}")
    bad = False
    for name, pm in parts.items():
        for sname, solid in (("thân", body), ("nắp", lid)):
            v = vol(pm ^ solid)
            if v > 0.01:
                bad = True
                print(f"  VA CHẠM: {name} ↔ {sname}: {v:.2f} mm³")
    print("Không va chạm" if not bad else "CÓ va chạm")
    for (x, y, sd) in locks:
        zt = lock_z[(x, y)]
        print(f"  trụ khóa {'dưới' if sd < 0 else 'trên'} x={x:.1f}: dài {D_BODY - zt:.1f} mm (z {zt:.1f}..{D_BODY:.1f}), "
              f"lỗ taro sâu {min(LOCK_TAP_DEPTH, D_BODY - zt - 0.6):.1f} -> vít M2.5 dài tối đa "
              f"{LID_T + min(LOCK_TAP_DEPTH, D_BODY - zt - 0.6):.1f}")
    tb, tl = to_trimesh(body), to_trimesh(lid)
    print("watertight: thân", tb.is_watertight, "nắp", tl.is_watertight)
    tb.export(os.path.join(HERE, "enclosure_body.stl"))
    tl.export(os.path.join(HERE, "enclosure_lid.stl"))
    to_trimesh(body_metal_pin).export(os.path.join(HERE, "enclosure_body_cot_thep.stl"))
    if os.path.exists(os.path.join(HERE, "enclosure_bezel_x2.stl")):
        os.remove(os.path.join(HERE, "enclosure_bezel_x2.stl"))   # viền đã liền thân
    sp = 2 * RING_RO + 4   # khay 2 vòng bảo vệ mắt in rời (đứng, đáy xuống bàn)
    tr = to_trimesh(ring.translate((0, 0, 0)) + ring.translate((sp, 0, 0)))
    print(f"vòng bảo vệ mắt in rời: Ø{2 * RING_RI:.1f}/Ø{2 * RING_RO:.1f} cao {RING_H} (nhô hơn viền liền thân "
          f"{RING_H - BEZEL_H:.1f} mm), kín {tr.is_watertight}; kính nhô hơn vòng {LENS_OUT - RING_H:.1f} mm")
    tr.export(os.path.join(HERE, "vong_bao_ve_mat_x2.stl"))
    # vòng không được thò ra ngoài mặt trước phẳng (bo/vát cạnh)
    fr = box(ROUND, FB_CHAMFER, -RING_H - 1, W - ROUND, H - ROUND, 0.5)
    print("vòng nằm trong mặt trước phẳng:", vol(rings_asm - fr) < 0.01)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(14, 6))
    asm = trimesh.util.concatenate([tb, tl])
    views = [("Thân — nhìn từ sau (mở)", tb, (25, 160)), ("Nắp — mặt ngoài", tl, (25, 20)),
             ("Lắp ráp — nhìn từ trước", asm, (20, -60))]
    for i, (title, m, (el, az)) in enumerate(views):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d")
        tri = m.vertices[m.faces][:, :, [0, 2, 1]]
        n = m.face_normals[:, [0, 2, 1]]
        light = np.array([0.4, -0.7, 0.6]); light /= np.linalg.norm(light)
        shade = 0.35 + 0.65 * np.clip(n @ light, 0, 1)
        ax.add_collection3d(Poly3DCollection(tri, facecolors=np.outer(shade, [0.62, 0.72, 0.82]), edgecolor="none"))
        ax.set_xlim(0, W); ax.set_ylim(-4, BOSS_Z + 4); ax.set_zlim(0, H)
        ax.set_box_aspect((W, BOSS_Z + 8, H)); ax.view_init(el, az); ax.set_title(title); ax.axis("off")
    plt.tight_layout()
    plt.savefig(os.path.join(HERE, "enclosure_preview.png"), dpi=110)
    print("Đã lưu STL + preview")
