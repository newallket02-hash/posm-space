"""Dựng từng khung hình (frame) cho video Núi Bà Đen 986m - Golden Lotus V²."""
import math
import random
import subprocess
import zlib

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from gfx import *  # noqa: F401,F403
from gfx import (CREAM, CYAN, FPS, GOLD, GOLD_D, GOLD_L, H, NAVY, RED, W, WHITE, Confetti, Sparkles, clamp, font,
                  glyph, in_out, kinetic, lerp, lotus, make_card, out_back, out_cubic, out_expo, paste, pill,
                  rounded_mask, smooth, star, text_width, vignette)

GOLD_GRAD = (GOLD_L, GOLD_D)
FLASH_AT, FLASH_END = 0.30, 1.55   # tiêu đề chương ở giữa khung hình
FLASH_Y, SUB_AT = 1020, 1.5         # tâm khối tiêu đề; thời điểm phụ đề dưới hiện ra
WIPE = 0.5                          # thời lượng gạt chuyển cảnh (giây)
INTRO_WORDS = [  # (text, y, size, t0, style)
    ("GOLDEN LOTUS · V²", 860, 58, 0.5, "gold"),
    ("CHINH PHỤC", 1010, 130, 1.0, "white"),
    ("NÚI BÀ ĐEN", 1170, 150, 1.5, "white"),
    ("986m", 1420, 330, 2.5, "grad"),
]
CERT_FLY, CERT_COUNT, CERT_SLAM = 0.8, 0.9, 1.7
STAMP = (775, 1440)                 # tâm con dấu trên màn hình
OUT_TEXT_AT = 3.4


def cover(img, fx, fy, z, out=(W, H)):
    sw, sh = img.size
    ar = out[0] / out[1]
    if sw / sh > ar:
        ch = sh
        cw = ch * ar
    else:
        cw = sw
        ch = cw / ar
    cw /= z
    ch /= z
    x0 = clamp(fx * sw - cw / 2, 0, sw - cw)
    y0 = clamp(fy * sh - ch / 2, 0, sh - ch)
    return img.resize(out, Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))


def beat_pulse(t, beat):
    return math.exp(-7.0 * ((t % beat) / beat))


# --------------------------------------------------------------- clip video
class ClipSource:
    """Đọc tuần tự khung hình từ clip đã chuẩn hóa 60fps, có speed-ramp (chậm - nhanh - chậm)."""

    def __init__(self, path, src_start, src_len, out_len):
        self.path, self.s0, self.sl, self.ol = path, src_start, src_len, out_len
        n = 256
        v = [0.55 + 1.9 * math.sin(math.pi * k / n) ** 2 for k in range(n + 1)]   # profile tốc độ
        c = np.cumsum(v)
        self.G = (c - c[0]) / (c[-1] - c[0])
        self.proc = None
        self.idx = -1
        self.last = None

    def _src_time(self, u):
        return self.s0 + self.sl * float(np.interp(clamp(u) * (len(self.G) - 1), np.arange(len(self.G)), self.G))

    def _open(self, ss):
        self.close()
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{ss:.4f}", "-i", self.path, "-t", f"{self.sl + 1:.3f}",
               "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=W * H * 3 * 2)
        self.base_idx = int(round(ss * FPS))
        self.idx = self.base_idx - 1

    def frame(self, t_local):
        s = self._src_time(t_local / self.ol)
        target = int(round(s * FPS))
        if self.proc is None or target < self.idx:
            self._open(max(0.0, target / FPS))
        while self.idx < target:
            buf = self.proc.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                break
            self.last = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1)
            self.idx += 1
        return self.last if self.last is not None else Image.new("RGB", (W, H), NAVY)

    def close(self):
        if self.proc:
            try:
                self.proc.kill()
            except Exception:
                pass
            self.proc = None


