"""Ban đêm: khuya chưa uống cafe thì mọi dáng / câu nói đều lim dim (gục ngủ thì giữ gục), trò giành đồ ăn bị từ chối;
uống cafe xong thì bình thường. Quay lại máy: hỏi lại câu còn dở một lần. (Không dựng cửa sổ Tk: gọi thẳng hàm.)"""
import time
from types import SimpleNamespace as NS

import claude_chan.character._character as CC
from claude_chan.character import Character
from claude_chan.core import State
from claude_chan.core.config import LINES, NIGHT_DOZE, NIGHT_EMOTE, PUFF_EMOTE
from claude_chan.game import FoodGame
from claude_chan.wellbeing import Wellbeing

# N1. khuya = 0h-5h mà chưa uống cafe (awake_until đã qua)
real_hours = CC.NIGHT_HOURS
try:
    CC.NIGHT_HOURS = range(24)  # giờ nào cũng là khuya
    sleepy = lambda awake_until: Character.sleepy.fget(NS(state=NS(awake_until=awake_until)))
    assert sleepy(0.0) and not sleepy(time.time() + 3600)  # chưa uống cafe / vừa uống cafe (tỉnh 60 phút)
    CC.NIGHT_HOURS = range(0)  # ban ngày
    assert not sleepy(0.0)
finally:
    CC.NIGHT_HOURS = real_hours

# N2. khuya: dáng nào cũng thành lim dim (kéo, cổ vũ, nghĩ, giật mình, uống cafe, bấm điện thoại, co ro...); gục thì giữ gục
face = lambda emote, **kw: Character._face_for(NS(**{"sleepy": False, "petting": False, "drag": {}, **kw}), emote)
for e in ("le_luoi", "co_vu", "dang_nghi", "bi_keo", "soc", "phe_qua", "xau_ho", "bam_dien_thoai/1_nhac_ngon", "bi_lanh/tho_01"):
    assert face(e, sleepy=True) == NIGHT_EMOTE, e
    assert face(e) == e, e  # ban ngày / đã uống cafe: giữ nguyên
assert face(NIGHT_DOZE, sleepy=True) == NIGHT_DOZE
assert face("le_luoi", petting=True) == PUFF_EMOTE and face("le_luoi", petting=True, drag={"prev": "x"}) == "le_luoi"
assert face("le_luoi", sleepy=True, petting=True) == NIGHT_EMOTE  # khuya được xoa đầu: vẫn lim dim
sleepy_face = lambda e, **kw: Character.sleepy_face(NS(**{"sleepy": True, "dozing": False, **kw}), e)
assert sleepy_face("mot_sach") == NIGHT_EMOTE and sleepy_face("mot_sach", sleepy=False) == "mot_sach"
assert sleepy_face("x", dozing=True) == "x"

# N3. khuya bấm "Chơi: giành đồ ăn": từ chối vì buồn ngủ, trò không chạy; ban ngày thì chạy (dừng ngay ở bước đầu)
said = []
char = NS(answering=False, asking=False, dozing=False, state=State(), sleepy=True,
          say=lambda line, emote, *a, **k: said.append(line))
game = FoodGame.__new__(FoodGame)  # khỏi __init__ (dựng sẵn khung bò ở luồng phụ)
game.char, game.job = char, None
game.start()
assert said and said[0] in LINES["game_sleepy"] and game.job is None

# V1-V3. quay lại máy: câu tự hỏi chưa đáp (3 tiếng đổ lại) thì hỏi lại một lần, bấm bong bóng trả lời được
said, replies = [], []
q = "Giữa trà sữa với cà phê thì bạn chọn cái nào?"
char = NS(pending_question=(q, time.time() - 50 * 60), sleepy_face=lambda e: e,
          say=lambda line, emote: said.append((line, emote)), allow_reply=lambda line: replies.append(line))
well = Wellbeing(char, State())
well.welcome_back()
assert q in said[-1][0] and replies == [q] and char.pending_question is None
well.welcome_back()  # lần sau: chỉ chào "về rồi", không hỏi lại
assert said[-1][0] in LINES["back"] and replies == [q]
char.pending_question = (q, time.time() - 4 * 3600)  # hỏi từ 4 tiếng trước: cũ rồi, thôi
well.welcome_back()
assert said[-1][0] in LINES["back"] and replies == [q]
char.sleepy_face = lambda e: NIGHT_EMOTE  # khuya: chào cũng lim dim
well.welcome_back()
assert said[-1][1] == NIGHT_EMOTE

# R. cầm ô: hạt mưa chạm mặt ô thì tan (không rơi lên mặt); ngoài mép ô / trên đỉnh ô thì rơi tiếp
from claude_chan.core.config import SIZE
under_umbrella = CC.under_umbrella
left, top = (CC.W - SIZE) / 2, CC.FX_H - SIZE  # góc trên trái hình nhân vật trong vùng hiệu ứng
assert under_umbrella(left + SIZE * 0.5, top + SIZE * 0.6)  # giữa mặt: dưới ô
assert under_umbrella(left + SIZE * 0.1, top + SIZE * 0.3)  # gần mép ô
assert not under_umbrella(left + SIZE * 0.5, top - 10)  # trên đỉnh ô
assert not under_umbrella(left - 20, top + SIZE * 0.6)  # ngoài mép ô bên trái

# S. khuya chưa uống cafe: lời dặn model kèm "đang buồn ngủ" để lời nói khớp mặt lim dim; uống cafe / ban ngày thì không
import claude_chan.brain._loop as BL
from claude_chan.brain import sleepy_note
from claude_chan.core.config import SLEEPY_NOTE
real_hours, st = BL.NIGHT_HOURS, State()
try:
    BL.NIGHT_HOURS = range(24)
    assert sleepy_note(st) == SLEEPY_NOTE
    st.awake_until = time.time() + 3600
    assert sleepy_note(st) == ""
    BL.NIGHT_HOURS, st.awake_until = range(0), 0.0
    assert sleepy_note(st) == ""
finally:
    BL.NIGHT_HOURS = real_hours
