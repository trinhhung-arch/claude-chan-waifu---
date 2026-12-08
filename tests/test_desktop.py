"""desktop: đọc được pin, mạng, thời gian rời máy, cửa sổ đang mở từ Windows, đúng kiểu."""
from claude_chan.desktop import active_title, activity_key, clipboard_image_seq, battery, fullscreen, idle_seconds, now_playing, online, screenshot_keys

pct, plugged = battery()
assert (pct is None or 0 <= pct <= 100) and isinstance(plugged, bool) and isinstance(online(), bool)
assert 0 <= idle_seconds() < 49 * 24 * 3600  # không âm
assert isinstance(active_title(), str) and isinstance(fullscreen(), bool) and isinstance(screenshot_keys(), bool)
playing = now_playing()  # đang phát gì theo Windows: None hoặc (tên, ca sĩ / kênh, app)
assert playing is None or (len(playing) == 3 and all(isinstance(x, str) for x in playing))
seq, has_image = clipboard_image_seq()
assert isinstance(seq, int) and isinstance(has_image, bool)
# việc đang làm theo tiêu đề: đổi file / gõ code trong cùng app không tính là chuyển việc; trình duyệt tính theo trang
assert activity_key("● main.py - waifu claude - Visual Studio Code") == activity_key("app.py - waifu claude - Visual Studio Code")
assert activity_key("Bài hát hay - YouTube - Google Chrome") == "youtube | google chrome"
assert activity_key("Bài hát hay - YouTube - Google Chrome") != activity_key("Zalo - Google Chrome")
assert activity_key("Claude") == "claude" and activity_key("") == ""

# tên video không rõ thì nghe tiếng: hai lần liền ra nhạc mới tính là nhạc
import claude_chan.desktop as desk
_heard = iter([True, True, False])
desk.hears_music = lambda: next(_heard)
vid = ("Chill cùng mình tối nay", "Kênh X", "Chrome")
assert desk.playing_music(("Blinding Lights", "The Weeknd", "Spotify.exe"))  # app nhạc: khỏi nghe
assert not desk.playing_music(vid, listen=True)  # mới nghe một lần
desk._listened["at"] = 0
assert desk.playing_music(vid, listen=True) and desk.playing_music(vid)  # hai lần đều nhạc; luồng khác dùng kết quả cũ
desk._listened["at"] = 0
assert not desk.playing_music(vid, listen=True)  # lần sau nghe ra tiếng nói
desk.hears_music = lambda: None  # không nghe được (im lặng / thiếu thư viện): giữ kết quả cũ
assert not desk.playing_music(("Video khác", "", "Chrome"), listen=True) and not desk.playing_music(None)

# app khác (Discord...) đang kêu thì bỏ lượt nghe, kẻo nghe lẫn
from types import SimpleNamespace as _NS
from claude_chan.desktop import loudest
_m = lambda v: _NS(GetPeakValue=lambda: v)
assert loudest([("discord.exe", _m(0.3)), ("system", _m(0.0))]) == ("discord.exe", 0.3)
assert loudest([("steam.exe", _m(0.01))]) is None and loudest([]) is None

# cửa sổ hệ thống thoáng qua (Alt+Tab, thông báo, tìm kiếm) không tính là đổi việc
from claude_chan.desktop import activity_key
assert activity_key("Task Switching") == "" and activity_key("New notification") == "" and activity_key("Search") == ""
assert activity_key("(3) Facebook - Google Chrome") == "(3) facebook | google chrome" and activity_key("Claude") == "claude"
