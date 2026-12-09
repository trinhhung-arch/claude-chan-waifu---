"""Ký ức lâu dài (ky_uc.txt) và nhật ký câu nói (nhat_ky.txt)."""
import re
import sys
import time

from datetime import date, datetime, timedelta

from ..core.config import (FOLLOWUP_DAYS, FOLLOWUP_FILE, FOOD_EMOJI, LOG_FILE, MAX_MEMORY, MEMORY_FILE, MEMORY_HEADER,
                           NIGHT_HOURS, SECRET_WORDS)

# chuyện buồn / nặng: luôn giữ, chỉ gửi model lúc người dùng đang nói chuyện (kèm lời dặn tế nhị), không hỏi han lại
HEAVY = re.compile(r"ung thư|bị bệnh|bệnh viện|nằm viện|nhập viện|phẫu thuật|\bmổ\b|qua đời|đã mất|mất rồi|\bmất (?:năm|vì|do|từ)\b"
                   r"|(?:mới|vừa) mất\b"
                   r"|\bkhuất\b|đám tang|tang lễ|\bgiỗ\b|tai nạn|trầm cảm|tự tử|tự làm đau|ly hôn|chia tay"
                   r"|cancer|passed away|\bdied\b|funeral|hospital|depress|suicid|self-harm|divorce|broke up", re.IGNORECASE)
# điều không được quên khi ký ức đầy (từng mất cả tên người dùng): tên, ngày quan trọng, người thân, chuyện buồn / nặng
KEEP = re.compile(r"\b(?:tên|sinh nhật|ngày cưới|em gái|em trai|anh trai|chị gái|anh chị em|bố|mẹ|cha|má|ông|bà|vợ|chồng"
                  r"|con trai|con gái|người yêu|bạn gái|bạn trai|người thân|gia đình|name|birthday|anniversary|mother|father"
                  r"|mom|dad|sister|brother|wife|husband|son|daughter|girlfriend|boyfriend|family)\b|" + HEAVY.pattern,
                  re.IGNORECASE)


def _trim(facts):
    """Quá MAX_MEMORY điều thì quên điều cũ nhất, nhưng chừa điều không được quên (KEEP)."""
    drop, out = len(facts) - MAX_MEMORY, []
    for f in facts:
        if drop > 0 and not KEEP.search(f):
            drop -= 1
        else:
            out.append(f)
    return out[-MAX_MEMORY:]  # toàn điều quan trọng mà vẫn quá: đành quên điều cũ nhất


def load_memory(path=None):
    """Đọc lại file mỗi lần dùng, để chỗ người dùng tự sửa/xoá trong file có tác dụng ngay."""
    try:
        lines = (path or MEMORY_FILE).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return _trim([s.strip() for s in lines if s.strip() and not s.startswith("#")])


# chuyện chỉ đúng lúc này (vừa hỏi, đang đọc / sửa lỗi...): model hay ghi nhầm thành ký ức lâu dài, rồi lần nào nói
# chuyện cũng lôi ra (ký ức từng đầy "Hùng vừa hỏi về local model..." nên câu nào cũng xoay quanh Ollama)
TEMPORARY = re.compile(r"\b(vừa|mới hỏi|just|currently|right now)\b|\bđang (hỏi|tìm hiểu|đọc|xem|code|giải quyết|sửa|gặp"
                       r"|cố|thử|làm bài|tập trung)|\bis (asking|reading|looking|trying|fixing|working on|learning about)",
                       re.IGNORECASE)


def _words(fact):
    return set(re.findall(r"\w+", fact.lower())) - {"bạn", "người", "dùng", "của", "là", "the", "user", "is"}


def _similar(a, b):
    """Hai điều gần như cùng ý (nói khác chữ): "Bạn tên là Hùng" ~ "Tên của người dùng là Hùng"."""
    wa, wb = _words(a), _words(b)
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.6


