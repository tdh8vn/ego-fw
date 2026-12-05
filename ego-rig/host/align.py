"""GĐ5 — ghép khung camera ↔ xung STROBE, quy mọi thời gian về đồng hồ Pico.

  python align.py <thư_mục_phiên>            -> frames_aligned.csv, clock.json, align_report.txt
  python align.py <phiên> --frame-lag 1      độ trễ camera→host thêm N khung (mặc định: 1 nếu phiên ghi bằng
                                             DirectShow trên PC [meta.json camera.backend = dshow], 0 nếu v4l2/box)

Đầu vào (từ recorder.py): frames.csv, strobe.csv, status.csv.
Cách làm:
 1. Đồng hồ Pico → host (CLOCK_MONOTONIC): hồi quy tuyến tính trên cận dưới của (host_rx − t_pico) của gói
    STROBE/STATUS (gói đến sớm nhất ≈ độ trễ USB nhỏ nhất), lặp loại điểm trễ.
 2. Lọc STROBE giả (nhiễu khi chân thả nổi): độ rộng xung hoặc chu kỳ lệch xa trung vị.
 3. Mỗi khung có v4l2_ts (host). Tìm độ lệch hằng d = v4l2_ts − strobe_mid(host) (trung vị), rồi ghép mỗi khung
    với STROBE có |v4l2_ts − d − strobe_mid| nhỏ nhất, chỉ nhận nếu < 1/3 chu kỳ khung; bảo đảm 1-1, tăng dần.
Đầu ra frames_aligned.csv (thời gian µs theo đồng hồ Pico — cùng đồng hồ với IMU):
  idx, v4l2_seq, strobe_seq, t_start_us, t_mid_us, t_end_us, exposure_us, residual_us, offset, size
  (strobe_seq = -1 nếu không ghép được; khi đó t_mid_us ước lượng từ v4l2_ts)
"""
import csv
import json
import os
import sys

import numpy as np


def ensure_decoded(sdir):
    """Đoạn ghi với giải mã hoãn (box không giải mã lúc ghi, 2026-12-05): giải mã pico.bin trước khi dùng."""
    if os.path.exists(os.path.join(sdir, "strobe.csv")):
        return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import recorder  # noqa: E402  (cần pyserial)
    r = recorder.ensure_decoded(sdir)
    if r:
        print(f"Đã giải mã pico.bin: {r}")


def load(path):
    with open(path) as f:
        r = csv.reader(f)
        head = next(r)
        rows = [[int(x) for x in row] for row in r if row]
    return head, np.array(rows, dtype=np.int64).reshape(-1, len(head))


