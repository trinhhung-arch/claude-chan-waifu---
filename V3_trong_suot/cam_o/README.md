# Cầm ô (che mưa)

Claude-chan cầm cây ô hồng in hình thỏ, có nơ, cười mỉm, dấu "!" bên trái. Dùng khi trời mưa (`RAIN_EMOTE` trong
`claude_chan/core/config.py`, nằm trong `WEATHER_POSES`):

- Nhắc "trời mưa, nhớ mang ô" thì cầm ô (`WEATHER_EMOTES` trong `wellbeing`).
- Nói xong thì về dáng cầm ô thay cho mỉm cười (`_done_talking` trong `character/_character.py`).
- Lúc rảnh đổi dáng thì hay chọn cầm ô, đang cầm thì 70% giữ nguyên (`idle_pose` trong `behaviors`).
- Khuya chưa uống cafe thì lim dim vẫn được ưu tiên; tạnh mưa thì về mỉm cười.
- Hạt mưa chạm mặt ô thì tan, không rơi lên mặt (`under_umbrella` trong `character/_character.py`: vòm ô là
  parabol theo tỉ lệ hình; chỉ áp dụng khi đang cầm ô, không nhảy, không bị kéo).

## Khung hình

| Ảnh | Mô tả |
|---|---|
| `cam_o.png` | cầm ô hồng, nền trong suốt, 1254px |

## Cách làm

Ảnh gốc 1254px nền đen, tóc hồng hơn các emote khác (trung vị 252,150,149 so với 253,141,127).

- Kéo màu tóc về tông chung bằng `tools/match_hair.py` với `pink_cut=251`: mặt dưới cái ô và nơ cũng hồng nhưng ngả
  tím (sắc ~245, kênh xanh dương cao hơn xanh lá ~20), tóc hồng cam (sắc ~0-3). Ngưỡng mặc định 245 chọn nhầm cả mặt
  dưới ô; 251 thì chỉ còn tóc (kể cả lọn tóc vểnh nằm trước mặt dưới ô). Sau khi chỉnh, tóc trung vị 253,141,127.
- Tách nền: vùng đen nối ra bốn mép + lỗ đen tuyền kín giữa lọn tóc (chừa vùng mặt kẻo mất lông mi).
