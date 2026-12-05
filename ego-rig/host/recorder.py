"""GĐ4 — recorder chạy trên TV box: ghi khung MJPEG thô của camera + toàn bộ gói của Pico (fw_main).

  python3 recorder.py                         # ghi tới khi Ctrl-C
  python3 recorder.py --duration 60 --size 1280x480 --fps 30
  python3 recorder.py --video /dev/egocam --pico /dev/ttyACM0 --out ~/recordings

  python3 recorder.py --segment 600           # chia đoạn 10 phút NỐI LIỀN: <phiên>/seg000, seg001, ...

  PC Windows (camera + Pico cắm thẳng PC, xem wincap.py):
  python recorder.py --video 0 --pico COM10 --exposure -9 --duration 60 --out ../calib/data

Mỗi phiên (hoặc mỗi đoạn) là 1 thư mục:
  video.mjpeg      các khung JPEG nối liền (không giải mã, không nén lại)
  frames.csv       idx, v4l2_seq, v4l2_ts_us, host_us, offset, size      (thời gian: CLOCK_MONOTONIC, µs)
  pico.bin         byte thô từ Pico (gói nhị phân, xem docs/protocol.md)
  pico_reads.csv   host_us, byte_offset, n   (mỗi lần đọc serial → ánh xạ đồng hồ Pico ↔ host)
  strobe.csv, imu.csv, status.csv, pico_log.txt   giải mã SAU, khi cần (align.py/export_kalibr.py tự gọi
                   ensure_decoded; hoặc recorder.py --recover <đoạn>). Không giải mã trên box lúc ghi (2026-12-05).
  meta.json        tham số, định dạng thật của camera, HELLO của Pico, thống kê, "calib" (hiệu chỉnh đã gắn)
  calib/           hiệu chỉnh Kalibr của bộ rig theo board_id Pico (chép từ CALIB_DIR/<board_id>/, xem calib/boards.txt)
Chia đoạn: camera không đóng -> khung cuối đoạn trước và khung đầu đoạn sau liền nhau (không mất/không trùng khung).
Dữ liệu Pico 2 đoạn liền kề CHỒNG ~1 s (OVERLAP_S) để khung sát ranh giới vẫn ghép STROBE; khi nối đoạn, bỏ gói IMU/STROBE
trùng theo seq.
Xem lại: ffmpeg -framerate 30 -i video.mjpeg -c copy video.mkv
"""
import argparse
import collections
import csv
import json
import os
import shutil
import signal
import sys
import threading
import time
from datetime import datetime

import serial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pico_proto import Hello, Imu, Log, Parser, Status, Strobe  # noqa: E402

if hasattr(time, "clock_gettime_ns"):
    def mono_us():
        return time.clock_gettime_ns(time.CLOCK_MONOTONIC) // 1000
else:   # Windows: QueryPerformanceCounter, cùng đồng hồ với wincap.mono_us()
    from wincap import mono_us  # noqa: E402


def open_capture(video, w, h, fps, nbuf=32, exposure=None, gain=None):
    """'/dev/videoN' -> v4l2 (box); số ('0') -> OpenCV DirectShow (PC Windows, wincap.py)."""
    if str(video).isdigit():
        from wincap import Capture as WinCapture
        return WinCapture(int(video), w, h, fps, exposure=exposure, gain=gain)
    from v4l2cap import Capture
    return Capture(video, w, h, fps, nbuf=nbuf)


def _bg_fsync(files):
    """flush (nhanh, vào page cache) ngay trong luồng ghi, còn fsync (eMMC có thể mất vài trăm ms) chạy ở luồng
    riêng trên bản dup của fd -> luồng đọc camera không bị chặn (trước đây gây rớt 3-5 khung mỗi 10 s)."""
    fds = []
    for f in files:
        f.flush()
        fds.append(os.dup(f.fileno()))

    def run():
        for fd in fds:
            try:
                os.fsync(fd)
            except OSError:
                pass
            finally:
                os.close(fd)

    threading.Thread(target=run, daemon=True).start()


# Cho trang xem trực tiếp (live_view.py), cùng tiến trình: chỉ gán tham chiếu, không chép -> không làm chậm ghi.
#   LIVE["f"] = (jpeg, v4l2_seq, host_us, sdir) khung mới nhất; LIVE["stats"] = thống kê ~2 s/lần (None = không ghi)
LIVE = {"f": None, "stats": None}

