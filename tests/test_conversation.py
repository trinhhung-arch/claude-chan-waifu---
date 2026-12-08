"""Nối mạch trò chuyện: chạy luồng nói chuyện thật (brain._loop.worker) với đồng hồ giả, model giả (ghi lại lời dặn +
lịch sử gửi đi), không chụp màn hình thật, không ghi ký ức, không đụng file dữ liệu thật."""
import contextlib
import queue
import random
import tempfile
import time as real_time
from pathlib import Path
from types import SimpleNamespace as NS

from PIL import Image

import claude_chan.brain._loop as L
from claude_chan.core import State, config
from claude_chan.core.config import CHITCHAT_SEEDS

T0 = 1_000_000.0
CODE, VIDEO = "main.py - Visual Studio Code", "Lofi beats - YouTube - Google Chrome"
Q = "Giữa trà sữa với cà phê thì bạn chọn cái nào?"


@contextlib.contextmanager
def patched(obj, **kw):
    old = {k: getattr(obj, k) for k in kw}
    try:
        for k, v in kw.items():
            setattr(obj, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


def sim(said, ask, ask_at, away=None, title=lambda el: CODE, seconds=None, lines=None):
    """Claude-chan tự nói `said` (lần đầu, ~giây 60; các lần sau trùng câu nên bị lọc) hoặc lần lượt `lines`; người dùng
    gửi `ask` lúc giây ask_at; away = (từ, tới) giây rời máy. -> [(lời dặn, lịch sử)] gửi model, [lời dặn tự nói]."""
    clock, answers, comments, st = [T0], [], [], State()

    def get(timeout=1):
        clock[0] += 1
        el = clock[0] - T0
        if away:
            (st.sleeping.set if away[0] <= el < away[1] else st.sleeping.clear)()
        if ask is not None and el == ask_at:
            return ask
        if el > (seconds or ask_at + 2):
            raise SystemExit
        raise queue.Empty

    def comment(prompt, jpeg, asks, history=(), activity=True):
        comments.append(prompt if jpeg is None else None)  # jpeg None: lượt chuyện phiếm
        line = next(lines) if lines else said
        return (line, "le_luoi", "code") if activity else (line, "le_luoi", None)

    def chat(client, prompt, jpeg=None, history=(), **k):
        answers.append((prompt, list(history)))
        return "ok", "mim_cuoi", [], None, None

    fake_time = NS(time=lambda: clock[0], strftime=real_time.strftime, localtime=real_time.localtime,
                   perf_counter=lambda: clock[0], sleep=lambda s: None)
    screen = lambda: Image.new("RGB", (64, 36), tuple(random.randint(0, 255) for _ in range(3)))  # màn hình luôn đổi
    with patched(L, time=fake_time, MOCK=False, ANSWER_ON=True, COMMENT_ON=True, COMMENT_GAP=60, log=lambda m: None,
                 idle_seconds=lambda: 999, fullscreen=lambda: False, screenshot=screen, now_playing=lambda: None,
                 active_title=lambda: title(clock[0] - T0), comment=comment, chat=chat, remember=lambda facts: None):
        try:
            L.worker(NS(put=lambda item: None), NS(get=get, empty=lambda: True), st)
        except SystemExit:
            pass
    return answers, comments


said_in = lambda answers, text: any(h["content"] == text for h in answers[-1][1])
noted = lambda answers: "phút trước bạn đã hỏi người dùng" in answers[-1][0]

# C1. gõ đáp lại 2 phút sau câu tự nói, cùng việc: câu đó nằm trong lịch sử (nói tiếp đúng mạch)
a, _ = sim("Code chăm ghê, nãy giờ chưa nghỉ luôn.", "ừ mệt thật", 180)
assert said_in(a, "Code chăm ghê, nãy giờ chưa nghỉ luôn.") and not noted(a)
# C2. câu tự hỏi, 12 phút sau mới gõ "cà phê": không chắc là đáp lại -> nhắc model kèm số phút
a, _ = sim(Q, "cà phê", 60 + 12 * 60)
assert noted(a) and Q in a[-1][0] and a[-1][0].startswith("Khoảng 12 phút") and not said_in(a, Q)  # nhắc ở đầu lời dặn
# C3. câu tự nói không phải câu hỏi, 12 phút sau: thôi, coi như chuyện mới
a, _ = sim("Code chăm ghê, nãy giờ chưa nghỉ luôn.", "cà phê", 60 + 12 * 60)
assert not noted(a) and not said_in(a, "Code chăm ghê, nãy giờ chưa nghỉ luôn.")
# C4. câu tự hỏi nhưng ngồi máy liền 35 phút mới gõ: quá 30 phút, coi như chuyện mới
a, _ = sim(Q, "cà phê", 60 + 35 * 60)
assert not noted(a) and not said_in(a, Q)
# C5. câu tự hỏi, rời máy 40 phút (đi vệ sinh, đi ăn): giờ vắng không tính -> vẫn nhắc, chỉ tính ~11 phút ngồi máy
a, _ = sim(Q, "cà phê", 120 + 40 * 60 + 600, away=(120, 120 + 40 * 60))
assert noted(a) and "Khoảng 11 phút" in a[-1][0]
# C6. bấm bong bóng để trả lời, 2 tiếng sau: luôn gửi kèm câu hỏi gốc
a, _ = sim(Q, ("reply", "cà phê", Q), 60 + 2 * 3600)
assert said_in(a, Q) and not noted(a) and a[-1][0].count('"cà phê"') == 1
# C7. đổi tab rồi mới đáp trong 5 phút: câu thường thì thôi; câu hỏi thì vẫn nhắc model (đổi tab cũng không sao)
switch = lambda el: CODE if el < 100 else VIDEO
a, _ = sim("Code chăm ghê, nãy giờ chưa nghỉ luôn.", "ừ", 200, title=switch)
assert not said_in(a, "Code chăm ghê, nãy giờ chưa nghỉ luôn.") and not noted(a)
a, _ = sim(Q, "cà phê", 200, title=switch)
assert noted(a)

# C8. chuyện phiếm: mỗi lượt bốc một ý gợi chuyện khác nhau trong kho (~200 ý), ghi vào file tạm (không đụng file thật)
words = "mèo chó biển núi mưa nắng trà sữa bánh kẹo phim nhạc game sách hoa trăng sao gió mây cây lá đèn ghế".split()
random.seed(5)
lines = iter([" ".join(random.sample(words, 5)) + "?" for _ in range(200)])  # mỗi câu một kiểu, khỏi bị lọc trùng
with tempfile.TemporaryDirectory() as d, patched(config, CHITCHAT_USED_FILE=Path(d) / "used.txt"):
    _, comments = sim(None, None, 0, seconds=3 * 3600, lines=lines)
    chit = [p for p in comments if p]
    seeds = [next(s for s in CHITCHAT_SEEDS if s in p) for p in chit]
    assert len(chit) >= 3 and len(set(seeds)) == len(seeds), seeds
    assert len((Path(d) / "used.txt").read_text(encoding="utf-8").splitlines()) == len(seeds)
