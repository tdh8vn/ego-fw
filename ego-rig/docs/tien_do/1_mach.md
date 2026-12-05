# 1. Mạch (sync board) + firmware Pico — tiến trình (2026-12-05)

## Trạng thái hiện tại: rev H — đã hàn xong, đã nạp fw_main 0.3.0, chạy đúng (2026-12-05)

- **2026-12-05: thử trên mạch rev H thật (có Q1)** — OK: nhận rev H, IMU WHO_AM_I = 0xE9, 0 lỗi CRC;
  STROBE qua Q1: 241/241 xung, mất 0, chu kỳ 33325 µs (σ 0,5 µs), 30,007 fps, phơi sáng TB ≈ 16 ms (cực tính đúng).
- Pico lúc nhận đang chạy MicroPython → reset 1200 baud không vào BOOTSEL; đã dùng `machine.bootloader()` rồi chép UF2.
  Sau khi nạp fw_main thì `build.ps1 -Upload` dùng được bình thường (cổng đổi COM5 → COM6).
- **2026-12-05: thử trên TV box** (ego-recorder tự ghi, phiên `0016_20261205_100005`, ~5 phút): 0 lỗi CRC, 0 byte rác.
  STROBE 9318 xung, seq liền, chu kỳ 33322 µs σ 0,38 µs (sau 3,3 s đầu); phơi sáng 15956–15958 µs.
  Ở giây 3,2 camera khựng ~0,25 s lúc khởi động (v4l2 cũng nhảy 1 seq) — phía camera, không phải mạch.
  IMU 399,1 Hz (đặt 400 Hz), mất 0, dt σ 0,5 µs. Nằm yên 60 s: |a| = 0,998 g (σ 0,0013), gyro lệch < 0,1 dps
  (σ 0,07 dps), nhiệt ~32 °C (raw/128+25).

- 1 lớp đồng (mặt dưới, hướng camera), không via, khe ≥ 0,5 mm. 80×25 mm, khoét góc dưới-phải (đầu USB-C chữ L của
  Pico), lỗ trùng lỗ camera (76,2 × 21,2).
- IMU ICM-45686 hàn THẲNG lên mặt đồng (7 chân rời), SPI0 phần cứng GP0–GP4 (INT1 GP0, CS GP1, SCK GP2, MOSI GP3,
  MISO GP4). GP7 nối GND = firmware nhận ra rev H.
- Chuyển mức STROBE 1,8 V → 3,3 V bằng NPN Q1 (SOT-23): STB → R1 10k → base; R2 10k base–GND; collector → GP21 +
  R3 10k kéo lên 3V3. Tín hiệu ĐẢO (fw 0.3.0 tự xử lý). C1 10 µF + C2 100 nF lọc nguồn IMU.
- **2026-12-04: R2 đổi 100k → 10k** vì bên mạch chỉ có 1 mã 10k 1206 → cả R1, R2, R3 đều 10k 1206. Vẫn chạy: STROBE
  1,8 V chia đôi 0,9 V qua 5k → Ib ≈ 50 µA, Ic ≈ 0,33 mA → Q1 bão hòa dư. Lớp đồng / file ủi KHÔNG đổi.
- Cần nhắc bên mạch có Q1 (NPN SOT-23, chân 1=B 2=E 3=C — kiểm lại loại mua) và C1/C2 1206.

## File

- Nguồn: `hardware/sync_board/gen_board.py` (+ `route.py`, `make_schematic.py`) → `sync_board.kicad_pcb`.
- Gói gửi bên mạch: `hardware/gui_ben_lam_mach_revH.zip` (thư mục `hardware/goi_revH_2026-12-03/GUI_BEN_LAM_MACH/`):
  KiCad, Gerber + khoan, `UI_TAY_A4_in_100phan_tram.pdf` (in 1:1, lật gương để ủi), PNG 600 dpi, bom.csv,
  `HUONG_DAN_MACH_revH.txt`, `DOC_TRUOC.txt`.
- Gói đầy đủ: `hardware/goi_revH_2026-12-03.zip`. Hướng dẫn lắp: `hardware/sync_board/fab/HUONG_DAN_MACH_revH.txt`.
- Tài liệu: `docs/pcb.md` (rev H ở đầu), các rev cũ `docs/pcb_rev_*.md`, `docs/wiring.md`, `docs/protocol.md`.
- LƯU Ý: `GUI_BEN_LAM_MACH/lap_rap_mat_dong_IMU_linh_kien.zip` (người dùng tự nén tối 03/12) còn R2 = 100k — không gửi.

## Firmware

- `firmware/fw_main/fw_main.ino` — **fw_main 0.3.0**: tự nhận rev H (GP7=0), bắt sườn xuống STROBE, đọc IMU qua SPI0.
  Build/nạp: `firmware/build.ps1`. Kiểm tra: gõ `i` + Enter → log "co IMU, board rev H"; strobe ~30/s.
- Bản cũ: `fw_main_0.2.0_backup.ino.txt`. Các fw thử: fw_sync_test (đạt 1200/1200), fw_strobe_probe, fw_trigger_test.

## Còn lại

- [x] Nhận mạch rev H, hàn (2026-12-05).
- [x] Nạp và thử fw_main 0.3.0 trên rev H thật — đạt (xem trên).
- [x] Thử dài trên TV box — đạt (xem trên).
- [x] IMU đã hàn cứng lên sync board (2026-12-05); đã báo mảng Hộp → bản 05b bỏ trụ IMU mặt trước.
- [x] 2026-12-05: nạp fw_main 0.3.0 vào **Pico mới** board_id 4250305539333108 (đang chạy MicroPython →
  `machine.bootloader()` → chép UF2; sau nạp là COM10). Đạt: nhận rev H, WHO_AM_I = E9, `imu_present True`, IMU chạy.
  (Trước đó cắm nhầm 1 Pico khác, board_id 415032423832350f, cũng đã nạp fw_main 0.3.0 — Pico đó không có IMU,
  WHO_AM_I = 00 là bình thường.)
- [x] 2026-12-05: sau khi chỉnh nét, thử STROBE với camera trên PC (`pico_dump.py --port COM10 --sec 30 --cam 0`):
  901/901 xung, mất 0, chu kỳ 33325,4 µs (σ 0,51), 30,007 fps, phơi sáng TB 15959 µs; 0 lỗi CRC; IMU 11923 mẫu
  (~400 Hz), queue_drop 0. Đạt, giống mạch trước.
