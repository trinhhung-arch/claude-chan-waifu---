"""Gọi model qua Ollama (máy này hoặc máy khác trong mạng): lời dặn hệ thống + ký ức + lịch sử, ép trả JSON đúng khuôn."""
import json
import sys
import time

from ..core.config import ANSWER_MODEL, CHAT_EMOTES, EMOTE_GUIDE, LANGUAGE, PERSONA, TACT_NOTE, VISION_MODEL
from ..memory import HEAVY, load_memory, relevant
from ._parse import (asks_knowledge, parse, parse_activity, parse_explaining, parse_facts, parse_focus, parse_followups,
                     parse_reminder)

WEEKDAYS = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]

# Emote mới thêm mà chưa có mô tả thì model chỉ thấy tên
SYSTEM = PERSONA + "\n\nChọn emote khớp với cảm xúc của câu bạn nói (chỉ ghi vào trường emote, KHÔNG viết tên emote vào câu nói):\n" + "\n".join(
    f"- {e}: {EMOTE_GUIDE.get(e, e.replace('_', ' '))}" for e in CHAT_EMOTES)


def classify(client, text, model=ANSWER_MODEL):
    """Hỏi model câu người dùng gõ là hỏi kiến thức hay tán gẫu -> True / False. Lỗi / trả bậy thì đoán bằng luật."""
    try:
        r = client.chat(
            model=model,
            messages=[{"role": "user", "content":
                       "Phân loại tin nhắn người dùng gửi cho nhân vật trò chuyện. \"kien_thuc\": hỏi kiến thức, sự thật,"
                       " cách làm, nhờ giải thích / dịch / viết / sửa code. \"tan_gau\": chào hỏi, kể chuyện, hỏi thăm"
                       f" nhân vật hay người dùng, đùa, than thở.\nTin nhắn: \"{text}\""}],
            format={"type": "object", "properties": {"loai": {"type": "string", "enum": ["kien_thuc", "tan_gau"]}},
                    "required": ["loai"]},
            options={"temperature": 0}, keep_alive="30m",
            think="low" if model.startswith("gpt-oss") else False)
        kind = json.loads(r.message.content).get("loai")
    except Exception as e:  # mất mạng, model lỗi, JSON hỏng: luật cũng đủ dùng
        print("Không phân loại được câu hỏi:", e, file=sys.stderr, flush=True)
        kind = None
    return kind == "kien_thuc" if kind in ("kien_thuc", "tan_gau") else asks_knowledge(text)


