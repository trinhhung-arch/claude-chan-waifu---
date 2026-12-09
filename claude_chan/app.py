"""Nối mọi module thành chương trình: nhân vật, luồng nói chuyện với model, chăm sóc, tập trung, hành vi tự phát, khay."""
import ctypes
import gc
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

from . import behaviors, brain, settings, tray
from .character import Character
from .core import State
from .core.config import TITLE, APP_ID, COLD_EMOTE, CLIP_MAX, ERROR_LOG, MEMORY_FILE, MEMORY_HEADER, MOCK, OPEN_FLAG, ROOT, tr
from .desktop import accept_drops, active_title, activity_key
from .dialogue import pick
from .focus import Focus
from .game import CafeRun, FoodGame
from .memory import log_line
from .wellbeing import Wellbeing


def main():
    # Màn hình scale 125%: không bật cái này thì Tk báo sai kích thước màn hình, nhân vật lệch khỏi góc
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    # hẹn giờ Windows mặc định chỉ chính xác ~15.6ms: after(16) hay thành 31ms, chuyển động còn ~30 khung/giây, trông giật
    ctypes.windll.winmm.timeBeginPeriod(1)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)  # cửa sổ Claude-chan ở taskbar mang icon riêng
    if sys.stderr is None:  # chạy bằng pythonw (tự khởi động) không có console: ghi lỗi ra file, mỗi lần chạy ghi đè
        sys.stderr = open(ERROR_LOG, "w", encoding="utf-8", buffering=1)  # ghi từng dòng ngay
    state = State()  # trạng thái chung, luồng nói chuyện với model cũng đọc
    char = Character(state)
    root = char.root
    focus = Focus(char, state, on_change=lambda: icon.update_menu())
    game, cafe = FoodGame(char), CafeRun(char)
    char.on_sleepy = cafe.offer  # khuya lim dim: hỏi xin cafe (Có / Không)
    asked, upgrades = [0], []  # số câu đã hỏi; số thứ tự câu model bảo là hỏi kiến thức

    def toggle_pause():
        if state.paused.is_set():
            state.paused.clear()
            char.say(pick("resume"), "lap_lanh")
        else:
            state.paused.set()
            char.say(pick("pause"), "xau_ho")
        icon.update_menu()  # pystray dựng menu Windows một lần rồi giữ nguyên: phải dựng lại thì dấu tích mới đổi

    def ask(question, reply_to=None):
        # trả lời câu Claude-chan vừa tự hỏi (bấm bong bóng): gửi kèm câu đó, đáp muộn bao lâu model vẫn hiểu mạch
        asks.put(("reply", question, reply_to) if reply_to else question)
        # hỏi kiến thức thì dáng nghĩ + "Để mình xem nào..."; tán gẫu thì bấm điện thoại + bong bóng đang gõ kiểu Messenger.
        # Câu lơ lửng: hiện bong bóng đang gõ ngay, hỏi model ở luồng riêng, là kiến thức thì poll() đổi sang dáng nghĩ
        sure = brain.sure_knowledge(question)
        char.start_thinking("thinking" if sure else None)
        if sure is None:
            asked[0] += 1
            n = asked[0]
            guess = (lambda: brain.asks_knowledge(question)) if MOCK else (lambda: brain.classify(brain.make_client(20), question))
            threading.Thread(target=lambda: guess() and upgrades.append(n), daemon=True).start()

    def ask_clipboard():
        """Gửi đoạn chữ đang có trong clipboard (người dùng vừa Ctrl+C) cho model giải thích / dịch."""
        if char.answering or char.dozing:  # đang nghĩ / giải thích câu trước / gục ngủ thì chưa nhận câu mới
            return
        try:
            clip = root.clipboard_get().strip()
        except tk.TclError:  # clipboard trống hoặc đang chứa ảnh, file...
            clip = ""
        char.show()
        char.close_ask()
        if not clip:
            return char.say(pick("clip_empty"), "suy_tu")
        asks.put(("clip", clip[:CLIP_MAX]))
        char.start_thinking("clip_read")

    def feed(paths):
        """Kéo thả file / ảnh vào người: nhai nhóp nhép trong lúc model nếm, xong nói một câu (như trả lời câu hỏi)."""
        if not paths or char.answering or char.asking or char.dozing or state.dragging.is_set():
            return
        char.show()
        asks.put(("feed", paths))
        char.start_thinking("eating", "de_thuong")  # mặt phồng má, tay ôm má: đang nhai
        char.chew()

    def fire_reminder(what):
        if char.asking:  # đang gõ câu hỏi thì đợi chút, kẻo che ô nhập
            return root.after(5000, fire_reminder, what)
        char.show()  # nhắc việc thì hiện lên dù đang ẩn
        char.say(pick("reminder", what=what), "lap_lanh", force=True)  # nhắc việc: gục ngủ cũng dậy nhắc

    def open_memory():
        if not MEMORY_FILE.exists():
            MEMORY_FILE.write_text(MEMORY_HEADER, encoding="utf-8")
        os.startfile(MEMORY_FILE)  # mở bằng Notepad (chương trình mặc định cho .txt)

    def toggle_walk():
        char.toggle_walk()
        icon.update_menu()

    def restart():
        """Lưu cài đặt xong: mở bản mới (đợi bản này thoát hẳn mới chạy) rồi thoát, cài đặt mới có hiệu lực từ đầu."""
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        args = [str(pythonw if pythonw.exists() else sys.executable), str(ROOT / "assistant.py"), "--restart"]
        subprocess.Popen(args + (["--mock"] if MOCK else []), cwd=ROOT)
        root.destroy()

    def open_settings():
        settings.open_window(root, restart)

    icon, todo = tray.build([
        (tr("Cài đặt..."), open_settings, {"default": True}),  # bấm trái vào icon ở khay = mở cửa sổ Claude-chan
        (tr("Hiện / ẩn nhân vật"), char.show_hide),
        (tr("Hỏi nhân vật..."), char.open_ask),
        (tr("Hỏi về đoạn vừa copy"), ask_clipboard),
        (tr("Chơi: giành đồ ăn"), game.start),
        (focus.label, focus.toggle),
        (tr("Tạm dừng nhìn màn hình"), toggle_pause, {"checked": lambda _: state.paused.is_set()}),
        (tr("Cho đi dạo khi rảnh"), toggle_walk, {"checked": lambda _: char.walk["on"]}),
        (tr("Mở file ký ức"), open_memory),
        (tr("Về góc mặc định"), char.reset_position),
        tray.SEPARATOR,
        (tr("Thoát"), root.destroy),
    ])
    char.on_click, char.on_ask = toggle_pause, ask

    held = []  # câu bình luận đang chờ nhân vật nói xong câu trước: [(lời, emote, lúc về, việc lúc đó)], giữ câu mới nhất

    def doing():  # việc người dùng đang làm theo tiêu đề cửa sổ (đang bấm vào nhân vật thì xét cửa sổ trước đó)
        title = active_title()
        return activity_key(state.seen_title if title == TITLE else title)

    def speak(line, emote, answer=False):
        if emote != "mot_sach" and brain.about_cold(line):  # nói về trời lạnh: co ro trong khăn thở ra khói
            emote = COLD_EMOTE
        emote = char.sleepy_face(emote)  # khuya lim dim: nói gì (kể cả trả lời, giải thích) cũng giữ mặt buồn ngủ
        char.say(line, emote, answer=answer)
        if not answer and brain.ASKING.search(line) and not char.dozing:  # tự hỏi (cả khi quên dấu ?): bấm bong bóng để trả lời
            char.allow_reply(line)
            char.pending_question = (line, time.time())  # chưa đáp mà rời máy: quay lại thì hỏi lại một lần
        if not MOCK:  # mock chọn emote ngẫu nhiên, ghi vào chỉ làm rối nhật ký
            log_line("trả lời" if answer else "bình luận", emote, line)

    def poll():
        tray.run_pending(todo)
        while upgrades:  # model bảo câu đang chờ là hỏi kiến thức (chỉ tính câu mới nhất)
            if upgrades.pop() == asked[0]:
                char.think_harder()
        while dropped:  # file vừa kéo thả vào người
            feed(dropped.pop(0))
        if OPEN_FLAG.exists():  # vừa bấm shortcut Claude-chan lúc app đang chạy: mở cửa sổ
            OPEN_FLAG.unlink(missing_ok=True)
            open_settings()
        # bỏ câu bình luận lúc đang tạm dừng, đang gõ câu hỏi (kẻo che ô nhập) hay đang chờ trả lời (bình luận
        # gửi đi trước câu hỏi mới về, đè mất bong bóng "đang nghĩ"); câu trả lời thì luôn hiện ngay
        mute = state.paused.is_set() or state.dragging.is_set() or char.asking or char.thinking or char.dozing or char.choice is not None
        while not out.empty():
            line, emote, *answer = out.get()  # answer = [True, nhắc, tập trung] nếu là câu trả lời
            if answer:
                char.answered()
                held.clear()  # bình luận cũ hơn câu trả lời: thôi khỏi nói
                speak(line, emote, answer=True)
            elif not mute:  # đang nói dở câu khác thì giữ lại, nói xong mới nói, khỏi bị cắt ngang giữa chừng
                held[:] = [(line, emote, time.time(), doing())]
            else:
                print(time.strftime("%H:%M:%S"), "Bỏ câu bình luận (đang tạm dừng / bị kéo / gõ câu hỏi / nghĩ):",
                      line[:50], file=sys.stderr, flush=True)
            if answer and answer[1]:  # hẹn giờ ở luồng giao diện; tắt chương trình thì mất lời nhắc
                minutes, what = answer[1]
                root.after(minutes * 60000, fire_reminder, what)
            if answer and answer[2]:  # "mình code 40 phút nha" -> bật chế độ tập trung đúng 40 phút
                focus.begin(answer[2], announce=False)
        if held and (mute or time.time() - held[0][2] > 15 or doing() != held[0][3]):  # cũ rồi / đã chuyển việc: bỏ
            print(time.strftime("%H:%M:%S"), "Bỏ câu bình luận đang chờ (chờ quá 15s / đã chuyển việc / bị chặn):",
                  held[0][0][:50], file=sys.stderr, flush=True)
            held.clear()
        if held and not char.talking:
            speak(*held.pop()[:2])
        root.after(200, poll)

    char.start()
    # ~130 nghìn đối tượng (ảnh dựng sẵn...) sống mãi: đóng băng để lần dọn rác toàn bộ khỏi quét chúng (~30ms, rơi đúng
    # lúc đang kéo / quăng nhân vật thì khựng)
    root.after(5000, lambda: (gc.collect(), gc.freeze()))
    # cửa sổ trong + hình + bong bóng (cửa sổ ngoài wm_frame bị Tk dựng lại lúc hiện lần đầu nên không dùng)
    dropped = accept_drops(root.winfo_id(), char.face.winfo_id(), char.bubble.winfo_id())
    behaviors.start(char, state)
    asks, out = brain.start(state)
    Wellbeing(char, state).start()
    focus.start()
    poll()
    icon.run_detached()
    try:
        root.mainloop()
    finally:
        icon.stop()  # thoát bằng chuột phải hay menu khay đều gỡ icon, không để icon ma lại trên taskbar
        ctypes.windll.winmm.timeEndPeriod(1)
