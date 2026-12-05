#!/usr/bin/env python3
"""Sinh bảng AprilGrid (Kalibr) để in A4/A3 + file YAML target cho Kalibr.

Bố cục tương thích 100 % với `kalibr_create_target_pdf --type apriltag` (ethz-asl/kalibr):
  - họ tag36h11, viền đen 2 bit (Kalibr: blackBorder = 2), khoảng cách = tagSpacing * tagSize,
  - ô vuông đen ở 4 góc mỗi tag (symmCorners),
  - tag ID 0 ở GÓC DƯỚI-TRÁI, tăng sang phải, rồi lên hàng trên (ID = cols*y + x, trục y hướng lên),
  - mỗi tag in đúng chiều chuẩn: ô hàng i (từ trên), cột j là trắng khi bit (35 - 6i - j) của mã = 1.
Mã tag lấy từ OpenCV (DICT_APRILTAG_36h11) và được kiểm tra khớp mã của Kalibr (ID 0..2) khi chạy.

Chạy:  PYTHONIOENCODING=utf-8 python host/gen_aprilgrid.py      -> calib/aprilgrid_{A4,A3}.pdf/.yaml
       thêm --check để render PDF và dò lại tag bằng OpenCV.
"""
import argparse
import os

import cv2
import fitz  # PyMuPDF
import numpy as np

MM = 72.0 / 25.4  # point / mm

# Mã tag36h11 ID 0..2 trong kalibr_create_target_pdf (AprilTagCodes.t36h11) — dùng để kiểm tra chiều tag.
KALIBR_T36H11_HEAD = [0xd5d628584, 0xd97f18b49, 0xdd280910e]

# (tên, khổ giấy mm (ngang, dọc) — đặt NẰM NGANG, cột, hàng, cạnh tag mm, tagSpacing)
TARGETS = [
    ("A4", (297.0, 210.0), 6, 4, 32.0, 0.3),
    ("A3", (420.0, 297.0), 6, 4, 46.0, 0.3),
]


def _opencv_bits(tag_id, dic):
    """Ma trận 6x6 (1 = trắng) của tag theo OpenCV, viền 1 bit bỏ đi."""
    img = cv2.aruco.generateImageMarker(dic, tag_id, 8 * 10, borderBits=1)
    cells = img.reshape(8, 10, 8, 10).mean(axis=(1, 3))
    return (cells[1:7, 1:7] > 127).astype(np.uint8)


def _code_msb_first(bits):
    code = 0
    for v in bits.flatten():
        code = (code << 1) | int(v)
    return code


def tag_bits_factory():
    """Trả hàm id -> ma trận 6x6 (1 = trắng, hàng 0 ở trên) đúng chiều Kalibr in ra."""
    dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    # Tìm phép xoay/lật biến ảnh OpenCV thành ảnh Kalibr (đọc MSB trước, hàng từ trên xuống).
    transforms = []
    for flip in (False, True):
        for k in range(4):
            transforms.append((flip, k))
    for flip, k in transforms:
        def tf(b, flip=flip, k=k):
            b = np.fliplr(b) if flip else b
            return np.rot90(b, k)
        if all(_code_msb_first(tf(_opencv_bits(i, dic))) == c for i, c in enumerate(KALIBR_T36H11_HEAD)):
            return lambda i: tf(_opencv_bits(i, dic)), (flip, k)
    raise SystemExit("Không khớp được mã tag36h11 của OpenCV với Kalibr — dừng.")


