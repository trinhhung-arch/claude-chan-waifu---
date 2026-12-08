# Buồn ngủ ban đêm (dáng đứng yên)

Từ 0h tới trước 5h sáng (`NIGHT_HOURS`), Claude-chan mắt lim dim, chữ "zzz" cạnh đầu và đứng yên dáng này. Không
đi dạo, không trốn ra rìa, không nhảy lên cửa sổ, không tự đổi dáng. Vẫn thở nhẹ như mọi dáng khác.

Im lặng `NIGHT_DOZE_MINUTES` phút (5 phút: không nói gì, không bị chọc / kéo / xoa đầu) thì gục xuống bàn ngủ.
Nói chuyện, bị kéo, được xoa đầu... vẫn đổi mặt như thường; xong chừng 10 giây thì về lại dáng lim dim, rồi lại
im 5 phút mới gục tiếp.

Đang gục ngủ thì ngủ say, không làm được gì: không nhấc lên kéo được, xoa đầu không biết, không hỏi được (bấm đúp hay
menu khay), không hỏi đoạn copy, không cho ăn file, không chơi giành đồ ăn; mọi câu tự nói (bình luận, đổi app, nhạc,
cổ vũ, tạm dừng, nhắc nghỉ, pin...) đều im (`Character.say` bỏ qua khi `dozing`). Chỉ nhắc việc đã hẹn mới dậy nhắc. Phải bấm liền 3-4 lần (mỗi lần cách nhau dưới 4 giây) mới tỉnh: mấy lần
đầu chỉ cựa mình, chữ z bay lên; lần cuối lơ mơ nói một câu rồi về dáng lim dim (`Character._poke_sleeper`).

## Khung hình

| Ảnh | Mô tả |
|---|---|
| `lim_dim.png` | mắt lim dim, mặt ỉu, ba chữ z bay cạnh đầu |
| `gat_ban.png` | gục xuống bàn học ngủ, tóc phủ kín, hai bàn tay đặt trên bàn, chữ Z to bay lên |

Không có khung chớp mắt. `lim_dim`: ảnh gốc 1024px nền đen. Tách nền: các vùng đen nối ra mép trên, trái, phải, cộng
các lỗ đen kín giữa lọn tóc (chừa vùng mặt kẻo mất lông mi). Kéo màu tóc về tông chung bằng `tools/match_hair.py`,
rồi phóng lên 1254px như các emote khác. `gat_ban`: ảnh gốc 1024px nền đen (hai bàn tay lộ ra trên bàn), tách nền đen nối ra cả bốn mép (khe giữa chân bàn
ở mép dưới cũng là nền) và mọi lỗ đen kín giữa lọn tóc, kể cả lỗ nhỏ trong vòng tóc trên đỉnh; kéo màu tóc như trên.

## Code

- Tên ảnh: `NIGHT_EMOTE`, `NIGHT_DOZE`, số phút `NIGHT_DOZE_MINUTES` trong `claude_chan/core/config.py`.
- Nạp ảnh: `emote_frames()` trong `claude_chan/character/_art.py`.
- Về dáng lim dim / gục xuống bàn lúc rảnh, tắt các trò di chuyển: `idle_pose` trong `claude_chan/behaviors/__init__.py`.
- Nói xong thì về dáng này thay vì mỉm cười: `Character._done_talking` trong `claude_chan/character/_character.py`.
