"""Đọc câu trả lời JSON của model: lời nói + emote, điều cần nhớ, lời nhờ nhắc, số phút tập trung."""
import json
import re

from ..core.config import CHAT_EMOTES, EMOTES, LANGUAGE, tr

# tên emote lọt vào lời nói (":co_vu:", "(co_vu)", "[emote: soc]", "co_vu" đứng trơ...) và mã kiểu ":abc_xyz:": model
# thỉnh thoảng viết cả tên emote vào câu, bong bóng hiện nguyên chữ đó. Tên một chữ không gạch dưới (buon, soc) chỉ bỏ
# khi có dấu hiệu là tên emote (bọc ":" / ngoặc / sau "emote:"), kẻo xoá nhầm chữ trong code như hàm buon()
_NAMES = "|".join(sorted(map(re.escape, EMOTES), key=len, reverse=True))
_UNDERSCORED = "|".join(re.escape(e) for e in EMOTES if "_" in e)
_EMOTE_TAG = re.compile(
    rf"[\[(]\s*(?:emote\s*[:=]\s*)?:?(?:{_NAMES}):?\s*[\])]"  # (co_vu)  [emote: soc]  (:buon:)
    rf"|(?:emote\s*[:=]\s*)(?:{_NAMES})\b"  # emote: soc
    rf"|:(?:{_NAMES}):"  # :soc:
    rf"|\b(?:{_UNDERSCORED})\b"  # co_vu đứng trơ (tên có gạch dưới, câu tiếng Việt không viết vậy)
    r"|:[a-z]+(?:_[a-z]+)+:",  # mã emoji :thumbs_up:
    re.IGNORECASE)


# xưng hô lệch của model (nhật ký từng có "tôi", "tớ", "em thấy", "mình thấy mày..."): Claude-chan luôn "mình" - "bạn"
_PRONOUNS = [(re.compile(r"\b(tao|tớ|tôi)\b", re.IGNORECASE), "mình"),
             (re.compile(r"\b(mày|cậu)\b", re.IGNORECASE), "bạn"),
             (re.compile(r"\bem(?= (thấy|nghĩ|cũng|là|sẽ|muốn|nhớ|biết|hiểu|tin|đang|vừa|thích)\b)", re.IGNORECASE), "mình")]


_FIELDS = re.compile(r"\b(loi_noi|hoat_dong|ghi_nho|giai_thich|nhac_phut|nhac_viec|tap_trung_phut|hoi_han|con_ngay)\b")


def fix_pronouns(line):
    """Đổi cách xưng hô lệch về "mình" (Claude-chan) và "bạn" (người dùng), giữ chữ hoa đầu câu."""
    for pattern, word in _PRONOUNS:
        line = pattern.sub(lambda m: word.capitalize() if m.group(0)[0].isupper() else word, line)
    return line


_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]")


def clean(line):
    """Bỏ tên emote / mã emoji khỏi lời nói, gộp khoảng trắng thừa, bỏ dấu cách đứng trước dấu câu; tiếng Việt thì sửa
    luôn xưng hô cho đúng "mình" - "bạn"."""
    line = _EMOJI.sub("", line)  # bong bóng chữ Tk hiện emoji thành ô vuông / đen trắng, lại nghe như máy: bỏ
    line = " ".join(_FIELDS.sub(" ", _EMOTE_TAG.sub(" ", line)).split())  # tên trường JSON lọt vào câu nói
    line = re.sub(r"\s+([.,!?~])", r"\1", line)
    return fix_pronouns(line) if LANGUAGE == "vi" else line


