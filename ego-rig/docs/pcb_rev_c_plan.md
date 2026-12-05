# Sync board rev C — thêm hub USB (kế hoạch, 2026-12-01)

Mục tiêu: **một dây USB-C** từ TV box vào board; board chia ra camera + Pico.

## Khung cơ khí (theo bản vẽ camera TYVCAM-F2439GS-2)

- Camera PCB 80 × 25 × 1,6 mm; 4 lỗ góc Ø2,2 (vòng đồng Ø3,2) cách nhau **76,2 × 21,2 mm**; ống kính cách nhau 60 mm.
- Sync board **80 × 25 mm, cùng 4 lỗ góc** → bắt chồng sau lưng camera bằng trụ đồng M2 (≥ 6 mm, tránh đầu cắm
  USB cao 2,8 mm ở giữa mép dưới camera).

## Khối mạch mới

| Khối | Linh kiện | Ghi chú (theo datasheet CH334/CH335 V2.2) |
|---|---|---|
| Hub | **WCH CH334P**, QFN16 3×3 mm, MTT | 1 XO, 2 XI, 3 DM4, 4 DP4, 5 DM3, 6 DP3, 7 DM2, 8 DP2, 9 DM1, 10 DP1, 11 DMU, 12 DPU, 13 RESET#/CDP (để hở), 14 PGANG (để hở), 15 V5, 16 VDD33, EP = GND |
| Thạch anh | 12 MHz SMD 3225 | nối thẳng XI/XO, **tụ tải tích hợp trong chip** |
| Tụ hub | V5: 1 µF; VDD33: 10 µF + 0,1 µF | |
| Cổng vào | USB-C 16 pin (USB 2.0), CC1/CC2 mỗi chân 5,1 kΩ xuống GND | thiết bị (sink) |
| Bảo vệ | USBLC6-2SC6 trên D+/D− upstream; cầu chì PTC ~0,75–1 A trên VBUS | |
| Cổng 1 → camera | J3 JST-GH 4 pin: 5V, D−, D+, GND | cáp tự bấm sang đầu cắm USB 5 pin của camera (VCC, D−, D+, GND, GND) |
| Cổng 2 → Pico | pad TP2 (D−) / TP3 (D+) dưới Pico; 5V → VBUS (chân 40) | Pico hàn dán; **không cắm micro-USB của Pico cùng lúc** |

Giữ nguyên phần đồng bộ rev B: U2 SN74LV1T34, R1 1k, R4 100k, J1 STROBE, J2 IMU.

## Giả định cần kiểm

- Footprint/kích thước pad EP của CH334P lấy theo bản vẽ gói trong datasheet; số chân TP2/TP3 của Pico theo datasheet Pico.
- Đầu cắm USB trên camera là loại gì (bước 1,25 / 1,5 / 2,0 mm) → quyết định cáp J3.
- Dây D+/D− đi ngắn (< 25 mm); board 2 lớp 1,6 mm không đạt đúng 90 Ω vi sai, chấp nhận được với đoạn ngắn,
  hoặc đặt board 4 lớp / 1,0 mm nếu xưởng cho.
