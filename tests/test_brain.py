"""brain: đọc JSON của model (lời, emote, ký ức, nhắc việc, tập trung) và gói tin gửi model."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from claude_chan import memory
from claude_chan.brain import SYSTEM, chat, parse, parse_explaining, parse_facts, parse_focus, parse_reminder
from claude_chan.core.config import CHAT_EMOTES, EMOTE_GUIDE

# nhờ nhắc việc: chỉ nhận số phút hợp lý (1 phút tới 24 giờ)
assert parse_reminder('{"nhac_phut": 15, "nhac_viec": " uống   nước "}') == (15, "uống nước")
assert parse_reminder('{"nhac_phut": 30, "nhac_viec": ""}') == (30, "việc bạn nhờ")
assert parse_reminder('{"nhac_phut": "45", "nhac_viec": "họp"}') == (45, "họp")  # số dạng chữ
for bad in ('{"nhac_phut": 0, "nhac_viec": ""}', '{"nhac_phut": -5}', '{"nhac_phut": 99999}', '{"nhac_phut": "abc"}',
            '{"loi_noi": "hi"}', '{"nhac_phut": null}', "hỏng", "[1]"):
    assert parse_reminder(bad) is None, bad

assert parse_facts('{"loi_noi": "ok", "emote": "soc", "ghi_nho": ["  Thích   mèo ", "", 5]}') == ["Thích mèo", "5"]
assert parse_facts('{"ghi_nho": "không phải list"}') == [] and parse_facts("hỏng") == [] and parse_facts("[1]") == []

# "mình code 40 phút": số phút tập trung hợp lý 1-240
assert parse_focus('{"tap_trung_phut": 40}') == 40 and parse_focus('{"tap_trung_phut": "30"}') == 30
for bad in ('{"tap_trung_phut": 0}', '{"tap_trung_phut": 500}', '{"tap_trung_phut": null}', '{"loi_noi": "hi"}', "hỏng", "[1]"):
    assert parse_focus(bad) is None, bad

# chuyện sắp tới để hôm sau hỏi han: [(việc, còn mấy ngày)], bỏ mục hỏng / số ngày vô lý
from claude_chan.brain import parse_followups
assert parse_followups('{"hoi_han": [{"viec": " thi  Toán ", "con_ngay": 1}, {"viec": "", "con_ngay": 2},'
                       ' {"viec": "đi chơi", "con_ngay": -1}, {"viec": "họp", "con_ngay": "abc"}, "rác",'
                       ' {"viec": "phỏng vấn", "con_ngay": "3"}]}') == [("thi Toán", 1), ("phỏng vấn", 3)]
assert parse_followups('{"hoi_han": "không"}') == [] and parse_followups("hỏng") == [] and parse_followups("[1]") == []

assert "- bi_keo" not in SYSTEM and parse('{"loi_noi": "hi", "emote": "bi_keo"}') == ("hi", "mim_cuoi")
assert parse('{"loi_noi": " Code đẹp ghê! ", "emote": "lap_lanh"}') == ("Code đẹp ghê!", "lap_lanh")
assert parse('{"loi_noi": "hi", "emote": "khong_co"}') == ("hi", "mim_cuoi")  # emote lạ
assert parse("không phải json") == ("không phải json", "mim_cuoi")
assert parse('{"emote": "buon"}') == ("...", "buon")
assert parse("[1, 2]") == ("[1, 2]", "mim_cuoi")  # JSON nhưng không phải object

sent = {}


class FakeClient:
    def chat(self, **kw):
        sent.update(kw)
        return SimpleNamespace(message=SimpleNamespace(
            content='{"loi_noi": "Lỗi đỏ kìa!", "emote": "soc", "ghi_nho": ["Đang làm logo waifu"],'
                    ' "nhac_phut": 15, "nhac_viec": "uống nước"}'))


saved = memory.MEMORY_FILE
memory.MEMORY_FILE = Path(tempfile.mkdtemp()) / "ky_uc.txt"  # ký ức giả, không đụng ký ức thật
memory.MEMORY_FILE.write_text("Bạn tên Hùng\n", encoding="utf-8")
try:
    # bình luận màn hình: có ảnh, có ký ức, KHÔNG học, KHÔNG nhắc việc
    assert chat(FakeClient(), "xem màn hình", b"jpg") == ("Lỗi đỏ kìa!", "soc", [], None, None, [])
    system, user = sent["messages"]
    assert all(f"- {e}: {EMOTE_GUIDE[e]}" in system["content"] for e in CHAT_EMOTES)
    assert "- Bạn tên Hùng" in system["content"]  # ký ức được gửi kèm
    assert user["images"] == [b"jpg"] and sent["format"]["properties"]["emote"]["enum"] == CHAT_EMOTES
    assert "ghi_nho" not in sent["format"]["properties"] and sent["options"]["num_ctx"] == 8192
    # trả lời câu hỏi: gửi kèm lịch sử và giờ hiện tại, được học, được nhờ nhắc
    hist = [{"role": "user", "content": "đây là gì"}, {"role": "assistant", "content": "logo đó"}]
    assert chat(FakeClient(), "15 phút nữa nhắc mình uống nước", history=hist, learn=True) == (
        "Lỗi đỏ kìa!", "soc", ["Đang làm logo waifu"], (15, "uống nước"), None, [])
    assert sent["messages"][1:3] == hist and "images" not in sent["messages"][3]  # không nhìn màn hình thì không gửi ảnh
    assert sent["format"]["required"] == ["loi_noi", "giai_thich", "emote", "ghi_nho", "hoi_han", "nhac_phut", "nhac_viec",
                                          "tap_trung_phut"]
    import time  # chuyện sắp tới: model cần thứ, ngày hôm nay để đổi "thứ Sáu này" ra số ngày
    assert time.strftime("%d/%m/%Y") in sent["messages"][3]["content"] and "hoi_han" in sent["messages"][3]["content"]
    assert "giai_thich" in sent["messages"][3]["content"]  # có dặn model khi nào là đang giải thích
    assert "Không ghi việc tạm thời" in sent["messages"][3]["content"]  # "đang code 20 phút" không vào ký ức
    assert "lúc đùa" in sent["messages"][3]["content"]  # câu đùa / thử nhân vật không thành ký ức
    assert "Bây giờ là " in sent["messages"][3]["content"]  # model cần giờ để đổi "lúc 3 giờ chiều" ra số phút
    # chuyện buồn trong ký ức: chỉ gửi lúc người dùng đang nói chuyện, kèm lời dặn tế nhị; tự bình luận thì không gửi
    from claude_chan.core.config import TACT_NOTE
    memory.MEMORY_FILE.write_text("Bạn tên Hùng\nBà ngoại mất năm 2020\n", encoding="utf-8")
    chat(FakeClient(), "xem màn hình", b"jpg")
    assert "Bà ngoại" not in sent["messages"][0]["content"] and TACT_NOTE not in sent["messages"][0]["content"]
    chat(FakeClient(), "nay buồn quá", learn=True)
    assert "- Bà ngoại mất năm 2020" + TACT_NOTE in sent["messages"][0]["content"]
finally:
    memory.MEMORY_FILE = saved

# hai model: bình luận màn hình bằng model có mắt, trả lời câu hỏi bằng model chữ (gpt-oss: nghĩ ít cho nhanh)
from claude_chan.core.config import ANSWER_MODEL, VISION_MODEL
saved = memory.MEMORY_FILE
memory.MEMORY_FILE = Path(tempfile.mkdtemp()) / "ky_uc.txt"
try:
    chat(FakeClient(), "xem màn hình", b"jpg")
    assert sent["model"] == VISION_MODEL and sent["think"] is False  # Gemma 4... mặc định nghĩ ngầm rất lâu: tắt
    chat(FakeClient(), "mấy giờ rồi", history=[], learn=True, model=ANSWER_MODEL)
    assert sent["model"] == ANSWER_MODEL and "images" not in sent["messages"][-1]
    assert sent["think"] == ("low" if ANSWER_MODEL.startswith("gpt-oss") else False)
    chat(FakeClient(), "hỏi", model="gpt-oss:20b")
    assert sent["think"] == "low"
finally:
    memory.MEMORY_FILE = saved

# đang giải thích thì luôn đeo kính mọt sách, model chọn emote gì cũng vậy
assert parse_explaining('{"giai_thich": true}') and not parse_explaining('{"giai_thich": false}')
assert not parse_explaining('{"giai_thich": "true"}') and not parse_explaining("hỏng") and not parse_explaining("[1]")


class ExplainClient:
    def __init__(self, explaining):
        self.explaining = explaining

    def chat(self, **kw):
        return SimpleNamespace(message=SimpleNamespace(content='{"loi_noi": "List comprehension là...", "giai_thich": '
                                                               + ("true" if self.explaining else "false")
                                                               + ', "emote": "mim_cuoi"}'))


saved = memory.MEMORY_FILE
memory.MEMORY_FILE = Path(tempfile.mkdtemp()) / "ky_uc.txt"
try:
    assert chat(ExplainClient(True), "list comprehension là gì", learn=True)[1] == "mot_sach"
    assert chat(ExplainClient(False), "chào bạn", learn=True)[1] == "mim_cuoi"
finally:
    memory.MEMORY_FILE = saved

# tên emote lọt vào lời nói thì bỏ đi, không hiện lên bong bóng
assert parse('{"loi_noi": "Chăm chỉ quá! Hãy tiếp tục nha! :co_vu:", "emote": "co_vu"}') == (
    "Chăm chỉ quá! Hãy tiếp tục nha!", "co_vu")
assert parse('{"loi_noi": "Hay ghê (lap_lanh) nè", "emote": "lap_lanh"}')[0] == "Hay ghê nè"
assert parse('{"loi_noi": "Cố lên [emote: co_vu]!", "emote": "co_vu"}')[0] == "Cố lên!"
assert parse('{"loi_noi": "Ok :thumbs_up: luôn", "emote": "mim_cuoi"}')[0] == "Ok luôn"
assert parse('{"loi_noi": "Biến my_var và hàm buon() vẫn giữ", "emote": "mim_cuoi"}')[0] == "Biến my_var và hàm buon() vẫn giữ"
assert parse('{"loi_noi": ":co_vu:", "emote": "co_vu"}')[0] == "..."
assert parse('{"loi_noi": "Ui :soc: thật luôn (buon)", "emote": "soc"}')[0] == "Ui thật luôn"
assert parse('{"loi_noi": "Hay quá co_vu", "emote": "co_vu"}')[0] == "Hay quá"

# API trên mạng theo chuẩn OpenAI: ảnh gửi dạng data URL, ép khuôn JSON, key ở header, 400 thì lùi dần, lỗi khác thì báo
import httpx
from claude_chan.brain import ApiClient

calls = []


def fake_api(request):
    body = json.loads(request.content) if request.content else None
    calls.append((request.method, request.url.path, request.headers.get("authorization"), body))
    if request.url.path.endswith("/models"):
        return httpx.Response(200, json={"data": [{"id": "gpt-b"}, {"id": "gpt-a"}]})
    if body["model"] == "kho-tinh":  # model khó tính: không nhận temperature, không nhận khuôn JSON chi tiết
        if "temperature" in body or body.get("response_format", {}).get("type") == "json_schema":
            return httpx.Response(400, json={"error": "unsupported"})
    if body["model"] == "sai-key":
        return httpx.Response(401, json={"error": "bad key"})
    return httpx.Response(200, json={"choices": [{"message": {"content": '{"loi_noi": "Chào nha", "emote": "mim_cuoi"}'}}]})


api = ApiClient("https://api.vd.com/v1/", "sk-thu", 5)
api._client = httpx.Client(transport=httpx.MockTransport(fake_api), headers=api._client.headers)
r = api.chat(model="vd-mo", messages=[{"role": "system", "content": "dặn"}, {"role": "user", "content": "xem", "images": [b"jpg"]}],
             format={"type": "object", "properties": {"loi_noi": {}, "emote": {}}}, options={"temperature": 0.8},
             keep_alive="30m", think="low")
method, path, auth, body = calls[-1]
assert r.message.content.startswith('{"loi_noi": "Chào nha"') and (method, path, auth) == ("POST", "/v1/chat/completions", "Bearer sk-thu")
assert body["messages"][0] == {"role": "system", "content": "dặn"} and body["temperature"] == 0.8
assert body["messages"][1]["content"] == [{"type": "text", "text": "xem"},
                                          {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,anBn"}}]
assert body["response_format"]["type"] == "json_schema" and "keep_alive" not in body and "think" not in body
calls.clear()
api.chat(model="kho-tinh", messages=[{"role": "user", "content": "hi"}], format={"properties": {"loi_noi": {}}},
         options={"temperature": 0.8})
assert len(calls) == 3 and calls[-1][3]["response_format"] == {"type": "json_object"} and "temperature" not in calls[-1][3]
assert "loi_noi" in calls[-1][3]["messages"][0]["content"]  # nhắc tên trường JSON khi chỉ ép "trả JSON"
try:
    api.chat(model="sai-key", messages=[{"role": "user", "content": "hi"}])
    raise AssertionError("phải báo lỗi")
except RuntimeError as e:
    assert "401" in str(e)
assert api.models() == ["gpt-a", "gpt-b"]
saved = memory.MEMORY_FILE
memory.MEMORY_FILE = Path(tempfile.mkdtemp()) / "ky_uc.txt"
try:  # cả đường chat() của app chạy được với ApiClient
    assert chat(api, "xem màn hình", b"jpg", model="vd-mo")[:2] == ("Chào nha", "mim_cuoi")
finally:
    memory.MEMORY_FILE = saved

# không có model (máy yếu): vẫn hiểu nhờ nhắc việc và giờ tập trung bằng quy tắc đơn giản
from claude_chan.brain import quick_intent
assert quick_intent("15 phút nữa nhắc mình uống nước nhé") == ((15, "uống nước"), None)
assert quick_intent("nhắc tôi gọi mẹ sau 2 tiếng nha") == ((120, "gọi mẹ"), None)
assert quick_intent("mình code 40 phút") == (None, 40) and quick_intent("học nửa tiếng") == (None, 30)
assert quick_intent("làm bài 1 tiếng") == (None, 60)
# tiếng Anh (tắt AI mà để giao diện tiếng Anh)
assert quick_intent("remind me to drink water in 15 minutes") == ((15, "drink water"), None)
assert quick_intent("In 2 hours remind me to call mom please") == ((120, "call mom"), None)
assert quick_intent("remind me in 30 mins to stretch!") == ((30, "stretch"), None)
assert quick_intent("remind me to eat in half an hour") == ((30, "eat"), None)
assert quick_intent("I'll code for 40 minutes") == (None, 40) and quick_intent("study for an hour") == (None, 60)
assert quick_intent("focus 25 min") == (None, 25)
for q in ("Python là gì", "nhắc mình 0 phút", "code 500 phút", "hôm nay 3 giờ chiều trời đẹp", "what is python",
          "remind me 0 minutes", "my network took 5 minutes", "it's 3 hours past noon"):
    assert quick_intent(q) == (None, None), q

# cho "ăn" file: ảnh thì gửi kèm ảnh cho model đọc ảnh, file khác chỉ gửi tên / loại cho model chữ, lỗi thì câu có sẵn
from PIL import Image
from claude_chan.brain import taste
import claude_chan.brain._feed as feed_mod
calls = []
fake_ask = lambda prompt, jpeg, model: (calls.append((prompt, jpeg, model)), ("Ngon!", "lap_lanh"))[1]
with tempfile.TemporaryDirectory() as d:
    Image.new("RGB", (40, 30), "red").save(Path(d) / "meo.png")
    (Path(d) / "bao_cao.docx").write_bytes(b"x" * 2048)
    feed_mod.COMMENT_ON = feed_mod.ANSWER_ON = True
    assert taste([str(Path(d) / "meo.png")], fake_ask) == ("Ngon!", "lap_lanh")
    assert calls[-1][1][:2] == b"\xff\xd8" and calls[-1][2] == VISION_MODEL and "meo.png" in calls[-1][0]
    taste([str(Path(d) / "bao_cao.docx"), str(Path(d) / "meo.png")], fake_ask)
    assert calls[-1][1] is None and calls[-1][2] == ANSWER_MODEL and "bao_cao.docx" in calls[-1][0] and "2KB" in calls[-1][0]
    assert "kèm 1 cái nữa" in calls[-1][0]
    feed_mod.ANSWER_ON = False
    line, emote = taste([str(Path(d) / "bao_cao.docx")], fake_ask)
    assert "bao_cao.docx" in line or "docx" in line
    (Path(d) / "README").write_bytes(b"x")  # file không đuôi: câu có sẵn phải ra "file không đuôi này...", không phải "không đuôi này..."
    for _ in range(20):
        line = taste([str(Path(d) / "README")], fake_ask)[0]
        assert "không đuôi" not in line.replace("file không đuôi", ""), line
    line, emote = taste([str(Path(d) / "khong_co.png")], fake_ask)  # file đã mất: không sập, nói câu nghẹn
    assert emote == "buon"

# tự nói thích / ghét gì thì nhớ được cả khi không có model
from claude_chan.brain import likes_from
assert likes_from("mình thích ăn phở lắm") == ["Thích ăn phở"]
assert likes_from("Tớ rất mê Genshin, nhưng tớ ghét dậy sớm nha") == ["Thích Genshin", "Không thích dậy sớm"]
assert likes_from("I really love cats so much!") == ["Thích cats"] and likes_from("I don't like coffee") == ["Không thích coffee"]
assert likes_from("bạn có nhớ mình thích gì không") == [] and likes_from("bạn có thích mèo không?") == [] and likes_from("Python là gì") == [] and likes_from("mình thích bạn") == []

# xưng hô: Claude-chan luôn "mình" - "bạn", dù model lỡ viết tao / mày / tôi / tớ / cậu / em thấy
from claude_chan.brain import fix_pronouns
assert fix_pronouns("Mình thấy mày chăm chỉ quá!") == "Mình thấy bạn chăm chỉ quá!"
assert fix_pronouns("Tôi là Claude-chan, tớ thích cậu lắm") == "Mình là Claude-chan, mình thích bạn lắm"
assert fix_pronouns("em thấy bạn hơi căng thẳng, có em gái nào đâu") == "mình thấy bạn hơi căng thẳng, có em gái nào đâu"
assert fix_pronouns("Học tiếng Anh với chị Google") == "Học tiếng Anh với chị Google"  # không đụng chữ khác

# báo model trạng thái nhạc thật, kẻo nó cứ đoán "bạn đang nghe nhạc"
import claude_chan.brain._loop as loop_mod
loop_mod.now_playing = lambda: None
assert "KHÔNG phát nhạc" in loop_mod.music_note()
loop_mod.now_playing = lambda: ("Review iPhone 17", "Tinhte", "Chrome")  # video thường trên YouTube: không phải nhạc
assert "KHÔNG phải nhạc" in loop_mod.music_note() and "xem video" in loop_mod.music_note()
loop_mod.now_playing = lambda: ("Letter From Ajax", "Mafumafu", "Spotify.exe")
assert '"Letter From Ajax" của Mafumafu' in loop_mod.music_note() and "đừng lần nào" in loop_mod.music_note()
assert "KHÔNG nói gì về nhạc" in loop_mod.music_note(["Nghe bài này chill phết đó!"])  # vừa nhắc rồi: lần này thôi
assert "Letter From Ajax" in loop_mod.music_note(["Code chăm quá, nghỉ chút đi!"])
loop_mod.now_playing = lambda: (_ for _ in ()).throw(OSError("winrt lỗi"))
assert loop_mod.music_note() == ""

# nhớ cả ngày làm gì: chỉ ghi khi đổi việc, qua ngày làm lại; câu kể cho model có giờ bắt đầu từng việc
from claude_chan.brain import parse_activity, timeline_note, track
tl = []
track(tl, "code Python", "2026-11-26", "10:20"); track(tl, "Code python", "2026-11-26", "10:50")
track(tl, "xem YouTube", "2026-11-26", "11:05"); track(tl, "", "2026-11-26", "11:10")
assert tl == ["2026-11-26", ("10:20", "code Python"), ("11:05", "xem YouTube")]
note = timeline_note(tl[1:], "11:30")
assert "11:30" in note and "10:20 code Python → 11:05 xem YouTube" in note and timeline_note([]) == ""
assert "đã kéo dài khoảng 25 phút" in note and "30 phút" in note
quiet = timeline_note(tl[1:], "11:30", history=None)  # bình luận tự nói thường: không kèm chuỗi việc, khỏi kể lể
assert "10:20" not in quiet and "→" not in quiet and "xem YouTube" in quiet and "25 phút" in quiet
assert "→" in timeline_note(tl[1:], "11:30", history="mention") and "MỘT" in timeline_note(tl[1:], "11:30", history="mention")
track(tl, "đọc tài liệu", "2026-11-27", "08:00")
assert tl == ["2026-11-27", ("08:00", "đọc tài liệu")]
assert parse_activity('{"loi_noi": "hi", "emote": "mim_cuoi", "hoat_dong": " code  Python "}') == "code Python"
assert parse_activity("không phải json") == ""
assert "hoat_dong" not in parse('{"loi_noi": "Thấy bạn đổi hoat_dong nhanh ghê", "emote": "mim_cuoi"}')[0]

# lọc câu tự bình luận vô lý / lặp lại
from claude_chan.brain import asks_knowledge, implausible, too_similar
assert asks_knowledge("Python list với tuple khác nhau thế nào?") and asks_knowledge("why is the sky blue")
assert asks_knowledge("Cách sửa lỗi import này") and asks_knowledge("photosynthesis là gì")
assert not asks_knowledge("chào bạn nha") and not asks_knowledge("hôm nay mệt quá") and not asks_knowledge("bạn ăn gì chưa")
assert asks_knowledge("tại sao bầu trời màu xanh") and asks_knowledge("React hook là gì vậy bạn") and asks_knowledge("print(x) bị sao thế")
assert not asks_knowledge("tên bạn là gì") and not asks_knowledge("sao bạn dễ thương thế") and not asks_knowledge("xin lỗi nha")
assert not asks_knowledge("hôm nay mình code mệt quá") and not asks_knowledge("hihi <3")
assert implausible("Mình thấy bạn mặt bạn nghiêm trọng thế") and implausible("Có lẽ mình nên đi pha trà ấm ấm cho bạn")
assert implausible("Đọc xong chắc mình phải đi uống thuốc với bạn đó") and implausible("I can see your face looks tired")
assert not implausible("Giá mà mình pha trà cho bạn được nhỉ~") and not implausible("Code nãy giờ, uống miếng nước đi~")
assert implausible("Hồi trước bạn bảo có phim làm bạn khóc dữ lắm, phim gì thế?") and implausible("Bạn từng kể thích mèo mà")
assert implausible("Hồi trước thấy bạn khóc dữ lắm") and implausible("You once told me you love cats")
assert implausible("Sáng nay mình chọn ăn bánh mì thay vì xôi đó.") and implausible("Tối qua mình uống trà sữa nè")
assert not implausible("Ước gì sáng nay được ăn bánh mì ha") and not implausible("Sáng nay bạn ăn gì chưa?")
assert implausible("Hồi trước nghe bảo bạn hay xem phim buồn lắm") and implausible("Hồi trước mình nghe nói bạn thích mèo")
assert not implausible("Hồi trước có bộ phim nào làm bạn khóc hết nước mắt không?")  # hỏi chuyện cũ thì được
assert not implausible("Hồi nãy bạn nói mệt, đỡ chưa?")  # chuyện vừa nói trong cuộc trò chuyện thì được
assert too_similar("Bạn nghe nhạc 'Việt Nam Ơi' à? Bài này mình cũng thích lắm đó!",
                   ["Ui, đang nghe nhạc 'Việt Nam Ơi' à? Bài này mình cũng thích lắm đó!"])
assert not too_similar("Đọc tài liệu chăm ghê, có cần mình giúp không?", ["Nghe nhạc hay quá, đang làm gì đó?"])
assert too_similar("Code chăm ghê, nghỉ tay uống nước chút đi~", ["Code chăm quá, nghỉ tay uống miếng nước đi nha"])  # chỉ khác vài chữ
assert not too_similar("Lỗi đỏ lòm kìa, đọc dòng đầu thử xem", ["Code chăm quá, nghỉ tay uống miếng nước đi nha"])

# câu chắc chắn thì luật quyết luôn, câu lơ lửng mới hỏi model
from types import SimpleNamespace as _NS
from claude_chan.brain import classify, sure_knowledge
assert sure_knowledge("giải thích giúp mình cái này") is True and sure_knowledge("haha vui ghê") is False
assert sure_knowledge("tại sao vậy bạn") is None and sure_knowledge("bạn ăn gì chưa?") is None


class _Fake:
    def __init__(self, reply): self.reply = reply
    def chat(self, **kw):
        if isinstance(self.reply, Exception): raise self.reply
        return _NS(message=_NS(content=self.reply))


assert classify(_Fake('{"loai": "kien_thuc"}'), "tại sao vậy bạn") is True
assert classify(_Fake('{"loai": "tan_gau"}'), "tại sao bầu trời màu xanh") is False
assert classify(_Fake(ConnectionError()), "tại sao bầu trời màu xanh") is True  # lỗi mạng: lùi về luật
assert classify(_Fake("không phải json"), "bạn ăn gì chưa?") is False

# thời tiết thật làm thông tin nền; vừa nhắc thời tiết thì lần này cấm; chưa biết thì cấm bịa
from claude_chan.brain import weather_note
assert "mưa rào, 27°C" in weather_note((81, 27.4, "Hà Nội")) and "thỉnh thoảng" in weather_note((81, 27.4, "Hà Nội"))
assert "KHÔNG nói về thời tiết" in weather_note((0, 30, "Huế"), ["Trời nắng ghê, uống nước nha!"])
assert "trời quang" in weather_note((0, 30, "Huế"), ["Code chăm quá!"]) and "KHÔNG biết" in weather_note(None)

# câu nói về trời lạnh -> dáng co ro; tủ lạnh, nước lạnh, lạnh lùng thì không
from claude_chan.brain import about_cold
assert all(about_cold(s) for s in ["Trời lạnh quá, mặc thêm áo nha~", "Hôm nay 12°C, rét ghê", "Lạnh buốt luôn á",
                                   "Nhớ mặc áo ấm nha", "It's so cold today", "Tuyết rơi kìa!"])
assert not any(about_cold(s) for s in ["Lấy nước lạnh trong tủ lạnh uống đi", "Anh ấy lạnh lùng ghê", "Code chăm quá nha",
                                       "Đồ lạnh ăn nhiều đau bụng đó"])

# bỏ emoji khỏi câu nói (bong bóng chữ hiện emoji thành ô vuông, nghe như máy)
_say = lambda line: parse('{"loi_noi": "%s", "emote": "mim_cuoi"}' % line)[0]
assert _say("Đi chơi vui nha 🎶🥺") == "Đi chơi vui nha" and _say("Mình hiểu rồi 👍🏻 nè") == "Mình hiểu rồi nè"
assert _say("Lạnh 12°C đó~") == "Lạnh 12°C đó~"

# ý gợi chuyện phiếm: ~200 ý, không bốc lại ý đã dùng trong 14 ngày (nhớ qua file tạm, không đụng dữ liệu thật)
import random as _r, tempfile as _tf
from datetime import date as _date, timedelta as _td
from pathlib import Path as _P
from claude_chan.core import config as _cfg
from claude_chan.core.config import CHITCHAT_SEEDS
from claude_chan.brain import pick_seed
assert len(CHITCHAT_SEEDS) >= 200 and len(set(CHITCHAT_SEEDS)) == len(CHITCHAT_SEEDS)
_real = _cfg.CHITCHAT_USED_FILE
with _tf.TemporaryDirectory() as _d:
    _cfg.CHITCHAT_USED_FILE = _P(_d) / "used.txt"
    _rnd, _day = _r.Random(3), _date(2026, 12, 1)
    _got = [pick_seed(_rnd, _day) for _ in range(len(CHITCHAT_SEEDS))]
    assert len(set(_got)) == len(CHITCHAT_SEEDS)  # trong 14 ngày: đi hết kho mới lặp
    assert pick_seed(_rnd, _day) in CHITCHAT_SEEDS  # hết kho: bốc lại từ đầu, không lỗi
    _cfg.CHITCHAT_USED_FILE.write_text(f"{(_day - _td(days=20)).isoformat()}\t{CHITCHAT_SEEDS[0]}\n", encoding="utf-8")
    assert len(set(pick_seed(_rnd, _day) for _ in range(400))) > 150  # ý dùng từ 20 ngày trước: được bốc lại
_cfg.CHITCHAT_USED_FILE = _real
# người dùng chưa đáp câu hỏi trước: không bốc ý cần họ đáp (kết thúc bằng "?")
_pool = {s for s in CHITCHAT_SEEDS if not s.endswith("?")}
assert len(_pool) >= 100  # lúc chờ vẫn đủ ý cho đa dạng
with _tf.TemporaryDirectory() as _d:
    _cfg.CHITCHAT_USED_FILE = _P(_d) / "used.txt"
    assert {pick_seed(_rnd, _day, waiting=True) for _ in range(300)} == _pool
_cfg.CHITCHAT_USED_FILE = _real