# Nhịp tim cho watchdog (2026-12-05, armbian/ego-watchdog-test): lúc đang ghi có file HB_DIR/recording; HB_DIR/alive
# chứa /proc/uptime (giây, đơn điệu — không dính đồng hồ box nhảy giờ) lần cuối CÓ KHUNG MỚI. Watchdog thấy đang ghi mà
# alive cũ > 120 s -> khởi động lại box. Không ghi (dừng/chờ camera) -> không có file recording -> không khởi động lại.
HB_DIR = "/run/ego-recorder"


def _heartbeat(name, clear=False):
    try:
        p = os.path.join(HB_DIR, name)
        if clear:
            if os.path.exists(p):
                os.remove(p)
            return
        os.makedirs(HB_DIR, exist_ok=True)
        with open("/proc/uptime") as f:
            up = f.read().split()[0]
        with open(p + ".tmp", "w") as f:
            f.write(up + "\n")
        os.replace(p + ".tmp", p)
    except OSError:
        pass   # PC/Windows hoặc không có quyền: bỏ qua

OVERLAP_S = 1.0   # dữ liệu Pico của 2 đoạn liền nhau chồng lên nhau ~1 s (để khung sát ranh giới vẫn ghép được STROBE)


class CamThread(threading.Thread):
    """Ghi khung MJPEG. rotate(sdir) chuyển sang đoạn mới ĐÚNG ranh giới khung, camera không đóng -> không hở."""

    def __init__(self, cap, sdir):
        super().__init__(daemon=True)
        self.cap, self.stop = cap, False
        self.n = self.bytes = self.seq_gaps = self.bad_jpeg = 0      # tổng cả lần ghi
        self.last_seq = None
        self.err = None
        self.sync = False
        self.pending = None
        self.closed = {}          # sdir -> thống kê đoạn (đã đóng file)
        self._open(sdir)

    def _open(self, sdir):
        self.sdir = sdir
        self.fv = open(os.path.join(sdir, "video.mjpeg"), "wb", buffering=4 << 20)
        self.fc = open(os.path.join(sdir, "frames.csv"), "w", newline="", buffering=1 << 16)
        self.w = csv.writer(self.fc)
        self.w.writerow(["idx", "v4l2_seq", "v4l2_ts_us", "host_us", "offset", "size"])
        self.off = 0
        self.seg = {"frames": 0, "v4l2_seq_gaps": 0, "bad_jpeg": 0, "first_host_us": None, "last_host_us": None}

    def _close(self):
        for f in (self.fv, self.fc):      # thẻ SD bị rút: đóng lỗi cũng bỏ qua, luồng vẫn ghi tiếp sang đoạn mới
            try:
                f.close()
            except OSError:
                pass
        self.closed[self.sdir] = self.seg

    def rotate(self, sdir):
        self.pending = sdir

    def run(self):
        try:
            while not self.stop:
                r = self.cap.read(1.0)
                if r is None:
                    continue
                data, seq, ts, host = r
                if self.pending:
                    nd, self.pending = self.pending, None
                    self._close()
                    self._open(nd)
                bad = not (data[:2] == b"\xff\xd8")
                gap = seq - self.last_seq - 1 if self.last_seq is not None and seq != self.last_seq + 1 else 0
                self.last_seq = seq
                self.fv.write(data)
                LIVE["f"] = (data, seq, host, self.sdir)
                self.w.writerow([self.seg["frames"], seq, ts, host, self.off, len(data)])
                self.off += len(data)
                self.n += 1
                self.bytes += len(data)
                self.bad_jpeg += bad
                self.seq_gaps += gap
                s = self.seg
                s["frames"] += 1
                s["bad_jpeg"] += bad
                s["v4l2_seq_gaps"] += gap
                s["first_host_us"] = s["first_host_us"] or host
                s["last_host_us"] = host
                if self.sync:
                    self.sync = False
                    _bg_fsync((self.fv, self.fc))
        except Exception as e:  # noqa: BLE001
            self.err = repr(e)
        finally:
            self._close()


