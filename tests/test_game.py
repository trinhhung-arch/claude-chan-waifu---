"""game: đồ ăn đặt xa nhân vật, trong màn hình; mỗi bước đi đúng hướng, không vượt đích."""
import math
import random

from claude_chan.game import far_spot, step

rnd = random.Random(1)
work, mouth = (0, 0, 1920, 1040), (1700, 950)
for _ in range(50):
    x, y = far_spot(work, mouth, rnd)
    assert 60 <= x <= 1860 and 60 <= y <= 980 and math.dist((x, y), mouth) >= 350
assert far_spot((0, 0, 400, 300), (200, 150), rnd)  # màn hình bé: vẫn ra một chỗ
assert step(0, 0, 300, 400, 50) == (30.0, 40.0)
assert step(0, 0, 3, 4, 50) == (3, 4)  # gần hơn một bước: tới luôn, không lố

# quán cafe nằm trọn trong màn hình, xa nhân vật
from claude_chan.game import shop_spot
for _ in range(50):
    x, y = shop_spot(work, 190, 180, mouth, rnd)
    assert 0 <= x <= 1920 - 190 and 0 <= y <= 1040 - 180 and abs(x + 95 - mouth[0]) + abs(y + 90 - mouth[1]) >= 400
assert shop_spot((0, 0, 150, 100), 190, 180, (75, 50), rnd) == (0, 0)  # màn hình bé hơn quán: góc trên trái
