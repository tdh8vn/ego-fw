# EGO-RIG — hồ sơ gửi xưởng (cập nhật 2026-12-01, rev F)

Thiết bị: camera stereo (TYVCAM-F2439GS-2, AR0234) + board đồng bộ (Raspberry Pi Pico) + IMU ICM-45686, trong 1 hộp in 3D.
Đầu ra: **2 dây USB-C** (camera và Pico) chui ra **cùng 1 lỗ** ở thành phải hộp.

## Thư mục

| Thư mục | Nội dung | Việc của xưởng |
|---|---|---|
| `1_mach_in_1_lop_revF/` | **Mạch in 1 lớp** (làm trong ngày: phay CNC hoặc ủi mạch) | Làm board + hàn |
| `1b_du_phong_mach_2_lop_revE/` | Mạch 2 lớp (đặt xưởng PCB, 1–3 ngày) — **chỉ dùng nếu không làm rev F** | — |
| `2_hop_in_3D/` | Hộp in 3D (STL) + bản vẽ kích thước — **theo rev F** | In 3D, lắp ráp |
| `3_IMU/` | Yêu cầu đấu dây và gắn IMU | Hàn dây + gắn module IMU khách mang đến |

## 1. Mạch in 1 lớp rev F (`1_mach_in_1_lop_revF/`)

**Đồng chỉ ở 1 mặt (mặt dưới), không có via.** Board 80 × 25 mm, khoét góc dưới-phải, phíp đồng 1 mặt dày 1,6 mm.
Dây rộng 0,4–0,8 mm, khe hở ≥ **0,5 mm** (dễ ủi mạch), phần còn lại đổ đồng GND.

Cách làm (chọn 1):
- **Phay CNC**: `sync_board_revF_1lop_gerber.zip` (B.Cu = lớp đồng, Edge.Cuts = viền, `.drl` = lỗ khoan; lỗ
  không cần mạ). Viền và chỗ khoét góc phay theo Edge.Cuts.
- **Ủi mạch (chuyển mực máy in laser)**: in `ui_mach_mat_duoi_IN_THANG_1-1.pdf` **tỉ lệ 100 % (Actual size, không
  co giãn)** lên giấy bóng, úp mặt mực xuống mặt đồng, ủi, ăn mòn. Kiểm tra bản in: board phải đo đúng **80 × 25 mm**.
  Bản `LAT_GUONG` dùng cho phương pháp phim cảm quang nếu tiệm yêu cầu ảnh lật.
- Lỗ: chân Pico Ø1,0 mm; lỗ vít M2 Ø2,2 mm.

Linh kiện (`BOM.csv`, vị trí: `lap_rap_mat_tren_Pico.pdf`, `lap_rap_mat_duoi_dong.pdf`, `vi_tri_linh_kien_CPL.csv`):

| Ref | Linh kiện | Gói | Mặt |
|---|---|---|---|
| U1 | Raspberry Pi Pico **bản cổng USB-C**, **cắm qua hàng rào chân đực 2,54 mm** (chân xuyên lỗ, hàn ở mặt đồng) | xuyên lỗ | trên |
| Q1 | MMBT3904 (2N3904 dán) | SOT-23 | dưới (mặt đồng) |
| R1, R2 | 4,7 kΩ | 0805 | dưới |
| R4 | 47 kΩ | 0805 | dưới |
| C1 | 10 µF | 0805 | dưới |
| C2 | 100 nF | 0805 | dưới |
| J1 | Đầu cắm 1,25 mm 2 chân SMD nằm ngang (Molex PicoBlade 53261-0271 hoặc tương đương) | SMD | dưới |
| J2 | Đầu cắm 1,25 mm 7 chân SMD nằm ngang (53261-0771 hoặc tương đương) | SMD | dưới |

Lưu ý hàn:
- Pico nằm **mặt trên**, chân hàng rào xuyên xuống, hàn ở **mặt đồng**. **Cổng USB-C của Pico quay về phía chỗ khoét góc.**
  Cắt chân thừa còn ~2 mm sau khi hàn (khe dưới board chỉ 6 mm).
