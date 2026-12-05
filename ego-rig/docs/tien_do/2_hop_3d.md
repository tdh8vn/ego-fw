# 2. Hộp in 3D — tiến trình (2026-12-05)

## Trạng thái hiện tại: bản 2026-12-05b — chưa in thử (04e in thật: trụ khóa vướng)

- **05b (2026-12-05):** IMU đã hàn cứng lên sync board → `IMU_ON_FRONT = False`, bỏ 2 trụ IMU mặt trước (thân −0,2 cm³,
  kích thước ngoài và mọi thứ khác giữ nguyên, không va chạm, STL kín). Gói: `hardware/hop_in_3d_2026-12-05b.zip`.

Gói in: `hardware/hop_in_3d_2026-12-05b.zip` (gói 05 và 04i còn giữ, đã cũ) (thư mục `hardware/goi_revH_2026-12-03/hop_in_3d/`): thân, nắp, khay
ống đệm, thân dự phòng cột thép, bản vẽ kích thước, `HUONG_DAN_IN.txt`. Các gói cũ 04 … 04h đã xóa (vào Thùng rác).

- Ngoài: **98,2 × 46,2 × 35,9 mm** (05: rộng thêm 5 mm mỗi bên, `CLR` 2,5 → 7,5; thân 33,4 + nắp 2,5; dán vòng mắt: 40,4) (rộng × cao × sâu, kể cả viền mắt), nắp 2,5 mm có trụ lồi sau + lõm Ø8 sâu 8.
- Lỗ mắt Ø19, (05) **mặt trước PHẲNG, viền mắt tách in rời** `vong_bao_ve_mat_x2.stl` (Ø23 / lỗ Ø19, cao 4,5 = `BEZEL_H`, dán
  lên mặt trước) → **thân in úp mặt trước xuống bàn, không support**; 3 trụ khóa có gân 45°. Ống kính nhô khỏi mặt hộp 8 mm (lộ khỏi vòng 3,5 mm).
- Không vít camera: 4 đế chữ nhật 7×6 (bị xén chừa đế ống kính 17×17×5 + 0,5) + 4 **cột đặc Ø1,7** in liền
  (04f: 1,5 → 1,8; 05: 1,8 → 1,7, lỗ Ø2 trên mạch hở 0,15/bên). Chồng: camera → ống 6 mm → sync board → ống 10 mm (góc khoét: 1 ống 17,6 mm) → nắp ép.
  Ống đệm OD 5,5 / lỗ 2,4. Cột mảnh dễ gãy → kèm `enclosure_body_cot_thep.stl` (đế có lỗ Ø1,6 cắm que thép Ø1,5).
- **Đế đỡ camera đã hạ 5 mm** (CAM_Z 19,2 → 14,2, LENS_OUT 3 → 8): camera ra trước, hộp mỏng đi 5 mm.
- Nắp: gờ cắm 3 mm (khe 0,35 mm/bên, máy in kém) + **3 vít M2.5 tự taro** (04f: in thật 04e bị vướng → bỏ trụ dưới
  x=50 cạnh đầu USB camera; chiều dài trụ script TỰ TÍNH: dừng 1 mm trước linh kiện cao nhất bên dưới, linh kiện nới
  1 mm/phía — `LOCK_XY_MARGIN`, `LOCK_Z_CLR`). (04g) 2 trụ trên dời ra khỏi vùng Pico: x = x0+59 và x0+71 (vùng
  trống ở thành trên chỉ có x0+56..x0+72). Cả 3 trụ dài 9, vít M2.5×8–10. (04h) Thêm lại trụ
  x0+14 trên Pico, tự ngắn còn 3,3; (04i) +1 mm qua `LOCK_EXTRA` → dài 4,3, cách đỉnh Pico (mô hình, BOOTSEL)
  0 mm, lỗ sâu 3,7, vít M2.5×6 → 4 vít. Khe trên giữ 4 mm.
