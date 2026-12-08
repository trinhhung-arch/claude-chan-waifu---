# Bấm điện thoại (dáng rảnh rỗi)

Lâu không nói gì, Claude-chan thỉnh thoảng đổi sang dáng ngồi ôm gối bấm điện thoại. Đây là một trong các dáng rảnh
rỗi trong `IDLE_POSES`, cùng với mỉm cười, suy tư và lè lưỡi. Người dùng nhắn câu tán gẫu thì cũng cầm điện thoại
bấm bấm như đang nhắn lại, kèm bong bóng "đang gõ" (`Character.start_thinking`).

## Khung hình

| Khung | Ảnh | Mô tả |
|---|---|---|
| 0 | `1_nhac_ngon.png` | ngón trỏ nhấc lên (khung nghỉ) |
| 1 | `2_chi_xuong.png` | ngón trỏ chỉ xuống màn hình |
| 2 | `3_cham_man_hinh.png` | ngón trỏ duỗi ra chạm màn hình |

Ba ảnh là cùng một bản vẽ, chỉ khác ngón tay, nên lúc gõ chỉ có ngón tay động. Ảnh gốc 1024px nền trắng: kéo màu tóc
về tông chung (253,141,127) bằng `tools/match_hair.py`, tách nền trắng nối ra mép trên/trái/phải và các lỗ nền kín trong tóc (giữ lòng trắng mắt, vệt sáng kẹp tóc, lòng bong bóng
"..."), rồi phóng lên 1254px như các emote khác.

## Nhịp

1. Gõ 2-6 cái liền, mỗi cái: chỉ xuống 0.06s, chạm 0.1-0.15s, chỉ xuống 0.06s, nhấc 0.09-0.17s.
2. Ngừng đọc màn hình 1-4 giây (ngón nhấc).
3. Lặp lại cho tới khi đổi sang dáng khác.

## Code

- Danh sách ảnh: `PHONE_FRAMES`, `PHONE_EMOTE`, `IDLE_POSES` trong `claude_chan/core/config.py`.
- Nạp ảnh: `emote_frames()` trong `claude_chan/character/_art.py`.
- Nhịp gõ: `Character._tap` trong `claude_chan/character/_character.py`.
