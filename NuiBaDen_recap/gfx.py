"""Hạ tầng đồ họa: easing, font, sprite chữ (kinetic typography), lấp lánh, confetti, hoa sen..."""
import functools
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 60

NAVY = (8, 32, 64)
CYAN = (25, 181, 240)
GOLD = (255, 200, 61)
GOLD_L = (255, 233, 140)
GOLD_D = (255, 150, 0)
WHITE = (255, 255, 255)
CREAM = (255, 246, 224)
RED = (205, 45, 55)


# ----------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def out_cubic(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def in_cubic(x):
    x = clamp(x)
    return x ** 3


def in_out(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def out_back(x, s=1.70158):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def out_expo(x):
    x = clamp(x)
    return 1 if x >= 1 else 1 - 2 ** (-10 * x)


# ------------------------------------------------------------------ fonts
_FONT_FILES = {
    "Black": ["/usr/share/fonts/opentype/inter/Inter-Black.otf"],
    "ExtraBold": ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"],
    "Bold": ["/usr/share/fonts/opentype/inter/Inter-Bold.otf"],
    "Medium": ["/usr/share/fonts/opentype/inter/Inter-Medium.otf"],
}
_FALLBACK = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
]


@functools.lru_cache(maxsize=256)
def font(size, weight="ExtraBold"):
    for p in _FONT_FILES.get(weight, []) + _FALLBACK:
        if os.path.exists(p):
            return ImageFont.truetype(p, int(size))
    return ImageFont.load_default()


def text_width(text, size, weight="ExtraBold", tracking=0):
    return font(size, weight).getlength(text) + tracking * max(0, len(text) - 1)


def fit_size(text, size, maxw, weight="ExtraBold", tracking=0):
    w = text_width(text, size, weight, tracking)
    return size if w <= maxw else max(12, int(size * maxw / w))


# ---------------------------------------------------------------- sprites
def _gradient(size, top, bottom):
    w, h = size
    col = Image.new("RGB", (1, h))
    px = col.load()
    for y in range(h):
        k = y / max(1, h - 1)
        px[0, y] = tuple(int(lerp(top[i], bottom[i], k)) for i in range(3))
    return col.resize((w, h))


@functools.lru_cache(maxsize=4096)
def glyph(ch, size, weight="ExtraBold", color=WHITE, grad=None, shadow=True, stroke=0, stroke_color=NAVY):
    """RGBA sprite một ký tự, baseline cố định (mọi ký tự cùng cỡ thẳng hàng)."""
    f = font(size, weight)
    asc, desc = f.getmetrics()
    pad = int(size * 0.18) + stroke
    w = int(math.ceil(f.getlength(ch))) + 2 * pad
    h = asc + desc + 2 * pad
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((pad, pad + asc), ch, font=f, fill=255, anchor="ls", stroke_width=stroke)
    if grad:
        body = _gradient((w, h), grad[0], grad[1])
    else:
        body = Image.new("RGB", (w, h), color)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = mask.filter(ImageFilter.GaussianBlur(size * 0.05)).point(lambda v: int(v * 0.65))
        sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_layer.putalpha(sh)
        out.alpha_composite(sh_layer, (0, int(size * 0.045)))
    if stroke:
        smask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(smask).text((pad, pad + asc), ch, font=f, fill=255, anchor="ls", stroke_width=stroke)
        sl = Image.new("RGBA", (w, h), stroke_color + (255,))
        sl.putalpha(smask)
        out.alpha_composite(sl)
        inner = Image.new("L", (w, h), 0)
        ImageDraw.Draw(inner).text((pad, pad + asc), ch, font=f, fill=255, anchor="ls")
        mask = inner
    fg = body.convert("RGBA")
    fg.putalpha(mask)
    out.alpha_composite(fg)
    return out


def paste(base, spr, cx, cy, scale=1.0, rot=0.0, alpha=1.0):
    """Dán sprite RGBA lên ảnh RGB, tâm (cx,cy), co giãn/xoay/độ mờ."""
    if scale <= 0.02 or alpha <= 0.01:
        return
    s = spr
    if abs(scale - 1) > 1e-3:
        s = s.resize((max(1, int(s.width * scale)), max(1, int(s.height * scale))), Image.BILINEAR)
    if abs(rot) > 0.05:
        s = s.rotate(rot, resample=Image.BILINEAR, expand=True)
    if alpha < 0.995:
        a = s.getchannel("A").point(lambda v, k=alpha: int(v * k))
        s = s.copy()
        s.putalpha(a)
    base.paste(s, (int(cx - s.width / 2), int(cy - s.height / 2)), s)


