"""Luồng chạy nền: cứ một lúc nhìn màn hình rồi bình luận, có câu hỏi thì trả lời ngay."""
import queue
import random
import re
import sys
import threading
import time
from collections import deque
from datetime import date, datetime

from ..core.config import (ANSWER_MODEL, ANSWER_ON, BUSY_TALK_SECONDS, CHAT_EMOTES, CHITCHAT_CHANCE, CHITCHAT_FRESH_DAYS, CHITCHAT_PROMPT, CHITCHAT_SEEDS, CHITCHAT_WAIT_NOTE, COMMENT_GAP, COMMENT_ON, COMMENT_PROMPT, COMMENT_WAIT_PROMPT, FOLLOWUP_PROMPT, GAME_INTERVAL,
                           HANDS_OFF_SECONDS, HISTORY_TURNS, INTERVAL, MOCK, NIGHT_HOURS, QUESTION_WAIT, SLEEPY_NOTE, RECAP_CHANCE, SAME_TAB_GAP, SAME_TAB_MAX, STILL_TALK_SECONDS, SWITCH_CHANCE, SWITCH_SETTLE, TITLE, tr)
from ..core import config
from ..desktop import active_title, activity_key, fullscreen, idle_seconds, now_playing, playing_music
from ..dialogue import pick
from ..memory import drop_followups, due_followup, plan_followups, remember
from ..vision import changed, is_private, screenshot, to_jpeg
from ._api import make_client
from ._client import chat
from ._feed import taste
from ._parse import asks_knowledge, implausible, likes_from, quick_intent, too_similar


def log(msg):
    """Một dòng có giờ vào log lỗi (data/assistant.log khi chạy bằng pythonw), ghi ngay ra file: để xem vì sao
    Claude-chan im lâu (đang gõ phím, màn hình không đổi, model nghĩ lâu...)."""
    print(f"{time.strftime('%H:%M:%S')} {msg}", file=sys.stderr, flush=True)


class Cancelled(Exception):
    """Lượt bình luận bị bỏ giữa chừng vì người dùng vừa hỏi."""


MUSIC_WORDS_SAID = re.compile(r"nhạc|bài hát|bài này|giai điệu|music|song|tune", re.IGNORECASE)
# câu tự nói đòi người dùng đáp: câu hỏi, cả khi model quên dấu ? ("kể mình nghe với!", "đố bạn...", "...đúng không~",
# "ăn gì chưa đó"). Không bắt "...không ta": hay là tự hỏi mình ("có món gì lạ không ta"), không phải hỏi người dùng
ASKING = re.compile(r"\?|kể (?:cho )?(?:mình|tớ) nghe|kể nghe|tell me|không biết bạn|đúng không|đố bạn"
                    r"|(?:không|hông|chưa) (?:đó|vậy|nhỉ|hen)\b", re.IGNORECASE)


def music_note(recent=()):
    """Câu báo model người dùng có đang phát nhạc / video thật không (hỏi Windows): không có câu này, model đoán theo
    ký ức "thích nghe nhạc khi làm việc" rồi lần nào cũng nói bạn đang nghe nhạc. Báo đang phát thì lại dễ câu nào cũng
    nhắc nhạc, nên: chỉ là thông tin nền, và mấy câu gần đây (recent) đã nhắc nhạc thì lần này cấm nhắc."""
    try:
        playing = now_playing()
    except Exception:  # dịch vụ phát nhạc của Windows lỗi: thôi không nói gì về nhạc
        return ""
    if not playing:
        return " Lúc này người dùng KHÔNG phát nhạc gì, đừng nói là họ đang nghe nhạc."
    if not playing_music(playing):  # video thường trên YouTube cũng hiện ở bảng phát của Windows: đừng gọi là nghe nhạc
        return (f' (Thông tin nền: người dùng đang xem video "{playing[0]}"' + (f" của kênh {playing[1]}" if playing[1] else "")
                + ", đây là video, KHÔNG phải nhạc: đừng nói là họ đang nghe nhạc.)")
    if any(MUSIC_WORDS_SAID.search(line) for line in recent):
        return " Bạn vừa nhắc chuyện nhạc rồi: lần này KHÔNG nói gì về nhạc, nói chuyện khác."
    return (f' (Thông tin nền: người dùng đang phát "{playing[0]}"' + (f" của {playing[1]}" if playing[1] else "")
            + ". Chỉ thỉnh thoảng mới nhắc tới, đừng lần nào cũng nói về nhạc.)")