def remember(facts, path=None):
    """Thêm điều mới vào file: bỏ trùng (kể cả cùng ý khác chữ), bỏ chuyện tạm thời lúc này, bỏ thứ bí mật (mật khẩu,
    dãy số dài như số tài khoản/số thẻ), giữ MAX_MEMORY điều mới nhất. Trả về danh sách điều thật sự được thêm."""
    path = path or MEMORY_FILE
    memory = load_memory(path)
    new = []
    for f in facts:
        if (any(_similar(f, m) for m in memory + new) or (TEMPORARY.search(f) and not HEAVY.search(f))  # "vừa mất" vẫn nhớ
                or any(w in f.lower() for w in SECRET_WORDS)
                or re.search(r"\d{8,}", f.replace(" ", "").replace(".", "").replace("-", ""))):
            continue
        new.append(f)
    if new:
        try:
            path.write_text(MEMORY_HEADER + "\n".join(_trim(memory + new)) + "\n", encoding="utf-8")
        except OSError as e:  # file đang bị khoá: lần sau nhớ lại
            print("Không ghi được ký ức:", repr(e), file=sys.stderr)
            return []
    return new


LIKE = re.compile(r"^(?:\w+\s+)?(?:rất\s+|really\s+)?(?:yêu thích|thích|mê|ghiền|yêu|likes?|loves?|enjoys?)\s+(.+)$",
                  re.IGNORECASE)
CORE = re.compile(r"\b(tên|thích|ghét|mê|sinh nhật|name|like|love|hate|birthday)\b", re.IGNORECASE)
STOP = {"bạn", "mình", "người", "dùng", "của", "là", "và", "có", "không", "với", "cho", "này", "đó", "the", "user", "and",
        "you", "what", "gì", "thì", "rất", "một", "những", "các"}


def likes(memory):
    """Thứ người dùng thích, lấy từ ký ức: "Thích bún bò" / "Hùng thích nghe nhạc" -> ["bún bò", "nghe nhạc"]."""
    out = []
    for fact in memory:
        m = LIKE.match(fact.strip(" ."))
        if m and not re.search(r"\b(không|chẳng|don't|not)\b", fact[:m.start(1)], re.IGNORECASE):
            out.append(m.group(1))
    return out


def favorite_food(memory):
    """Món ăn người dùng thích -> (tên món, emoji), không có thì None. "Thích ăn bún bò" -> ("bún bò", "🍜")."""
    for thing in likes(memory):
        food = re.sub(r"^(ăn|uống|eating|to eat)\s+", "", thing, flags=re.IGNORECASE)
        key = max((k for k in FOOD_EMOJI if k in food.lower()), key=len, default=None)
        if key:
            return food, FOOD_EMOJI[key]
    return None


def relevant(memory, text="", talking=False):
    """Ký ức đáng gửi cho model: tên, thích / ghét, sinh nhật, và điều có chữ trùng với câu đang nói (text). Gửi hết thì
    vài dòng lạc đề kéo câu nào cũng về một chuyện (từng toàn nói Ollama). talking: người dùng đang nói chuyện với bạn
    thì gửi thêm chuyện người thân, chuyện buồn (chữ ngắn như "mẹ", "em", "giỗ" không bắt được bằng chữ trùng); lúc tự
    bắt chuyện thì không gửi, kẻo tự khơi chuyện buồn."""
    words = set(re.findall(r"\w{3,}", text.lower())) - STOP
    return [f for f in memory if (talking or not HEAVY.search(f))
            and (CORE.search(f) or (talking and KEEP.search(f)) or words & (set(re.findall(r"\w{3,}", f.lower())) - STOP))]


def _followups(path):
    """[(ngày hỏi, ngày kể, việc)] trong file hỏi han; không có file thì []."""
    try:
        rows = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for r in rows:
        try:
            due, told, what = r.split("\t")
            out.append((date.fromisoformat(due), date.fromisoformat(told), what))
        except ValueError:  # dòng hỏng (sửa tay): chỉ bỏ dòng đó, lần ghi sau không làm mất cả file
            pass
    return out


def _save_followups(items, path):
    try:
        path.write_text("".join(f"{due}\t{told}\t{what}\n" for due, told, what in items), encoding="utf-8")
    except OSError as e:
        print("Không ghi được chuyện cần hỏi han:", repr(e), file=sys.stderr)


