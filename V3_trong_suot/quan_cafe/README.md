# Quán cafe (mua cafe cho Claude-chan lúc khuya)

Khuya (0h - 5h), Claude-chan lim dim chừng 1 phút thì hỏi xin cafe, bong bóng có hai nút **Có / Không**
(30 phút tối đa hỏi một lần; 25 giây không bấm thì coi như Không, im lặng cất bong bóng).

- **Có**: quán cafe hiện ở chỗ ngẫu nhiên trên màn hình (xa nhân vật, nằm trọn trong màn hình). Rê chuột vào quán
  chừng 0.4 giây là mua được: quán biến mất, ly cafe dính theo ngay dưới con trỏ. Mang ly chạm vào người Claude-chan
  thì cô ấy uống, cảm ơn, tim bay, và tỉnh táo 60 phút (về dáng mỉm cười, đi dạo... như ban ngày, không lim dim / gục
  ngủ nữa). 90 giây chưa mang tới thì quán / ly biến mất, cô ấy hơi buồn.
- **Không**: lơ mơ nói một câu ("vậy mình chợp mắt xíu nha..."), nói xong gục xuống bàn ngủ luôn (không chờ 5 phút);
  muốn đánh thức thì bấm 3-4 lần như thường.

Không cần bấm vào quán hay ly: hai cửa sổ này cho chuột bấm xuyên qua, app chỉ dò vị trí con trỏ.

## Ảnh

| Ảnh | Mô tả |
|---|---|
| `quan.png` | quán cafe 2 tầng, biển CAFE đỏ, 95x90 ô pixel; hiện phóng 2 lần (190x180px) |
| `ly_cafe.png` | ly cafe trắng cắt từ biển hiệu, 26x13 ô; hiện phóng 3 lần (78x39px) |

Ảnh gốc 760x720, mỗi ô pixel 8x8px, mép ô bị nhoè: lấy màu ở giữa mỗi ô ra ảnh đúng lưới, bỏ mọi chỗ trùng màu nền
xanh nhạt (203,219,252) kể cả lỗ trong chữ A. Phóng to bằng NEAREST cho ô vuông sắc nét (`pixel_art()`).

## Code

- Trò chơi: `CafeRun` (`offer`, `start`, `_tick`, `_end`) trong `claude_chan/game/_cafe.py`.
- Hai nút Có / Không trong bong bóng: `Character.ask_choice`, `_choose` trong `claude_chan/character/_character.py`.
- Lúc nào hỏi: `idle_pose` trong `claude_chan/behaviors/__init__.py` (gọi `char.on_sleepy`, app gán bằng `cafe.offer`).
- Số phút: `CAFE_ASK_MINUTES`, `CAFE_AWAKE_MINUTES` trong `claude_chan/core/config.py`.