# câu tự bình luận vô lý hay gặp: tả mặt / biểu cảm người dùng (không có camera), hứa làm việc ngoài đời
IMPLAUSIBLE = re.compile(
    r"mặt (của )?bạn|khuôn mặt|biểu cảm (của )?bạn|ánh mắt (của )?bạn|thấy bạn (cười|nhăn|khóc|ngáp|mỉm|cau|nhíu)"
    r"|(?<!giá mà )mình (?:(?:sẽ|đi|để|nên|phải|muốn) )*(pha|nấu|mang|mua|lấy|rót) (cho bạn )?(trà|nước|cà phê|cơm|mì|đồ ăn|thuốc|bánh)"
    r"|(đi|cùng) uống thuốc|ăn cùng bạn|đi ăn cùng"
    # kể mình đã ăn uống thật (ý "chọn ăn sáng bánh mì hay xôi" lúc chờ đáp ra "Sáng nay mình chọn ăn bánh mì" 4/4 lần)
    r"|(?:sáng|trưa|chiều|tối) (?:nay|qua) mình (?:\w+ ){0,2}(?:ăn|uống)\b"
    # bịa ký ức: "hồi trước bạn bảo...", "bạn từng kể..." (chỉ lọc câu tự nói; trúng cả câu nhắc ký ức thật thì nói câu khác)
    r"|hồi trước (?:thấy |nghe )?bạn (?:bảo|kể|nói)|hồi trước (?:mình )?(?:nghe|thấy) (?:bảo|nói|kể)"
    r"|bạn (?:từng|có lần) (?:kể|bảo|nói)"
    r"|your face|your expression|i can see you|(?<!wish )i'?ll (make|bring|cook) you"
    r"|you once (?:told|said|mentioned)|you (?:told me|mentioned) before", re.IGNORECASE)


def implausible(line):
    """Câu có điều nhân vật không thể biết / làm (thấy mặt người dùng, pha trà cho họ...)."""
    return bool(IMPLAUSIBLE.search(line))


# chắc chắn là hỏi kiến thức / nhờ làm việc, dù câu có "bạn", "mình"
KNOWLEDGE = re.compile(
    r"giải thích|nghĩa là|có nghĩa|nghĩa của|định nghĩa|khác nhau|khác gì|so sánh|hướng dẫn|công thức|thuật toán"
    r"|cách (?:làm|dùng|sửa|cài|viết|tính|học|nấu|chữa|khắc phục|để)|làm (?:sao|thế nào|cách nào) để|cho (?:mình|tớ|em|tôi) hỏi"
    r"|\bdịch\b(?! bệnh)|(?<!xin )\blỗi\b|\b(?:đoạn|dòng|viết) code\b|\bcode (?:này|kia|python|js|java|c\+\+|html|css)\b"
    r"|tóm tắt|liệt kê|ví dụ về|hoạt động (?:ra sao|thế nào|như thế nào)|phát minh|ai (?:đã )?(?:tạo|viết|là người)"
    r"|\bwhat (?:is|are|does|do)\b|\bhow (?:to|does|do i|can i|should i)\b|explain|meaning|difference|translate",
    re.IGNORECASE)
# câu hỏi chung chung: là kiến thức nếu hỏi về sự vật ("tại sao trời xanh"), là tán gẫu nếu hỏi về hai đứa ("sao bạn buồn")
ASKING = re.compile(r"là gì|là ai|tại sao|vì sao|sao lại|ra sao|như thế nào|làm thế nào|làm sao|bao nhiêu|ở đâu|khi nào"
                    r"|có nên|nên (?:dùng|chọn)|\bwhy\b|\bhow\b", re.IGNORECASE)
PERSONAL = re.compile(r"\b(?:bạn|cậu|em|tớ|mình|tôi|anh|chị|claude|chan)\b", re.IGNORECASE)
# gọi tên ở đầu / cuối câu ("bạn ơi, ...", "... vậy bạn?") không phải hỏi về người đó
VOCATIVE = re.compile(r"^\s*(?:bạn|cậu|em|claude(?:[- ]?chan)?)\s*(?:ơi\s*[,!]?|[,!])\s*"
                      r"|\s*(?:vậy|thế|nhé|nha|hả|hở|à|ạ|ơi)?\s*(?:bạn|cậu|em|claude(?:[- ]?chan)?)?\s*(?:ơi|nhé|nha|ạ)?[\s?!.~]*$",
                      re.IGNORECASE)
CODEISH = re.compile(r"[{}]|\w\(\)?|=>|==|\.(?:py|js|ts|html|css|json|exe)\b|\bimport\b|\bdef\b|Traceback|Error\b")


# nói về trời lạnh: "trời lạnh", "lạnh quá", "rét", "mặc áo ấm", "15°C"... nhưng không phải tủ lạnh, nước lạnh, lạnh lùng
COLD_TALK = re.compile(r"(?<!tủ )(?<!nước )(?<!đồ )(?<!món )lạnh(?! lùng| gáy| nhạt| tanh)|\brét\b|buốt|cóng|tuyết|áo ấm"
                       r"|\b(?:cold|freezing|chilly|snow\w*)\b", re.IGNORECASE)