def draw_target(name, page_mm, cols, rows, s_mm, spacing, bits_of, outdir):
    W, H = page_mm
    sp = spacing * s_mm
    grid_w = cols * s_mm + (cols + 1) * sp  # kể cả ô vuông góc ở mép
    grid_h = rows * s_mm + (rows + 1) * sp
    x0 = (W - grid_w) / 2 + sp            # góc dưới-trái của tag 0 (hệ mm, y hướng LÊN)
    y0 = (H - grid_h) / 2 + sp
    bit = s_mm / 10.0                     # 6 bit dữ liệu + 2x2 bit viền

    doc = fitz.open()
    page = doc.new_page(width=W * MM, height=H * MM)
    shape = page.new_shape()

    def rect(x, y, w, h):  # (x, y) = góc dưới-trái, mm, y hướng lên -> tọa độ PDF (y hướng xuống)
        shape.draw_rect(fitz.Rect(x * MM, (H - y - h) * MM, (x + w) * MM, (H - y) * MM))

    for ty in range(rows):
        for tx in range(cols):
            tid = cols * ty + tx
            px = x0 + tx * (s_mm + sp)
            py = y0 + ty * (s_mm + sp)
            b = bits_of(tid)
            # viền đen 2 bit
            rect(px, py, s_mm, 2 * bit)
            rect(px, py + s_mm - 2 * bit, s_mm, 2 * bit)
            rect(px, py, 2 * bit, s_mm)
            rect(px + s_mm - 2 * bit, py, 2 * bit, s_mm)
            for i in range(6):
                for j in range(6):
                    if not b[i, j]:  # 0 = đen
                        rect(px + (2 + j) * bit, py + (7 - i) * bit, bit, bit)
            # ô vuông góc (symmCorners)
            for cx, cy in ((px - sp, py - sp), (px + s_mm, py - sp), (px + s_mm, py + s_mm), (px - sp, py + s_mm)):
                rect(cx, cy, sp, sp)
    shape.finish(color=None, fill=(0, 0, 0), width=0)

    # Thước 100 mm để kiểm tra tỉ lệ in (ở lề dưới, cách lưới).
    ruler_y = (H - grid_h) / 2 - 8.0
    rx = (W - grid_w) / 2
    shape.draw_rect(fitz.Rect(rx * MM, (H - ruler_y - 1.0) * MM, (rx + 100) * MM, (H - ruler_y) * MM))
    for k in range(0, 11):
        t = 2.5 if k % 5 == 0 else 1.5
        x = rx + 10 * k
        shape.draw_line(fitz.Point(x * MM, (H - ruler_y) * MM), fitz.Point(x * MM, (H - ruler_y + t) * MM))
    shape.finish(color=(0, 0, 0), fill=(0, 0, 0), width=0.3)
    shape.commit()

    lines = [f"EGO-RIG AprilGrid {name}: tag36h11 {cols}x{rows}, tagSize = {s_mm:.0f} mm, tagSpacing = {spacing}",
             "In 100 % (Actual size), KHONG 'Fit to page'. Thuoc ben trai = 100 mm.",
             "Do lai canh tag sau khi in, sai thi sua tagSize trong YAML. Dan phang len tam cung."]
    for k, t in enumerate(lines):
        page.insert_text(fitz.Point((rx + 108) * MM, (H - ruler_y + 2.0 - 3.0 * (2 - k)) * MM), t,
                         fontsize=6.5, color=(0.3, 0.3, 0.3))
    page.insert_text(fitz.Point(rx * MM, (H - ruler_y + 5.5) * MM), "0", fontsize=6, color=(0.3, 0.3, 0.3))
    page.insert_text(fitz.Point((rx + 92) * MM, (H - ruler_y + 5.5) * MM), "100 mm", fontsize=6, color=(0.3, 0.3, 0.3))

    pdf = os.path.join(outdir, f"aprilgrid_{name}.pdf")
    doc.save(pdf)
    yml = os.path.join(outdir, f"aprilgrid_{name}.yaml")
    with open(yml, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# AprilGrid {name} — sinh bởi host/gen_aprilgrid.py. Đo lại cạnh tag (ô đen ngoài cùng) sau khi in\n"
                f"# và sửa tagSize nếu lệch (đơn vị mét). tagSpacing là TỈ LỆ (khoảng cách / cạnh tag).\n"
                f"target_type: 'aprilgrid'\n"
                f"tagCols: {cols}\n"
                f"tagRows: {rows}\n"
                f"tagSize: {s_mm / 1000:.4f}\n"
                f"tagSpacing: {spacing}\n")
    return pdf, (x0, y0, s_mm, sp, H)


def check(pdf, cols, rows, geom):
    """Render PDF và dò tag bằng OpenCV: đủ ID, ID 0 dưới-trái, tăng sang phải rồi lên trên."""
    x0, y0, s, sp, H = geom
    dpi = 150
    pix = fitz.open(pdf)[0].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    prm = cv2.aruco.DetectorParameters()
    prm.markerBorderBits = 2
    corners, ids, _ = cv2.aruco.ArucoDetector(dic, prm).detectMarkers(img)
    ids = [] if ids is None else ids.flatten().tolist()
    px_mm = dpi / 25.4
    bad = []
    for c, i in zip(corners, ids):
        cx, cy = c[0].mean(axis=0) / px_mm          # mm, y hướng xuống
        ex = x0 + (i % cols) * (s + sp) + s / 2
        ey = H - (y0 + (i // cols) * (s + sp) + s / 2)
        # Tag Kalibr = tag OpenCV xoay 180° (xem tag_bits_factory) -> góc 0 của OpenCV phải nằm DƯỚI-PHẢI trên giấy.
        c0 = c[0][0] / px_mm
        if abs(cx - ex) > 1 or abs(cy - ey) > 1 or c0[0] < cx or c0[1] < cy:
            bad.append(i)
    ok = sorted(ids) == list(range(cols * rows)) and not bad
    if bad:
        print('   ', [(i, (c[0].mean(axis=0) / px_mm).round(1).tolist()) for c, i in zip(corners, ids)][:4])
    print(f"  kiểm tra {os.path.basename(pdf)}: dò được {len(ids)}/{cols * rows} tag, sai vị trí/chiều: {bad} "
          f"-> {'OK' if ok else 'LỖI'}")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "calib"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    bits_of, tf = tag_bits_factory()
    print(f"Phép biến đổi OpenCV -> Kalibr: lật={tf[0]}, xoay90 x{tf[1]} (khớp mã ID 0..2)")
    ok = True
    for name, page, cols, rows, s, spc in TARGETS:
        pdf, geom = draw_target(name, page, cols, rows, s, spc, bits_of, a.out)
        print(f"{pdf}: {cols}x{rows} tag {s} mm, spacing {spc}")
        if a.check:
            ok &= check(pdf, cols, rows, geom)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