def fit_clock(t_pico, host, win_us=1_000_000):
    """host ≈ a*t_pico + b theo cận dưới: mỗi cửa sổ 1 s lấy gói có (host − t_pico) nhỏ nhất (độ trễ USB/đọc
    serial nhỏ nhất), hồi quy tuyến tính qua các điểm đó, lặp bỏ điểm nằm trên đường quá xa."""
    o = np.argsort(t_pico)
    t_pico, host = t_pico[o], host[o]
    lag = host - t_pico
    win = ((t_pico - t_pico[0]) // win_us).astype(int)
    idx = [np.flatnonzero(win == k)[np.argmin(lag[win == k])] for k in np.unique(win)]
    tp, hp = t_pico[idx], host[idx]
    a, b = np.polyfit(tp, hp, 1)
    for _ in range(3):
        r = hp - (a * tp + b)
        m = r <= np.percentile(r, 70)
        if m.sum() >= 3:
            a, b = np.polyfit(tp[m], hp[m], 1)
    res = host - (a * t_pico + b)
    return a, b, res


def filter_strobes(st):
    w = st[:, 2] - st[:, 1]
    wm = np.median(w)
    keep = (w > 0.5 * wm) & (w < 1.5 * wm + 200)
    s = st[keep]
    per = np.median(np.diff(s[:, 1]))
    good = np.ones(len(s), bool)
    d = np.diff(s[:, 1])
    bad = d < 0.6 * per                      # xung đến quá sớm sau xung trước → giả
    good[1:][bad] = False
    return s[good], per, int(len(st) - good.sum() - (~keep).sum() + (~keep).sum())


def default_frame_lag(sdir):
    """DirectShow (PC, wincap.py) giao khung trễ hơn 1 khung: Kalibr đo timeshift −31,7 ms với lag 0 (2026-12-05,
    bộ 2, phiên calib/cam2/data/imu/20261205_110643) -> lag 1. v4l2 trên box: lag 0."""
    try:
        cam = json.load(open(os.path.join(sdir, "meta.json"), encoding="utf-8")).get("camera") or {}
    except (OSError, ValueError):
        return 0
    return 1 if cam.get("backend") == "dshow" else 0


def main(sdir, frame_lag=None):
    ensure_decoded(sdir)
    if frame_lag is None:
        frame_lag = default_frame_lag(sdir)
    _, fr = load(os.path.join(sdir, "frames.csv"))          # idx seq ts host off size
    _, st = load(os.path.join(sdir, "strobe.csv"))          # seq rise fall mid host_rx
    pts_t, pts_h = [st[:, 2]], [st[:, 4]]
    sp = os.path.join(sdir, "status.csv")
    if os.path.exists(sp):
        _, ss = load(sp)
        if len(ss):
            pts_t.append(ss[:, 0]); pts_h.append(ss[:, 6])
    a, b, res = fit_clock(np.concatenate(pts_t).astype(float), np.concatenate(pts_h).astype(float))
    p2h = lambda t: a * t + b                                # noqa: E731
    h2p = lambda h: (h - b) / a                              # noqa: E731

    s, period, n_fake = filter_strobes(st)
    mid_h = p2h(s[:, 3].astype(float))
    ts = fr[:, 2].astype(float)

    j0 = np.clip(np.searchsorted(mid_h, ts), 1, len(mid_h) - 1)
    near = np.where(np.abs(ts - mid_h[j0 - 1]) < np.abs(ts - mid_h[j0]), j0 - 1, j0)
    d = np.median(ts - mid_h[near])                          # độ lệch hằng v4l2_ts − mid
    # (2026-12-05) d mơ hồ ±1 chu kỳ: "STROBE gần nhất" có thể là xung của khung SAU (d ≈ −14 ms thay vì +19 ms).
    # Khung không thể tới host trước giữa phơi sáng của chính nó -> d phải dương: đưa về (0, period].
    # Phiên lỗi cũ: Kalibr đo timeshift_cam_imu ≈ −31,7 ms (≈ −1 khung) -> sau sửa ≈ +1,6 ms.
    d_raw = d
    d = d % period + frame_lag * period
    if d < 0.1 * period or d > 0.9 * period:
        print(f"CẢNH BÁO: v4l2_ts − mid = {d / 1e3:.2f} ms sát ranh giới chu kỳ — ghép khung có thể lệch 1 xung")
    pred = ts - d
    j0 = np.clip(np.searchsorted(mid_h, pred), 1, len(mid_h) - 1)
    near = np.where(np.abs(pred - mid_h[j0 - 1]) < np.abs(pred - mid_h[j0]), j0 - 1, j0)
    resid = pred - mid_h[near]
    ok = np.abs(resid) < period / 3
    used, last = set(), -1
    for i in range(len(fr)):                                 # 1-1 và tăng dần
        if ok[i] and (near[i] in used or near[i] <= last):
            ok[i] = False
        if ok[i]:
            used.add(near[i]); last = near[i]

    # Tinh chỉnh: hồi quy v4l2_ts (host) theo t_mid (Pico) của các khung đã ghép — chính xác hơn gói serial
    # (σ ~0,4 ms trên mọi khung). Dùng để ước lượng t_mid cho khung không ghép được.
    mi = np.flatnonzero(ok)
    a2, b2 = np.polyfit(s[near[mi], 3].astype(float), ts[mi], 1) if len(mi) > 10 else (a, b + d)
    h2p = lambda h: (h - b2) / a2                            # noqa: E731
    pred = ts
    out = os.path.join(sdir, "frames_aligned.csv")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["idx", "v4l2_seq", "strobe_seq", "t_start_us", "t_mid_us", "t_end_us", "exposure_us",
                    "residual_us", "offset", "size"])
        for i in range(len(fr)):
            if ok[i]:
                k = near[i]
                w.writerow([fr[i, 0], fr[i, 1], s[k, 0], s[k, 1], s[k, 3], s[k, 2], s[k, 2] - s[k, 1],
                            round(resid[i] / a), fr[i, 4], fr[i, 5]])
            else:
                tm = int(round(h2p(pred[i])))
                w.writerow([fr[i, 0], fr[i, 1], -1, "", tm, "", "", "", fr[i, 4], fr[i, 5]])
    clock = {"host_us = a * pico_us + b": {"a": a, "b": b}, "drift_ppm": (a - 1) * 1e6,
             "v4l2_ts_us = a2 * strobe_mid_us + b2": {"a2": a2, "b2": b2}, "drift_ppm_from_frames": (a2 - 1) * 1e6,
             "usb_latency_floor_us_p50": float(np.percentile(res, 50)),
             "v4l2_ts_minus_strobe_mid_us": float(d), "frame_lag": frame_lag, "frame_period_us": float(period)}
    with open(os.path.join(sdir, "clock.json"), "w") as f:
        json.dump(clock, f, indent=2)
    r = resid[ok]
    gaps = np.diff(s[[near[i] for i in range(len(fr)) if ok[i]], 0])
    rep = [
        f"Phiên: {sdir}",
        f"Khung: {len(fr)}, STROBE: {len(st)} (bỏ {len(st) - len(s)} xung giả/nhiễu), chu kỳ {period:.1f} µs",
        f"Đồng hồ Pico→host: trôi {(a2 - 1) * 1e6:.2f} ppm (theo khung camera), {(a - 1) * 1e6:.2f} ppm (theo gói serial); "
        f"độ trễ gói trung vị trên cận dưới {np.percentile(res, 50):.0f} µs",
        f"Ghép: {ok.sum()}/{len(fr)} khung ({100 * ok.mean():.2f} %), "
        f"v4l2_ts − mid = {d / 1e3:.2f} ms (thô {d_raw / 1e3:.2f}, frame_lag {frame_lag}), phần dư σ {r.std():.0f} µs, max |{np.abs(r).max():.0f}| µs",
        f"STROBE ghép liên tiếp: {int((gaps == 1).sum())}/{len(gaps)} cặp; nhảy cóc: {int((gaps > 1).sum())}",
        f"Khung không ghép: {int((~ok).sum())} (t_mid ước lượng từ v4l2_ts)",
        f"Phơi sáng: TB {np.mean(s[:, 2] - s[:, 1]) / 1e3:.2f} ms",
    ]
    with open(os.path.join(sdir, "align_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(rep) + "\n")
    print("\n".join(rep))
    return ok.mean()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("session", nargs="?", default=".")
    ap.add_argument("--frame-lag", type=int, default=None)
    a = ap.parse_args()
    main(a.session, a.frame_lag)