class _PicoOut:
    def __init__(self, sdir):
        self.sdir = sdir
        self.fb = open(os.path.join(sdir, "pico.bin"), "wb", buffering=1 << 16)
        self.fr = open(os.path.join(sdir, "pico_reads.csv"), "w", newline="", buffering=1 << 16)
        self.w = csv.writer(self.fr)
        self.w.writerow(["host_us", "byte_offset", "n"])
        self.off = 0

    def write(self, host, d):
        self.w.writerow([host, self.off, len(d)])
        self.fb.write(d)
        self.off += len(d)

    def sync(self):
        _bg_fsync((self.fb, self.fr))

    def close(self):
        for f in (self.fb, self.fr):
            try:
                f.close()
            except OSError:
                pass


class PicoThread(threading.Thread):
    """Ghi byte thô của Pico. rotate(sdir): đoạn mới bắt đầu bằng ~OVERLAP_S giây dữ liệu cuối của đoạn cũ, đoạn cũ
    ghi tiếp thêm ~OVERLAP_S giây rồi mới đóng -> không mất gói nào ở ranh giới (gói trùng lọc theo seq)."""

    def __init__(self, port, sdir):
        super().__init__(daemon=True)
        self.s = serial.Serial(port, 115200, timeout=0.05)
        self.stop = False
        self.out = _PicoOut(sdir)
        self.old, self.old_until = None, 0
        self.recent = collections.deque()
        self.parser = Parser()
        self.n_strobe = self.n_imu = 0
        self.hello = None
        self.last_status = None
        self.err = None
        self.sync = False
        self.pending = None
        self.closed = set()

    def rotate(self, sdir):
        self.pending = sdir

    def _close_old(self):
        if self.old:
            self.old.close()
            self.closed.add(self.old.sdir)
            self.old = None

    def run(self):
        try:
            self.s.reset_input_buffer()
            self.s.write(b"z\nh\n")
            while not self.stop:
                d = self.s.read(1)                       # trả về ngay khi có byte → host_us chính xác
                now = mono_us()
                if self.old and now >= self.old_until:
                    self._close_old()
                if self.pending:
                    nd, self.pending = self.pending, None
                    self._close_old()
                    self.old, self.old_until = self.out, now + int(OVERLAP_S * 1e6)
                    self.out = _PicoOut(nd)
                    for h, x in self.recent:
                        self.out.write(h, x)
                if not d:
                    continue
                n = self.s.in_waiting
                if n:
                    d += self.s.read(n)
                self.out.write(now, d)
                if self.old:
                    self.old.write(now, d)
                self.recent.append((now, d))
                while self.recent and now - self.recent[0][0] > OVERLAP_S * 1e6:
                    self.recent.popleft()
                if self.sync:
                    self.sync = False
                    self.out.sync()
                for p in self.parser.feed(d):
                    if isinstance(p, Strobe):
                        self.n_strobe += 1
                    elif isinstance(p, Imu):
                        self.n_imu += 1
                    elif isinstance(p, Hello):
                        self.hello = p
                    elif isinstance(p, Status):
                        self.last_status = p
        except Exception as e:  # noqa: BLE001
            self.err = repr(e)
        finally:
            self._close_old()
            self.out.close()
            self.closed.add(self.out.sdir)
            self.s.close()


# (2026-12-05) KHÔNG giải mã pico.bin lúc chuyển đoạn/dừng: giải mã chiếm 100 % 1 nhân ~1–2 phút mỗi đoạn 10 phút trên
# box -> dòng điện tăng vọt, box nguồn yếu bị sụt áp và khởi động lại đúng lúc chuyển đoạn. Dữ liệu gốc (pico.bin +
# pico_reads.csv) đủ để giải mã sau: align.py / export_kalibr.py gọi ensure_decoded(); hoặc recorder.py --recover.
# Đặt EGO_DECODE_AT_STOP=1 để giải mã ngay như trước (vd. trên PC).
DECODE_AT_STOP = os.environ.get("EGO_DECODE_AT_STOP", "0") == "1"