- J1, J2 hàn ở mặt đồng, nằm **giữa 2 hàng chân Pico**, miệng cắm quay lên (về phía hàng chân 1–20).
- **Thứ tự chân J2 của rev F khác rev E** — xem `3_IMU/yeu_cau_IMU.md`.
- 3 lỗ M2 ở góc; 2 lỗ bên trái sát chân Pico: dùng **trụ/vít nylon**.
- Kiểm tra trước khi cắm: không chạm chập giữa các đường cạnh nhau (khe 0,5 mm), đặc biệt quanh J2.

Khác: `so_do_nguyen_ly.pdf`, `netlist.csv`, `sync_board.kicad_pcb` (KiCad 10), `sync_board_revF.step`, `anh_3D_*.png`.

## 2. Hộp in 3D (`2_hop_in_3D/`) — đã chỉnh cho rev F

- `enclosure_body.stl`, `enclosure_lid.stl`, `enclosure_bezel_x2.stl` (**in 2 cái**); `ban_ve_hop_kich_thuoc.pdf`;
  `gen_enclosure.py` để chỉnh tham số.
- Ngoài: 84,2 × 37,2 × 40,9 mm (+ mắt nhô 3 mm phía trước, trụ lồi 3,3 mm phía sau).
- PETG (hoặc PLA), lớp 0,2 mm, infill ≥ 40 %. Thân: mặt trước xuống bàn, không support. Nắp: mặt trong xuống bàn,
  support chạm bàn.

Vật tư lắp: 4 trụ đồng M2 đực–cái 6 mm; 3 trụ **nylon** M2 đực–cái **10 mm**; 3 vít M2 × 5 đầu bằng; 2 vít M2 × 4 tự taro
(IMU); 1 đai ốc M2; 2 **dây USB-C chữ L bẻ ngang** (dây Ø ≤ 4,2 mm, vỏ đầu ≤ 12,35 × 6,5 mm); keo CA.

Thứ tự lắp:
1. Dán 2 viền gờ quanh 2 lỗ mắt ở mặt trước hộp.
2. Gắn IMU vào 2 trụ giữa 2 mắt (xem `3_IMU/`), cắm sẵn dây IMU.
3. Đặt camera vào (mắt chui qua 2 lỗ), bắt 4 trụ đồng 6 mm qua 4 lỗ góc camera vào 4 trụ in.
4. Cắm dây USB-C chữ L vào cổng USB-C camera (mép dưới mặt trước camera), dây đi dọc đáy hộp ra thành phải.
5. Cắm dây STROBE (header camera: chân Strobe, GND) vào J1 và dây IMU vào J2 (mặt dưới sync board); đặt sync board lên
   3 trụ đồng (góc dưới-phải không có board — bắt đai ốc M2 giữ camera), bắt 3 trụ nylon 10 mm.
6. Cắm dây USB-C chữ L vào cổng Pico (đầu chữ L nằm ở chỗ khoét góc), dây đi xuống đáy.
7. Đặt **cả 2 dây USB** vào **lỗ ra chung** ở thành phải (sát đáy), đóng nắp, bắt 3 vít M2 × 5.

## 3. IMU (`3_IMU/yeu_cau_IMU.md`)

Khách mang module IMU đến. Xưởng hàn dây 1,25 mm 7 chân theo bảng **rev F** trong file và gắn lên 2 trụ ở mặt trước hộp
(chỉnh trụ theo lỗ module thật nếu cần).

## Cần xác nhận với khách

- Pico bản USB-C của khách: cổng thò ~1,3 mm khỏi mép board, tâm cổng cao ~1,6 mm so với mặt Pico.
- Header camera: chân **Strobe** và **GND** (tài liệu hãng: chân 4 Strobe, chân 5 GND) → cáp vào J1.
- Firmware build với `-DSTROBE_INVERTED=1` (khách tự nạp).