- (ĐÃ BỎ ở 05b) **2 trụ IMU ở mặt trước** (rev G, `IMU_ON_FRONT = True`, tạm thời theo yêu cầu): giữa 2 mắt, cao 5 mm, trái lỗ tròn,
  phải rãnh, M2.5 tự taro. Module IMU cách PCB camera ~2,6 mm.
- Lỗ ra chung 2 dây USB ở thành phải sát đáy (rộng 4,6). Khe thoát nhiệt mặt trên. Vát 45° cạnh dưới-trước.
- Kiểm tra va chạm trong script: không va chạm; STL kín.

## File

- Nguồn: `hardware/enclosure/gen_enclosure.py` (tham số đầu file; có mô hình linh kiện + kiểm va chạm).
  `gen_spacers.py` (ống đệm), `make_drawings.py <thư_mục>` (bản vẽ), `build_viewer.py` → `xem_hop_3d.html`
  (xem 3D: `.claude/launch.json` cấu hình "xem-hop-3d", http.server cổng 8765).
- Bản lưu trước mỗi lần sửa lớn: `gen_enclosure_truvit_2026-12-04.py`, `gen_enclosure_truoc_2026-12-04b.py`,
  `gen_enclosure_2vit_2026-12-04.py`, `gen_enclosure_4vit_2026-12-04e.py`, `gen_enclosure_3vit_2026-12-04f.py`, `gen_enclosure_3vit_2026-12-04g.py`, `gen_enclosure_4vit_2026-12-04h.py`, `gen_enclosure_revH_lo17.py`, `gen_enclosure_revG_imu_front.py`, `gen_enclosure_04i_truoc_rong_2026-12-05.py`, `gen_enclosure_4vit_2026-12-05.py`, `gen_enclosure_vien45_lienthan_2026-12-05.py`, `gen_enclosure_vongchup_2026-12-05.py`, `gen_enclosure_imu_front_2026-12-05.py` (trước khi bỏ trụ IMU).
- Chạy (Windows): `PYTHONIOENCODING=utf-8 python gen_enclosure.py`.
- `docs/enclosure.md` đã CŨ (rev E) — tham khảo `HUONG_DAN_IN.txt` của gói mới.

## Lịch sử 2026-12-04 (theo yêu cầu người dùng)

lỗ mắt +2 mm (17→19) → sửa cấn đế ống kính 5 mm (mô hình đế đúng 17×17) → bỏ lỗ taro nhỏ, đổi đế chữ nhật + cột +
ống đệm, sync board lắp sau → nới khe nắp 0,35 → cột Ø2,4 → Ø1,5 + hạ đế 5 mm + khóa nắp 2 vít → 4 vít (hộp cao
thêm 3,5) → giữ cao cũ bằng trụ trên nhỏ → thêm lại 2 trụ IMU → (04f) bỏ 1 trụ dưới, trụ khóa tự tính dài, cột Ø1,8 → (04g) 2 trụ trên dời sang phải, ngoài Pico → (04h) thêm trụ ngắn trên Pico → (04i) trụ đó +1 mm. 2026-12-05: hộp rộng +5 mm mỗi bên, cột Ø1,7, bỏ trụ trên x0+59, trụ x0+71 cắt còn 4,3 (`LOCK_MAXLEN`) → 3 vít (1 dài 8–10 + 2 dài 6), viền mắt tách in rời cao 4,5, mặt trước phẳng để in úp mặt xuống (thân in hết cần support); trụ khóa thêm gân 45°.

## Còn lại

- [ ] In thử bản 05b: cột Ø1,7 lọt lỗ mạch Ø2 không, gờ nắp, 3 trụ vít (2 trụ trên ngắn 4,3: có chạm Pico/linh kiện không, vít 6 không chạm), in úp mặt trước có thật không cần support không, vòng mắt dán đồng tâm, có che góc nhìn không, khớp camera + sync board + Pico thật.
- [x] IMU chuyển hẳn lên sync board: `IMU_ON_FRONT = False`, đã chạy lại, đóng gói 05b (2026-12-05).
- [ ] Cập nhật `docs/enclosure.md` cho bản hiện tại.