def ensure_decoded(sdir, log=print):
    """Có pico.bin mà chưa có strobe.csv (đoạn ghi với giải mã hoãn) -> giải mã ngay, cập nhật meta.json."""
    if os.path.exists(os.path.join(sdir, "strobe.csv")) or not os.path.exists(os.path.join(sdir, "pico.bin")):
        return None
    log(f"Giải mã pico.bin của {sdir} ...")
    r = decode_session(sdir)
    mp = os.path.join(sdir, "meta.json")
    try:
        meta = json.load(open(mp, encoding="utf-8"))
        meta["pico_decoded"] = r
        write_meta(sdir, meta)
    except (OSError, ValueError):
        pass
    return r


def decode_session(sdir):
    """Giải mã pico.bin → strobe.csv / imu.csv / status.csv / pico_log.txt, gắn host_us của lần đọc chứa gói."""
    # (2026-12-05) Đọc/ghi TUẦN TỰ, không gom list: đoạn 10 phút có ~240k gói IMU + ~600k lần đọc -> gom list tốn hàng
    # trăm MB, chạy song song lúc đang ghi trên box 1,8 GB không swap (nghi gây treo box).
    heads = {"strobe": ["seq", "t_rise_us", "t_fall_us", "t_mid_us", "host_rx_us"],
             "imu": ["seq", "t_us", "ax", "ay", "az", "gx", "gy", "gz", "temp", "host_rx_us"],
             "status": ["t_us", "strobe_n", "imu_n", "queue_drop", "strobe_short", "imu_present", "host_rx_us"]}
    files = {k: open(os.path.join(sdir, f"{k}.csv"), "w", newline="") for k in heads}
    ws = {k: csv.writer(f) for k, f in files.items()}
    for k, h in heads.items():
        ws[k].writerow(h)
    cnt = {"strobe": 0, "imu": 0, "status": 0, "log": 0}
    p = Parser()
    try:
        with open(os.path.join(sdir, "pico_reads.csv")) as fr, open(os.path.join(sdir, "pico.bin"), "rb") as fb, \
                open(os.path.join(sdir, "pico_log.txt"), "w", encoding="utf-8") as fl:
            r = csv.reader(fr)
            next(r)
            pos = 0
            for row in r:
                if len(row) != 3 or not all(x.isdigit() for x in row):
                    break                                # dòng cuối bị cắt dở (mất điện/treo lúc đang ghi)
                host, off, n = int(row[0]), int(row[1]), int(row[2])
                if off != pos:
                    fb.seek(off)
                chunk = fb.read(n)
                pos = off + len(chunk)
                for k in p.feed(chunk):
                    if isinstance(k, Strobe):
                        ws["strobe"].writerow([k.seq, k.t_rise, k.t_fall, k.t_mid, host]); cnt["strobe"] += 1
                    elif isinstance(k, Imu):
                        ws["imu"].writerow([k.seq, k.t, *k.acc, *k.gyr, k.temp, host]); cnt["imu"] += 1
                    elif isinstance(k, Status):
                        ws["status"].writerow([k.t_us, k.strobe_n, k.imu_n, k.queue_drop, k.strobe_short,
                                               int(k.imu_present), host]); cnt["status"] += 1
                    elif isinstance(k, (Log, Hello)):
                        fl.write(f"{host} {k}\n"); cnt["log"] += 1
    finally:
        for f in files.values():
            f.close()
    return cnt | {"crc_errors": p.crc_errors, "junk_bytes": p.junk_bytes}


def free_gb(path):
    return shutil.disk_usage(path).free / 1e9


CALIB_DIR = os.environ.get("EGO_CALIB_DIR", "/opt/ego-rig/calib")


def attach_calib(sdir, board_id, calib_dir=None):
    """Chép hiệu chỉnh của bộ rig (CALIB_DIR/<board_id>/: camchain.yaml, camchain-imucam.yaml, INFO.txt) vào
    <sdir>/calib/. Trả dict ghi vào meta.json["calib"]; status: ok | missing (chưa hiệu chỉnh bộ này) | no_pico."""
    calib_dir = calib_dir or CALIB_DIR
    if not board_id:
        return {"status": "no_pico"}
    src = os.path.join(calib_dir, str(board_id).lower())
    if not os.path.isdir(src):
        return {"status": "missing", "board_id": board_id, "searched": src}
    dst = os.path.join(sdir, "calib")
    os.makedirs(dst, exist_ok=True)
    files = sorted(f for f in os.listdir(src) if os.path.isfile(os.path.join(src, f)))
    for f in files:
        shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
    info = ""
    if "INFO.txt" in files:
        with open(os.path.join(src, "INFO.txt"), encoding="utf-8") as fh:
            info = fh.read().strip()
    return {"status": "ok", "board_id": board_id, "from": src, "files": files, "info": info}


