"""Nối mạch trò chuyện: chạy luồng nói chuyện thật (brain._loop.worker) với đồng hồ giả, model giả (ghi lại lời dặn +
lịch sử gửi đi), không chụp màn hình thật, không ghi ký ức, không đụng file dữ liệu thật."""
import contextlib
import queue
import random
import tempfile
import time as real_time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS

from PIL import Image

import claude_chan.brain._loop as L
from claude_chan import memory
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


def sim(said, ask, ask_at, away=None, title=lambda el: CODE, seconds=None, lines=None, rec=None, journal="", followups="",
        plans=()):
    """Claude-chan tự nói `said` (lần đầu, ~giây 60; các lần sau trùng câu nên bị lọc) hoặc lần lượt `lines`; người dùng
    gửi `ask` lúc giây ask_at; away = (từ, tới) giây rời máy. -> [(lời dặn, lịch sử)] gửi model, [lời dặn tự nói].
    rec = {"spoken": [], "prompts": []}: ghi thêm (giây, câu) nhân vật nói ra và mọi lời dặn tự nói gửi model.
    journal: nội dung nhật ký câu nói lúc mở app.  followups: nội dung file hỏi han lúc mở app (rec["followups"]: lúc
    tắt).  plans: chuyện sắp tới model rút ra từ câu người dùng gõ."""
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
        if rec is not None:
            rec["prompts"].append(prompt)
        line = next(lines) if lines else said
        return (line, "le_luoi", "code") if activity else (line, "le_luoi", None)

    def chat(client, prompt, jpeg=None, history=(), **k):
        answers.append((prompt, list(history)))
        return "ok", "mim_cuoi", [], None, None, list(plans)

    fake_time = NS(time=lambda: clock[0], strftime=real_time.strftime, localtime=real_time.localtime,
                   perf_counter=lambda: clock[0], sleep=lambda s: None)
    screen = lambda: Image.new("RGB", (64, 36), tuple(random.randint(0, 255) for _ in range(3)))  # màn hình luôn đổi
    # nhật ký hôm nay lúc mở app = journal, file tạm: không đọc nhật ký thật (có câu hỏi hôm nay thì test chạy khác đi);
    # file hỏi han cũng tạm, giờ nào cũng được hỏi han (test chạy lúc nửa đêm vẫn vậy)
    with tempfile.TemporaryDirectory() as d, patched(config, LOG_FILE=Path(d) / "nhat_ky.txt"), \
            patched(memory, FOLLOWUP_FILE=Path(d) / "hoi_han.txt", NIGHT_HOURS=range(0)), \
            patched(L, time=fake_time, MOCK=False, ANSWER_ON=True, COMMENT_ON=True, COMMENT_GAP=60, log=lambda m: None,
                    idle_seconds=lambda: 999, fullscreen=lambda: False, screenshot=screen, now_playing=lambda: None,
                    active_title=lambda: title(clock[0] - T0), comment=comment, chat=chat, remember=lambda facts: None):
        config.LOG_FILE.write_text(journal, encoding="utf-8")
        memory.FOLLOWUP_FILE.write_text(followups, encoding="utf-8")
        try:
            L.worker(NS(put=lambda item: rec and rec["spoken"].append((clock[0] - T0, item[0]))),
                     NS(get=get, empty=lambda: True), st)
        except SystemExit:
            pass
        if rec is not None:
            rec["followups"] = memory.FOLLOWUP_FILE.read_text(encoding="utf-8")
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

# C9. hỏi han: chuyện người dùng kể hôm qua tới ngày -> lượt tự nói đầu tiên là hỏi han chuyện đó (không chụp màn hình),
# hỏi rồi thì xoá khỏi danh sách; người dùng kể chuyện sắp tới -> ghi lại (ngày hỏi = hôm sau ngày diễn ra)
from datetime import date, timedelta
today = date.today()
rec = {"spoken": [], "prompts": []}
a, comments = sim("Thi Toán sao rồi?", "mai mình phỏng vấn", 200, rec=rec, plans=[("phỏng vấn công ty A", 1)],
                  followups=f"{today}\t{today - timedelta(days=1)}\tthi cuối kỳ môn Toán\n")
