# Hộp in 3D (2026-12-01)

Nguồn: `hardware/enclosure/gen_enclosure.py` (Python + manifold3d). Sửa tham số đầu file rồi chạy:

    python gen_enclosure.py     # -> enclosure_body.stl, enclosure_lid.stl, enclosure_preview.png

Script tự kiểm va chạm giữa hộp và mô hình khối của camera, ống kính, đầu đực USB-C, sync board và linh kiện;
kết quả hiện tại: **không va chạm**, cả hai STL kín (watertight).

## Kích thước (rev E)

- Thân: **84,2 × 37,2 × 37,2 mm** (rộng × cao × sâu). Phía trước: **mắt camera nhô 3 mm**, có **viền gờ tròn Ø19
  cao 2,5 mm** quanh mỗi mắt (kính nhô hơn gờ 0,5 mm) — viền in rời (`enclosure_bezel_x2.stl`, in 2 cái) rồi dán.
  Phía sau: trụ Ø14 **thụt vào trong 2,6 mm** (cách linh kiện Pico 0,5 mm) và **nhô ra ngoài 4,5 mm**, trong có lõm Ø8 sâu 8 mm (đáy 1,6 mm). Mọi cạnh bo R4.
- Trong: camera 80 × 25 (khe 0,5 mm); dưới camera 7 mm cho đầu USB-C chữ L của camera và đường đi 2 dây; trên camera
  2 mm cho dây mảnh STROBE/IMU.
- **IMU gắn mặt trong của mặt trước**, giữa 2 mắt: 2 trụ Ø4,4 cao 3 mm, lỗ Ø1,7 (vít M2 tự taro), cách nhau 15 mm
  (chỉnh `IMU_HOLE_DX`, `IMU_W/H` khi có module thật). Dây IMU vòng qua mép trên camera tới J2.
- **Pico cắm dây USB-C chữ L ngay trong hộp**: đầu chữ L nằm ở chỗ khoét góc sync board, dây đi xuống đáy.
- **Một lỗ ra duy nhất** ở thành phải sát đáy (rộng 4,6 mm, dài từ z = 24,5 mm tới mép sau thân, hở về phía nắp):
  luồn **cả 2 dây** (camera + Pico) vào rồi đóng nắp → bên ngoài chỉ còn 2 sợi dây ra cùng một chỗ.
- Mặt trên: khe thoát nhiệt.

## Xếp chồng (z từ mặt trước hộp)

| z (mm) | Thành phần |
|---|---|
| −3,0 | đỉnh kính (viền gờ tới −2,5) |
| 0 – 2 | mặt trước |
| 5 – 9 | board IMU trên 2 trụ 3 mm |
| 19,2 – 20,8 | PCB camera, tựa 4 trụ in Ø5 |
| 20,8 – 26,8 | trụ đồng M2 đực–cái 6 mm; phích J1/J2 nằm trong khe này |
| 26,8 – 28,4 | sync board rev E |
| 31,0 | trục cổng USB-C Pico / đầu chữ L |
| 28,4 – 33,4 | trụ đệm nylon M2 5 mm (3 cái) |
| 34,8 – 37,2 | nắp, 3 vít M2 |
| 32,1 – 41,7 | trụ chứa lõm ốc (thụt vào trong từ 32,1, nhô ra ngoài tới 41,7) |

## Vật tư

- 4 trụ đồng M2 đực–cái 6 mm (góc dưới-phải chỉ giữ camera: bắt thêm 1 đai ốc M2).
- 3 trụ đệm **nylon** M2 đực–cái 5 mm + 3 vít M2 × 5 đầu bằng cho nắp.
- 2 vít M2 × 4 tự taro cho IMU.
- 2 dây **USB-C chữ L bẻ ngang**, Ø dây ≤ 4,2 mm, vỏ đầu ≤ 12,35 × 6,5 mm, phần cứng ≤ 12 mm + 6 mm theo hướng dây.
- Ốc cấy nhiệt / đai ốc cho lõm Ø8 × 8.

## In

- PLA/PETG, lớp 0,2 mm, thành 3 vòng, infill 20–30 %.
- **Thân**: đặt mặt trước (phẳng) xuống bàn in, trụ mọc lên, không cần support.
- **Viền gờ**: in 2 cái, mặt vát lên trên; dán bằng keo CA quanh 2 lỗ mắt.
- **Nắp**: trụ nhô cả hai mặt nên cần support. Đặt **mặt trong xuống bàn**, bật support "chỉ chạm bàn" (support cao 2,6 mm dưới tấm nắp); mặt ngoài in sau cùng nên đẹp.
- Thân: rãnh dây camera và cửa USB là lỗ ngang trên thành đứng — in được không support.
- Nên in thử thân trước để kiểm chiều cao ống kính thật (22,2 ± 0,5 mm); lệch thì chỉnh `LENS_H` / `LENS_RECESS`.

## Giả định cần kiểm

- Mặt sau camera trống (đã xác nhận) → phích J1/J2 (dày ~3 mm) nằm được trong khe 6 mm.
- Đầu dây USB-C chữ L nhô dưới mép camera ≤ 6,5 mm, dây Ø ≤ 4,2 mm; lớn hơn thì tăng `BOT_GAP` / `CABLE_D`.
- Chụp ống kính Ø14 ở đoạn 0–5 mm tính từ đỉnh (lỗ mặt trước Ø14,6); kiểm bằng thước kẹp, lệch thì chỉnh `LENS_HOLE_D`.
- Cổng USB-C trên Pico thò ~1,3 mm khỏi mép, tâm cao ~1,6 mm trên mặt Pico.
- Kích thước và lỗ vít board IMU thật (mặc định 20 × 16 mm, 2 lỗ cách 15 mm).

**Rev G (2026-12-01)**: dùng nguyên hộp rev F (board, lỗ vít, độ cao Pico như cũ). Không còn J1/J2: dây IMU và dây
STROBE hàn thẳng lên pad mặt dưới board, đi trong khe 6 mm giữa board và camera như cũ.

**IMU thật (2026-12-01)**: module V1.3 ~15,1 × 18,0 mm, 2 lỗ M2 cùng 1 cạnh, tâm cách ~13,95 mm (đo lại từ ảnh mặt sau theo bước chân 2,54; ảnh có thước cho 13,5
±0,5). Gắn xoay ngang (cạnh lỗ ở dưới, hàng chân ở trên). Trụ trái lỗ tròn, trụ phải lỗ **rãnh** nhận 13,2–14,7 mm
(`IMU_HOLE_SPAN`), tâm lỗ cách tâm hộp −5,25 mm theo đứng. Bản trước: `gen_enclosure_revF.py`.
Kiểm tra mặt cắt: `imu_mount_preview.png`.

**Viền mắt liền thân (2026-12-01)**: bỏ `enclosure_bezel_x2.stl`; viền Ø19 nhô 2,5 mm in liền thân. Thân in miệng hở úp
xuống bàn, mặt trước ngửa lên, support trong lòng hộp. Bản viền rời: `gen_enclosure_bezel_roi.py`.

**Rev H (2026-12-03)**: IMU lên mặt đồng sync board (hướng camera) → `IMU_ON_FRONT = False` (bỏ trụ IMU mặt trước);
Pico giữ độ cao rev G, ống đệm 10 mm. Bản IMU ở mặt trước: `gen_enclosure_revG_imu_front.py`.
