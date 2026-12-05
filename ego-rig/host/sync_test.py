"""Test đồng bộ camera <-> Pico bằng LED onboard (dùng với firmware/fw_sync_test).

Camera chĩa vào LED GP25 của Pico (10–30 cm, LED nằm trong khung hình cả hai mắt).
Pico nháy LED trễ d µs sau cạnh lên STROBE, d quét dần. Script:
  1. ghi khung (xám, thu nhỏ 1/2) + thời điểm host nhận, song song đọc dòng S/L từ Pico;
  2. tự tìm vùng LED ở mắt trái và mắt phải (điểm nhấp nháy mạnh nhất);
  3. tính cho mỗi xung STROBE j: LED có chồng lên cửa sổ phơi sáng [rise_j, fall_j] không (dự đoán);
  4. tìm độ lệch chỉ số khung <-> STROBE cho tương quan dự đoán/đo lớn nhất, báo độ khớp;
  5. in độ sáng theo (thời điểm LED - cạnh lên STROBE) để thấy cửa sổ phơi sáng thật.

Chạy:  python sync_test.py [--port COM4] [--cam 0] [--sec 40] [--fps 30] [--exposure -5]
"""
import argparse
import csv
import threading
import time

import cv2
import numpy as np
import serial


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM4")
    ap.add_argument("--cam", type=int, default=0)
    ap.add_argument("--sec", type=float, default=40)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--exposure", type=float, default=None, help="DirectShow exposure (log2), bỏ trống = auto")
    ap.add_argument("--led-w", type=int, default=300)
    ap.add_argument("--step", type=int, default=250)
    ap.add_argument("--max", type=int, default=None, help="trễ LED tối đa µs (mặc định 1,3 chu kỳ khung)")
    ap.add_argument("--csv", default="sync_test.csv")
    return ap.parse_args()


class SerialReader(threading.Thread):
    def __init__(self, s):
        super().__init__(daemon=True)
        self.s, self.stop, self.S, self.L, self.notes = s, False, {}, [], []

    def run(self):
        buf = b""
        while not self.stop:
            buf += self.s.read(4096)
            t_host = time.perf_counter()
            *lines, buf = buf.split(b"\n")
            for ln in lines:
                p = ln.decode(errors="replace").strip().split(",")
                try:
                    if p[0] == "S":
                        self.S[int(p[1])] = (int(p[2]), int(p[3]), t_host)
                    elif p[0] == "L":
                        self.L.append((int(p[1]), int(p[2]), int(p[3]), int(p[4])))
                    elif p[0].startswith("#"):
                        self.notes.append(",".join(p))
                except (ValueError, IndexError):
                    pass


def find_led(stack, x0, x1):
    """Điểm có biên độ nhấp nháy lớn nhất trong cột [x0, x1)."""
    sub = stack[:, :, x0:x1].astype(np.int16)
    amp = np.percentile(sub, 99, axis=0) - np.median(sub, axis=0)
    amp = cv2.GaussianBlur(amp.astype(np.float32), (5, 5), 0)
    cv2.imwrite(f"sync_amp_{x0}.png", cv2.normalize(amp, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8))
    y, x = np.unravel_index(np.argmax(amp), amp.shape)
    return int(y), int(x) + x0, float(amp[y, x - 0])


def roi_series(stack, y, x, r=3):
    h, w = stack.shape[1:]
    return stack[:, max(0, y - r):min(h, y + r + 1), max(0, x - r):min(w, x + r + 1)].reshape(len(stack), -1).mean(1)


