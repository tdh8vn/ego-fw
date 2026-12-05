"""Chép các đoạn đã ghi xong từ TV box về máy tính, kiểm kích thước từng file, rồi đánh dấu `.offloaded` trên box
(để autorec với ROTATE=offloaded/always được phép xóa khi đầy đĩa).

  python offload.py --dest D:\\ego_data                         # chép mọi đoạn chưa chép
  python offload.py --dest D:\\ego_data --box root@192.168.50.40 --remote /root/recordings
  python offload.py --dest D:\\ego_data --dry-run               # chỉ liệt kê

Dùng ssh/tar có sẵn trong Windows 10+ (OpenSSH, bsdtar), đăng nhập bằng KHÓA SSH (BatchMode, không hỏi mật khẩu).
Chỉ chép đoạn có meta.json status done/recovered (đoạn đang ghi bị bỏ qua). Chỉ đánh dấu khi MỌI file khớp kích thước.
"""
import argparse
import json
import os
import subprocess
import sys

LIST_PY = r"""
import glob, json, os, sys
out = sys.argv[1]; res = []
for mp in sorted(glob.glob(os.path.join(out, "[0-9][0-9][0-9][0-9]_*", "seg[0-9][0-9][0-9]", "meta.json"))):
    d = os.path.dirname(mp)
    try: st = json.load(open(mp)).get("status")
    except Exception: st = "?"
    files = {f: os.path.getsize(os.path.join(d, f)) for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))}
    res.append({"rel": os.path.relpath(d, out), "status": st, "offloaded": ".offloaded" in files, "files": files})
print(json.dumps(res))
"""


def ssh(box, cmd, **kw):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", box, cmd], **kw)


def main():
    ap = argparse.ArgumentParser(description="Chép đoạn ghi từ TV box về máy tính và đánh dấu .offloaded")
    ap.add_argument("--dest", required=True, help="thư mục đích trên máy tính")
    ap.add_argument("--box", default="root@192.168.50.40")
    ap.add_argument("--remote", default="/root/recordings")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--recopy", action="store_true", help="chép lại cả đoạn đã đánh dấu")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # console Windows cp1252

    r = ssh(a.box, f"python3 -c '{LIST_PY}' {a.remote}", capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"Không liệt kê được trên box: {r.stderr.strip()}")
    segs = json.loads(r.stdout)
    todo = [s for s in segs if s["status"] in ("done", "recovered") and (a.recopy or not s["offloaded"])]
    skip = [s for s in segs if s["status"] not in ("done", "recovered")]
    mb = sum(sum(v for k, v in s["files"].items() if k != ".offloaded") for s in todo) / 1e6
    print(f"Box: {len(segs)} đoạn; cần chép {len(todo)} ({mb:.0f} MB); đang ghi/chưa xong {len(skip)}")
    if a.dry_run:
        for s in todo:
            print("  ", s["rel"], s["status"])
        return
    os.makedirs(a.dest, exist_ok=True)
    ok = bad = 0
    for s in todo:
        rel = s["rel"]
        print(f"Chép {rel} ...", end=" ", flush=True)
        src = subprocess.Popen(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", a.box,
                                f"tar -C {a.remote} --exclude=.offloaded -cf - {rel}"], stdout=subprocess.PIPE)
        x = subprocess.run(["tar", "-xf", "-", "-C", a.dest], stdin=src.stdout)   # chép dạng luồng, không nạp RAM
        src.stdout.close()
        tar_out = src
        src.wait()
        local = os.path.join(a.dest, *rel.split("/"))
        miss = [f for f, n in s["files"].items() if f != ".offloaded"
                and (not os.path.isfile(os.path.join(local, f)) or os.path.getsize(os.path.join(local, f)) != n)]
        if tar_out.returncode or x.returncode or miss:
            print(f"LỖI (tar {tar_out.returncode}/{x.returncode}, file lệch: {miss[:5]}) -> KHÔNG đánh dấu")
            bad += 1
            continue
        m = ssh(a.box, f"touch {a.remote}/{rel}/.offloaded")
        if m.returncode:
            print("chép xong nhưng không đánh dấu được trên box")
            bad += 1
            continue
        print("OK, đã đánh dấu")
        ok += 1
    print(f"Xong: {ok} đoạn OK, {bad} lỗi. Dữ liệu ở {os.path.abspath(a.dest)}")


if __name__ == "__main__":
    main()
