# Gà gật (mặt ngáp `ngap`)

Lúc Claude-chan đang ở mặt ngáp (`V3_trong_suot/ngap.png`), thay vì chớp mắt nhanh thì thỉnh thoảng gà gật: mí mắt sụp xuống từ từ.

## Khung hình (theo thứ tự mí sụp dần)

| Nấc | Ảnh | Mô tả |
|---|---|---|
| 0 | `../ngap.png` | mắt mở |
| 1 | `1_nham_1_4.png` | mí sụp 1/4 |
| 2 | `2_nham_2_4.png` | mí sụp 2/4 |
| 3 | `3_lim_dim.png` | lim dim (sụp 3/4) |
| 4 | `../ngap_chop.png` | nhắm hẳn (cũng là ảnh chớp mắt của `ngap`) |

Ảnh 1-3 vẽ từ ảnh gốc nền đen 1024px: tách nền, phóng 1.23 lần cho khớp `ngap.png` (1254px). Ảnh 1 và 2 chỉ lấy vùng mắt
dán lên `ngap.png` để miệng ngáp giữ nguyên, không nhấp nháy giữa các nấc.

## Nhịp (một lần gà gật)

1. Mở lờ đờ 9-16 giây.
2. Hạ dần 0 -> 3 (mỗi nấc 0.22s), giữ lim dim 0.4-0.8s.
3. Hé lên 3 -> 1 (mỗi nấc 0.11s), giữ 0.35s.
4. Sụp dần 1 -> 4 (mỗi nấc 0.24s); lúc nhắm hẳn có 1-2 chữ z bay lên, giữ 1.1-1.7s.
5. Mở ra 4 -> 0 (mỗi nấc 0.09s), rồi lặp lại.

## Code

- Danh sách ảnh: `DROWSY_LIDS` trong `claude_chan/core/config.py`.
- Nạp ảnh: `emote_frames()` trong `claude_chan/character/_art.py`.
- Nhịp mí: `Character._blink` trong `claude_chan/character/_character.py`.