def write_meta(sdir, meta):
    tmp = os.path.join(sdir, "meta.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, os.path.join(sdir, "meta.json"))


def disable_autosuspend():
    try:   # tắt USB autosuspend (cần root) để camera/Pico không bị ngắt giữa chừng
        with open("/sys/module/usbcore/parameters/autosuspend", "w") as f:
            f.write("-1")
    except OSError:
        pass


def _finalize(sdir, meta, cam, pico, reason, log, wait_s=15.0):
    """Chờ cả 2 luồng đóng file của đoạn rồi giải mã Pico và ghi meta.json status=done."""
    t_end = time.monotonic() + wait_s
    while time.monotonic() < t_end:
        cam_ok = sdir in cam.closed or not cam.is_alive()
        pico_ok = not pico or sdir in pico.closed or not pico.is_alive()
        if cam_ok and pico_ok:
            break
        time.sleep(0.1)
    seg = cam.closed.get(sdir, {})
    meta["stop_mono_us"] = seg.get("last_host_us") or mono_us()
    meta["stop_reason"] = reason
    meta["frames"] = seg.get("frames", 0)
    meta["v4l2_seq_gaps"] = seg.get("v4l2_seq_gaps", 0)
    meta["bad_jpeg"] = seg.get("bad_jpeg", 0)
    meta["first_frame_host_us"] = seg.get("first_host_us")
    meta["errors"] = {"camera": cam.err, "pico": pico.err if pico else None}
    if pico:
        meta["pico_hello"] = vars(pico.hello) if pico.hello else None
        try:
            meta["calib"] = attach_calib(sdir, pico.hello.board_id if pico.hello else None)
        except OSError as e:
            meta["calib"] = {"status": "error", "error": repr(e)}
        if meta["calib"]["status"] != "ok":
            log(f"CHÚ Ý hiệu chỉnh: {meta['calib']}")
        meta["pico_overlap_s"] = OVERLAP_S
        if DECODE_AT_STOP:
            try:
                meta["pico_decoded"] = decode_session(sdir)
            except Exception as e:  # noqa: BLE001
                meta["pico_decoded"] = {"error": repr(e)}
        else:
            meta["pico_decoded"] = "deferred"   # giải mã sau (ensure_decoded) — xem DECODE_AT_STOP
    meta["status"] = "done"
    try:
        write_meta(sdir, meta)
    except OSError as e:
        log(f"Không ghi được meta.json của {sdir} (thẻ SD bị rút?): {e!r}")
        return
    dur = (meta["stop_mono_us"] - meta["start_mono_us"]) / 1e6
    log(f"Xong đoạn {sdir} ({reason}): {meta['frames']} khung / {dur:.1f} s, rớt {meta['v4l2_seq_gaps']}; "
        + (f"Pico: {meta['pico_decoded']}" if pico else "không ghi Pico"))


def record(sdir, video, size, fps, pico_port=None, duration=0, stopping=None, min_free_gb=0.0, extra_meta=None,
           log=print, segment_s=0, next_sdir=None, on_tick=None, switch=None, exposure=None, gain=None):
    """Ghi vào sdir; nếu segment_s > 0 thì cứ segment_s giây chuyển sang đoạn next_sdir(i) (i = 1, 2, ...) mà KHÔNG
    đóng camera/Pico -> các đoạn nối liền, không hở khung. extra_meta: dict hoặc hàm(i) -> dict.
    on_tick(): gọi ~30 s một lần và trước mỗi đoạn mới (dọn đĩa).
    switch(cur) -> bool: gọi mỗi ~2 s; True = chuyển NGAY sang đoạn mới next_sdir(i) (đổi nơi lưu: cắm/rút/tháo thẻ SD),
    nối liền như chia đoạn. Trả về lý do dừng:
    duration | signal | disk_full | camera_error | pico_error. meta.json mỗi đoạn: status=recording lúc mở, done lúc xong."""
    w, h = (int(x) for x in size.lower().split("x"))
    stopping = stopping or threading.Event()

    def new_meta(d, i):
        os.makedirs(d, exist_ok=True)
        m = {"args": {"video": video, "pico": pico_port, "size": size, "fps": fps, "duration": duration,
                      "segment_s": segment_s},
             "status": "recording", "start_realtime": time.time(), "start_mono_us": mono_us(), "session": d,
             "segment_index": i}
        m.update((extra_meta(i) if callable(extra_meta) else extra_meta) or {})
        return m

    meta = new_meta(sdir, 0)
    pico = None
    if pico_port:
        pico = PicoThread(pico_port, sdir)
        pico.start()
        time.sleep(0.3)
    try:
        cap = open_capture(video, w, h, fps, nbuf=32, exposure=exposure, gain=gain)   # v4l2: ~1 s đệm
    except Exception:
        if pico:
            pico.stop = True
            pico.join(3)
        raise
    cam_info = {"width": cap.width, "height": cap.height, "pixfmt": cap.pixfmt, "fps": cap.fps}
    if hasattr(cap, "exposure"):   # wincap (PC)
        cam_info |= {"backend": "dshow", "exposure": cap.exposure, "gain": cap.gain,
                     "ts_note": "v4l2_ts_us = host_us lúc read() trả khung; v4l2_seq = số đếm"}
    meta["camera"] = cam_info
    write_meta(sdir, meta)
    cam = CamThread(cap, sdir)
    cam.start()
    _heartbeat("alive")
    _heartbeat("recording")
    log(f"Ghi vào {sdir}  camera {cap.width}x{cap.height} {cap.pixfmt} @ {cap.fps:g} fps"
        + ("" if pico else "  (KHÔNG có Pico)") + (f", đoạn {segment_s:g} s nối liền" if segment_s else ""))

    t0 = time.monotonic()
    seg_t0, seg_i, cur = t0, 0, sdir
    finishers = []
    last = (t0, 0, 0, 0)
    last_tick = t0
    reason = "signal"
    k = 0
    while not stopping.is_set():
        stopping.wait(2.0)
        if stopping.is_set():
            break
        now = time.monotonic()
        k += 1
        if duration and now - t0 >= duration:
            reason = "duration"
            break
        dt = now - last[0]
        fr = (cam.n - last[1]) / dt
        mbps = (cam.bytes - last[2]) / dt / 1e6
        srate = ((pico.n_strobe if pico else 0) - last[3]) / dt
        st = pico.last_status if pico else None
        if k % 5 == 1:
            log(f"[{now - t0:6.1f}s] cam {fr:5.1f} fps {mbps:4.1f} MB/s, rớt(seq) {cam.seq_gaps}, khung {cam.n}"
                + (f" | strobe {srate:5.1f}/s, tổng {pico.n_strobe}, CRC lỗi {pico.parser.crc_errors}"
                   f", imu {pico.n_imu}" + (f", pico drop {st.queue_drop}" if st else "") if pico else ""))
        LIVE["stats"] = {"t_rec_s": now - t0, "fps": fr, "mbps": mbps, "frames": cam.n, "seq_gaps": cam.seq_gaps,
                         "pico": bool(pico), "strobe_hz": srate if pico else None,
                         "imu_n": pico.n_imu if pico else None, "seg": cur}
        if cam.n > last[1]:
            _heartbeat("alive")
        last = (now, cam.n, cam.bytes, pico.n_strobe if pico else 0)
        if cam.err or (fr == 0 and now - t0 > 5):
            reason = "camera_error"
            log("LỖI camera:", cam.err or "không có khung")
            break
        if pico and pico.err:
            reason = "pico_error"
            log("LỖI Pico:", pico.err)
            break
        sw = False
        if switch and next_sdir:
            try:
                sw = bool(switch(cur))
            except Exception as e:  # noqa: BLE001
                log(f"switch() lỗi: {e!r}")
        if on_tick and now - last_tick >= 30 and not sw:
            last_tick = now
            on_tick()
        if not sw and min_free_gb and free_gb(cur) < min_free_gb:
            if on_tick:
                on_tick()
            if free_gb(cur) < min_free_gb:
                reason = "disk_full"
                log(f"Đĩa còn < {min_free_gb} GB -> dừng")
                break
        if next_sdir and (sw or (segment_s and now - seg_t0 >= segment_s)):
            if on_tick and not sw:
                on_tick()
            seg_i += 1
            nd = next_sdir(seg_i)
            nmeta = new_meta(nd, seg_i)
            nmeta["camera"] = cam_info
            write_meta(nd, nmeta)
            cam.rotate(nd)
            if pico:
                pico.rotate(nd)
            th = threading.Thread(target=_finalize, args=(cur, meta, cam, pico, "storage" if sw else "segment", log), daemon=True)
            th.start()
            finishers.append(th)
            cur, meta, seg_t0 = nd, nmeta, now
        if k % 5 == 0:   # đẩy dữ liệu xuống đĩa mỗi ~10 s: mất điện đột ngột chỉ mất vài giây cuối
            cam.sync = True
            if pico:
                pico.sync = True

    LIVE["stats"] = None
    _heartbeat("recording", clear=True)
    cam.stop = True
    cam.join(3)
    cap.close()
    if pico:
        pico.stop = True
        pico.join(3)
    for th in finishers:
        th.join(30)
    _finalize(cur, meta, cam, pico, reason, log, wait_s=3.0)
    return reason


def recover(sdir, decode=False):
    """Phiên bị mất điện giữa chừng (meta.json status=recording): đếm khung, đánh dấu recovered (nhanh, vài giây).
    decode=True: giải mã luôn pico.bin (nặng — autorec KHÔNG làm, để ghi được ngay khi khởi động)."""
    mp = os.path.join(sdir, "meta.json")
    try:
        meta = json.load(open(mp, encoding="utf-8"))
    except (OSError, ValueError):
        meta = {"session": sdir}
    if os.path.exists(os.path.join(sdir, "frames.csv")):
        with open(os.path.join(sdir, "frames.csv")) as f:
            meta["frames"] = max(0, sum(1 for _ in f) - 1)
    if os.path.exists(os.path.join(sdir, "pico.bin")):
        meta["pico_decoded"] = decode_session(sdir) if decode else "deferred"
    meta["status"] = "recovered"
    write_meta(sdir, meta)
    return meta


def main():
    ap = argparse.ArgumentParser(description="Ghi camera + Pico trên TV box")
    ap.add_argument("--video", default="/dev/egocam")
    ap.add_argument("--pico", default="/dev/pico", help="udev symlink từ setup_armbian.sh (hoặc /dev/ttyACM0)")
    ap.add_argument("--size", default="1280x480")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", default=os.path.expanduser("~/recordings"))
    ap.add_argument("--duration", type=float, default=0, help="giây, 0 = tới khi Ctrl-C")
    ap.add_argument("--segment", type=float, default=0, help="giây mỗi đoạn (nối liền, không hở); 0 = 1 đoạn")
    ap.add_argument("--no-pico", action="store_true")
    ap.add_argument("--exposure", type=float, default=None,
                    help="CHỈ PC Windows: phơi sáng DirectShow log2(giây), vd -9 ≈ 2 ms; mặc định auto")
    ap.add_argument("--gain", type=float, default=None, help="CHỈ PC Windows: gain camera")
    ap.add_argument("--recover", metavar="SESSION_DIR", help="giải mã lại phiên bị mất điện giữa chừng rồi thoát")
    a = ap.parse_args()
    if a.recover:
        print(recover(a.recover, decode=True).get("pico_decoded"))
        return

    disable_autosuspend()
    stopping = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stopping.set())
    signal.signal(signal.SIGTERM, lambda *_: stopping.set())
    sdir = os.path.join(a.out, datetime.now().strftime("%Y%m%d_%H%M%S"))
    nxt = None
    if a.segment:
        base, sdir = sdir, os.path.join(sdir, "seg000")
        nxt = lambda i: os.path.join(base, f"seg{i:03d}")  # noqa: E731
    record(sdir, a.video, a.size, a.fps, None if a.no_pico else a.pico, a.duration, stopping,
           log=lambda *x: print(*x, flush=True), segment_s=a.segment, next_sdir=nxt, exposure=a.exposure, gain=a.gain)


if __name__ == "__main__":
    main()
