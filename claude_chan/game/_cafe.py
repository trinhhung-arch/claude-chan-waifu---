"""Mua cafe cho Claude-chan: khuya mà cô ấy lim dim buồn ngủ thì hỏi xin cafe (Có / Không). Có: quán cafe pixel hiện ở chỗ ngẫu nhiên trên màn hình, rê chuột vào quán một chút là mua
được ly cafe (ly dính theo con trỏ), mang ly tới chỗ Claude-chan là cô ấy uống, cảm ơn, tỉnh táo CAFE_AWAKE_MINUTES phút (hết lim dim / gục ngủ). Không cần bấm: cửa sổ quán
và ly đều cho chuột bấm xuyên qua, chỉ dò vị trí con trỏ."""
import random
import time

from ..character import overlay, pixel_art
from ..core.config import CAFE_ASK_MINUTES, CAFE_AWAKE_MINUTES, NIGHT_EMOTE, SIZE
from ..dialogue import pick

SHOP_SCALE, CUP_SCALE = 2, 3  # phóng ảnh pixel: quán 95x90 ô -> 190x180px, ly 26x13 ô -> 78x39px
BUY_SECONDS = 0.4  # rê chuột trong quán chừng này giây là mua
GIVE_UP_SECONDS = 90  # chừng này giây chưa mang cafe tới thì thôi


def shop_spot(work, w, h, avoid, rnd=random):
    """Góc trên trái để quán (w x h) nằm trọn trong vùng làm việc, xa chỗ avoid (giữa nhân vật) nếu được."""
    l, t, r, b = work
    tries = [(rnd.randint(l, max(l, r - w)), rnd.randint(t, max(t, b - h))) for _ in range(30)]
    return max(tries, key=lambda p: min(400, abs(p[0] + w / 2 - avoid[0]) + abs(p[1] + h / 2 - avoid[1])))


class CafeRun:
    def __init__(self, char):
        self.char, self.job, self.asked = char, None, 0.0

    def offer(self):
        """Khuya, đang lim dim: hỏi xin cafe, CAFE_ASK_MINUTES phút tối đa một lần."""
        c = self.char
        if self.job or c.playing or time.time() - self.asked < CAFE_ASK_MINUTES * 60:
            return
        self.asked = time.time()
        c.ask_choice(pick("cafe_offer"), NIGHT_EMOTE, self.start, self._refused)

    def _refused(self, quiet):
        """Bấm Không: nói một câu rồi gục xuống bàn ngủ luôn. Hết giờ không bấm: im lặng, vẫn lim dim."""
        if not quiet:
            self.char.say(pick("cafe_no"), NIGHT_EMOTE)
            self.char.doze_next = True

    def start(self):
        c = self.char
        if self.job or c.playing or c.answering or c.asking or c.dozing or c.state.hidden.is_set():
            return
        c.peek = c.perch = None
        c.stop_walk()
        c.playing = True  # đứng chờ cafe, đừng đi dạo / trốn
        self.shop_img, self.cup_img = pixel_art("quan_cafe/quan", SHOP_SCALE), pixel_art("quan_cafe/ly_cafe", CUP_SCALE)
        self.shop = overlay(c.root)
        self.shop.config(image=self.shop_img)
        w, h = self.shop_img.width(), self.shop_img.height()
        r = c.root
        self.x, self.y = shop_spot(tuple(c.work), w, h, (r.winfo_rootx() + r.winfo_width() / 2, r.winfo_rooty() + r.winfo_height() - SIZE / 2))
        win = self.shop.winfo_toplevel()
        win.geometry(f"+{self.x}+{self.y}")
        win.update_idletasks()
        win.deiconify()
        self.cup, self.inside, self.t0 = None, None, time.time()
        c.say(pick("cafe_start"), "de_thuong")
        self.job = r.after(30, self._tick)

    def _tick(self):
        c, now = self.char, time.time()
        if c.state.hidden.is_set():  # ẩn xuống khay giữa chừng: thôi, không nói gì
            return self._end(None)
        if now - self.t0 > GIVE_UP_SECONDS:
            return self._end(False)
        px, py = c.root.winfo_pointerxy()
        if self.cup is None:  # chưa mua: con trỏ ở trong quán đủ lâu thì mua
            self.shop.winfo_toplevel().lift()
            w, h = self.shop_img.width(), self.shop_img.height()
            if self.x <= px <= self.x + w and self.y <= py <= self.y + h:
                self.inside = self.inside or now
                if now - self.inside >= BUY_SECONDS:
                    self.shop.winfo_toplevel().destroy()
                    self.cup = overlay(c.root)
                    self.cup.config(image=self.cup_img)
                    self._follow(px, py)
                    self.cup.winfo_toplevel().deiconify()
                    c.say(pick("cafe_bought"), "lap_lanh")
            else:
                self.inside = None
        else:  # đang cầm ly: ly theo con trỏ, chạm vào người Claude-chan là đưa
            self._follow(px, py)
            r = c.root
            left, top = r.winfo_rootx() + (r.winfo_width() - SIZE) // 2, r.winfo_rooty() + r.winfo_height() - SIZE
            if left <= px <= left + SIZE and top <= py <= top + SIZE:
                return self._end(True)
        self.job = c.root.after(30, self._tick)

    def _follow(self, px, py):
        win = self.cup.winfo_toplevel()
        win.geometry(f"+{px - self.cup_img.width() // 2}+{py + 12}")  # ly ngay dưới đầu con trỏ, khỏi che mũi tên
        win.lift()

    def _end(self, given):
        """given: True = đã mang cafe tới, False = quá lâu không mang, None = dừng ngang (ẩn)."""
        c = self.char
        self.job, c.playing = None, False
        for lab in (self.shop, self.cup):
            if lab is not None and lab.winfo_exists():
                lab.winfo_toplevel().destroy()
        if given:
            c.state.awake_until = time.time() + CAFE_AWAKE_MINUTES * 60  # tỉnh rồi: nói xong về mỉm cười, không lim dim nữa
            c.say(pick("cafe_thanks"), "phe_qua")
            c.burst("heart", 3)
        elif given is False:
            c.say(pick("cafe_skip"), "buon")