assert 'chuyện sắp tới của họ: "thi cuối kỳ môn Toán", diễn ra hôm qua' in rec["prompts"][0] and comments[0] is not None
assert rec["spoken"][0][1] == "Thi Toán sao rồi?"
assert rec["followups"] == f"{today + timedelta(days=2)}\t{today}\tphỏng vấn công ty A\n"

# C8. chuyện phiếm: mỗi lượt bốc một ý gợi chuyện khác nhau trong kho (~200 ý), ghi vào file tạm (không đụng file thật)
words = "mèo chó biển núi mưa nắng trà sữa bánh kẹo phim nhạc game sách hoa trăng sao gió mây cây lá đèn ghế".split()
random.seed(5)
lines = iter([" ".join(random.sample(words, 5)) + "." for _ in range(200)])  # mỗi câu một kiểu, khỏi bị lọc trùng
with tempfile.TemporaryDirectory() as d, patched(config, CHITCHAT_USED_FILE=Path(d) / "used.txt"):
    _, comments = sim(None, None, 0, seconds=3 * 3600, lines=lines)
    chit = [p for p in comments if p]
    seeds = [next(s for s in CHITCHAT_SEEDS if s in p) for p in chit]
    assert len(chit) >= 3 and len(set(seeds)) == len(seeds), seeds
    assert len((Path(d) / "used.txt").read_text(encoding="utf-8").splitlines()) == len(seeds)

# C9. tự hỏi mà người dùng không đáp: 30 phút ngồi máy không hỏi thêm (chỉ nhận xét), lời dặn nhắc các câu đã hỏi hôm nay
assert L.question_note([], None, 0) == "" and L.ASKING.search("Có gì hay kể mình nghe với!")
# câu hỏi quên dấu ? vẫn là hỏi; tự hỏi mình ("...không ta") hay câu kể ("không đói") thì không
assert all(L.ASKING.search(s) for s in ["Ăn gì chưa đó, đừng để bụng đói nha.", "Đố bạn biết con gì ngủ nhiều nhất đó.",
                                         "Viết essay khó nhằn lắm đúng không~", "Không biết bạn có giống mình không nữa."])
assert not any(L.ASKING.search(s) for s in ["Có món gì ăn lạ miệng mà thú vị không ta.", "Mình không đói lắm.",
                                             "Code chăm ghê, nãy giờ chưa nghỉ luôn."])
assert "CHƯA trả lời" in L.question_note(["Ăn sáng chưa?"], 100.0, 160.0) and "Ăn sáng chưa?" in L.question_note(["Ăn sáng chưa?"], None, 0)
assert "CHƯA trả lời" not in L.question_note(["Ăn sáng chưa?"], 100.0, 100.0 + L.QUESTION_WAIT)
mix = iter([" ".join(random.sample(words, 5)) + ("?" if i % 2 == 0 else ".") for i in range(500)])  # hỏi, nhận xét xen kẽ
rec = {"spoken": [], "prompts": []}
with tempfile.TemporaryDirectory() as d, patched(config, CHITCHAT_USED_FILE=Path(d) / "used.txt"):
    sim(None, None, 0, seconds=3600, lines=mix, rec=rec)