WEATHER_WORDS_SAID = re.compile(r"mưa|nắng|nóng|lạnh|rét|tuyết|thời tiết|ô dù|áo mưa"
                                r"|(?<![a-z])(?:rain|sunny|hot|cold|snow|weather)(?![a-z])", re.IGNORECASE)
SKY_TEXT = [(0, 0, "trời quang"), (1, 2, "ít mây"), (3, 3, "nhiều mây, âm u"), (45, 48, "sương mù"),
            (51, 57, "mưa phùn"), (61, 67, "mưa"), (71, 77, "tuyết rơi"), (80, 82, "mưa rào"), (85, 86, "mưa tuyết"),
            (95, 99, "dông, sấm sét")]


def reply_hint(question, minutes):
    """Câu nhắc model: tin nhắn sắp tới có thể là câu trả lời cho câu bạn tự hỏi `minutes` phút trước (gõ thường, không
    bấm bong bóng nên không chắc)."""
    return (f'Khoảng {round(minutes)} phút trước bạn đã hỏi người dùng: "{question}". Tin nhắn dưới đây CÓ THỂ là câu trả'
            " lời cho câu đó: nếu đúng là trả lời thì đáp tiếp đúng mạch; nếu là chuyện khác thì bỏ qua câu hỏi cũ, đừng"
            " nhắc tới nó.\n")


def question_note(asked, open_q, now):
    """Bạn bè thật không hỏi lại chuyện đã hỏi trong ngày, và hỏi mà mình chưa đáp thì thôi hỏi dồn.
    asked: câu tự hỏi người dùng hôm nay; open_q: lúc hỏi câu gần nhất mà họ chưa đáp (None: đã đáp / chưa hỏi)."""
    note = (" Hôm nay bạn đã hỏi người dùng: " + " | ".join(asked) + ". Đừng hỏi lại những ý đó, kể cả hỏi bằng cách khác."
            if asked else "")
    if open_q is not None and now - open_q < QUESTION_WAIT:
        note += (" Câu hỏi gần nhất họ CHƯA trả lời (chắc đang bận): lần này KHÔNG hỏi gì, cũng đừng bảo họ kể, chỉ nhận"
                 " xét hoặc cảm thán một câu ngắn.")
    return note


def asked_today(path, today=None):
    """Tắt app mở lại trong ngày vẫn nhớ: đọc nhật ký hôm nay -> (câu đã tự hỏi, lúc hỏi câu cuối nếu người dùng chưa
    đáp). Có dòng "trả lời" sau câu hỏi nghĩa là người dùng đã nhắn gì đó: coi như đã đáp. Đọc lỗi thì như chưa hỏi gì."""
    today = today or time.strftime("%Y-%m-%d")
    asked, open_q = deque(maxlen=8), None
    try:
        for row in path.read_text(encoding="utf-8").splitlines():
            parts = row.split("\t", 3)
            if len(parts) < 4 or not parts[0].startswith(today):
                continue
            if parts[1] == "trả lời":
                open_q = None
            elif parts[1] == "bình luận" and ASKING.search(parts[3]):
                asked.append(parts[3])
                open_q = datetime.strptime(parts[0], "%Y-%m-%d %H:%M:%S").timestamp()
    except (OSError, ValueError):
        return deque(maxlen=8), None
    return asked, open_q


def as_tell(seed):
    """Ý "hỏi họ X" -> "kể mình X" (trong kho ý, "mình" là Claude-chan, "họ" là người dùng): lúc người dùng chưa đáp câu
    hỏi trước thì tự kể về mình thay vì hỏi tiếp. Ý không bắt đầu bằng "hỏi" giữ nguyên."""
    return re.sub(r"\bhọ\b", "mình", re.sub(r"^hỏi (?:họ )?", "kể mình ", seed)) if seed.startswith("hỏi ") else seed


def pick_seed(rnd=random, today=None, waiting=False):
    """Bốc một ý gợi chuyện phiếm chưa dùng trong CHITCHAT_FRESH_DAYS ngày (nhớ qua file, kể cả tắt app mở lại); dùng
    hết rồi thì bốc lại từ đầu. Không ghi được file thì vẫn bốc, chỉ là có thể lặp sớm.
    waiting: người dùng chưa đáp câu hỏi trước -> bỏ qua ý cần họ đáp (ý kết thúc bằng "?")."""
    today = today or date.today()
    used = {}
    try:
        for row in config.CHITCHAT_USED_FILE.read_text(encoding="utf-8").splitlines():
            day, _, seed = row.partition("\t")
            if seed and (today - date.fromisoformat(day)).days < CHITCHAT_FRESH_DAYS:
                used[seed] = day
    except (OSError, ValueError):
        pass
    pool = [s for s in CHITCHAT_SEEDS if not (waiting and s.endswith("?"))]
    seed = rnd.choice([s for s in pool if s not in used] or pool)
    used[seed] = today.isoformat()
    try:
        config.CHITCHAT_USED_FILE.write_text("".join(f"{d}\t{s}\n" for s, d in used.items()), encoding="utf-8")
    except OSError:
        pass
    return seed