def about_cold(text):
    """Câu nói về trời lạnh / bị lạnh -> dùng dáng co ro trong khăn (bi_lanh) thay cho emote model chọn."""
    return bool(COLD_TALK.search(text))


def asks_knowledge(text):
    """Câu hỏi cần tra / nghĩ (kiến thức, cách làm, code...) thì mới nói "Để mình xem nào...";
    chào hỏi, tán gẫu thì không (nghe như máy)."""
    if KNOWLEDGE.search(text) or CODEISH.search(text) or len(text.split()) > 30:
        return True
    return bool(ASKING.search(text)) and not PERSONAL.search(VOCATIVE.sub(" ", text))


def sure_knowledge(text):
    """True: chắc là hỏi kiến thức; False: chắc là tán gẫu (không phải câu hỏi); None: lơ lửng, nên hỏi model (classify)."""
    if KNOWLEDGE.search(text) or CODEISH.search(text) or len(text.split()) > 30:
        return True
    return None if ASKING.search(text) or "?" in text else False


def too_similar(line, recent, limit=0.5):
    """Câu na ná một câu vừa nói (trùng >= 50% số từ, chỉ khác vài chữ): nói lại nghe như máy."""
    words = set(re.findall(r"\w+", line.lower()))
    for old in recent:
        other = set(re.findall(r"\w+", old.lower()))
        if words and other and len(words & other) / len(words | other) >= limit:
            return True
    return False


LIKE_VI = re.compile(r"\b(?:mình|tôi|tớ|tui|em)\s+(?:rất\s+|cực\s+|siêu\s+|cực kỳ\s+)?(không thích|thích|mê|ghiền|yêu"
                     r"|ghét)\s+([^.!?,;\n]+)", re.IGNORECASE)
LIKE_EN = re.compile(r"\bI\s+(?:really\s+|totally\s+)?(don't like|do not like|like|love|enjoy|adore|hate)\s+([^.!?,;\n]+)",
                     re.IGNORECASE)
FILLER = re.compile(r"(\s+(lắm|ghê|quá|nhất|cực|nha|nhé|á|đó|nè|luôn|lắm luôn|so much|a lot|very much))+\s*$", re.IGNORECASE)


def likes_from(text):
    """Thứ người dùng tự nói là thích / ghét, không cần model: "mình thích ăn phở lắm" -> ["Thích ăn phở"],
    "I hate mornings" -> ["Không thích mornings"]. Model cũng được dặn ghi, đây là lưới an toàn (trùng ý thì
    remember tự bỏ)."""
    out = []
    if "?" in text or re.search(r"\b(gì|nào|không nhỉ|what|which)\b", text, re.IGNORECASE):  # đang hỏi, không phải kể
        return out
    for verb, thing in [*LIKE_VI.findall(text), *LIKE_EN.findall(text)]:
        thing = FILLER.sub("", " ".join(thing.split())).strip()
        if 2 <= len(thing) <= 60 and thing.lower() not in ("bạn", "you", "it", "nó", "cái đó", "that"):
            neg = verb.lower() in ("không thích", "ghét", "don't like", "do not like", "hate")
            out.append(("Không thích " if neg else "Thích ") + thing)
    return out


UNIT = r"(phút|ph|p|tiếng|giờ|h|minutes?|mins?|hours?|hrs?)\b"
HOUR_UNITS = ("tiếng", "giờ", "h", "hour", "hours", "hr", "hrs")


