"""behaviors: loại app theo tiêu đề cửa sổ."""
from claude_chan.behaviors import app_category, gaming, is_favorite, is_music, song_name

assert app_category("assistant.py - waifu claude - Visual Studio Code") == "code"
assert app_category("Steam") == "game" and app_category("Zalo") == "chat" and app_category("Discord | #general") == "chat"
assert app_category("Slay the Spire 2", is_fullscreen=True) == "game"  # game toàn màn hình
assert app_category("Funny cats - YouTube - Google Chrome", is_fullscreen=True) is None  # video trình duyệt: không phải game
assert app_category("Slay the Spire 2") is None and app_category("") is None

# nhạc: app nghe nhạc thì luôn là nhạc; trình duyệt thì tên phải có dấu hiệu bài hát
assert is_music(("Blinding Lights", "The Weeknd", "Spotify.exe")) and is_music(("Lofi beats to study", "Lofi Girl", "Chrome"))
assert is_music(("Firefly Wedding Opening FULL『PERIOD』by iri | Lyrics (Kan/Rom/Eng)", "MAFUYU", "Chrome"))
assert not is_music(("Hướng dẫn nấu phở", "Bếp Nhà", "Chrome")) and not is_music(None)
assert song_name("Firefly Wedding Opening FULL『PERIOD』by iri | Lyrics (Kan/Rom/Eng)") == "Firefly Wedding Opening FULL"
assert song_name("Shape of You (Official Music Video)") == "Shape of You" and len(song_name("a" * 80)) == 41

# nhún theo nhạc chỉ khi đang mở tab YouTube
assert is_favorite("Letter From Ajax (Official MV)", ["bài hát Letter From Ajax"]) and is_favorite("x - Ajax lofi", ["'Ajax'"])
assert not is_favorite("Blinding Lights", ["bài hát Letter From Ajax"]) and not is_favorite("Ajax", ["mì"])
# chơi game / toàn màn hình: không đi dạo
assert gaming("Steam", False) and gaming("YouTube - Google Chrome", True)
assert not gaming("main.py - Visual Studio Code", False)

# video thường trên YouTube không phải nhạc (chữ "ost", "ending", "cover" nằm trong chữ khác)
assert not is_music(("Top 10 most trending gadgets", "Tech Review", "Chrome"))
assert not is_music(("How to discover your passion", "TEDx Talks", "Chrome"))
assert not is_music(("Ghost hunting at night", "Vlog", "Chrome"))
assert is_music(("Hãy Trao Cho Anh", "Sơn Tùng M-TP - Topic", "Chrome")) and is_music(("Shape of You (Cover)", "x", "Chrome"))

# con trỏ: trên người / sát bên cạnh / ở xa
from claude_chan.behaviors import cursor_zone
fig = (100, 100, 320, 320)
assert cursor_zone((200, 200), fig) == "on" and cursor_zone((330, 200), fig) == "near" and cursor_zone((60, 90), fig) == "near"
assert cursor_zone((500, 200), fig) is None and cursor_zone((200, 20), fig) is None