asked = [t for t, line in rec["spoken"] if line.endswith("?")]
assert len(asked) >= 2 and all(b - a >= L.QUESTION_WAIT for a, b in zip(asked, asked[1:])), asked
assert any(line.endswith(".") and asked[0] < t < asked[1] for t, line in rec["spoken"])  # trong lúc chờ: vẫn nhận xét
assert any("CHƯA trả lời" in p for p in rec["prompts"]) and any("Hôm nay bạn đã hỏi" in p for p in rec["prompts"])
# lượt chuyện phiếm lúc chờ: không bốc ý cần họ đáp ("?"), ý "hỏi ..." đã đổi thành "kể mình ...", dặn chỉ tự kể
topics = [p.split("quanh ý: ")[1].split(" (tự nói")[0] for p in rec["prompts"] if config.CHITCHAT_WAIT_NOTE in p]
assert topics and not any(t.startswith("hỏi") or t.endswith("?") for t in topics), topics
# lượt nhìn màn hình lúc chờ: lời dặn bỏ phần rủ hỏi han (để nguyên thì model vẫn hay hỏi dù đã dặn đừng hỏi)
assert "hỏi han" not in config.COMMENT_WAIT_PROMPT and "cũng được" not in config.COMMENT_WAIT_PROMPT
assert "KHÔNG hỏi gì" in config.COMMENT_WAIT_PROMPT
screen = [("CHƯA trả lời" in p, p.startswith(config.COMMENT_WAIT_PROMPT)) for p in rec["prompts"] if p.startswith("Đây là màn hình")]
assert {w for w, _ in screen} == {True, False} and all(w == used for w, used in screen), screen
assert L.as_tell("hỏi họ thích học online hay học trực tiếp") == "kể mình thích học online hay học trực tiếp"
assert L.as_tell("hỏi nếu trúng số thì việc đầu tiên họ làm") == "kể mình nếu trúng số thì việc đầu tiên mình làm"
assert L.as_tell("hỏi chọn mèo hay chó") == "kể mình chọn mèo hay chó"
assert L.as_tell("khen họ dạo này chăm chỉ") == "khen họ dạo này chăm chỉ"  # không phải ý "hỏi": giữ nguyên
# C10. người dùng gõ gì đó (coi như đã đáp): lượt sau hỏi tiếp được, khỏi chờ 30 phút
qs = iter([" ".join(random.sample(words, 5)) + "?" for _ in range(100)])
rec = {"spoken": [], "prompts": []}
with tempfile.TemporaryDirectory() as d, patched(config, CHITCHAT_USED_FILE=Path(d) / "used.txt"):
    sim(None, "ừ", 300, seconds=900, lines=qs, rec=rec)
asked = [t for t, line in rec["spoken"] if line.endswith("?")]
assert len(asked) >= 2 and asked[0] < 300 < asked[1] < 900, asked

# C11. tắt app mở lại trong ngày: đọc nhật ký hôm nay, nhớ câu đã hỏi (cả câu quên dấu ?) và câu đang chờ đáp
day = real_time.strftime("%Y-%m-%d")
journal = ("2020-01-01 09:00:00\tbình luận\tle_luoi\tHôm qua ngủ ngon không?\n"  # ngày khác: bỏ
           f"{day} 09:00:00\tbình luận\tmim_cuoi\tĂn sáng chưa đó?\n{day} 09:05:00\ttrả lời\tmim_cuoi\tỪ, bánh mì ngon ghê.\n"
           f"{day} 09:10:00\tbình luận\tle_luoi\tCode chăm ghê.\n{day} 09:20:00\tbình luận\tle_luoi\tĐố bạn con gì ngủ nhiều nhất đó\n")
with tempfile.TemporaryDirectory() as d:
    log = Path(d) / "nhat_ky.txt"
    log.write_text(journal, encoding="utf-8")
    asked, open_q = L.asked_today(log)
    assert list(asked) == ["Ăn sáng chưa đó?", "Đố bạn con gì ngủ nhiều nhất đó"], asked
    assert open_q == datetime.strptime(f"{day} 09:20:00", "%Y-%m-%d %H:%M:%S").timestamp()
    log.write_text(journal + f"{day} 09:21:00\ttrả lời\tmim_cuoi\tCon mèo!\n", encoding="utf-8")
    assert L.asked_today(log)[1] is None  # câu hỏi cuối đã được đáp
    asked, open_q = L.asked_today(Path(d) / "khong_co.txt")
    assert not asked and open_q is None
rec = {"spoken": [], "prompts": []}  # mở app: lời dặn đầu tiên đã nhắc câu hỏi trong nhật ký
sim("Code chăm ghê.", None, 0, seconds=120, rec=rec, journal=journal)
assert rec["prompts"] and "Đố bạn con gì ngủ nhiều nhất đó" in rec["prompts"][0], rec["prompts"][:1]