def kinetic(base, text, cx, cy, size, t, t0=0.0, stagger=0.035, weight="ExtraBold", color=WHITE,
            grad=None, tracking=0, maxw=980, exit_t=None, exit_dur=0.28, stroke=0, pop=0.38):
    """Chữ động: từng ký tự bật lên (overshoot) lần lượt; tùy chọn thoát phóng to + mờ dần."""
    size = fit_size(text, size, maxw, weight, tracking)
    f = font(size, weight)
    adv = [f.getlength(c) + tracking for c in text]
    total = sum(adv) - tracking
    x = cx - total / 2
    ex = 0.0 if exit_t is None else clamp((t - exit_t) / exit_dur)
    for i, ch in enumerate(text):
        w = adv[i] - tracking
        mid = x + w / 2
        x += adv[i]
        if ch == " ":
            continue
        k = (t - t0 - i * stagger) / pop
        if k <= 0:
            continue
        e = out_back(k)
        sc = e * (1 + 0.35 * ex)
        yo = (1 - out_cubic(k)) * size * 0.7 - ex * size * 0.4
        rt = (1 - out_cubic(k)) * (9 if i % 2 else -9)
        al = clamp(k * 4) * (1 - ex)
        g = glyph(ch, size, weight, color, grad, True, stroke)
        paste(base, g, mid, cy + yo, sc, rt, al)


def line_pop(base, text, cx, cy, size, t, t0, **kw):
    return kinetic(base, text, cx, cy, size, t, t0, **kw)


@functools.lru_cache(maxsize=64)
def star(size, color=WHITE):
    """Sprite lấp lánh 4 cánh + quầng sáng."""
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    pts = []
    for k in range(8):
        a = k * math.pi / 4 - math.pi / 2
        r = c * 0.97 if k % 2 == 0 else c * 0.13
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    d.polygon(pts, fill=color + (255,))
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((c * 0.55, c * 0.55, c * 1.45, c * 1.45), fill=color + (120,))
    glow = glow.filter(ImageFilter.GaussianBlur(s * 0.06))
    glow.alpha_composite(im)
    return glow.resize((size, size), Image.LANCZOS)


class Sparkles:
    def __init__(self, seed, n=14, box=(60, 160, W - 60, H - 160), colors=(WHITE, GOLD_L, WHITE), size=(34, 78)):
        r = random.Random(seed)
        self.items = [(r.uniform(box[0], box[2]), r.uniform(box[1], box[3]), r.uniform(0, 6.28),
                       r.uniform(0.9, 1.9), r.randint(*size), r.choice(colors)) for _ in range(n)]

    def draw(self, base, t, alpha=1.0):
        for x, y, ph, per, sz, col in self.items:
            v = math.sin(t * 6.283 / per + ph)
            if v <= 0:
                continue
            v = v ** 2
            paste(base, star(sz, col), x, y - 12 * math.sin(t + ph), 0.25 + 0.95 * v, t * 25 + ph * 20, v * alpha)


class Confetti:
    COLORS = [GOLD, GOLD_L, CYAN, WHITE, (255, 110, 150), (120, 230, 255)]

    def __init__(self, seed, n=80, origin=(W / 2, H * 0.45), spread=1500):
        r = random.Random(seed)
        self.p = []
        for _ in range(n):
            a = r.uniform(-math.pi * 0.95, -math.pi * 0.05)
            v = r.uniform(500, spread)
            self.p.append(dict(x=origin[0] + r.uniform(-60, 60), y=origin[1], vx=math.cos(a) * v * 0.7,
                               vy=math.sin(a) * v, w=r.uniform(14, 30), h=r.uniform(8, 16), ph=r.uniform(0, 6.28),
                               sp=r.uniform(4, 12), c=r.choice(self.COLORS)))

    def draw(self, base, dt):
        if dt <= 0:
            return
        d = ImageDraw.Draw(base)
        for p in self.p:
            x = p["x"] + p["vx"] * dt * math.exp(-dt * 0.7)
            y = p["y"] + p["vy"] * dt * math.exp(-dt * 0.5) + 520 * dt * dt * 0.5 + 40 * dt
            if y > H + 40 or x < -40 or x > W + 40:
                continue
            ang = p["ph"] + p["sp"] * dt
            sq = abs(math.cos(ang * 0.8)) * 0.8 + 0.2  # lật mặt giấy
            cw, ch = p["w"] / 2, p["h"] / 2 * sq
            ca, sa = math.cos(ang), math.sin(ang)
            pts = [(x + ca * dx - sa * dy, y + sa * dx + ca * dy) for dx, dy in ((-cw, -ch), (cw, -ch), (cw, ch), (-cw, ch))]
            d.polygon(pts, fill=p["c"])