# ----------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, plan):
        self.p = plan
        self.beat = 60.0 / plan["bpm"]
        self.scenes = plan["scenes"]
        self._img, self._bg, self._card, self._spark, self._clip = {}, {}, {}, {}, {}
        self.vig = vignette(0.5)
        self.hud_bg = pill((800, 150))
        self.cap_cache = {}
        self.cert = self._build_cert()
        self.stamp = self._build_stamp()
        self.dusk = self._build_dusk()
        self.moon = self._build_moon()
        self.tiles = None
        self.confetti = {}
        self.alt_keys = plan["alt_keys"]

    # ---------------------------------------------------------- tài nguyên
    def img(self, path):
        if path not in self._img:
            im = Image.open(path).convert("RGB")
            if max(im.size) > 3200:
                im.thumbnail((3200, 3200), Image.LANCZOS)
            self._img[path] = im
        return self._img[path]

    def bg(self, path, focus=(0.5, 0.5), tint=None):
        key = (path, tint)
        if key not in self._bg:
            small = cover(self.img(path), focus[0], focus[1], 1.0, (270, 480)).filter(ImageFilter.GaussianBlur(7))
            small = ImageEnhance.Brightness(ImageEnhance.Color(small).enhance(1.25)).enhance(0.55)
            if tint:
                small = Image.blend(small, Image.new("RGB", small.size, tint[0]), tint[1])
            self._bg[key] = small
        return self._bg[key]

    def bg_frame(self, path, t, focus=(0.5, 0.5), tint=None):
        s = self.bg(path, focus, tint)
        z = 1.12 + 0.05 * math.sin(t * 0.7)
        cw, ch = s.width / z, s.height / z
        x0 = (s.width - cw) / 2 + math.sin(t * 0.45) * (s.width - cw) * 0.45
        y0 = (s.height - ch) / 2 + math.cos(t * 0.35) * (s.height - ch) * 0.45
        return s.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

    def sparkles(self, key, n=14, **kw):
        if key not in self._spark:
            self._spark[key] = Sparkles(zlib.crc32(str(key).encode()), n, **kw)
        return self._spark[key]

    def alt(self, t):
        k = self.alt_keys
        if t <= k[0][0]:
            return k[0][1]
        for (t0, a0), (t1, a1) in zip(k, k[1:]):
            if t < t1:
                return lerp(a0, a1, smooth((t - t0) / (t1 - t0)))
        return k[-1][1]

    # -------------------------------------------------------------- khung chính
    def frame(self, i):
        t = i / FPS
        sc = self.scene_at(t)
        base = getattr(self, "r_" + sc["kind"])(sc, t)
        # HUD độ cao (ẩn ở intro / chứng nhận / tổng kết)
        h0, h1 = self.p["hud"]
        ha = clamp((t - h0) / 0.4) * clamp((h1 - t) / 0.3)
        if ha > 0.01:
            self.draw_hud(base, t, ha)
        # gạt chuyển cảnh vàng + hoa sen
        for b in self.p["cuts"]:
            if abs(t - b) < WIPE / 2:
                self.draw_wipe(base, (t - (b - WIPE / 2)) / WIPE)
        return base.tobytes()

    def scene_at(self, t):
        for sc in self.scenes:
            if sc["start"] <= t < sc["end"]:
                return sc
        return self.scenes[-1]

    # ------------------------------------------------------------ các cảnh
    def r_full(self, sc, t):
        loc = t - sc["start"]
        u = loc / (sc["end"] - sc["start"])
        fx = lerp(sc["focus"][0], sc["focus_to"][0], smooth(u))
        fy = lerp(sc["focus"][1], sc["focus_to"][1], smooth(u))
        z = lerp(sc["zoom"][0], sc["zoom"][1], u)
        z *= 1 + 0.1 * (1 - out_expo(loc / 0.55)) + 0.012 * beat_pulse(t, self.beat)
        base = cover(self.img(sc["photo"]), fx, fy, z)
        base.paste((0, 0, 0), mask=self.vig)
        self.sparkles(sc["id"], 10).draw(base, t, 0.9)
        self.overlays(base, sc, t)
        return base

    def r_clip(self, sc, t):
        loc = t - sc["start"]
        if sc["id"] not in self._clip:
            self._clip[sc["id"]] = ClipSource(sc["clip"], sc["src_start"], sc["src_len"], sc["end"] - sc["start"])
        fr = self._clip[sc["id"]].frame(loc)
        z = 1 + 0.06 * (loc / (sc["end"] - sc["start"])) + 0.012 * beat_pulse(t, self.beat)
        base = fr.resize((W, H), Image.BILINEAR, box=(W * (1 - 1 / z) / 2, H * (1 - 1 / z) / 2,
                                                    W - W * (1 - 1 / z) / 2, H - H * (1 - 1 / z) / 2)) if z > 1.001 else fr.copy()
        base.paste((0, 0, 0), mask=self.vig)
        self.sparkles(sc["id"], 8).draw(base, t, 0.8)
        self.overlays(base, sc, t)
        return base

    def card_sprite(self, path):
        if path not in self._card:
            im = self.img(path)
            port = im.height > im.width
            self._card[path] = make_card(im, 800 if port else 985)
        return self._card[path]

    def r_card(self, sc, t):
        loc = t - sc["start"]
        u = loc / (sc["end"] - sc["start"])
        base = self.bg_frame(sc["photo"], t, sc.get("focus", (0.5, 0.5)))
        base.paste((0, 0, 0), mask=self.vig)
        self.sparkles(sc["id"], 16).draw(base, t, 0.85)
        spr = self.card_sprite(sc["photo"])
        cx, cy = W / 2, sc.get("cy", 930)
        k = loc / 0.8
        e = out_back(k, 1.25)
        d = {"left": (-1.2 * W, 0), "right": (1.2 * W, 0), "bottom": (0, 1.1 * H), "top": (0, -1.1 * H)}[sc["fly"]]
        rot_end = sc.get("rot", 3.0)
        px = lerp(cx + d[0], cx, e)
        py = lerp(cy + d[1], cy, e)
        rot = lerp(-sc.get("spin", 14.0), rot_end, e) + 1.3 * math.sin(loc * 2.0) * clamp(k - 0.8)
        zz = 1 + 0.06 * u + 0.01 * beat_pulse(t, self.beat)
        paste(base, spr, px, py, zz, rot)
        self.overlays(base, sc, t)
        return base

    # ------------------------------------------------------------- phủ chữ
    def overlays(self, base, sc, t):
        loc = t - sc["start"]
        if sc.get("flash"):
            a = clamp((loc - FLASH_AT + 0.1) / 0.25) * clamp((FLASH_END + 0.2 - loc) / 0.3)
            if a > 0.01:
                base.paste((0, 8, 24), mask=Image.new("L", (W, H), int(150 * a)))
            if sc.get("kicker"):
                kinetic(base, sc["kicker"], W / 2, FLASH_Y - 200, 46, loc, FLASH_AT, 0.03, color=GOLD, tracking=10,
                        exit_t=FLASH_END)
            lines = sc["flash"]
            gap = 190
            y0 = FLASH_Y - (len(lines) - 1) * gap / 2
            for n, ln in enumerate(lines):
                kinetic(base, ln, W / 2, y0 + n * gap, 175, loc, FLASH_AT + 0.12 * n, 0.03, grad=GOLD_GRAD if n == len(lines) - 1 and sc.get("goldlast") else None,
                        exit_t=FLASH_END, stroke=0)
        if sc.get("sub"):
            e = out_cubic((loc - SUB_AT) / 0.45)
            if e > 0:
                spr = self.caption(sc.get("kicker") or "", sc["sub"])
                paste(base, spr, W / 2, 1500 + (1 - e) * 70, 0.9 + 0.1 * e, 0, e)

    def caption(self, kicker, sub):
        key = (kicker, sub)
        if key not in self.cap_cache:
            size = 58
            w = int(max(text_width(sub, size, "ExtraBold"), 360)) + 120
            h = 150 if kicker else 112
            im = pill((w, h), fill=(6, 22, 44, 175)).copy()
            d = ImageDraw.Draw(im)
            yy = h / 2
            if kicker:
                f = font(28, "Bold")
                tw = text_width(kicker, 28, "Bold", 8)
                x = (w - tw) / 2
                for ch in kicker:
                    d.text((x, 38), ch, font=f, fill=GOLD, anchor="lm")
                    x += f.getlength(ch) + 8
                yy = 96
            d.text((w / 2, yy), sub, font=font(size, "ExtraBold"), fill=WHITE, anchor="mm")
            self.cap_cache[key] = im
        return self.cap_cache[key]

    # ---------------------------------------------------------------- HUD
    def draw_hud(self, base, t, ha):
        a = self.alt(t)
        done = a >= 985.5
        layer = self.hud_bg.copy()
        d = ImageDraw.Draw(layer)
        num = f"{int(round(a))}"
        col = GOLD if done else WHITE
        d.text((40, 44), "ĐỘ CAO", font=font(27, "Bold"), fill=(150, 220, 255), anchor="lm")
        d.text((640, 50), num, font=font(66, "ExtraBold"), fill=col, anchor="rm")
        d.text((652, 58), "m", font=font(36, "Bold"), fill=col, anchor="lm")
        d.text((720, 40), "/986", font=font(24, "Bold"), fill=(170, 190, 215), anchor="lm")
        x0, x1, y = 40, 760, 112
        d.rounded_rectangle((x0, y - 8, x1, y + 8), 8, fill=(255, 255, 255, 60))
        fx = x0 + (x1 - x0) * clamp(a / 986)
        d.rounded_rectangle((x0, y - 8, max(x0 + 16, fx), y + 8), 8, fill=GOLD + (255,))
        d.ellipse((fx - 15, y - 15, fx + 15, y + 15), fill=WHITE + (255,), outline=GOLD_D + (255,), width=5)
        if done:
            d.rounded_rectangle((2, 2, 797, 147), 74, outline=GOLD + (255,), width=5)
        pop = 1.0
        if done:
            pop += 0.08 * math.exp(-8 * (t - self.p["climax"])) if t >= self.p["climax"] else 0
        paste(base, layer, W / 2, 245, pop, 0, ha)

    # -------------------------------------------------------- gạt chuyển cảnh
    def draw_wipe(self, base, p):
        e = in_out(p)
        hw, sl = 900, 240
        cx = lerp(-hw - sl - 60, W + hw + sl + 60, e)
        d = ImageDraw.Draw(base)
        d.polygon([(cx - hw - sl - 230, 0), (cx - hw - sl - 60, 0), (cx - hw + sl - 60, H), (cx - hw + sl - 230, H)], fill=CYAN)
        d.polygon([(cx - hw - sl - 60, 0), (cx - hw - sl, 0), (cx - hw + sl, H), (cx - hw + sl - 60, H)], fill=WHITE)
        d.polygon([(cx - hw - sl, 0), (cx + hw - sl, 0), (cx + hw + sl, H), (cx - hw + sl, H)], fill=GOLD)
        d.polygon([(cx + hw - sl, 0), (cx + hw - sl + 38, 0), (cx + hw + sl + 38, H), (cx + hw + sl, H)], fill=WHITE)
        paste(base, lotus(380, WHITE, NAVY, False), cx, H / 2, 1.0 + 0.0 * e, 0)

    # --------------------------------------------------------------- INTRO
    def r_intro(self, sc, t):
        loc = t - sc["start"]
        base = self.bg_frame(sc["photo"], t, sc.get("focus", (0.55, 0.45)), tint=(NAVY, 0.45))
        # tia nắng xoay
        ray = Image.new("L", (540, 960), 0)
        rd = ImageDraw.Draw(ray)
        cxr, cyr = 270, 300
        for k in range(18):
            a0 = math.radians(k * 20 + loc * 8)
            a1 = a0 + math.radians(9)
            R = 1200
            rd.polygon([(cxr, cyr), (cxr + R * math.cos(a0), cyr + R * math.sin(a0)), (cxr + R * math.cos(a1), cyr + R * math.sin(a1))], fill=44)
        ray = ray.filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
        base.paste(GOLD_L, mask=ray)
        base.paste((0, 0, 0), mask=self.vig)
        self.sparkles("intro", 22, box=(40, 120, W - 40, H - 200)).draw(base, t)
        paste(base, lotus(470), W / 2, 600, out_back(loc / 0.7) * (1 + 0.012 * beat_pulse(t, self.beat)), 3 * math.sin(loc * 1.7),
              clamp(loc / 0.25))
        for text, y, size, t0, style in INTRO_WORDS:
            kw = dict(color=GOLD, tracking=12) if style == "gold" else dict(grad=GOLD_GRAD, weight="Black") if style == "grad" else {}
            kinetic(base, text, W / 2, y, size, loc, t0, 0.04, **kw)
        k = loc - 2.5
        if 0 <= k < 0.6:
            base.paste((255, 255, 255), mask=Image.new("L", (W, H), int(170 * (1 - k / 0.6) ** 2)))
        return base

    # ---------------------------------------------------------- SUMMIT + 986m
    def r_summit(self, sc, t):
        base = self.r_full(sc, t)
        dt = t - self.p["climax"]
        if dt >= 0:
            if dt < 0.5:
                base.paste((255, 255, 255), mask=Image.new("L", (W, H), int(200 * (1 - dt / 0.5) ** 2)))
            r = 120 + dt * 1500
            if r < 1800:
                d = ImageDraw.Draw(base)
                d.ellipse((W / 2 - r, 900 - r, W / 2 + r, 900 + r), outline=GOLD, width=max(3, int(26 * (1 - dt / 1.2))) if dt < 1.2 else 0)
            if "c" not in self.confetti:
                self.confetti["c"] = Confetti(7, 90, (W / 2, 1000))
            self.confetti["c"].draw(base, dt)
            kinetic(base, "986m", W / 2, 1290, 270, t, self.p["climax"], 0.05, grad=GOLD_GRAD, weight="Black")
            kinetic(base, "ĐÃ CHẠM ĐỈNH!", W / 2, 1480, 70, t, self.p["climax"] + 0.35, 0.03, color=WHITE)
        return base

    # --------------------------------------------------------- CHỨNG NHẬN
    def _text_row(self, im, text, cx, cy, size, weight="ExtraBold", color=NAVY, grad=None, tracking=0):
        f = font(size, weight)
        tw = text_width(text, size, weight, tracking)
        x = cx - tw / 2
        d = ImageDraw.Draw(im)
        for ch in text:
            if grad:
                g = glyph(ch, size, weight, color, grad, False)
                im.alpha_composite(g, (int(x - size * 0.18), int(cy - g.height / 2 + size * 0.04)))
            else:
                d.text((x, cy), ch, font=f, fill=color, anchor="lm")
            x += f.getlength(ch) + tracking

    def _build_cert(self):
        cw, ch, pad = 900, 1240, 90
        out = Image.new("RGBA", (cw + 2 * pad, ch + 2 * pad), (0, 0, 0, 0))
        sh = Image.new("L", out.size, 0)
        sh.paste(rounded_mask((cw, ch), 44).point(lambda v: int(v * 0.6)), (pad, pad + 24))
        shl = Image.new("RGBA", out.size, (0, 0, 20, 0))
        shl.putalpha(sh.filter(ImageFilter.GaussianBlur(34)))
        out.alpha_composite(shl)
        card = Image.new("RGBA", (cw, ch), GOLD_D + (255,))
        gold = Image.new("RGBA", (cw, ch), GOLD + (255,))
        card.paste(gold, (0, 0), rounded_mask((cw, ch), 44))
        inner = Image.new("RGBA", (cw - 28, ch - 28), CREAM + (255,))
        card.paste(inner, (14, 14), rounded_mask(inner.size, 32))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((38, 38, cw - 38, ch - 38), 22, outline=GOLD_D + (255,), width=4)
        self._text_row(card, "CHỨNG NHẬN", cw // 2, 330, 88, "Black", grad=((255, 196, 40), (214, 128, 0)), tracking=8)
        d.line((170, 410, cw // 2 - 40, 410), fill=GOLD_D + (255,), width=4)
        d.line((cw // 2 + 40, 410, cw - 170, 410), fill=GOLD_D + (255,), width=4)
        card.alpha_composite(star(46, GOLD_D), (cw // 2 - 23, 387))
        self._text_row(card, "ĐÃ CHINH PHỤC", cw // 2, 482, 58, "Bold", NAVY, tracking=6)
        self._text_row(card, "ĐỈNH NÚI BÀ ĐEN", cw // 2, 584, 80, "ExtraBold", NAVY)
        # biểu tượng núi + cờ (góc trái dưới); góc phải dành cho con dấu
        by = 1085
        d.polygon([(95, by), (190, 1010), (255, 1040), (345, by)], fill=(120, 205, 245, 255))
        d.polygon([(90, by), (170, 1030), (215, 1050), (262, 935), (320, 1030), (372, by)], fill=NAVY + (255,))
        d.polygon([(262, 935), (232, 985), (254, 975), (262, 992), (278, 972), (296, 988)], fill=WHITE + (255,))
        d.line((262, 935, 262, 898), fill=GOLD_D + (255,), width=5)
        d.polygon([(262, 898), (300, 910), (262, 922)], fill=RED + (255,))
        self._text_row(card, "GOLDEN LOTUS · V²", 232, 1140, 32, "ExtraBold", (10, 70, 120), tracking=2)
        d.text((232, 1188), self.p.get("date", ""), font=font(30, "Bold"), fill=(120, 130, 150), anchor="mm")
        card.alpha_composite(lotus(190), (cw // 2 - 95, 80))
        out.paste(card, (pad, pad), card)
        return out

    def _build_stamp(self):
        S = 420
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = S // 2
        d.ellipse((6, 6, S - 6, S - 6), outline=RED + (255,), width=14)
        d.ellipse((34, 34, S - 34, S - 34), outline=RED + (255,), width=5)
        for txt, y, sz, wt in (("ĐÃ CHINH PHỤC", c - 92, 38, "ExtraBold"), ("986m", c + 5, 124, "Black"), ("GOLDEN LOTUS V²", c + 96, 30, "ExtraBold")):
            d.text((c, y), txt, font=font(sz, wt), fill=RED + (255,), anchor="mm")
        noise = Image.fromarray(np.where(np.random.default_rng(5).normal(128, 70, (S, S)) > 95, 255, 165).astype(np.uint8))
        im.putalpha(ImageChops.multiply(im.getchannel("A"), noise))
        return im

    def r_cert(self, sc, t):
        loc = t - sc["start"]
        base = self.bg_frame(sc["photo"], t, sc.get("focus", (0.5, 0.5)))
        base.paste((0, 0, 0), mask=self.vig)
        self.sparkles("cert", 24, colors=(GOLD, WHITE, GOLD_L)).draw(base, t)
        k = loc / CERT_FLY
        e = out_back(k, 1.2)
        cx, cy = W / 2, 990
        px, py = cx, lerp(cy + 1350, cy, e)
        rot = lerp(11, 0, e)
        zz = 1 + 0.018 * math.sin(loc * 1.4) * clamp(k - 1) + 0.01 * beat_pulse(t, self.beat) * clamp(k - 1)
        paste(base, self.cert, px, py, zz, rot)
        if loc > CERT_COUNT:
            v = int(round(986 * out_cubic((loc - CERT_COUNT) / 0.7)))
            fD, fm = font(280, "Black"), font(112, "Black")
            adv = max(fD.getlength(c) for c in "0123456789")
            mw = fm.getlength("m")
            x0 = W / 2 - (3 * adv + mw + 10) / 2
            ybase = py - 620 + 880                      # baseline số: y=880 trong toạ độ thẻ (thẻ cao 1240, tâm = py)
            for n, dg in enumerate(str(v).rjust(3)):
                if dg != " ":
                    asc, desc = fD.getmetrics()
                    paste(base, glyph(dg, 280, "Black", WHITE, GOLD_GRAD, False), x0 + adv * (n + 0.5), ybase - (asc - desc) / 2, zz)
            asc, desc = fm.getmetrics()
            paste(base, glyph("m", 112, "Black", WHITE, GOLD_GRAD, False), x0 + 3 * adv + 10 + mw / 2, ybase - (asc - desc) / 2, zz)
        dt = loc - CERT_SLAM
        if dt >= 0:
            kk = out_cubic(dt / 0.16)
            sc_ = lerp(2.6, 1.0, kk) * (1 + 0.04 * math.exp(-10 * dt) * math.sin(dt * 40))
            paste(base, self.stamp, STAMP[0], STAMP[1], sc_ * 0.80, -14, clamp(dt / 0.06))
            if dt < 0.9:
                r = 70 + dt * 1300
                ImageDraw.Draw(base).ellipse((STAMP[0] - r, STAMP[1] - r, STAMP[0] + r, STAMP[1] + r), outline=GOLD_L, width=max(2, int(18 * (1 - dt / 0.9))))
            if dt < 0.28:
                a = 22 * (1 - dt / 0.28)
                rr = random.Random(int(t * FPS))
                base = ImageChops.offset(base, int(rr.uniform(-a, a)), int(rr.uniform(-a, a)))
            if "k" not in self.confetti:
                self.confetti["k"] = Confetti(11, 60, STAMP, 1100)
            self.confetti["k"].draw(base, dt)
        return base

    # ------------------------------------------------------------- TỔNG KẾT
    def _build_dusk(self):
        col = np.zeros((H, 1, 3), np.float32)
        stops = [(0.0, (10, 14, 44)), (0.45, (52, 34, 104)), (0.78, (196, 82, 120)), (1.0, (255, 150, 90))]
        for y in range(H):
            u = y / (H - 1)
            for (u0, c0), (u1, c1) in zip(stops, stops[1:]):
                if u <= u1:
                    k = (u - u0) / (u1 - u0)
                    col[y, 0] = [lerp(c0[j], c1[j], k) for j in range(3)]
                    break
        return Image.fromarray(np.repeat(col, W, axis=1).astype(np.uint8))

    def _build_moon(self):
        s = 220
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((40, 40, 180, 180), fill=(255, 244, 200, 255))
        cut = Image.new("L", (s, s), 0)
        ImageDraw.Draw(cut).ellipse((72, 28, 212, 168), fill=255)
        im.putalpha(ImageChops.subtract(im.getchannel("A"), cut))
        glow = im.filter(ImageFilter.GaussianBlur(26))
        glow.alpha_composite(im)
        return glow

    def _tile_sprites(self):
        if self.tiles is None:
            self.tiles = []
            for pth in self.p["tiles"]:
                crop = cover(self.img(pth), 0.5, 0.45, 1.0, (300, 400))
                self.tiles.append(make_card(crop, 300 + 20, border=10, radius=24, shadow=20))
        return self.tiles

    def r_outro(self, sc, t):
        loc = t - sc["start"]
        dur = sc["end"] - sc["start"]
        base = self.dusk.copy()
        self.sparkles("dusk", 40, box=(30, 60, W - 30, 1100), colors=(WHITE, GOLD_L), size=(18, 46)).draw(base, t)
        paste(base, self.moon, 860, 230 + 10 * math.sin(loc), 1.0, 0, clamp(loc / 0.6))
        tiles = self._tile_sprites()
        n = len(tiles)
        cols = 3
        dirs = [(-1, -1), (0, -1.3), (1, -1), (-1.3, 0), (0, 1.3), (1.3, 0), (-1, 1), (0, 1.3), (1, 1)]
        for idx, spr in enumerate(tiles):
            c, r = idx % cols, idx // cols
            tx = W / 2 + (c - 1) * 335
            ty = 960 + (r - 1) * 430
            k = (loc - 0.15 - idx * 0.13) / 0.7
            if k <= 0:
                continue
            e = out_back(k, 1.2)
            dx, dy = dirs[idx % len(dirs)]
            px = lerp(tx + dx * 900, tx, e) + 6 * math.sin(loc * 1.3 + idx)
            py = lerp(ty + dy * 1300, ty, e) + 8 * math.sin(loc * 1.1 + idx * 1.7)
            paste(base, spr, px, py, 0.97 + 0.02 * math.sin(loc + idx), lerp(-18 if idx % 2 else 18, (-3 if idx % 2 else 3), e))
        dim = clamp((loc - OUT_TEXT_AT + 0.3) / 0.5)
        if dim > 0:
            base.paste((6, 8, 30), mask=Image.new("L", (W, H), int(222 * dim)))
            L = loc
            kinetic(base, "TỔNG KẾT BUỔI TỐI", W / 2, 650, 48, L, OUT_TEXT_AT, 0.03, color=GOLD, tracking=8)
            kinetic(base, "NÚI BÀ ĐEN", W / 2, 810, 150, L, OUT_TEXT_AT + 0.25, 0.04)
            kinetic(base, "986m", W / 2, 1050, 320, L, OUT_TEXT_AT + 0.6, 0.06, grad=GOLD_GRAD, weight="Black")
            kinetic(base, f"{len(tiles)} khoảnh khắc · 1 đội · 1 đỉnh cao", W / 2, 1290, 46, L, OUT_TEXT_AT + 1.1, 0.02, weight="Bold")
            paste(base, lotus(150), W / 2, 1440, out_back((L - OUT_TEXT_AT - 1.4) / 0.5), 0, clamp((L - OUT_TEXT_AT - 1.4) * 4))
            kinetic(base, "GOLDEN LOTUS · V²", W / 2, 1560, 62, L, OUT_TEXT_AT + 1.5, 0.03, color=GOLD, tracking=10)
        fade = clamp((dur - loc) / 0.8)
        if fade < 1:
            base.paste((0, 0, 0), mask=Image.new("L", (W, H), int(255 * (1 - fade))))
        return base


# --------------------------------------------------------------- âm thanh
def sfx_events(plan):
    """Danh sách (thời điểm, tên hiệu ứng, gain) khớp đúng với hoạt ảnh."""
    ev = []
    for b in plan["cuts"]:
        ev.append((b - 0.30, "whoosh", 0.9))
    for t0, name in ((0.0, "pop"), (0.5, "pop"), (1.0, "pop"), (1.5, "pop")):
        ev.append((t0 + 0.02, name, 0.8))
    ev.append((2.5, "ding", 0.55))
    for sc in plan["scenes"]:
        if sc.get("flash"):
            ev.append((sc["start"] + FLASH_AT, "pop", 0.85))
        if sc.get("sub"):
            ev.append((sc["start"] + SUB_AT, "pop", 0.45))
    c = plan["climax"]
    ev += [(c, "ding", 1.0), (c, "sparkle", 0.8), (c + 0.35, "pop", 0.8)]
    cs = plan["cert_start"]
    ev += [(cs + 0.15, "whoosh", 0.7), (cs + CERT_SLAM, "stamp", 1.0), (cs + CERT_SLAM + 0.05, "sparkle", 0.9)]
    os_ = plan["outro_start"]
    for k in range(9):
        ev.append((os_ + 0.15 + k * 0.13 + 0.1, "pop", 0.5))
    ev.append((os_ + OUT_TEXT_AT, "pop", 0.8))
    ev.append((os_ + OUT_TEXT_AT + 0.6, "ding", 0.6))
    return sorted(ev)