def main():
    a = parse_args()
    s = serial.Serial(a.port, 115200, timeout=0.05)
    period = 1e6 / a.fps
    mx = a.max if a.max is not None else int(1.3 * period)
    s.write(f"x\nw{a.led_w}\np{a.step}\nm{mx}\nr\n".encode())
    time.sleep(0.3)
    s.reset_input_buffer()

    cap = cv2.VideoCapture(a.cam, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise SystemExit("Không mở được camera")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, a.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, a.height)
    cap.set(cv2.CAP_PROP_FPS, a.fps)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    if a.exposure is not None:
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        cap.set(cv2.CAP_PROP_EXPOSURE, a.exposure)

    for _ in range(int(a.fps * 1.5)):   # bỏ khung đầu cho camera ổn định
        cap.read()
    sr = SerialReader(s)
    sr.start()
    s.write(b"r\ng\n")
    frames, t_frames = [], []
    t_end = time.perf_counter() + a.sec
    print(f"Đang ghi {a.sec:.0f} s ... (LED rộng {a.led_w} µs, bước {a.step} µs, tối đa {mx} µs)")
    while time.perf_counter() < t_end:
        ok, f = cap.read()
        if not ok:
            continue
        t_frames.append(time.perf_counter())
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        frames.append(cv2.resize(g, (g.shape[1] // 2, g.shape[0] // 2), interpolation=cv2.INTER_AREA))
    s.write(b"x\n")
    time.sleep(0.3)
    sr.stop = True
    if a.exposure is not None:
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
    cap.release()

    stack = np.stack(frames)
    t_frames = np.array(t_frames)
    n = len(stack)
    dt = np.diff(t_frames)
    print(f"\nKhung: {n}, fps host {(n - 1) / (t_frames[-1] - t_frames[0]):.2f}, "
          f"khoảng cách > 1,5 chu kỳ: {(dt > 1.5 / a.fps).sum()} lần (nghi rớt khung)")

    ks = sorted(sr.S)
    if not ks:
        raise SystemExit("Không nhận được xung STROBE nào từ Pico")
    # lọc xung lỗi (tiếp xúc chập chờn / nhiễu): độ rộng quá ngắn hoặc đến quá sớm sau xung trước
    w_med = np.median([sr.S[k][1] - sr.S[k][0] for k in ks])
    good, last = [], None
    for k in ks:
        r_, f_ = sr.S[k][0], sr.S[k][1]
        if f_ - r_ < 0.5 * w_med or (last is not None and r_ - last < 0.6 * period):
            continue
        good.append(k)
        last = r_
    if len(good) < len(ks):
        print(f"Bỏ {len(ks) - len(good)} xung STROBE lỗi (rộng < 50 % trung vị hoặc chu kỳ < 60 %) "
              f"-> kiểm tra dây STROBE/GND nếu con số này lớn")
    ks = good
    k0, k1 = ks[0], ks[-1]
    rise = np.array([sr.S[k][0] for k in ks], dtype=np.int64)
    fall = np.array([sr.S[k][1] for k in ks], dtype=np.int64)
    expo = fall - rise
    per = np.diff(rise)
    print(f"STROBE: {len(ks)} xung (k {k0}..{k1}, thiếu {k1 - k0 + 1 - len(ks)}), "
          f"chu kỳ TB {per.mean():.1f} µs (σ {per.std():.1f}), phơi sáng TB {expo.mean():.1f} µs "
          f"(min {expo.min()}, max {expo.max()})")
    print(f"LED: {len(sr.L)} xung; ghi chú Pico: {sr.notes[-3:]}")

    # LED ở mắt trái / phải
    W2 = stack.shape[2]
    yl, xl, al = find_led(stack, 0, W2 // 2)
    yr, xr, ar = find_led(stack, W2 // 2, W2)
    print(f"LED mắt trái ở ({2 * xl},{2 * yl}) biên độ {al:.0f}; mắt phải ở ({2 * xr},{2 * yr}) biên độ {ar:.0f}")
    bl = roi_series(stack, yl, xl)
    br = roi_series(stack, yr, xr)

    # dự đoán: LED chồng lên cửa sổ phơi sáng của STROBE thứ idx
    led = np.array([(on, off, d, k) for (k, d, on, off) in sr.L], dtype=np.int64)
    pred = np.zeros(len(ks))
    for i in range(len(ks)):
        if len(led):
            ov = np.minimum(led[:, 1], fall[i]) - np.maximum(led[:, 0], rise[i])
            pred[i] = np.clip(ov, 0, None).sum()

    def best_offset(b):
        bz = (b - b.mean()) / (b.std() + 1e-9)
        best = (-2, 0, 0)
        # chu kỳ quét LED dài ~ (max/step) khung nên tương quan lặp lại -> chỉ tìm gần 0
        for off in range(-30, 31):           # khung i <-> strobe i + off
            i0 = max(0, -off)
            i1 = min(n, len(ks) - off)
            if i1 - i0 < 50:
                continue
            p = pred[i0 + off:i1 + off]
            if p.std() == 0:
                continue
            c = np.corrcoef(bz[i0:i1], p)[0, 1]
            if c > best[0]:
                best = (c, off, i1 - i0)
        return best

    for name, b in (("trái", bl), ("phải", br)):
        c, off, m = best_offset(b)
        print(f"\nMắt {name}: tương quan tốt nhất {c:.3f} khi khung i <-> STROBE i{off:+d} ({m} cặp)")
        i0 = max(0, -off)
        i1 = min(n, len(ks) - off)
        p = pred[i0 + off:i1 + off] > 0
        bb = b[i0:i1]
        thr = (np.percentile(bb, 5) + np.percentile(bb, 99)) / 2
        o = bb > thr
        print(f"   ngưỡng sáng {thr:.1f}: dự đoán sáng & thấy sáng {np.sum(p & o)}, dự đoán sáng & tối {np.sum(p & ~o)}, "
              f"dự đoán tối & thấy sáng {np.sum(~p & o)}, dự đoán tối & tối {np.sum(~p & ~o)}")
        if name == "trái":
            best_left = (off, i0, i1)

    # độ sáng theo thời điểm LED so với cạnh lên STROBE của chính khung đó
    off, i0, i1 = best_left
    rel = {}
    for (k, d, on, off_t) in sr.L:
        j = ks.index(k) if k in sr.S else None
        if j is None:
            continue
        for jj in (j, j + 1):                  # LED có thể rơi vào khung kế tiếp
            fi = jj - off
            if 0 <= fi < n and jj < len(ks):
                rel.setdefault(int((on - rise[jj]) // 500) * 500, []).append(bl[fi])
    print("\nĐộ sáng LED (mắt trái) theo t_LED_on − t_rise của khung (bước 0,5 ms):")
    base = np.percentile(bl, 20)
    for key in sorted(rel):
        if -3000 <= key <= expo.mean() + 3000:
            v = np.mean(rel[key]) - base
            print(f"   {key / 1000:7.1f} ms  {v:6.1f}  {'#' * int(max(0, v) / 2)}")
    print(f"   (phơi sáng đo bằng STROBE: 0 .. {expo.mean() / 1000:.2f} ms)")

    # độ trễ host: khung đến host bao lâu sau khi kết thúc phơi sáng
    b0 = np.median([t_host - f_us / 1e6 for (_, f_us, t_host) in sr.S.values()]) - 0.0005
    lat = [t_frames[i] - (fall[i + off] / 1e6 + b0) for i in range(i0, i1)]
    print(f"\nĐộ trễ ước lượng từ cuối phơi sáng tới lúc host nhận khung: TB {1000 * np.mean(lat):.1f} ms, "
          f"σ {1000 * np.std(lat):.1f} ms (độ chính xác ±1 ms do ước lượng lệch đồng hồ qua USB)")

    np.savez("sync_test_raw.npz", t_frames=t_frames, bl=bl, br=br, ks=np.array(ks), rise=rise, fall=fall,
             led=led, roi=np.array([yl, xl, yr, xr]), mean_img=stack.mean(0).astype(np.uint8))
    with open(a.csv, "w", newline="") as fcsv:
        w = csv.writer(fcsv)
        w.writerow(["frame", "t_host", "bright_left", "bright_right", "strobe_k", "t_rise_us", "t_fall_us", "led_overlap_us"])
        for i in range(n):
            j = i + off
            row = [i, f"{t_frames[i]:.6f}", f"{bl[i]:.2f}", f"{br[i]:.2f}"]
            row += [ks[j], rise[j], fall[j], int(pred[j])] if 0 <= j < len(ks) else ["", "", "", ""]
            w.writerow(row)
    print(f"Đã lưu {a.csv}")


if __name__ == "__main__":
    main()
