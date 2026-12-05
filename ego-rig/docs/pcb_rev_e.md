# Sync board rev E — dùng cổng USB-C có sẵn của Pico (2026-12-01)

Pico (bản có cổng USB-C) cắm dây USB-C chữ L **ngay trong hộp**; board khoét góc dưới-phải để đầu dây nằm gọn.
Không hub, không J4. Các bản cũ: rev D `docs/pcb_rev_d.md` + `hardware/sync_board_revD/`, rev C, rev B.

File KiCad 10: `hardware/sync_board/` (sửa script rồi chạy lại):

    python.exe (KiCad) gen_board.py   # đặt linh kiện + gán net
    python.exe (KiCad) route.py       # Freerouting đi dây + đổ đồng GND hai mặt

Kết quả: `sync_board.kicad_pcb`, `fab/sync_board_gerber.zip`, `fab/bom.csv`, `fab/positions.csv`, `render_*.png`.
DRC: **0 lỗi điện, 0 chưa nối**; còn cảnh báo vùng chừa lỗ vít H1/H3 chồng vùng chừa Pico (khoảng đồng thật ~1 mm).

## Cơ khí

- Viền 80 × 25 mm, **khoét góc dưới-phải** từ x = 55 mm (còn dải 4,5 mm ở mép trên). 3 lỗ M2 trùng lỗ camera
  (trên-trái, trên-phải, dưới-trái); lỗ dưới-phải bỏ.
- Mặt trên (quay ra sau): Pico hàn dán, **cổng USB-C của Pico quay sang phải**, thò vào chỗ khoét.
- Mặt dưới (quay vào camera): J1, J2 miệng quay vào trong (phích nằm trong khe camera–board); Q1, R1, R2, R4, C1, C2.
- Pad TP2/TP3 dưới Pico thu nhỏ, không nối (USB đi qua cổng của Pico).

## Linh kiện (8 dòng BOM)

| Ref | Linh kiện | Gói | Ghi chú |
|---|---|---|---|
| U1 | Raspberry Pi Pico **bản USB-C** | castellated | nguồn + USB qua cổng của Pico |
| Q1 | MMBT3904 | SOT-23 | chuyển mức STROBE 1,8 → 3,3 V, **đảo pha** |
| R1 / R4 / R2 | 4,7 kΩ / 47 kΩ / 4,7 kΩ | 0603 | bazơ nối tiếp / bazơ → GND / colectơ kéo lên 3V3 |
| J1 | 1,25 mm 2 pin (PicoBlade / "JST 1.25") | SMD ngang | 1 STROBE, 2 GND |
| J2 | 1,25 mm 7 pin | SMD ngang | 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND |
| C1, C2 | 10 µF + 100 nF | 0805/0603 | 3V3 cho IMU |

## Lưu ý

- Firmware: build `fw_main` với `-DSTROBE_INVERTED=1`.
- Footprint KiCad là Pico chuẩn (chân giống hệt); bản USB-C chỉ khác cổng. **Kiểm** Pico USB-C thật: cổng có thò
  ~1,3 mm khỏi mép board và tâm cổng cao ~1,6 mm trên mặt Pico (dùng cho hộp).
- Dây Pico: USB-C chữ L **bẻ ngang** (dây ra song song mặt board, hướng xuống đáy hộp).
