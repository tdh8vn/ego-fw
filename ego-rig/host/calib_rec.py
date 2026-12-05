"""Ghi phiên hiệu chỉnh (Kalibr) KÈM trang xem trực tiếp, để người cầm rig nhìn bảng có trong khung hình không.

  systemctl stop ego-recorder                         # camera chỉ mở được bởi 1 chương trình
  python3 calib_rec.py --duration 200 --out /root/calib/stereo
  -> mở http://<IP box>:8080 (điện thoại/PC cùng mạng) trong lúc ghi

Mọi tham số (trừ --port) chuyển nguyên cho recorder.py. Phơi sáng/gain đặt trước bằng v4l2-ctl (recorder không đổi).
"""
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_view  # noqa: E402
import recorder  # noqa: E402


def main():
    argv = sys.argv[1:]
    port = 8080
    if "--port" in argv:
        i = argv.index("--port")
        port = int(argv[i + 1])
        del argv[i:i + 2]
    out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.expanduser("~/recordings")

    def state():
        return {"state": "recording" if recorder.LIVE["stats"] else "starting", "out": out, "storage": "calib",
                "free_gb": None, "alert": {"level": "ok", "msg": ""}}

    threading.Thread(target=live_view.start, args=(port, state, print), daemon=True).start()
    sys.argv = [sys.argv[0]] + argv
    recorder.main()


if __name__ == "__main__":
    main()