def quick_intent(text):
    """Hiểu câu nhờ không cần model (tiếng Việt lẫn tiếng Anh): "15 phút nữa nhắc mình uống nước" / "remind me to drink
    water in 15 minutes" -> nhắc (15, việc); "mình code 40 phút" / "học 1 tiếng" / "study for half an hour" -> tập trung
    40 / 60 / 30 phút. -> (nhắc hoặc None, phút hoặc None)."""
    low = " ".join(text.lower().split())
    m = re.search(r"(\d+)\s*" + UNIT, low)
    if m:
        minutes = int(m.group(1)) * (60 if m.group(2) in HOUR_UNITS else 1)
    elif re.search(r"nửa (tiếng|giờ)|half an? hour|half hour", low):
        minutes = 30
    else:
        minutes = 60 if re.search(r"\b(an|one) hour\b", low) else None
    if not minutes or not 1 <= minutes <= 24 * 60:
        return None, None
    key = "nhắc" if "nhắc" in low else "remind" if re.search(r"\bremind", low) else None
    if key:
        what = low.split(key, 1)[1].strip()
        what = re.sub(r"^(mình|tôi|tớ|em|anh|chị|bạn|tui|t|me|us)\s+", "", what)
        # bỏ cụm thời gian: "sau 2 tiếng nữa", "in 15 minutes", "after half an hour"
        what = re.sub(r"\s*(sau|trong|in|after|for)?\s*(\d+|nửa|half an?|an|one)\s*" + UNIT + r"(\s*nữa)?", " ", what)
        what = re.sub(r"^to\s+", "", " ".join(what.split()))
        what = re.sub(r"\s*(nhé|nha|nhá|với|giúp|giùm|đi|nhe|please|pls)?[.!~ ]*$", "", what).strip()
        return (minutes, what[:100] or tr("việc bạn nhờ")), None
    if (any(w in low for w in ("tập trung", "làm", "học", "code", "viết", "ôn"))
            or re.search(r"\b(focus|work|working|study|studying|coding|write|writing|learn|learning)\b", low)) \
            and minutes <= 240:
        return None, minutes
    return None, None


def parse(content):
    """Câu trả lời của model -> (lời nói, emote); emote lạ thì về mim_cuoi."""
    try:
        data = json.loads(content)
        line, emote = str(data.get("loi_noi", "")).strip(), data.get("emote")
    except (json.JSONDecodeError, AttributeError):
        line, emote = str(content).strip(), None
    return clean(line) or "...", emote if emote in CHAT_EMOTES else "mim_cuoi"


def parse_activity(content):
    """"hoat_dong" -> nhãn ngắn việc người dùng đang làm ("code Python"), không có / lỗi thì ""."""
    try:
        return " ".join(str(json.loads(content).get("hoat_dong") or "").split())[:40]
    except (json.JSONDecodeError, AttributeError):
        return ""


def parse_explaining(content):
    """"giai_thich" = true: câu trả lời đang giải thích / dạy / chỉ cách làm gì đó (lúc đó luôn đeo kính mọt sách)."""
    try:
        return json.loads(content).get("giai_thich") is True
    except (json.JSONDecodeError, AttributeError):
        return False


def parse_facts(content):
    """Lấy danh sách "ghi_nho" trong câu trả lời của model; hỏng thì coi như không có gì mới."""
    try:
        facts = json.loads(content).get("ghi_nho", [])
    except (json.JSONDecodeError, AttributeError):
        return []
    if not isinstance(facts, list):
        return []
    return [" ".join(str(f).split())[:200] for f in facts if str(f).strip()][:5]


def parse_followups(content):
    """"hoi_han" -> [(việc, còn mấy ngày)]: chuyện sắp tới người dùng vừa kể (mai thi, thứ 6 phỏng vấn...) để hôm sau ngày
    đó hỏi han; hỏng / số ngày vô lý (âm, quá 30) thì bỏ."""
    try:
        items = json.loads(content).get("hoi_han", [])
    except (json.JSONDecodeError, AttributeError):
        return []
    out = []
    for item in items if isinstance(items, list) else []:
        try:
            what, days = " ".join(str(item.get("viec") or "").split())[:80], int(item.get("con_ngay"))
        except (AttributeError, TypeError, ValueError):
            continue
        if what and 0 <= days <= 30:
            out.append((what, days))
    return out[:3]


def parse_reminder(content):
    """"nhac_phut"/"nhac_viec" trong câu trả lời -> (phút, việc), hoặc None nếu không nhờ nhắc / số phút vô lý."""
    try:
        data = json.loads(content)
        minutes, what = int(data.get("nhac_phut") or 0), " ".join(str(data.get("nhac_viec") or "").split())
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError):
        return None
    return (minutes, what[:100] or tr("việc bạn nhờ")) if 1 <= minutes <= 24 * 60 else None


def parse_focus(content):
    """"tap_trung_phut" -> số phút người dùng nói sẽ làm việc/học tập trung (1-240), không có thì None."""
    try:
        minutes = int(json.loads(content).get("tap_trung_phut") or 0)
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError):
        return None
    return minutes if 1 <= minutes <= 240 else None
