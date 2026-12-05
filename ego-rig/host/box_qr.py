#!/usr/bin/env python3
"""Sinh thẻ QR cho từng box: quét QR 1 -> điện thoại vào wifi riêng của box (hotspot luôn bật),
quét QR 2 -> mở trang xem camera + trạng thái ghi (http://10.42.0.1:8080/).

Box phải chạy ego-wifi-setup ở chế độ luôn bật (armbian/wifi-setup/install.sh --ap EgoRig-01).
iPhone thường tự bật trang xem ngay sau khi vào wifi (captive portal); Android hiện thông báo
"Đăng nhập vào mạng" (bấm vào), hoặc quét QR 2.

    python host/box_qr.py                         # EgoRig-01, EgoRig-02, mật khẩu mặc định egorig1234
    python host/box_qr.py EgoRig-01 EgoRig-03 --password <mật khẩu>   # mật khẩu trùng AP_PASSWORD trên box

Ra: deliverables/qr/<SSID>_the.png (thẻ in ~6×13 cm ở 300 dpi), <SSID>_wifi.png, <SSID>_xem.png.
Cần: pip install segno pillow
"""
import argparse
import os
import sys

import segno
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def wifi_payload(ssid, password):
    """Chuỗi QR wifi chuẩn (Android 10+ / iOS 11+ camera đều hiểu)."""
    esc = lambda s: "".join("\\" + c if c in '\\;,:"' else c for c in s)
    if password:
        return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(password)};;"
    return f"WIFI:T:nopass;S:{esc(ssid)};;"


def qr_image(data, scale):
    q = segno.make(data, error="m")
    import io
    buf = io.BytesIO()
    q.save(buf, kind="png", scale=scale, border=2)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def font(size, bold=False):
    for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        for d in (r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu", ""):
            try:
                return ImageFont.truetype(os.path.join(d, name), size)
            except OSError:
                pass
    return ImageFont.load_default()


def card(ssid, password, url, out_dir):
    wifi = wifi_payload(ssid, password)
    q1, q2 = qr_image(wifi, 14), qr_image(url, 14)
    q1.save(os.path.join(out_dir, f"{ssid}_wifi.png"))
    q2.save(os.path.join(out_dir, f"{ssid}_xem.png"))

    W, pad = 720, 40                      # 720 px ≈ 6 cm ở 300 dpi
    qs = W - 2 * pad - 120                # cỡ QR trên thẻ
    q1r, q2r = q1.resize((qs, qs), Image.NEAREST), q2.resize((qs, qs), Image.NEAREST)
    H = 2 * qs + 420
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f_title, f_step, f_small = font(64, True), font(34, True), font(26)

    def center(y, text, f, fill="black"):
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=fill)

    center(28, ssid, f_title)
    y = 120
    center(y, "Bước 1: quét để vào wifi", f_step)
    img.paste(q1r, ((W - qs) // 2, y + 50))
    y += 50 + qs + 8
    center(y, f"Wifi: {ssid}   ·   Mật khẩu: {password or '(không)'}", f_small, "#333")
    y += 60
    center(y, "Bước 2: quét để xem camera", f_step)
    img.paste(q2r, ((W - qs) // 2, y + 50))
    y += 50 + qs + 8
    center(y, url, f_small, "#333")
    center(y + 40, "iPhone thường tự mở trang ngay sau bước 1", f_small, "#666")
    d.rectangle([2, 2, W - 3, H - 3], outline="#999", width=3)   # đường cắt
    path = os.path.join(out_dir, f"{ssid}_the.png")
    img.save(path, dpi=(300, 300))
    return path, wifi


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ssid", nargs="*", default=["EgoRig-01", "EgoRig-02"])
    ap.add_argument("--password", default="egorig1234", help="AP_PASSWORD trong /etc/ego-wifi-setup.conf")
    ap.add_argument("--url", default="http://10.42.0.1:8080/", help="trang xem (AP_IP:PREVIEW_PORT)")
    ap.add_argument("--out", default=os.path.join(ROOT, "deliverables", "qr"))
    a = ap.parse_args()
    if a.password and not 8 <= len(a.password) <= 63:
        sys.exit("Mật khẩu WPA2 phải 8-63 ký tự")
    os.makedirs(a.out, exist_ok=True)
    for s in a.ssid:
        path, _ = card(s, a.password, a.url, a.out)
        print(f"{s}: {path}")


if __name__ == "__main__":
    main()
