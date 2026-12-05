"""Ngắm camera vào LED GP25 của Pico trước khi chạy sync_test.py (Pico chạy fw_sync_test).

LED bật/tắt mỗi 0,5 s (bật = sáng suốt khung). Cửa sổ hiện ảnh trực tiếp và khoanh tròn điểm thay đổi
mạnh nhất giữa lúc bật và tắt ở từng mắt. Ngắm tới khi cả hai vòng tròn nằm đúng trên LED, rồi bấm q.
Chạy:  python aim_led.py [COM4] [cam]
"""
import sys
import time

import cv2
import numpy as np
import serial

port = sys.argv[1] if len(sys.argv) > 1 else "COM4"
cam = int(sys.argv[2]) if len(sys.argv) > 2 else 0
s = serial.Serial(port, 115200, timeout=0.05)
c = cv2.VideoCapture(cam, cv2.CAP_DSHOW)
c.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
c.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
c.set(cv2.CAP_PROP_FPS, 30)
c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
s.write(b"x\nw10000\np20\nm0\n")
on, last_on, last_off, t0 = False, None, None, time.time()
t_end = time.time() + 180
while time.time() < t_end:
    if time.time() - t0 > 0.5:
        on = not on
        t0 = time.time()
        s.write(b"g\n" if on else b"x\n")
    ok, f = c.read()
    if not ok:
        continue
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.int16)
    if time.time() - t0 > 0.2:          # bỏ khung chuyển tiếp
        if on:
            last_on = g
        else:
            last_off = g
    view = f.copy()
    if last_on is not None and last_off is not None:
        d = cv2.GaussianBlur(np.clip(last_on - last_off, 0, 255).astype(np.uint8), (7, 7), 0)
        for x0 in (0, 640):
            sub = d[:, x0:x0 + 640]
            y, x = np.unravel_index(np.argmax(sub), sub.shape)
            col = (0, 255, 0) if sub[y, x] > 40 else (0, 0, 255)
            cv2.circle(view, (x + x0, y), 18, col, 2)
            cv2.putText(view, f"{sub[y, x]}", (x + x0 + 20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    cv2.putText(view, "LED " + ("BAT" if on else "TAT") + "  - vong xanh la = thay LED, do = chua thay. q de thoat",
                (10, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.imshow("Ngam LED", view)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
s.write(b"x\nw300\np250\n")
c.release()
cv2.destroyAllWindows()