# ------------------------------------------------------------- hoa sen
@functools.lru_cache(maxsize=16)
def lotus(size, fill=GOLD, line=GOLD_D, glow=True):
    S = size * 3
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    base_y = S * 0.80
    cx = S / 2

    def petal(angle, length, width, col, ln):
        pts = []
        n = 40
        for sgn in (1, -1):
            rng = range(n + 1) if sgn == 1 else range(n, -1, -1)
            for k in rng:
                u = k / n
                px = sgn * width * math.sin(math.pi * u ** 0.85) * (1 - 0.25 * u)
                py = -length * u
                pts.append((px, py))
        a = math.radians(angle)
        out = [(cx + x * math.cos(a) - y * math.sin(a), base_y + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
        d.polygon(out, fill=col + (255,), outline=ln + (255,))
        d.line(out + [out[0]], fill=ln + (255,), width=max(2, S // 90))

    d = ImageDraw.Draw(im)
    if glow:
        g = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((S * 0.1, S * 0.12, S * 0.9, S * 0.95), fill=col_a(fill, 110))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(S * 0.08)))
        d = ImageDraw.Draw(im)
    for ang, ln_, w in ((-68, 0.46, 0.15), (68, 0.46, 0.15), (-42, 0.58, 0.17), (42, 0.58, 0.17), (-20, 0.68, 0.18), (20, 0.68, 0.18)):
        petal(ang, S * ln_, S * w, tuple(int(c * 0.9) for c in fill), line)
    petal(0, S * 0.74, S * 0.19, fill, line)
    d.arc((S * 0.06, S * 0.66, S * 0.94, S * 0.95), 15, 165, fill=line + (255,), width=max(3, S // 60))
    d.arc((S * 0.18, S * 0.74, S * 0.82, S * 0.99), 20, 160, fill=line + (200,), width=max(2, S // 80))
    return im.resize((size, size), Image.LANCZOS)


def col_a(c, a):
    return tuple(c) + (a,)


# ------------------------------------------------------- hình khối tiện ích
def rounded_mask(size, radius):
    m = Image.new("L", (size[0] * 2, size[1] * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] * 2 - 1, size[1] * 2 - 1), radius * 2, fill=255)
    return m.resize(size, Image.LANCZOS)


def make_card(photo, width, border=16, radius=38, shadow=40):
    """Khung ảnh (viền trắng, bo góc, bóng đổ) -> RGBA."""
    ph = photo.copy()
    ph.thumbnail((width - 2 * border, 4000), Image.LANCZOS)
    cw, ch = ph.width + 2 * border, ph.height + 2 * border
    pad = shadow * 2
    out = Image.new("RGBA", (cw + 2 * pad, ch + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("L", out.size, 0)
    sh.paste(rounded_mask((cw, ch), radius).point(lambda v: int(v * 0.55)), (pad, pad + shadow // 2))
    sh = sh.filter(ImageFilter.GaussianBlur(shadow * 0.7))
    shl = Image.new("RGBA", out.size, (0, 0, 20, 0))
    shl.putalpha(sh)
    out.alpha_composite(shl)
    card = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
    ph_mask = rounded_mask(ph.size, max(8, radius - border // 2))
    card.paste(ph, (border, border), ph_mask)
    card.putalpha(rounded_mask((cw, ch), radius))
    out.alpha_composite(card, (pad, pad))
    return out


def vignette(strength=0.55):
    m = Image.new("L", (W // 6, H // 6), 0)
    px = m.load()
    for y in range(m.height):
        for x in range(m.width):
            dx = (x / m.width - 0.5) * 2
            dy = (y / m.height - 0.5) * 2
            r = math.sqrt(dx * dx * 0.9 + dy * dy * 0.6)
            px[x, y] = int(255 * strength * clamp((r - 0.55) / 0.85) ** 1.6)
    return m.resize((W, H), Image.BILINEAR)


def pill(size, fill=(6, 22, 44, 150), outline=(255, 255, 255, 70), radius=None):
    w, h = size
    r = radius or h // 2
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=fill, outline=outline, width=3)
    return im.resize(size, Image.LANCZOS)