def sleepy_note(state):
    """Khuya chưa uống cafe: mặt nhân vật lim dim, nên lời nói cũng phải ngái ngủ cho khớp."""
    return SLEEPY_NOTE if time.localtime().tm_hour in NIGHT_HOURS and time.time() > state.awake_until else ""


def weather_note(sky, recent=()):
    """Câu báo model thời tiết thật (state.sky) làm thông tin nền; mấy câu gần đây đã nhắc thời tiết thì cấm nhắc,
    kẻo câu nào cũng "trời mưa nhớ mang ô". Chưa biết thời tiết thì bảo model đừng nói tới (kẻo tự bịa)."""
    if not sky:
        return " Bạn KHÔNG biết thời tiết ngoài trời lúc này, đừng nói gì về thời tiết."
    code, temp, place = sky
    desc = next((t for lo, hi, t in SKY_TEXT if lo <= code <= hi), "")
    fact = (f"{place}, đúng chỗ người dùng đang ở (chắc chắn rồi: đừng hỏi họ ở đâu hay chỗ họ có mưa / lạnh không): "
            f"{desc + ', ' if desc else ''}{round(temp)}°C")
    if any(WEATHER_WORDS_SAID.search(line) for line in recent):
        return f" (Thời tiết lúc này ở {fact}. Bạn vừa nhắc thời tiết rồi: lần này KHÔNG nói về thời tiết.)"
    return f" (Thông tin nền: thời tiết lúc này ở {fact}. Chỉ thỉnh thoảng nhắc tới khi hợp, đừng lần nào cũng nói.)"


def timeline_note(timeline, now=None, history="ask"):
    """timeline = [(giờ bắt đầu "HH:MM", việc)] hôm nay (chỉ ghi khi đổi việc) -> câu cho model: việc hiện tại đã kéo dài
    bao lâu (chỉ nhắc "ngồi lâu" khi >= 30 phút, kẻo vừa ngồi 1 phút đã hỏi đau lưng chưa). Chuỗi việc trong ngày:
    history="ask" (người dùng hỏi) kèm để trả lời được "hôm nay mình làm gì"; "mention" (thỉnh thoảng lúc tự bình luận)
    kèm và cho nhắc nhẹ một chuyện; None thì không kèm, kẻo lần nào model cũng kể lể "bạn vừa làm cái này rồi cái kia"."""
    if not timeline:
        return ""
    now = now or time.strftime("%H:%M")
    (h, m), (sh, sm) = map(int, now.split(":")), map(int, timeline[-1][0].split(":"))
    minutes = max(0, h * 60 + m - sh * 60 - sm)
    past = (f" Hôm nay người dùng lần lượt: {' → '.join(f'{t} {a}' for t, a in timeline[-8:])} (giờ là lúc bắt đầu"
            " việc đó)." if history else "")
    rule = {"ask": " Chuỗi việc đó chỉ dùng khi họ hỏi tới; đừng tự kể lại.",
            "mention": " Lần này có thể nhắc nhẹ MỘT chuyện trong đó nếu thấy tự nhiên (vd quay lại việc cũ), đừng kể cả chuỗi.",
            None: " Đừng kể lại người dùng đã làm những gì trước đó."}[history]
    return (f" Bây giờ là {now}.{past} Việc hiện tại ({timeline[-1][1]}) đã kéo dài khoảng {minutes} phút. Chỉ nhắc chuyện"
            f" ngồi lâu / nghỉ ngơi khi việc đã kéo dài từ 30 phút trở lên, và đừng lần nào cũng nhắc.{rule}")


def track(timeline, label, day, now_hm):
    """Thêm việc mới vào nhật ký trong ngày (qua ngày thì làm lại từ đầu; cùng việc với lần trước thì thôi)."""
    if timeline and timeline[0] != day:
        timeline[:] = [day]
    if not timeline:
        timeline.append(day)
    if label and (len(timeline) == 1 or timeline[-1][1].lower() != label.lower()):
        timeline.append((now_hm, label))
        del timeline[1:-20]  # giữ 20 việc gần nhất