_GENERIC = {"đi", "được", "hôm", "nay", "mai", "qua", "rồi", "sẽ", "đã", "đang", "xong", "sao", "nha", "nè", "lắm"}


def _event_words(text):
    return set(re.findall(r"\w{2,}", text.lower())) - STOP - _GENERIC


def _about(event, text):
    """Câu text nói tới chuyện event: có >= 2 chữ chính của event ("thi Toán xong rồi" ~ "thi cuối kỳ môn Toán")."""
    topic = _event_words(event)
    return bool(topic) and len(topic & _event_words(text)) >= min(2, len(topic))


def _same_event(a, b):
    """Hai chuyện (ngày hỏi, ngày kể, việc) là một: chữ chính chuyện này nằm trọn trong chuyện kia (kể lại, dời ngày),
    hoặc cùng ngày và trùng >= 2 chữ ("ôn thi Toán" ~ "thi cuối kỳ môn Toán"). "thi cuối kỳ môn Văn" là chuyện khác."""
    wa, wb = _event_words(a[2]), _event_words(b[2])
    return wa <= wb or wb <= wa or (a[0] == b[0] and len(wa & wb) >= 2)


def plan_followups(items, today=None, path=None):
    """items = [(việc, còn mấy ngày)] model rút từ câu người dùng kể ("mai mình thi" -> ("thi cuối kỳ", 1)): ghi lại để
    hôm sau ngày đó hỏi han. Bỏ chuyện buồn / nặng (không tự khơi lại), chuyện bí mật; cùng chuyện kể lại (dời ngày)
    thì thay bản cũ; giữ tối đa 10 chuyện. Trả về các chuyện được ghi."""
    path, today = path or FOLLOWUP_FILE, today or date.today()
    saved, new = _followups(path), []
    for what, days in items:
        item = (today + timedelta(days=days + 1), today, what)
        if not _event_words(what) or HEAVY.search(what) or any(w in what.lower() for w in SECRET_WORDS):
            continue
        saved = [s for s in saved if not _same_event(s, item)]
        new.append(item)
    if new:
        _save_followups((saved + new)[-10:], path)
    return [n[2] for n in new]


def due_followup(now=None, path=None):
    """Chuyện đã tới ngày hỏi han (ngoài giờ đêm) -> (ngày diễn ra, việc), chuyện tới hạn sớm nhất; không có thì None.
    Chuyện quá FOLLOWUP_DAYS ngày mà chưa hỏi được (không mở máy) thì bỏ luôn khỏi file."""
    path, now = path or FOLLOWUP_FILE, now or datetime.now()
    items = _followups(path)
    fresh = [i for i in items if (now.date() - i[0]).days <= FOLLOWUP_DAYS]
    if len(fresh) < len(items):
        _save_followups(fresh, path)
    due = sorted(i for i in fresh if i[0] <= now.date())
    return (due[0][0] - timedelta(days=1), due[0][2]) if due and now.hour not in NIGHT_HOURS else None


def drop_followups(text, today=None, path=None):
    """Bỏ chuyện khỏi danh sách hỏi han khi đã nói tới rồi: text đúng là chuyện đó (vừa hỏi han xong: chỉ bỏ đúng nó),
    hoặc người dùng tự kể chuyện đó từ ngày nó diễn ra trở đi, khỏi hỏi lại điều họ vừa kể."""
    path, today = path or FOLLOWUP_FILE, today or date.today()
    items = _followups(path)
    keep = [i for i in items if i[2] != text]
    if len(keep) == len(items):
        keep = [i for i in items if not (i[0] - timedelta(days=1) <= today and _about(i[2], text))]
    if len(keep) < len(items):
        _save_followups(keep, path)


def log_line(kind, emote, line, path=LOG_FILE):
    """Ghi một dòng, các cột cách nhau bằng tab, để sau đọc lại xem model chọn emote có hợp không."""
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{kind}\t{emote}\t{' '.join(line.split())}\n")
    except OSError as e:  # file đang bị khoá (OneDrive đồng bộ...): bỏ dòng này, đừng làm treo nhân vật
        print("Không ghi được nhật ký:", repr(e), file=sys.stderr)
