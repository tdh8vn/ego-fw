# Kịch bản ghi dữ liệu hiệu chỉnh (Kalibr) — dùng cho mọi bộ camera

Đồng hồ: dùng số **"ĐANG GHI 00:00:xx"** ở góc trên trang xem http://localhost:8080 (PC) hoặc http://<IP box>:8080.
Khoảng cách tính theo bảng **A3** (tag 46 mm). Camera ~640×480/mắt, góc rộng (f ≈ 272 px):
bảng ở 35 cm → tag ~36 px (tốt); 70 cm → ~18 px (giới hạn xa, phiên đầu bỏ vì quá xa). **Giữ chủ yếu 30–50 cm.**

## Chuẩn bị (trước khi bấm ghi)

- [ ] Bảng A3 in 100 %, dán **phẳng** lên tấm cứng (không cong, không gợn). Đo cạnh 1 tag = 46 mm.
- [ ] Đèn: càng sáng càng tốt, chiếu đều lên bảng, **không lóa** (nghiêng bảng xem có vệt sáng không).
- [ ] Tắt mọi chương trình đang dùng camera (trang lấy nét, Camera app...).
- [ ] Mạch: camera + Pico cắm, dây USB đủ dài để đi lại ~1 m, dây không giật camera.
- [ ] Mở trang xem, thấy ảnh 2 mắt, STROBE ~30/s, có IMU.

Quy tắc chung: **chậm và dừng**. Mỗi tư thế giữ yên ~1–2 s rồi chuyển (phơi sáng vài ms → đi nhanh là nhòe).
Bảng luôn **trọn trong khung** (không cắt mép bảng) ở ít nhất 1 mắt; tốt nhất cả 2 mắt.

---

## Phiên 1 — STEREO (200 s, phơi sáng -3 ≈ 3,9 ms)

Cách làm: **camera đặt cố định** (kê trên bàn/giá), **người cầm bảng** di chuyển trước camera, mắt nhìn màn hình.
(Hoặc ngược lại: bảng dán tường, cầm camera — cũng được, nhưng cầm bảng dễ phủ góc hơn.)

| Thời gian | Làm gì |
|---|---|
| 0:00–0:05 | Bảng giữa khung, cách 40 cm, mặt bảng **thẳng** vào camera. Đứng yên. |
| 0:05–0:35 | Ở giữa, nghiêng bảng lần lượt: **trái 45° → phải 45° → ngửa lên 45° → cúi xuống 45°** (mỗi hướng ~6 s, giữ yên 2 s ở cuối). |
| 0:35–1:35 | **Phủ khung hình** — đưa bảng tới 9 ô (lưới 3×3), mỗi ô ~6 s: góc **trên-trái → trên-giữa → trên-phải → giữa-phải → dưới-phải → dưới-giữa → dưới-trái → giữa-trái → giữa**. Ở góc/mép: đẩy bảng ra **sát mép ảnh** (mép bảng chạm mép khung). **Hàng dưới làm kỹ** (lần trước thiếu). |
| 1:35–2:05 | **Xa–gần**: lại gần 25–30 cm (bảng gần kín khung) 10 s, đưa ra 60 cm 10 s, về 40 cm 10 s. |
| 2:05–2:45 | **Xoay quanh trục nhìn** (như vặn vô lăng) 0° → 45° → 90° ở các vị trí: giữa, 4 góc. Kết hợp nghiêng nhẹ. |
| 2:45–3:20 | **Bù chỗ thiếu**: 4 góc + **hàng dưới** lần nữa, bảng nghiêng ~30°. |

Kiểm nhanh sau khi ghi (Claude chạy): số ảnh thấy bảng, độ phủ 4×4 ô của mỗi mắt, cỡ tag (px).

---

## Phiên 2 — CAMERA–IMU (90 s, phơi sáng -4 ≈ 2,25 ms) — CẦN ĐÈN SÁNG

Cách làm: **bảng dán cố định trên tường/bàn** (không được xê dịch suốt phiên), **người cầm mạch** (camera + sync board
cùng khối, IMU gắn cứng) và chuyển động. Cách bảng 40–60 cm, bảng luôn trong khung.

| Thời gian | Làm gì |
|---|---|
| 0:00–0:05 | Cầm mạch **đứng yên tuyệt đối**, nhìn thẳng bảng. |
| 0:05–0:20 | **Quay** (giữ tâm camera gần chỗ cũ): **lắc trái-phải** (yaw) ×5 → **gật lên-xuống** (pitch) ×5 → **nghiêng đầu trái-phải** (roll) ×5. Biên độ ~±20–30°, ~1 lần/giây. |
| 0:20–0:35 | **Tịnh tiến** (giữ hướng nhìn): **trái-phải** ×5 (~±15 cm) → **lên-xuống** ×5 → **tới-lui** ×5 (40↔60 cm). |
| 0:35–1:20 | **Trộn tự do**: vừa quay vừa tịnh tiến, đủ cả 6 hướng, đổi tốc độ (chậm ↔ vừa). Nhanh vừa phải: ảnh không nhòe trên trang xem. Bảng không ra khỏi khung. |
| 1:20–1:30 | **Đứng yên tuyệt đối** tới khi hết giờ. |

Lưu ý: không đập/va mạch, không để dây USB kéo giật. Nếu bảng ra khỏi khung > 2 s → làm lại phiên.

---

## Sau khi ghi (Claude làm)

`align.py` → `export_kalibr.py` (stereo: `--every 8 --gray`; IMU: không `--every`) → `kalibr_bagcreater` →
`kalibr_calibrate_cameras` / `kalibr_calibrate_imu_camera` (Docker trong WSL, xem `docs/tien_do/3_hieu_chinh.md`).
Kết quả lưu vào thư mục của bộ (vd `calib/cam2/`).
