"""memory: ký ức (thêm, bỏ trùng, bỏ bí mật, giới hạn), nhật ký."""
import tempfile
from pathlib import Path

from claude_chan import memory
from claude_chan.core.config import MAX_MEMORY
from claude_chan.memory import load_memory, log_line, remember

saved = memory.MEMORY_FILE
memory.MEMORY_FILE = Path(tempfile.mkdtemp()) / "ky_uc.txt"  # test không đụng ký ức thật của bạn
try:
    assert load_memory() == [] and remember([]) == []
    assert remember(["Bạn tên Hùng", "Bạn tên Hùng", "Thích game thẻ bài"]) == ["Bạn tên Hùng", "Thích game thẻ bài"]
    assert remember(["Bạn tên Hùng"]) == []  # đã nhớ rồi
    assert remember(["Tên của người dùng là Hùng", "Hùng vừa hỏi về local model", "Hùng đang tìm hiểu về Ollama",
                     "Hùng is asking about Python"]) == []  # cùng ý khác chữ / chuyện tạm thời lúc này: không nhớ
    assert remember(["Mật khẩu wifi là abc123", "STK 0123 4567 89", "Số điện thoại 0912.345.678", "Thứ 6 nộp bài"]) == ["Thứ 6 nộp bài"]
    assert load_memory() == ["Bạn tên Hùng", "Thích game thẻ bài", "Thứ 6 nộp bài"]
    assert remember(["Ông nội vừa mất"]) == ["Ông nội vừa mất"]  # chuyện buồn có chữ "vừa": không phải chuyện tạm thời
    memory.MEMORY_FILE.write_text("# ghi chú\nBạn tên Hùng\n\nThích code Python\n", encoding="utf-8")  # người dùng tự sửa file
    assert load_memory() == ["Bạn tên Hùng", "Thích code Python"]
    remember([f"điều {i}" for i in range(40)])
    mem = load_memory()
    # quên điều cũ nhất, nhưng tên thì giữ (ký ức từng đầy rồi mất luôn tên người dùng)
    assert len(mem) == MAX_MEMORY and mem[-1] == "điều 39" and mem[0] == "Bạn tên Hùng" and "Thích code Python" not in mem
    # người dùng tự dán thêm nhiều dòng vào file: đọc ra vẫn giữ người thân / chuyện buồn, bỏ điều vặt cũ nhất
    memory.MEMORY_FILE.write_text("\n".join(["Bà ngoại mất năm 2020"] + [f"vặt {i}" for i in range(MAX_MEMORY)]), encoding="utf-8")
    mem = load_memory()
    assert len(mem) == MAX_MEMORY and mem[0] == "Bà ngoại mất năm 2020" and "vặt 0" not in mem and mem[-1] == f"vặt {MAX_MEMORY - 1}"
finally:
    memory.MEMORY_FILE = saved

# điều không được quên (KEEP) và chuyện buồn / nặng (HEAVY)
from claude_chan.memory import HEAVY, KEEP
assert all(KEEP.search(f) for f in ("Tên là Hùng", "Sinh nhật ngày 12/5", "Mẹ làm giáo viên", "Có em gái học lớp 10",
                                     "Bà ngoại mất năm 2020", "Bố đang nằm viện"))
assert not any(KEEP.search(f) for f in ("Thích code Python", "Thích con mèo", "Hay bị mất ngủ", "Học lớp ba"))
assert all(HEAVY.search(f) for f in ("Bà ngoại mất năm 2020", "Bố đang nằm viện", "Ông đã qua đời", "Mẹ bị ung thư",
                                      "Ông nội mới mất tuần trước"))
assert not any(HEAVY.search(f) for f in ("Mẹ làm giáo viên", "Hay bị mất ngủ", "Mất file bài tập", "Thích phim kinh dị"))

