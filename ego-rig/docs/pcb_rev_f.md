# Sync board rev F — MẠCH 1 LỚP (làm trong ngày) (2026-12-01)

Rev F = rev E chuyển sang **đồng 1 mặt, không via**: Pico (bản USB-C) cắm qua **hàng rào chân xuyên lỗ**, hàn ở mặt đồng
(mặt dưới); Q1/R/C (0805) và J1/J2 (SMD) cùng ở mặt đồng. Làm được bằng phay CNC hoặc ủi mạch trong ngày.
Rev E (2 lớp, Pico hàn dán): `docs/pcb_rev_e.md`, `hardware/sync_board_revE/`.

File KiCad 10: `hardware/sync_board/` — `gen_board.py` (đặt linh kiện, gán net, **đi tay 6 đường J2 → Pico, khóa**),
`route.py` (`SINGLE_LAYER = True`: cấm đồng lớp trên, Freerouting đi phần còn lại ở mặt dưới, đổ GND mặt dưới),
`make_schematic.py` (sơ đồ nguyên lý PDF).

Kết quả: 0 via, 0 đường lớp trên, 71 đoạn dây mặt dưới; DRC **0 lỗi điện, 0 chưa nối** (còn cảnh báo vùng chừa lỗ
vít/Pico). Dây 0,4 mm (3V3 0,8 mm), khe ≥ **0,5 mm** (đủ rộng để ủi mạch; J1/J2 pad 0,7 mm, khe giữa chân 0,55 mm), pad chân Pico Ø1,9 (khoan 1,0). Bản khe 0,35 mm cũ: `hardware/sync_board_revF_035/`.

## Khác rev E

| | rev E | rev F |
|---|---|---|
| Lớp đồng | 2, có via | **1 (mặt dưới)**, không via |
| Pico | hàn dán castellated | **cắm hàng rào chân** (cao thêm 2,5 mm) |
| J1/J2 | mép trên, miệng quay vào | **giữa 2 hàng chân Pico**, miệng quay lên |
| Thứ tự J2 | 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND | **1 SDO, 2 CS, 3 GND, 4 SCLK, 5 SDI, 6 3V3, 7 INT1** |
| R/C | 0603 | 0805 (dễ hàn tay) |
| Hộp | thân 37,2 mm, trụ nylon 5 mm | thân **40,9 mm**, trụ nylon **10 mm** |

## Xuất file (`hardware/sync_board/fab/`)

- `sync_board_revF_1lop_gerber.zip`: B.Cu, B.Mask, Edge.Cuts, `.drl` (phay CNC).
- `ui_mach_mat_duoi_IN_THANG_1-1.pdf`: in laser **100 %** để ủi (đã kiểm: ra đúng 80,1 × 25,1 mm); `..._LAT_GUONG_1-1.pdf`
  cho phim cảm quang nếu cần ảnh lật.
- `lap_rap_mat_tren_Pico.pdf`, `lap_rap_mat_duoi_dong.pdf`, `bom.csv`, `positions.csv`.

Gói gửi xưởng: `deliverables/ego-rig_goi_gui_xuong_revF_2026-12-01.zip`.
Firmware: `fw_main` build với `-DSTROBE_INVERTED=1`.
