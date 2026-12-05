"""Ống đệm in 3D xỏ vào cột đặc Ø1,8 in liền thân hộp (2026-12-04, không còn vít).
Thứ tự: camera -> ống 6 mm -> sync board -> ống 10 mm -> nắp ép; góc board khoét: ống 17,6 mm."""
from manifold3d import Manifold
import trimesh, numpy as np

OD, ID = 5.5, 2.4          # ngoài / lỗ (cột Ø1,8, 2026-12-04f)
SEG = 64
def tube(h):
    return Manifold.cylinder(h, OD / 2, OD / 2, SEG) - Manifold.cylinder(h + 2, ID / 2, ID / 2, SEG).translate([0, 0, -1])

import runpy, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    G = runpy.run_path("gen_enclosure.py")
L6 = G["STANDOFF"]; L10 = G["SPACER_USED"]; LC = L6 + G["PCB_T"] + L10   # góc board khoét: 1 ống dài
plate = Manifold()
for i in range(4):                      # 3 cái + 1 dự phòng
    plate += tube(L6).translate([i * 9.0, 0, 0])
    plate += tube(L10).translate([i * 9.0, 10.0, 0])
for i in range(2):                      # 1 cái + 1 dự phòng
    plate += tube(LC).translate([i * 9.0, 20.0, 0])
m = plate.to_mesh()
name = f"ong_dem_cot_{L6:g}_{L10:g}_{LC:g}mm.stl"
trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts).export(name)
print(name, f": 4 x {L6:g} mm + 4 x {L10:g} mm + 2 x {LC:g} mm, OD {OD} ID {ID}")