def chat(client, prompt, jpeg=None, history=(), learn=False, model=VISION_MODEL, about="", activity=False):
    """Gọi model -> (lời nói, emote, điều mới cần nhớ, lời nhờ nhắc (phút, việc) hoặc None, số phút tập trung hoặc None,
    chuyện sắp tới để hỏi han [(việc, còn mấy ngày)]).
    history: các lượt hỏi-đáp trước (chỉ chữ).  learn=True (chỉ khi trả lời câu người dùng tự gõ, không học từ ảnh
    màn hình): model liệt kê điều mới đáng nhớ, lời nhờ nhắc việc, và phiên làm việc N phút nếu người dùng nói tới.
    model: model trên Ollama; gpt-oss chỉ đọc chữ (đừng đưa jpeg) và được bảo nghĩ ít cho nhanh."""
    memory = relevant(load_memory(), about, talking=learn)  # about: câu người dùng vừa nói, để kèm điều nhớ có liên quan
    system = SYSTEM + ("\n\nNhững điều bạn nhớ về người dùng (dùng khi hợp lúc, đừng lần nào cũng nhắc):\n"
                       + "\n".join(f"- {m}" for m in memory) + (TACT_NOTE if any(map(HEAVY.search, memory)) else "")
                       if memory else "")
    props = {"loi_noi": {"type": "string"}, "emote": {"type": "string", "enum": CHAT_EMOTES}}
    if activity:  # bình luận màn hình: ghi luôn người dùng đang làm gì, để nhớ cả ngày (xem _loop.timeline_note)
        props["hoat_dong"] = {"type": "string"}
        prompt += (' Ngoài lời nói, điền thêm trường "hoat_dong": tên việc người dùng đang làm trên màn hình, 2-5 chữ, đọc'
                   ' từ cửa sổ / app đang mở (vd "code Python trong VS Code", "xem YouTube", "đọc tài liệu", "chat với'
                   ' Claude", "chơi game", "nhắn tin Zalo"). Trường này chỉ để ghi sổ, KHÔNG nhắc tới nó trong lời nói.')
    if learn:
        # đứng trước emote: model quyết "có đang giải thích không" rồi mới chọn emote; true thì app tự đeo kính mọt sách
        props = {"loi_noi": props["loi_noi"], "giai_thich": {"type": "boolean"}, "emote": props["emote"]}
        prompt += (' "giai_thich" = true nếu câu trả lời đang giải thích, định nghĩa, dạy hay chỉ cách làm một điều gì'
                   ' (kiến thức, code, từ ngữ, cách dùng...); chỉ chào hỏi, đùa, an ủi, nhận lời nhắc thì false.')
        props["ghi_nho"] = {"type": "array", "items": {"type": "string"}}
        prompt += (' Trong "ghi_nho", liệt kê điều MỚI đáng nhớ lâu dài mà người dùng vừa tự nói về bản thân, mỗi'
                   ' điều một câu ngắn. QUAN TRỌNG NHẤT: thứ họ thích / không thích (món ăn, đồ uống, game, nhạc, ca sĩ,'
                   ' phim, anime, môn học, màu, con vật, hoạt động...) thì LUÔN ghi, dạng "Thích ..." / "Không thích ...";'
                   " nhưng chỉ ghi điều họ tự nói ra, đừng tự suy (sắp thi Toán không có nghĩa là thích Toán)."
                   " Ngoài ra: tên, ngày quan trọng như sinh nhật, trường / nghề nghiệp. Không có gì mới thì để []. Không ghi việc tạm thời trong hôm nay (đang làm gì trong bao lâu,"
                   " hẹn giờ, lời nhắc, câu họ vừa hỏi, thứ họ đang đọc / tìm hiểu / sửa), điều đã có trong danh sách bạn nhớ"
                   " (dù nói khác chữ) thì đừng ghi lại; không ghi mật khẩu, số tài khoản, mã OTP. Không ghi điều họ nói lúc"
                   " đùa, trêu, thử bạn hay nói quá cho vui (câu vô lý, rùng rợn để chọc bạn); chuyện buồn / nặng (bệnh,"
                   " mất người thân) chỉ ghi khi họ kể nghiêm túc, rõ ràng. Mỗi điều phải tự hiểu được khi đọc riêng: ghi rõ"
                   ' tên người / thứ (vd "Thích nghe nhạc Sơn Tùng"), không dùng "họ", "nó", "cái đó".')
        props["hoi_han"] = {"type": "array", "items": {"type": "object", "properties": {
            "viec": {"type": "string"}, "con_ngay": {"type": "integer"}}, "required": ["viec", "con_ngay"]}}
        today = time.localtime()
        prompt += (f" Hôm nay là {WEEKDAYS[today.tm_wday]}, {time.strftime('%d/%m/%Y', today)}. Trong \"hoi_han\", liệt kê"
                   " chuyện SẮP TỚI của chính người dùng mà bạn thân sẽ hỏi han lại sau khi nó xong (thi, kiểm tra, nộp bài,"
                   ' phỏng vấn, đi chơi xa, buổi hẹn, trận đấu...): "viec" = tả ngắn 2-8 chữ, đọc riêng vẫn hiểu (vd "thi'
                   ' cuối kỳ môn Toán", "đi Đà Lạt với gia đình"); "con_ngay" = mấy ngày nữa thì diễn ra (hôm nay = 0, mai'
                   " = 1, thứ Sáu này = số ngày từ hôm nay tới thứ Sáu); việc đang theo đuổi nhiều ngày thì ghi đúng việc"
                   ' đó (vd "ôn IELTS", đừng đổi thành "thi IELTS") và con_ngay = 3. Chuyện đã xong, việc hằng ngày, lời'
                   " nhờ nhắc, chuyện buồn / nặng, câu đùa thì KHÔNG ghi. Chuyện sắp tới (kể cả chuyện buồn / nặng như"
                   ' người thân sắp mổ) KHÔNG ghi vào "ghi_nho". Không có thì để [].')
        props["nhac_phut"], props["nhac_viec"] = {"type": "integer"}, {"type": "string"}
        props["tap_trung_phut"] = {"type": "integer"}
        prompt += (f" Bây giờ là {time.strftime('%H:%M')}. Nếu người dùng nói sắp làm việc / học / code / tập trung"
                   ' trong một khoảng thời gian (vd "mình code 40 phút", "làm bài nửa tiếng", "học 1 tiếng"), điền'
                   ' "tap_trung_phut" = số phút đó và để "nhac_phut" = 0 (app tự canh giờ, hết giờ sẽ nhắc nghỉ).'
                   ' Còn nếu người dùng nhờ nhắc một việc khác sau một lúc hay vào một giờ trong 24 giờ tới, điền'
                   ' "nhac_phut" = số phút tính từ bây giờ và "nhac_viec" = việc cần nhắc. Không có thì để 0 và "".')
    if LANGUAGE == "en":  # lời dặn viết tiếng Việt, nhắc lại để câu nói ra tiếng Anh
        prompt += " Write loi_noi in English." + (' When reminding, "nhac_viec" must name the task in English, e.g. "drink water".' if learn else "")
    msg = {"role": "user", "content": prompt}
    if jpeg:
        msg["images"] = [jpeg]
    r = client.chat(
        model=model,
        messages=[{"role": "system", "content": system}, *history, msg],
        format={  # Ollama ép model trả đúng JSON này, emote chỉ được nằm trong danh sách
            "type": "object",
            "properties": props,
            "required": list(props),
        },
        # num_ctx: mặc định Ollama chỉ đọc 2-4 nghìn token, ký ức + lịch sử + ảnh sẽ bị cắt mất phần đầu mà không báo
        options={"temperature": 0.6, "num_ctx": 8192},  # 0.8 hay ra câu bay bổng vô lý; 0.6 vẫn đủ đa dạng
        keep_alive="30m",
        # gpt-oss luôn "nghĩ" trước khi trả lời; mức low cho nhanh, câu nghĩ nằm riêng (message.thinking), không lẫn vào lời nói
        # gpt-oss luôn nghĩ: mức low cho nhanh. Model khác (Gemma 4...) mặc định cũng "suy nghĩ" ngầm hàng nghìn chữ, một
        # câu bình luận mất 60-140s: tắt đi (đo được 22s -> 0.6s); model không biết nghĩ thì bỏ qua cờ này
        think="low" if model.startswith("gpt-oss") else False,
    )
    content = r.message.content
    if activity:
        return (*parse(content), parse_activity(content))
    if not learn:
        return (*parse(content), [], None, None, [])
    line, emote = parse(content)
    if parse_explaining(content):  # giải thích điều gì thì luôn là mọt sách, không để model tự chọn emote khác
        emote = "mot_sach"
    return line, emote, parse_facts(content), parse_reminder(content), parse_focus(content), parse_followups(content)
