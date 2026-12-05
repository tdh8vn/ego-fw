# EGO-RIG — hướng dẫn cho Claude

Rig đeo đầu ghi dữ liệu egocentric: camera stereo + IMU, đồng bộ phần cứng bằng Pico, ghi trên TV box.
Code và tài liệu nằm trong `ego-rig/` (xem `ego-rig/README.md` cho kiến trúc và cấu trúc thư mục).

## Lấy context từ đâu

Công việc chia theo 4 mảng; mỗi mảng có 1 file tiến trình. **Đầu session: đọc file của mảng đang làm.
Cuối mỗi phần việc: cập nhật trạng thái và danh sách "Còn lại" trong file đó.**

| Mảng | File tiến trình | Tài liệu / code chính |
|---|---|---|
| Quy tắc chung + mục lục | `ego-rig/docs/tien_do/README.md` | — |
| 1. Mạch (sync board) + firmware Pico | `ego-rig/docs/tien_do/1_mach.md` | `ego-rig/docs/pcb.md`, `wiring.md`, `protocol.md`; `ego-rig/hardware/sync_board/`, `ego-rig/firmware/` |
| 2. Hộp in 3D | `ego-rig/docs/tien_do/2_hop_3d.md` | `ego-rig/hardware/enclosure/gen_enclosure.py`, gói in mới nhất `ego-rig/hardware/hop_in_3d_*.zip` |
| 3. Đồng bộ + hiệu chỉnh camera/IMU (Kalibr) | `ego-rig/docs/tien_do/3_hieu_chinh.md` | `ego-rig/docs/align_kalibr.md`, `sync_test.md`; `ego-rig/host/align.py`, `export_kalibr.py` |
| 4. TV box (recorder, thẻ SD, trang xem) | `ego-rig/docs/tien_do/4_box.md` | `ego-rig/docs/recorder.md`; `ego-rig/host/`, `ego-rig/armbian/` |

Không rõ đang làm mảng nào thì hỏi người dùng, hoặc đọc `ego-rig/docs/tien_do/README.md`.

## Quy tắc bắt buộc

- Trả lời bằng **tiếng Việt**. Nêu rõ giả định. Hỏi trước khi bắt người dùng thao tác phần cứng.
- TV box: chỉ SSH bằng **khóa** `root@192.168.50.40` (`ssh -o BatchMode=yes ...`). **Không bao giờ** dùng mật khẩu,
  kể cả khi được yêu cầu.
- Mật khẩu wifi, khóa API cloud: người dùng tự gõ, Claude không nhập. Tải file về: hỏi trước. Thông tin người dùng
  là riêng tư.
- Pico: **GP21 và GP26 luôn là INPUT.**
- File sinh bằng script (`gen_board.py`, `gen_enclosure.py`, `gen_spacers.py`, `build_viewer.py`…): sửa script rồi
  chạy lại, không sửa tay file sinh ra. Trước khi sửa lớn, lưu bản sao script (đặt tên kèm ngày).
- Windows: chạy Python có in tiếng Việt với `PYTHONIOENCODING=utf-8`. Script chạy trên box: đổi CRLF → LF
  (`install_recorder.sh` đã tự làm).

## Tài liệu ở thư mục gốc

- `外部触发TPT_U20_AR0234_使用说明...pdf`: hướng dẫn kích ngoài/STROBE của camera (bản dịch).
- `USB_CAM_SF_TOOL.exe`, `触发.bin`: công cụ và firmware nạp cho camera (firmware dùng thật: `60fps_strobe.bin`).
