# Tiến trình công việc EGO-RIG — chia theo mảng (cập nhật 2026-12-04)

Mỗi mảng 1 file, dùng làm điểm bắt đầu khi mở session riêng cho mảng đó:

| File | Mảng |
|---|---|
| [1_mach.md](1_mach.md) | Sync board (PCB), firmware Pico |
| [2_hop_3d.md](2_hop_3d.md) | Hộp in 3D |
| [3_hieu_chinh.md](3_hieu_chinh.md) | Đồng bộ thời gian, hiệu chỉnh camera + IMU (Kalibr) |
| [4_box.md](4_box.md) | TV box X96W: recorder, thẻ SD, trang xem góc camera |

## Quy tắc chung (mọi session)

- Trả lời tiếng Việt. Hỏi trước khi bắt người dùng thao tác phần cứng. Nêu rõ giả định.
- Box: chỉ SSH bằng khóa `root@192.168.50.40` (ethernet; wifi 192.168.50.226). KHÔNG dùng mật khẩu dù được yêu cầu.
- Mật khẩu wifi / khóa API do người dùng tự gõ. Tải file về phải hỏi trước. Thông tin người dùng là riêng tư.
- Pico: GP21 và GP26 luôn là INPUT.
- Code sinh bằng script (gen_board.py, gen_enclosure.py…): sửa script rồi chạy lại, không sửa tay file sinh ra.

## Phần cứng tóm tắt

- Camera stereo Hampo TYVCAM-F2439GS-2 (AR0234, board 80×25, 2 ống kính cách 60 mm, cầu Sunplus), firmware vá
  `60fps_strobe.bin` (R0x3270=0x0100) để có STROBE 1,8 V.
- IMU ICM-45686 module V1.3 (SPI). Pico RP2040 (bản USB-C) là đồng hồ chuẩn: gắn thời gian IMU + STROBE.
- TV box X96W (Amlogic S905W ARM64, chỉ USB 2.0, eMMC 14,6 GB) chạy Armbian, ghi dữ liệu.