# hỏi han: chuyện sắp tới người dùng kể -> hôm sau ngày diễn ra thì hỏi; hỏi rồi, tự kể rồi, quá hạn, chuyện buồn thì thôi
from datetime import date, datetime, timedelta
from claude_chan.core.config import FOLLOWUP_DAYS
from claude_chan.memory import drop_followups, due_followup, plan_followups
with tempfile.TemporaryDirectory() as d:
    f, d0 = Path(d) / "hoi_han.txt", date(2026, 12, 9)
    at = lambda day, hour=9: datetime(2026, 12, 1, hour) + timedelta(days=day - 1)
    events = lambda: [r.split("\t")[2] for r in f.read_text(encoding="utf-8").splitlines()]
    assert due_followup(at(10), f) is None  # chưa có file
    assert plan_followups([("thi cuối kỳ môn Toán", 1), ("đi viếng đám tang ông", 2), ("phỏng vấn công ty A", 0)], d0, f) \
        == ["thi cuối kỳ môn Toán", "phỏng vấn công ty A"]  # chuyện buồn: không tự khơi lại
    assert due_followup(at(9, 20), f) is None and due_followup(at(10, 2), f) is None  # chưa tới ngày / giờ đêm
    assert due_followup(at(10), f) == (d0, "phỏng vấn công ty A")
    drop_followups("phỏng vấn công ty A", date(2026, 12, 10), f)  # hỏi rồi: chỉ bỏ đúng chuyện đó
    assert due_followup(at(10), f) is None and due_followup(at(11), f) == (date(2026, 12, 10), "thi cuối kỳ môn Toán")
    # kể thêm môn khác: chuyện khác; kể lại chuyện cũ (dời ngày): thay bản cũ
    plan_followups([("thi cuối kỳ môn Văn", 3)], d0, f)
    plan_followups([("thi Toán", 2)], d0, f)
    assert events() == ["thi cuối kỳ môn Văn", "thi Toán"]
    # người dùng tự kể: trước ngày diễn ra (đang ôn) thì sau vẫn hỏi; từ ngày đó trở đi thì khỏi hỏi, môn khác vẫn giữ
    drop_followups("đang ôn thi Toán nè", d0, f)
    assert events() == ["thi cuối kỳ môn Văn", "thi Toán"]
    drop_followups("thi Toán xong rồi, dễ ẹc", date(2026, 12, 11), f)
    assert events() == ["thi cuối kỳ môn Văn"]
    # tới ngày mà quá FOLLOWUP_DAYS ngày chưa hỏi được (không mở máy): bỏ khỏi file
    assert due_followup(at(13 + FOLLOWUP_DAYS), f) == (date(2026, 12, 12), "thi cuối kỳ môn Văn")
    assert due_followup(at(14 + FOLLOWUP_DAYS), f) is None and events() == []
    assert plan_followups([("đi", 1), ("xong rồi", 0)], d0, f) == []  # không có chữ chính: rác
    f.write_text("hỏng\n2026-13-01\t2026-12-09\tsai ngày\n2026-12-11\t2026-12-09\tthi Sử\n", encoding="utf-8")  # sửa tay hỏng
    assert due_followup(at(11), f) == (date(2026, 12, 10), "thi Sử")
    plan_followups([(f"thi môn {m}", 1) for m in "Toán Văn Anh Lý Hóa Sinh Sử Địa GDCD Tin Nhạc".split()], d0, f)
    assert len(events()) == 10 and events()[0] == "thi môn Văn"  # tối đa 10 chuyện

# nhật ký: mỗi câu một dòng, 4 cột tab; câu nhiều dòng/tab bị gộp thành một dòng
with tempfile.TemporaryDirectory() as d:
    log = Path(d) / "nhat_ky.txt"
    log_line("bình luận", "soc", "Lỗi đỏ kìa!\nSửa đi\tnha", path=log)
    log_line("trả lời", "mot_sach", "Dòng 12 thiếu dấu ngoặc.", path=log)
    rows = [r.split("\t") for r in log.read_text(encoding="utf-8").splitlines()]
    assert [r[1:] for r in rows] == [["bình luận", "soc", "Lỗi đỏ kìa! Sửa đi nha"], ["trả lời", "mot_sach", "Dòng 12 thiếu dấu ngoặc."]]
    assert len(rows[0][0]) == 19  # 2026-11-25 01:20:33
log_line("x", "y", "z", path=Path(d) / "khong_ton_tai" / "a.txt")  # thư mục không có: không được làm sập

# sở thích trong ký ức: món ruột cho mini game / rủ ăn trưa, chỉ gửi ký ức liên quan cho model
from claude_chan.memory import favorite_food, likes, relevant
mem = ["Tên của người dùng là Hùng", "Thích ăn bún bò", "Không thích cà phê", "Hùng thích nghe nhạc khi làm việc",
       "Thích bài hát Letter From Ajax", "Dự án: Ollama local model", "Sinh nhật ngày 12/5"]
assert likes(mem) == ["ăn bún bò", "nghe nhạc khi làm việc", "bài hát Letter From Ajax"]
assert favorite_food(mem) == ("bún bò", "🍜") and favorite_food(["Thích trà sữa trân châu"]) == ("trà sữa trân châu", "🧋")
assert favorite_food(["Thích Genshin"]) is None
assert "Dự án: Ollama local model" not in relevant(mem, "hôm nay ăn gì")  # lạc đề: không gửi
assert "Dự án: Ollama local model" in relevant(mem, "ollama của mình lỗi rồi")  # đang nói đúng chuyện đó: gửi
assert {"Tên của người dùng là Hùng", "Thích ăn bún bò", "Sinh nhật ngày 12/5"} <= set(relevant(mem))
# người thân / chuyện buồn: gửi khi người dùng đang nói chuyện (chữ "mẹ", "giỗ" ngắn quá, không bắt được bằng chữ trùng);
# lúc tự bắt chuyện thì chuyện buồn không gửi, kể cả khi có chữ "tên" hay chữ trùng
fam = ["Tên là Hùng", "Mẹ làm giáo viên", "Bà ngoại tên Lan, mất năm 2020", "Thích trà sữa"]
assert relevant(fam) == ["Tên là Hùng", "Thích trà sữa"]
assert relevant(fam, "nay giỗ bà", talking=True) == fam
assert "Bà ngoại tên Lan, mất năm 2020" not in relevant(fam, "bà ngoại Lan mất năm 2020")