def comment(prompt, jpeg, asks, history=(), activity=True):
    """Nhờ model bình luận ảnh màn hình, nhưng có câu hỏi mới thì bỏ ngay: cắt kết nối (Ollama thấy client ngắt thì
    dừng viết, rảnh trả lời luôn), khỏi bắt người dùng chờ hết câu bình luận 20-50 giây mà sau đó cũng không hiện."""
    client, done = make_client(180), threading.Event()  # kết nối riêng cho lượt này, cắt được

    def watch():
        while not done.wait(0.2):
            if not asks.empty():
                client._client.close()  # httpx bên trong client: đóng là lệnh đang chờ ở luồng kia thoát ra ngay
                return

    threading.Thread(target=watch, daemon=True).start()
    try:
        if not activity:  # chuyện phiếm: không có màn hình nên không ghi việc đang làm
            return (*chat(client, prompt, jpeg, history)[:2], None)
        return chat(client, prompt, jpeg, history, activity=True)  # (lời, emote, việc đang làm); không học, không nhắc
    except Exception:
        if not asks.empty():
            raise Cancelled from None
        raise
    finally:
        done.set()


def worker(out, asks, state):
    """out nhận (lời, emote) = bình luận, hoặc (lời, emote, True, nhắc, tập trung) = trả lời câu hỏi (hiện cả khi đang
    tạm dừng), nhắc = (phút, việc) nếu nhờ nhắc việc, tập trung = số phút nếu người dùng nói sắp làm việc bao lâu.
    asks: câu người dùng hỏi.  state: trạng thái chung (tạm dừng, ngủ, ẩn, cửa sổ đang mở).
    Mỗi giây xem tên cửa sổ: chuyển sang việc khác (đổi app / trang web) thì SWITCH_SETTLE giây sau nhìn + nói về việc
    mới ngay, kể cả lúc đang gõ; bình thường INTERVAL giây một lượt, cần rảnh tay HANDS_OFF_SECONDS giây, nhưng đang làm
    việc liên tục thì cứ BUSY_TALK_SECONDS giây vẫn nói chen một câu; màn hình đứng yên thì STILL_TALK_SECONDS giây mới
    nói lại. Câu nghĩ xong mà người dùng đã chuyển việc thì bỏ, nhìn lại."""
    client = make_client(180)
    recent = deque(maxlen=6)  # (câu bình luận, việc lúc đó) gần nhất
    streak = 0  # số câu đã tự nói liền (mọi tab chung một đếm, đổi tab không làm lại): càng nhiều càng nói thưa
    history = deque(maxlen=HISTORY_TURNS * 2)  # các lượt hỏi-đáp gần nhất, chỉ trong RAM
    timeline = []  # [ngày, (giờ, việc)...] người dùng làm gì hôm nay, chỉ trong RAM
    last = None  # ảnh đã gửi model lần gần nhất
    hiding = False  # đang ở cửa sổ riêng tư
    offline = False  # đã báo mất kết nối chưa
    look_at = time.time() + 3  # lúc tới lượt nhìn màn hình thường
    said_at = time.time()  # lúc bình luận gần nhất
    key, cur_title, switch = None, "", None  # việc đang làm, tiêu đề cửa sổ, (lúc chuyển, tiêu đề việc trước)
    tick = time.time()  # lượt vòng lặp trước (bù giờ vắng mặt cho last_comment)
    last_comment = None  # (câu, lúc, việc) câu tự nói gần nhất: người dùng đáp lại thì nói tiếp đúng mạch
    # câu tự hỏi hôm nay (để không hỏi lại) và lúc hỏi câu gần nhất mà người dùng chưa đáp (gõ gì cũng coi như đã đáp):
    # đọc lại từ nhật ký, nên tắt app mở lại trong ngày vẫn nhớ
    asked, open_q = asked_today(config.LOG_FILE)
    asked_day = time.strftime("%Y-%m-%d")
    busy_since = None  # đang chờ người dùng rảnh tay từ lúc nào (ghi log một lần mỗi đợt chờ)

    def current_title():
        t = active_title()
        return state.seen_title if t == TITLE else t  # đang bấm vào nhân vật thì xét cửa sổ trước đó

    while True:
        try:  # mỗi giây xem lại (đổi việc, tới lượt), có câu hỏi thì trả lời ngay
            question = asks.get(timeout=1)
        except queue.Empty:
            question = None
        now = time.time()
        if state.sleeping.is_set() and last_comment:  # người dùng rời máy: thời gian vắng không tính vào "câu hỏi còn mới"
            last_comment = (last_comment[0], last_comment[1] + now - tick, last_comment[2])
        if state.sleeping.is_set() and open_q:  # rời máy không phải là lơ câu hỏi: giờ vắng không tính
            open_q += now - tick
        tick = now
        # chơi game / xem video toàn màn hình: nói thưa hơn cho đỡ phiền
        interval = (15 if MOCK else GAME_INTERVAL) if fullscreen() else (5 if MOCK else INTERVAL)
        title = current_title()
        k = activity_key(title)
        if k and k != key:
            if switch and now - switch[0] < SWITCH_SETTLE and k == switch[3]:  # lướt qua tab khác rồi quay lại việc cũ
                switch = None
                log(f"Lướt qua rồi quay lại: {title[:40]}")
            elif key is not None:
                switch = (now, cur_title, False, key)  # (lúc chuyển, tiêu đề việc trước, đã tung xem có nói chưa, việc trước)
                log(f"Chuyển việc: {cur_title[:40]} -> {title[:40]}")
            key = k
        cur_title = title
        if isinstance(question, tuple) and question[0] == "feed":  # ("feed", [đường dẫn]): được cho "ăn" file / ảnh
            line, emote = taste(question[1], lambda p, jpeg, model: chat(client, p, jpeg, model=model)[:2])
            out.put((line, emote, True, None, None))
            continue
        reply_to = None
        if isinstance(question, tuple) and question[0] == "reply":  # ("reply", câu trả lời, câu Claude-chan đã hỏi)
            _, question, reply_to = question
        if question is not None:
            # ("clip", chữ): hỏi về đoạn vừa copy -> chỉ gửi chữ đó, không chụp màn hình, không học, không nhắc việc
            clip = isinstance(question, tuple)
            text, remind, focus = (question[1] if clip else question), None, None
            # người dùng đáp lại câu Claude-chan tự nói: đưa câu đó vào lịch sử để nói tiếp đúng mạch. Bấm bong bóng để
            # trả lời thì chắc chắn; gõ thường thì: vừa nói (cùng việc, 5 phút) -> coi như đáp lại; câu hỏi trong 30 phút
            # -> chỉ nhắc model, để nó tự xét tin nhắn này có phải trả lời câu đó không
            reply_note = ""
            if reply_to:
                history.append({"role": "assistant", "content": reply_to})
            elif not clip and last_comment:
                ago = now - last_comment[1]
                if last_comment[2] == key and ago < 300:
                    history.append({"role": "assistant", "content": last_comment[0]})
                elif ASKING.search(last_comment[0]) and ago < 1800:  # 30 phút ngồi máy (giờ rời máy không tính)
                    reply_note = reply_hint(last_comment[0], ago / 60)
            last_comment = open_q = None
            try:
                blind = clip or state.paused.is_set() or is_private(title)  # tạm dừng / riêng tư: trả lời mà không nhìn màn hình
                if clip:
                    prompt = ("Người dùng vừa copy đoạn dưới đây và nhờ bạn: nếu là code thì giải thích nó làm gì (và chỉ ra"
                              " lỗi nếu thấy), nếu là tiếng nước ngoài thì dịch sang tiếng Việt, còn lại thì tóm tắt ý chính."
                              f" Tối đa 3 câu ngắn, rồi chọn emote hợp cảm xúc.\n---\n{text}\n---")
                else:
                    prompt = ((f'Người dùng hỏi bạn: "{text}". Trả lời đúng câu hỏi, tối đa 3 câu ngắn, rồi chọn emote hợp cảm xúc.'
                               if asks_knowledge(text) else  # tán gẫu: đáp như nhắn tin với bạn thân, đừng dài dòng như trợ lý
                               f'Người dùng nói với bạn: "{text}". Đây là nói chuyện phiếm: đáp lại tự nhiên như nhắn tin với bạn'
                               " thân, 1-2 câu ngắn (theo GIỌNG NÓI), rồi chọn emote hợp cảm xúc.")
                              + (" Lúc này bạn KHÔNG được xem màn hình, chỉ trả lời bằng hiểu biết của mình." if blind
                                 else f' Bạn không thấy màn hình lúc này, chỉ biết người dùng đang mở cửa sổ "{title}"'
                                      " (chỉ để hiểu ngữ cảnh: đừng nhắc tên cửa sổ / file đó, trừ khi họ hỏi về nó)."))
                    if MUSIC_WORDS_SAID.search(text) or re.search(r"\b(nghe|bài|listen)", text, re.IGNORECASE):
                        prompt += music_note()  # hỏi tới nhạc thì mới báo đang phát gì
                    prompt += weather_note(state.sky) + sleepy_note(state)  # "trời hôm nay thế nào" thì trả lời được
                    prompt = reply_note + prompt  # đặt đầu lời dặn: để cuối thì model hay bỏ qua
                    if not blind:
                        prompt += timeline_note(timeline[1:])
                plans = []  # chuyện sắp tới người dùng kể (mai thi...): để hôm sau hỏi han
                if MOCK:  # giả lập: "nhớ" -> ghi nhớ nguyên câu; nhắc việc / giờ tập trung hiểu bằng quick_intent
                    line = (f"(thử) Đoạn bạn copy: {text[:40]}..." if clip
                            else f"(thử) Bạn hỏi: {text}" + (" (mình không nhìn màn hình)" if blind else ""))
                    emote, facts = random.choice(CHAT_EMOTES), ([text] if not clip and "nhớ" in text.lower() else [])
                    remind, focus = (None, None) if clip else quick_intent(text)
                elif not ANSWER_ON:  # tắt trả lời (máy yếu / không có model chữ): chỉ hiểu nhắc việc, giờ tập trung
                    remind, focus = (None, None) if clip else quick_intent(text)
                    line, emote, facts = ((pick("no_model_ok"), "nhay_mat_ok", []) if remind or focus
                                          else (pick("no_model"), "buon", []))
                else:
                    line, emote, facts, remind, focus, plans = chat(client, prompt, None, list(history), learn=not clip, about=text,
                                                             model=ANSWER_MODEL)
                if clip and (MOCK or ANSWER_ON):  # giải thích / dịch đoạn vừa copy luôn là lúc giải thích: kính mọt sách
                    emote = "mot_sach"
                history.extend([{"role": "user", "content": f"[đoạn vừa copy] {text[:300]}" if clip else text},
                                {"role": "assistant", "content": line}])
                if not clip:  # tự nói thích / ghét gì thì luôn nhớ, kể cả khi tắt AI hay model quên ghi
                    facts = [*facts, *likes_from(text)]
                remember(facts)  # nhớ lặng lẽ, không thêm "(Mình nhớ rồi nha!)" vào câu trả lời
                if not clip:  # tự kể chuyện đã diễn ra ("thi xong rồi") thì khỏi hỏi han; chuyện sắp tới thì ghi để hỏi sau
                    drop_followups(text)
                    for what in plan_followups(plans):
                        log(f"Ghi để hỏi han sau: {what}")
                at = lambda minutes: time.strftime('%H:%M', time.localtime(time.time() + minutes * 60))
                if focus:  # phiên làm việc: app canh giờ + nhắc nghỉ, không cần thêm lời nhắc trùng
                    remind = None
                    line += tr(" (Bắt đầu tập trung {m} phút, xong lúc {t})").format(m=focus, t=at(focus))
                if remind:
                    line += tr(" (Mình sẽ nhắc lúc {t})").format(t=at(remind[0]))
            except Exception as e:
                print("Lỗi:", repr(e), file=sys.stderr)
                line, emote, remind, focus = pick("ask_fail"), "buon", None, None
            out.put((line, emote, True, remind, focus))
            continue
        due_switch = switch is not None and now - switch[0] >= SWITCH_SETTLE
        if due_switch and not switch[2]:  # lần chuyển này: tung một lần xem có nói ngay về việc mới không
            if random.random() >= SWITCH_CHANCE:
                log("Chuyển việc nhưng lần này không nói ngay, để nhịp thường")
                switch, due_switch = None, False
            else:
                switch = (*switch[:2], True, switch[3])
        if not due_switch and now < look_at:
            continue
        # đang ngủ (người dùng rời máy) hoặc bị ẩn xuống khay thì không chụp, máy chạy model đỡ tốn GPU;
        # vừa có câu hỏi (nhân vật đang nghĩ) thì không chụp, không bình luận: trả lời trước đã
        # tắt bình luận (máy yếu / không có model đọc ảnh): không bao giờ chụp màn hình
        skip = [why for why, on in (("tạm dừng (che mắt)", state.paused.is_set()), ("đang ngủ (rời máy)", state.sleeping.is_set()),
                                     ("đang ẩn", state.hidden.is_set()), ("đang bị kéo", state.dragging.is_set()),
                                     ("có câu hỏi chờ", not asks.empty())) if on]
        if not (MOCK or COMMENT_ON) or skip:
            if skip:
                log("Bỏ lượt: " + ", ".join(skip))
            look_at, switch = now + interval, None
            continue
        quiet = now - said_at
        if quiet > SAME_TAB_MAX:  # im lâu rồi: lần sau nói lại bình thường
            streak = 0
        same_gap = min(SAME_TAB_GAP * 2 ** (streak - 1), SAME_TAB_MAX) if streak else 0
        # vừa nói chưa lâu: chờ; nói riêng về việc vừa chuyển sang thì phải cách câu trước gấp đôi, và đã nói liền nhiều
        # câu thì cũng thưa dần (nửa nhịp thường), kẻo nhảy tab liên tục thành nói nhiều hơn ngồi yên
        gap = max(COMMENT_GAP * 2, same_gap // 2) if due_switch else COMMENT_GAP
        if quiet < gap:
            look_at = said_at + gap
            continue
        if not due_switch and quiet < same_gap:  # ở mãi một tab: đã nói vài câu rồi thì giãn dần, khỏi nói liên tục
            look_at = said_at + same_gap
            continue
        if idle_seconds() < HANDS_OFF_SECONDS and not due_switch and quiet < BUSY_TALK_SECONDS:
            if busy_since is None:  # đang gõ / rê chuột: chưa chụp, mỗi giây xem lại
                busy_since = now
                log(f"Chờ rảnh tay {HANDS_OFF_SECONDS}s (đang gõ phím / rê chuột)")
            continue
        if busy_since is not None:
            log(f"Thôi chờ sau {now - busy_since:.0f}s" + (" (đang làm việc nhưng im lâu rồi: nói chen)"
                                                           if quiet >= BUSY_TALK_SECONDS else ""))
            busy_since = None
        if due_switch:
            log("Vừa chuyển việc: nhìn + nói về việc mới")
        look_at = now + interval
        try:
            if is_private(title):  # kiểm tra ngay trước lúc chụp; riêng tư thì không chụp gì cả
                if not hiding:
                    out.put((pick("private"), "xau_ho"))
                hiding, switch = True, None
                continue
            hiding = False
            today = time.strftime("%Y-%m-%d")
            if today != asked_day:  # qua ngày mới: chuyện hôm qua đã hỏi thì hôm nay hỏi lại được
                asked_day = today
                asked.clear()
            waiting = open_q is not None and time.time() - open_q < QUESTION_WAIT  # câu tự hỏi trước chưa được đáp
            # chuyện người dùng kể trước đó (thi, phỏng vấn...) đã tới ngày: hỏi han trước mọi chuyện khác
            follow = None if waiting or due_switch else due_followup()
            chit = not follow and streak >= 2 and not due_switch and random.random() < CHITCHAT_CHANCE  # ở lâu một tab: xen chuyện phiếm
            if chit or follow:  # không chụp màn hình
                img, jpeg, shot_key, was_switch = last, None, key, None
                log(f"Lượt hỏi han: {follow[1]}" if follow else "Lượt chuyện phiếm (ở lâu một tab)")
            else:
                img = screenshot()
                if not changed(img, last) and not due_switch and quiet < STILL_TALK_SECONDS:
                    log("Bỏ lượt: màn hình gần như không đổi so với lần trước")
                    continue
                if not asks.empty() or state.dragging.is_set():  # vừa có câu hỏi / bị kéo lúc đang chụp: bỏ ảnh này
                    continue
                jpeg, shot_key, was_switch = to_jpeg(img), key, switch
            if MOCK and (chit or follow):
                line, emote = (f"(thử) {follow[1]} sao rồi?" if follow else "(thử) Chuyện phiếm nè: bạn ăn gì chưa?"), random.choice(CHAT_EMOTES)
            elif follow:
                when = {1: "hôm qua", 2: "hôm kia"}.get((date.today() - follow[0]).days, f"hôm {follow[0].day}/{follow[0].month}")
                prompt = FOLLOWUP_PROMPT.format(now=time.strftime("%H:%M"), when=when, what=follow[1]) + sleepy_note(state)
                t0 = time.time()
                line, emote, _ = comment(prompt, None, asks, list(history), activity=False)
                log(f"Hỏi han xong sau {time.time() - t0:.1f}s: {line[:50]}")
            elif chit:
                said = [old for old, _ in recent]
                seed = pick_seed(waiting=waiting)  # đang chờ đáp: chỉ ý không cần họ đáp, "hỏi họ X" thành "kể mình X"
                prompt = CHITCHAT_PROMPT.format(now=time.strftime("%H:%M"), topic=as_tell(seed) if waiting else seed) + weather_note(state.sky, said) + sleepy_note(state) + (
                    " Mấy câu bạn vừa nói: " + " | ".join(said) + ". Lần này nói chuyện KHÁC hẳn, đừng lặp ý." if said else "")
                prompt += question_note(asked, open_q, time.time()) + (CHITCHAT_WAIT_NOTE if waiting else "")
                t0 = time.time()
                line, emote, _ = comment(prompt, None, asks, list(history), activity=False)
                log(f"Chuyện phiếm xong sau {time.time() - t0:.1f}s: {line[:50]}")
            elif MOCK:
                line, emote = f"(thử) Ảnh màn hình {len(jpeg) // 1024}KB, mình thấy rồi nha!", random.choice(CHAT_EMOTES)
            else:
                same = [line for line, k2 in recent if k2 == key]  # chỉ câu cùng việc: chuyện việc cũ đừng kéo theo
                recap = random.random() < RECAP_CHANCE  # thỉnh thoảng mới được nhắc chuyện trước đó
                prompt = ((COMMENT_WAIT_PROMPT if waiting else COMMENT_PROMPT) + f' Cửa sổ người dùng đang mở lúc này: "{title}".'
                          + ((f' Họ VỪA chuyển sang đây từ "{was_switch[1]}": nói về việc mới này.' if recap
                              else " Họ VỪA chuyển sang việc này: nói về việc mới, đừng nhắc việc trước.") if was_switch else "")
                          + " Luôn nói về việc HIỆN TẠI trên màn hình"
                          + ("." if recap else "; đừng kể lại họ vừa làm gì trước đó.")
                          + music_note(same) + weather_note(state.sky, [old for old, _ in recent]) + sleepy_note(state))
                if same:
                    prompt += (" Mấy câu bạn vừa nói: " + " | ".join(same)  # lần này phải nói ý khác hẳn, không lặp
                               + ". Lần này nói ý KHÁC hẳn (chuyện khác, kiểu câu khác), đừng lặp lại.")
                prompt += timeline_note(timeline[1:], history="mention" if recap else None)
                prompt += question_note(asked, open_q, time.time())
                t0 = time.time()
                line, emote, label = comment(prompt, jpeg, asks, list(history))
                log(f"Bình luận xong sau {time.time() - t0:.1f}s model nghĩ: {line[:50]}")
                track(timeline, label, time.strftime("%Y-%m-%d"), time.strftime("%H:%M"))
            why = ("vô lý" if implausible(line) else "lặp lại" if too_similar(line, [old for old, _ in recent] + list(asked))
                   else "hỏi dồn (câu hỏi trước chưa được đáp)" if waiting and ASKING.search(line) else None)
            if not MOCK and why:
                log(f"Bỏ câu {why}: {line[:60]}")
                if follow:  # câu hỏi han hỏng thì thôi chuyện đó, kẻo lượt nào cũng hỏi lại hỏng lại
                    drop_followups(follow[1])
                last = img  # màn hình này coi như đã xem, lượt sau mới thử lại
                continue
            if activity_key(current_title()) != shot_key:  # nghĩ xong thì người dùng đã sang việc khác: câu đã cũ
                log("Bỏ câu đã cũ: người dùng vừa chuyển việc trong lúc model nghĩ")
                continue
            last, said_at, switch = img, time.time(), None  # chỉ nhớ ảnh khi gửi thành công, lỗi thì lượt sau gửi lại
            recent.append((line, shot_key))
            streak += 1
            last_comment = (line, said_at, shot_key)
            if ASKING.search(line):  # tự hỏi: nhớ để khỏi hỏi lại trong ngày, và chờ họ đáp rồi mới hỏi câu khác
                asked.append(line)
                open_q = said_at
            if follow:
                drop_followups(follow[1])  # hỏi han rồi: mỗi chuyện chỉ hỏi một lần
            out.put((line, emote))
            offline = False
        except Cancelled:  # người dùng vừa hỏi: trả lời ngay ở vòng sau, ảnh này lượt sau gửi lại nếu cần
            log("Bỏ lượt bình luận giữa chừng: có câu hỏi")
        except Exception as e:  # máy chạy Ollama tắt, mất mạng, model chưa tải...
            print("Lỗi:", repr(e), file=sys.stderr)
            switch = None
            if not offline:  # báo một lần mỗi đợt mất kết nối, không nhắc lại mỗi lượt
                out.put((pick("offline"), "buon"))
            offline = True


def start(state):
    """Chạy luồng nền -> (asks, out): bỏ câu hỏi vào asks (chuỗi, ("clip", chữ) để giải thích đoạn vừa copy, hoặc
    ("feed", [đường dẫn]) khi được kéo thả file vào người),
    lấy lời nói ra từ out (xem worker)."""
    asks, out = queue.Queue(), queue.Queue()
    threading.Thread(target=worker, args=(out, asks, state), daemon=True).start()
    return asks, out
