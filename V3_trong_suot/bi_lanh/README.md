# Bị lạnh (ngày lạnh / có tuyết)

Khi thời tiết thật (Open-Meteo, thành phố trong Cài đặt) lạnh từ `COLD_C` độ trở xuống (mặc định 15°C) hoặc có tuyết:

- Nhắc mặc ấm ("Lạnh 12°C đó, mặc thêm áo ấm nha~") với dáng này.
- Nói xong về dáng này thay cho mỉm cười; lúc rảnh đổi dáng thì phần lớn thời gian vẫn co ro trong khăn.
- Đang ở dáng này thì lúc nào cũng run nhè nhẹ (lệch ngang ±1px qua lại mỗi 60ms), 4-9 giây lại một đợt run mạnh
  (lắc ngang ±3px, đổi bên mỗi khung, ~0.4 giây).
- Thở ra khói liên tục: 18 khung (khung vẽ 0.2 giây, khung chuyển 0.11 giây, khung khói mờ dần 0.15 giây); khung chưa
  có khói giữ 0.7 giây (nghỉ giữa hai hơi thở); một vòng chừng 3.2 giây.
- Ngày lạnh còn có 7 bông tuyết lác đác rơi chậm quanh người (không phải tuyết thật; trời có tuyết thật thì 26 bông).
- Trời ấm lên thì về dáng mỉm cười như thường. Ban đêm (lim dim / gục ngủ) vẫn ưu tiên dáng buồn ngủ.

## Khung hình

| Ảnh | Mô tả |
|---|---|
| `tho_01, 04, 07, 10, 13` | 5 khung vẽ: chưa thở (không khói, khung nghỉ) -> vừa thở ra -> khói nhỏ ở miệng -> phả ra -> khói to nhất |
| `tho_02-12` (trừ khung vẽ) | 2 khung chuyển dần (1/3, 2/3) giữa mỗi cặp khung vẽ |
| `tho_14-18` | khói "to nhất" (khung 13) mờ dần tại chỗ (còn 80%, 60%, 40%, 22%, 8%) rồi về khung 01 |

Bạn vẽ thêm 2 khung "tan dần", "gần hết" (ảnh 75, 76) nhưng không dùng làm khung riêng: chạy hết thì khói như tua ngược,
nên chỉ dừng ở khói "to nhất" (khung 13) rồi cho khói đó mờ dần.

Ảnh gốc 1024px nền đen, 7 khung (78, 77, 72-76) gần như trùng nhau (ngoài khói chỉ lệch vài điểm do vẽ lại). Phóng 1254px, kéo màu
tóc bằng `tools/match_hair.py`; tách nền trên khung 1 (khung không khói; vùng đen nối ra mép + lỗ đen tuyền kín ngoài vùng mặt).
Vùng khói: mảng khác nhau lớn nhất giữa các khung (góc dưới trái), nới rộng và làm mềm mép; ngoài vùng đó mọi khung
lấy y hệt khung 1 nên không nháy. Trong vùng khói:

- Khói bay ra ngoài người (trên nền đen) đổi thành hơi trắng xanh, càng sáng càng đục (nền trong suốt chỉ có đục /
  không nên khói mỏng thì mất, khói dày thành mảng trắng).
- Khói chỉ làm sáng lên: chỗ khói xám làm tối hơn khung 1 (vạch run, tóc) thì giữ khung 1.
- Khung chuyển: trộn màu + độ đục của hai khung vẽ liền nhau theo tỉ lệ 1/3, 2/3.

## Code

- Tên ảnh: `COLD_FRAMES`, `COLD_EMOTE` trong `claude_chan/core/config.py`; nạp ở `emote_frames()` (`claude_chan/character/_art.py`).
- Dáng nghỉ ngày lạnh: `Character._done_talking`; thở ra khói: `Character._steam`; run nhẹ liên tục: `Character._tremble`; đợt run mạnh: `Character._shiver`;
  tuyết lác đác: `Character.set_weather` / `_weather_tick` (`claude_chan/character/_character.py`).
- Đổi dáng lúc rảnh: `idle_pose` trong `claude_chan/behaviors/__init__.py`.
- Câu nhắc: `check_sky`, `WEATHER_EMOTES` trong `claude_chan/wellbeing/__init__.py`.
