# EGO-RIG — hồ sơ gửi xưởng rev G (siêu đơn giản) — 2026-12-01

Thiết bị: camera stereo (TYVCAM-F2439GS-2) + board đồng bộ (Raspberry Pi Pico) + IMU ICM-45686, trong 1 hộp in 3D.
Đầu ra: **2 dây USB-C** (camera và Pico) chui ra **cùng 1 lỗ** ở thành phải hộp.

| Thư mục | Nội dung | Việc của xưởng |
|---|---|---|
| `1_mach_in_revG/` | Mạch in **1 lớp**, chỉ có Pico + 1 điện trở + pad hàn dây | Làm board + hàn |
| `2_hop_in_3D/` | Hộp in 3D (STL) + bản vẽ kích thước | In 3D, lắp ráp |
| `3_IMU/` | Đấu dây và gắn IMU | Hàn 7 dây + gắn module IMU khách mang đến |

## 1. Mạch in (`1_mach_in_revG/`)

**Đồng 1 mặt (mặt dưới), không via.** Board 80 × 25 mm, khoét góc dưới-phải, phíp đồng 1 mặt 1,6 mm. Dây 0,6–0,8 mm,
khe hở ≥ 0,5 mm, phần còn lại là đồng GND.

Cách làm (chọn 1):
- **Ủi mạch**: in `ui_mach_mat_duoi_IN_THANG_1-1.pdf` **tỉ lệ 100 % (Actual size)**, úp mặt mực xuống mặt đồng, ủi,
  ăn mòn. Board trên giấy phải đo đúng **80 × 25 mm**. (`LAT_GUONG` dùng cho phim cảm quang nếu cần ảnh lật.)
- **Phay CNC**: `sync_board_revG_1lop_gerber.zip` (lỗ không cần mạ).
- Khoan: 40 lỗ chân Pico Ø1,0 mm; 3 lỗ vít M2 Ø2,2 mm.

Linh kiện (`BOM.csv`):

| Ref | Linh kiện | Ghi chú |
|---|---|---|
| U1 | Raspberry Pi Pico **bản cổng USB-C** + 2 hàng rào chân đực 2,54 mm 1×20 | Pico mặt trên, chân xuyên xuống, hàn ở mặt đồng. **Cổng USB-C quay về phía chỗ khoét góc.** Cắt chân thừa còn ~2 mm |
| R1 | Trở cắm **1 kΩ 1/4 W** (470 Ω–2,2 kΩ đều được) | bẻ chân, nằm sát mặt đồng, hàn lên 2 pad vuông cách nhau 10 mm |
| — | Dây 28–30 AWG | 7 dây IMU (xem `3_IMU/`) + 2 dây camera |

Dây camera (header camera theo tài liệu hãng: chân 4 Strobe, chân 5 GND):
- **STB** ← chân **Strobe** camera; **GND_CAM** ← chân **GND** camera. Vị trí pad: `lap_rap_mat_duoi_dong.pdf`.

Kiểm tra trước khi cắm: đo không chạm chập giữa các pad IMU cạnh nhau và giữa 3V3 với GND.

Khác: `so_do_nguyen_ly.pdf`, `netlist.csv`, `sync_board.kicad_pcb` (KiCad 10), `sync_board_revG.step`, `anh_3D_*.png`.

## 2. Hộp in 3D (`2_hop_in_3D/`)

- `enclosure_body.stl` (viền quanh 2 mắt **liền thân**), `enclosure_lid.stl`; `ban_ve_hop_kich_thuoc.pdf`.
- Ngoài: 84,2 × 37,2 × 40,9 mm (+ mắt nhô 3 mm phía trước, trụ lồi 3,3 mm phía sau).
- PETG (hoặc PLA), lớp 0,2 mm, infill ≥ 40 %. **Thân: miệng hở úp xuống bàn, mặt trước ngửa lên**, bật support
  (chỉ nằm trong lòng hộp, gỡ ra sau). Nắp: mặt trong xuống bàn.

Vật tư: 4 trụ đồng M2 đực–cái 6 mm; 3 trụ **nylon** M2 đực–cái **10 mm**; 3 vít M2 × 5; 2 vít M2 × 4 tự taro (IMU);
1 đai ốc M2; 2 **dây USB-C chữ L bẻ ngang** (dây Ø ≤ 4,2 mm, vỏ đầu ≤ 12,35 × 6,5 mm).

Thứ tự lắp:
1. Gỡ sạch support trong lòng hộp (nhất là quanh 6 trụ và 2 lỗ mắt).
2. Gắn IMU vào 2 trụ giữa 2 mắt (`3_IMU/`), hàn sẵn 7 dây IMU.
3. Đặt camera vào, bắt 4 trụ đồng 6 mm qua 4 lỗ góc camera.
4. Cắm dây USB-C chữ L vào camera, dây đi dọc đáy hộp ra thành phải.
5. Hàn 7 dây IMU và 2 dây camera lên pad mặt dưới sync board; đặt board lên 3 trụ đồng (góc dưới-phải bắt đai ốc M2
   giữ camera), bắt 3 trụ nylon 10 mm.
6. Cắm dây USB-C chữ L vào Pico (đầu chữ L nằm ở chỗ khoét góc), dây đi xuống đáy.
7. Đặt **cả 2 dây USB** vào **lỗ ra chung** ở thành phải, đóng nắp, bắt 3 vít M2 × 5.

## Ghi chú cho khách

- Firmware: `fw_main` bản mặc định (`STROBE_INVERTED=0`) — giống bản đang nạp.
- STROBE 1,8 V vào thẳng Pico: đã chạy ổn khi test, nhưng thấp hơn ngưỡng bảo đảm của RP2040 (~2,0 V) — xem `docs/pcb.md`.
