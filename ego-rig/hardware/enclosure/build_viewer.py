"""Dựng lại xem_hop_3d.html (three.js, STL nhúng base64) từ gen_enclosure.py. Chạy: python build_viewer.py"""
import base64, contextlib, io, json, re, runpy
from manifold3d import Manifold

with contextlib.redirect_stdout(io.StringIO()):
    G = runpy.run_path("gen_enclosure.py")
P, to_tm = G["parts"], G["to_trimesh"]


def pick(*keys):
    return sum((m for n, m in P.items() if any(k in n for k in keys)), Manifold())


layers = {
    "than": (G["body"], "#5a6470", "Thân hộp"),
    "nap": (G["lid"], "#7b8794", "Nắp sau"),
    "vong": (G["rings_asm"], "#455a64", "Vòng bảo vệ mắt (in rời)"),
    "camera": (pick("PCB camera", "ống kính", "USB-C camera"), "#2e7d32", "Camera"),
    "mach": (pick("sync board", "IMU", "R1..R3", "hàng rào"), "#b8860b", "Sync board + IMU"),
    "pico": (pick("Pico +", "USB-C trên Pico"), "#1565c0", "Pico"),
    "ong": (pick("ống đệm"), "#e65100", "Ống đệm"),
    "vit": (pick("vít"), "#e0e0e0", "Vít M2.5 khóa nắp"),
    "day": (pick("chữ L", "dây"), "#9e9e9e", "Đầu cắm + dây USB"),
}
data = {}
for k, (m, col, name) in layers.items():
    b = io.BytesIO()
    to_tm(m).export(b, file_type="stl")
    data[k] = {"stl": base64.b64encode(b.getvalue()).decode(), "color": col, "name": name}
s = open("xem_hop_3d.html", encoding="utf-8").read()
W, H, D = G["W"], G["H"], G["D"]
s = re.sub(r"const DATA=.*?, W=[\d.]+, H=[\d.]+, D=[\d.]+;",
           lambda _: f"const DATA={json.dumps(data)}, W={W}, H={H}, D={D};", s, flags=re.S)
s = re.sub(r"<b>Hộp camera stereo[^<]*</b><br>[^<]*<div", f"<b>Hộp camera stereo – cột Ø{G["PIN_D"]}, 3 vít khóa nắp</b><br>"
           f"{W:.1f} × {H:.1f} × {D:.1f} mm<div", s)
s = s.replace("const order={than:0,camera:0,ong:0,mach:1,pico:1.6,day:0,nap:2.6};",
              "const order={than:0,camera:0,ong:0,mach:1,pico:1.6,day:0,nap:2.6,vit:3.2};")
open("xem_hop_3d.html", "w", encoding="utf-8").write(s)
print("xem_hop_3d.html", len(s) // 1024, "KB")
