#!/usr/bin/env python3
"""Vịt Xanh DUO renderer (Vịt Xanh + Gà con).  python3 vitxanh_duo.py script.json out.mp4 [--still N]"""
import json, math, os, subprocess, sys, random, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
NAVY = (43, 60, 100); WHITE = (255, 255, 255); ORANGE = (245, 160, 60); BLUSH = (232, 178, 210)
CREAM = (254, 240, 214); PINKTXT = (214, 108, 124)
CHARS = {
    "duck":  {"body": (158, 211, 245), "belly": (233, 246, 253), "gloss": (225, 243, 255), "tag": (158, 211, 245),
              "ko": "파랑이", "vi": "Vịt Xanh", "top": "curl", "cx": 285},
    "chick": {"body": (253, 218, 110), "belly": (255, 234, 160), "gloss": (255, 246, 205), "tag": (253, 218, 110),
              "ko": "병아리", "vi": "Gà con", "top": "sprout", "cx": 715},
}
# TikTok safe zone: keep key content inside x 60..940, y 150..1440
SAFE_L, SAFE_R, SAFE_T, SAFE_B = 60, 940, 150, 1440
CX = (SAFE_L + SAFE_R) // 2
SIZE = 430; BASE_Y = 650  # sprite top-left y

def font(size):
    for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]:
        if os.path.exists(p): return ImageFont.truetype(p, size, index=1)  # KR face, covers Vietnamese
    return ImageFont.load_default()
_fc = {}
def F(s):
    if s not in _fc: _fc[s] = font(s)
    return _fc[s]

S = 2
def P(*v): return [x * S for x in v]

def draw_bird(who, eyes="open", mouth=False, blink=False, wing_up=False, hold=None, wear=None):
    c = CHARS[who]; BODY, BELLY = c["body"], c["belly"]
    im = Image.new("RGBA", (1000 * S, 1000 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); lw = 11 * S
    if c["top"] == "curl":  # Vịt Xanh signature: thin stem + open spiral loop
        d.line(P(500, 190, 492, 120), fill=NAVY, width=9 * S)
        d.arc(P(445, 30, 565, 140), 100, 420, fill=NAVY, width=9 * S)
        d.arc(P(478, 62, 535, 112), 250, 520, fill=NAVY, width=8 * S)
    else:  # sprout: two little feathers
        d.arc(P(430, 90, 520, 200), 270, 360, fill=NAVY, width=lw)
        d.arc(P(500, 70, 600, 200), 180, 270, fill=NAVY, width=lw)
    d.ellipse(P(85, 470, 215, 610), fill=BODY, outline=NAVY, width=lw)
    if wing_up:
        d.ellipse(P(820, 320, 965, 435), fill=BODY, outline=NAVY, width=lw)
    else:
        d.ellipse(P(810, 470, 940, 610), fill=BODY, outline=NAVY, width=lw)
    for x in (330, 565):  # webbed feet with toes
        d.polygon(P(x, 885, x + 115, 885, x + 128, 952, x + 95, 934, x + 64, 954, x + 33, 934, x - 2, 952), fill=ORANGE, outline=NAVY, width=8 * S)
    d.ellipse(P(165, 175, 860, 925), fill=BODY, outline=NAVY, width=lw)
    belly = Image.new("L", im.size, 0); ImageDraw.Draw(belly).ellipse(P(285, 580, 740, 900), fill=255)
    bm = Image.new("L", im.size, 0); ImageDraw.Draw(bm).ellipse(P(178, 188, 847, 912), fill=255)
    belly = Image.fromarray(np.minimum(np.array(belly), np.array(bm)))
    im.paste(Image.new("RGBA", im.size, BELLY + (255,)), (0, 0), belly); d = ImageDraw.Draw(im)
    d.arc(P(235, 230, 620, 620), 195, 250, fill=c["gloss"], width=22 * S)
    d.ellipse(P(410, 228, 438, 256), fill=c["gloss"])
    for bb in [(248, 560, 345, 615), (675, 560, 772, 615)]:
        d.ellipse(P(*bb), fill=BLUSH)
        x0, y0 = bb[0] + 30, bb[1] + 18
        d.line(P(x0, y0 + 20, x0 + 12, y0), fill=WHITE, width=4 * S); d.line(P(x0 + 22, y0 + 20, x0 + 34, y0), fill=WHITE, width=4 * S)
    e = "closed" if blink and eyes in ("open", "surprised", "sad", "angry") else eyes
    for i, (cx, cy) in enumerate([(382, 503), (638, 503)]):
        e2 = ("happy" if i == 1 else "open") if e == "wink" else e
        if e2 in ("open", "sad", "angry"):
            d.ellipse(P(cx - 48, cy - 55, cx + 48, cy + 55), fill=NAVY)
            d.ellipse(P(cx - 2, cy - 38, cx + 34, cy - 2), fill=WHITE)
            d.ellipse(P(cx - 28, cy + 12, cx - 10, cy + 30), fill=WHITE)
        elif e2 == "surprised":
            d.ellipse(P(cx - 55, cy - 62, cx + 55, cy + 62), fill=WHITE, outline=NAVY, width=10 * S)
            d.ellipse(P(cx - 20, cy - 22, cx + 20, cy + 22), fill=NAVY)
        elif e2 == "happy":
            d.arc(P(cx - 45, cy - 25, cx + 45, cy + 55), 200, 340, fill=NAVY, width=12 * S)
        elif e2 == "closed":
            d.arc(P(cx - 45, cy - 50, cx + 45, cy + 25), 20, 160, fill=NAVY, width=12 * S)
        elif e2 == "sleepy":
            d.chord(P(cx - 48, cy - 40, cx + 48, cy + 50), 0, 180, fill=NAVY)
            d.line(P(cx - 55, cy + 5, cx + 55, cy + 5), fill=NAVY, width=10 * S)
    if e == "sad":
        d.line(P(330, 425, 410, 405), fill=NAVY, width=10 * S); d.line(P(610, 405, 690, 425), fill=NAVY, width=10 * S)
    if e == "angry":
        d.line(P(330, 400, 420, 435), fill=NAVY, width=12 * S); d.line(P(600, 435, 690, 400), fill=NAVY, width=12 * S)
    if wear == "glasses":
        for gx in (382, 638):
            d.rounded_rectangle(P(gx - 92, 448, gx + 92, 565), 40 * S, fill=(30, 34, 52), outline=NAVY, width=8 * S)
            d.line(P(gx - 55, 470, gx - 20, 470), fill=(120, 130, 160), width=8 * S)
        d.line(P(474, 480, 546, 480), fill=(30, 34, 52), width=12 * S)
        d.line(P(200, 480, 290, 495), fill=(30, 34, 52), width=10 * S); d.line(P(730, 495, 820, 480), fill=(30, 34, 52), width=10 * S)
    if wear == "nerd":  # round professor glasses
        for gx in (382, 638):
            d.ellipse(P(gx - 82, 425, gx + 82, 582), outline=NAVY, width=11 * S)
            d.arc(P(gx - 55, 445, gx + 10, 500), 200, 260, fill=WHITE, width=6 * S)
        d.arc(P(462, 470, 558, 530), 200, 340, fill=NAVY, width=9 * S)
    if who == "duck":  # small oval bill with a smile line (Vịt Xanh signature)
        if mouth:
            d.ellipse(P(450, 532, 570, 622), fill=ORANGE, outline=NAVY, width=8 * S)
            d.ellipse(P(478, 562, 542, 606), fill=(196, 72, 72))
        else:
            d.ellipse(P(450, 540, 570, 600), fill=ORANGE, outline=NAVY, width=8 * S)
            d.arc(P(466, 548, 554, 586), 20, 160, fill=NAVY, width=6 * S)
    else:
        if mouth:
            d.polygon(P(470, 545, 550, 545, 510, 575), fill=ORANGE, outline=NAVY, width=8 * S)
            d.polygon(P(478, 583, 542, 583, 510, 612), fill=ORANGE, outline=NAVY, width=8 * S)
        else:
            d.ellipse(P(470, 545, 550, 590), fill=ORANGE, outline=NAVY, width=8 * S)
    if hold == "gift":
        d.rounded_rectangle(P(330, 610, 690, 860), 18 * S, fill=(242, 170, 180), outline=NAVY, width=10 * S)
        d.rectangle(P(490, 610, 530, 860), fill=(240, 196, 90))
        d.ellipse(P(430, 560, 510, 620), outline=NAVY, fill=(240, 196, 90), width=8 * S)
        d.ellipse(P(510, 560, 590, 620), outline=NAVY, fill=(240, 196, 90), width=8 * S)
        for bb in [(270, 690, 390, 790), (630, 690, 750, 790)]:
            d.ellipse(P(*bb), fill=BODY, outline=NAVY, width=12 * S)
    if hold == "tteok":
        d.line(P(300, 720, 40, 330), fill=(190, 150, 100), width=10 * S)
        for k in range(4):
            px, py = 85 + k * 52, 395 + k * 78
            d.rounded_rectangle(P(px - 38, py - 24, px + 38, py + 24), 20 * S, fill=(232, 80, 60), outline=NAVY, width=7 * S)
            d.line(P(px - 18, py - 10, px + 4, py - 10), fill=(255, 170, 150), width=5 * S)
        d.ellipse(P(240, 650, 370, 770), fill=BODY, outline=NAVY, width=12 * S)
    if hold == "icecream":
        d.polygon(P(770, 620, 900, 620, 835, 830), fill=(225, 175, 110), outline=NAVY, width=8 * S)
        d.line(P(795, 660, 870, 660), fill=(190, 140, 80), width=5 * S); d.line(P(810, 710, 860, 710), fill=(190, 140, 80), width=5 * S)
        d.ellipse(P(755, 500, 915, 650), fill=(250, 180, 200), outline=NAVY, width=8 * S)
        d.ellipse(P(790, 525, 830, 560), fill=(255, 225, 235))
        d.ellipse(P(760, 690, 880, 800), fill=BODY, outline=NAVY, width=12 * S)
    if hold == "card":
        d.rounded_rectangle(P(735, 300, 975, 455), 22 * S, fill=(250, 205, 90), outline=NAVY, width=9 * S)
        d.rectangle(P(735, 335, 975, 365), fill=NAVY)
        d.rounded_rectangle(P(765, 390, 820, 430), 6 * S, fill=(255, 240, 190), outline=NAVY, width=4 * S)
        d.ellipse(P(800, 440, 910, 540), fill=BODY, outline=NAVY, width=12 * S)
    return im.resize((1000, 1000), Image.LANCZOS)

_cache = {}
def sprite(*k):
    if k not in _cache: _cache[k] = draw_bird(*k).resize((SIZE, SIZE), Image.LANCZOS)
    return _cache[k]

def heart(d, cx, cy, r, col):
    d.ellipse([cx - r, cy - r, cx, cy], fill=col); d.ellipse([cx, cy - r, cx + r, cy], fill=col)
    d.polygon([(cx - r, cy - r * 0.45), (cx + r, cy - r * 0.45), (cx, cy + r)], fill=col)

def star(d, cx, cy, r, col):
    pts = [(cx + (r if i % 2 == 0 else r * .3) * math.cos(math.pi / 4 * i - math.pi / 2),
            cy + (r if i % 2 == 0 else r * .3) * math.sin(math.pi / 4 * i - math.pi / 2)) for i in range(8)]
    d.polygon(pts, fill=col)

def static_bg(title_ko, title_vi):
    g = np.linspace(0, 1, H)[:, None, None]
    top, mid = np.array([236, 222, 190]), np.array(CREAM)
    arr = np.where(g < 0.08, top * (1 - g / 0.08) + mid * (g / 0.08), mid).astype(np.uint8)
    img = Image.fromarray(np.repeat(arr, W, axis=1), "RGB").convert("RGBA"); d = ImageDraw.Draw(img)
    cols = [(236, 150, 160), (236, 196, 100), (150, 196, 240), (150, 204, 180), (186, 170, 230)]
    pts = [(x, 115 + 60 * math.sin(math.pi * x / W)) for x in range(-30, W + 120, 100)] if BGSTYLE != "plain" else []
    for i, (x, y) in enumerate(pts[:-1]):
        nx, ny = pts[i + 1]
        d.polygon([(x + 5, y), (nx - 5, ny), ((x + nx) / 2, (y + ny) / 2 + 95)], fill=cols[i % 5], outline=NAVY, width=5)
    if pts: d.line(pts, fill=NAVY, width=7)
    tl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(tl)
    if title_ko:  # bilingual: Korean navy on top, Vietnamese pink below
        maxw = SAFE_R - SAFE_L - 80
        kl, ks = _fit(d, title_ko, [88, 76, 66, 60], maxw); vl, vs = _fit(d, title_vi, [44, 40, 36, 34], maxw)
        bw = max(max(d.textlength(x, font=F(ks)) for x in kl), max(d.textlength(x, font=F(vs)) for x in vl)) + 110
        bh = 22 + len(kl) * int(ks * 1.22) + 10 + len(vl) * int(vs * 1.3) + 24
        by = 300 if bh < 240 else 270; bx = CX - bw / 2
        d.rounded_rectangle([bx, by, bx + bw, by + bh], 46, fill=(254, 249, 240), outline=NAVY, width=6)
        yy = by + 18
        for x in kl: w = d.textlength(x, font=F(ks)); d.text((CX - w / 2, yy), x, font=F(ks), fill=NAVY); yy += int(ks * 1.22)
        yy += 10
        for x in vl: w = d.textlength(x, font=F(vs)); d.text((CX - w / 2, yy), x, font=F(vs), fill=PINKTXT); yy += int(vs * 1.3)
    elif title_vi:  # Vietnamese-only fallback (clip thuần Việt)
        maxw = SAFE_R - SAFE_L - 80
        vl, vs = _fit(d, title_vi, [72, 64, 58, 52], maxw)
        bw = max(d.textlength(x, font=F(vs)) for x in vl) + 110
        bh = 26 + len(vl) * int(vs * 1.28) + 26
        by = 300 if bh < 200 else 280; bx = CX - bw / 2
        d.rounded_rectangle([bx, by, bx + bw, by + bh], 46, fill=(254, 249, 240), outline=NAVY, width=6)
        yy = by + 22
        for x in vl: w = d.textlength(x, font=F(vs)); d.text((CX - w / 2, yy), x, font=F(vs), fill=NAVY); yy += int(vs * 1.28)
    return img, tl

BALLOONS = [((95, 520), (250, 190, 100)), ((140, 340), (240, 160, 170)), ((215, 215), (160, 200, 245)),
            ((830, 410), (240, 160, 170)), ((895, 260), (196, 186, 236)), ((985, 500), (170, 214, 210))]
def balloons(d, t):
    for i, ((bx, by), col) in enumerate(BALLOONS):
        by += math.sin(t * 1.6 + i) * 10; bx += math.sin(t * 1.1 + i * 2) * 4
        sx = bx + math.sin(t * 2 + i) * 6
        d.line([(bx, by + 78), (sx, by + 190), (bx, by + 300)], fill=NAVY, width=3, joint="curve")
        d.ellipse([bx - 64, by - 78, bx + 64, by + 78], fill=col, outline=NAVY, width=5)
        d.arc([bx - 45, by - 60, bx + 10, by - 5], 190, 260, fill=WHITE, width=7)
        d.polygon([(bx - 8, by + 85), (bx + 8, by + 85), (bx, by + 74)], fill=col, outline=NAVY)

def lunchbox(d, state, cx, cy, k=1.0):
    w, h = 330 * k, 150 * k; x0, y0 = cx - w / 2, cy - h / 2
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], 24 * k, fill=(242, 170, 180), outline=NAVY, width=5)
    d.rounded_rectangle([x0 + 16 * k, y0 + 16 * k, x0 + w - 16 * k, y0 + h - 16 * k], 12 * k, fill=(255, 248, 235), outline=NAVY, width=3)
    rice = {"full": 1.0, "half": 0.55, "empty": 0.0}.get(state, 1.0)
    rx, ry = x0 + 85 * k, y0 + h / 2 + 22 * k
    if rice > 0:
        d.chord([rx - 62 * k, ry - 95 * k * rice, rx + 62 * k, ry + 10 * k], 180, 360, fill=WHITE, outline=NAVY, width=3)
        for j in range(4): d.ellipse([rx - 30 * k + j * 18 * k, ry - 22 * k, rx - 25 * k + j * 18 * k, ry - 17 * k], fill=(150, 120, 90))
    else:
        d.ellipse([rx - 62 * k, ry - 12 * k, rx + 62 * k, ry + 10 * k], fill=WHITE, outline=NAVY, width=3)
    d.rounded_rectangle([x0 + 165 * k, y0 + 30 * k, x0 + 230 * k, y0 + 65 * k], 6 * k, fill=(250, 210, 90), outline=NAVY, width=3)
    d.ellipse([x0 + 160 * k, y0 + 90 * k, x0 + 235 * k, y0 + 115 * k], fill=(236, 120, 70), outline=NAVY, width=3)
    for (a, b) in [(270, 45), (292, 40), (280, 68)]:
        d.ellipse([x0 + a * k - 15 * k, y0 + b * k - 15 * k, x0 + a * k + 15 * k, y0 + b * k + 15 * k], fill=(120, 190, 110), outline=NAVY, width=2)
    d.line([x0 + 285 * k, y0 + 80 * k, x0 + 285 * k, y0 + 95 * k], fill=(120, 190, 110), width=5)
    d.ellipse([x0 + 268 * k, y0 + 98 * k, x0 + 295 * k, y0 + 125 * k], fill=(240, 150, 70), outline=NAVY, width=2)

def _fit(d, text, sizes, maxw):
    for sz in sizes:
        if d.textlength(text, font=F(sz)) <= maxw: return [text], sz
    sz = sizes[-1]; words = text.split(" ")
    if len(words) < 2: return [text], sz
    best = min(range(1, len(words)), key=lambda k: abs(d.textlength(" ".join(words[:k]), font=F(sz)) - d.textlength(" ".join(words[k:]), font=F(sz))))
    return [" ".join(words[:best]), " ".join(words[best:])], sz

def caption(d, line, alpha):  # bilingual: Korean navy + Vietnamese pink line (Vietnamese-only if no "ko")
    sp = line.get("speaker"); ko, vi = line.get("ko", ""), line.get("vi", "")
    if not (ko or vi): return
    maxw = SAFE_R - SAFE_L - 60
    if ko:
        kl, ks = _fit(d, ko, [66, 60, 56, 54], maxw); vcol = PINKTXT
        vl, vs = _fit(d, vi, [44, 40, 36, 34], maxw) if vi else ([], 34)
    else:
        kl, ks = [], 0; vcol = NAVY; vl, vs = _fit(d, vi, [58, 52, 48, 44], maxw)
    h = 34 + len(kl) * int(ks * 1.3) + (8 if kl and vl else 0) + len(vl) * int(vs * 1.32) + 26
    bx0, by1, bx1 = SAFE_L, 1430, SAFE_R; by0 = by1 - h
    d.rounded_rectangle([bx0 + 6, by0 + 8, bx1 + 6, by1 + 8], 34, fill=(222, 206, 176, alpha))
    d.rounded_rectangle([bx0, by0, bx1, by1], 34, fill=(254, 251, 245, alpha), outline=NAVY + (alpha,), width=5)
    yy = by0 + 26
    for tline in kl:
        w = d.textlength(tline, font=F(ks)); d.text((CX - w / 2, yy), tline, font=F(ks), fill=NAVY + (alpha,)); yy += int(ks * 1.3)
    if kl and vl: yy += 8
    for tline in vl:
        w = d.textlength(tline, font=F(vs)); d.text((CX - w / 2, yy), tline, font=F(vs), fill=vcol + (alpha,)); yy += int(vs * 1.32)
    if sp in CHARS:
        tag = f"{CHARS[sp]['ko']} · {CHARS[sp]['vi']}" if ko else CHARS[sp]['vi']; ft = F(34); tw = d.textlength(tag, font=ft)
        d.rounded_rectangle([bx0 + 30, by0 - 34, bx0 + 30 + tw + 44, by0 + 22], 28, fill=CHARS[sp]["tag"] + (alpha,), outline=NAVY + (alpha,), width=4)
        d.text((bx0 + 52, by0 - 30), tag, font=ft, fill=NAVY + (alpha,))

CAST = ("duck", "chick")
def pos_of(who, line):
    st = line.get(who, {})
    base = CX if len(CAST) == 1 else CHARS[who]["cx"]
    return st.get("x", base), st.get("scale", 1.0)

def chair(d, cx):  # office chair behind the character
    top = BASE_Y + 120; seat = BASE_Y + SIZE - 55
    d.rounded_rectangle([cx - 190, top, cx + 190, seat], 60, fill=(150, 140, 190), outline=NAVY, width=6)
    d.rounded_rectangle([cx - 230, seat - 10, cx + 230, seat + 40], 22, fill=(130, 120, 175), outline=NAVY, width=6)
    d.rectangle([cx - 14, seat + 40, cx + 14, seat + 95], fill=(110, 110, 130), outline=NAVY, width=4)
    for wx in (-120, 0, 120):
        d.line([(cx, seat + 95), (cx + wx, seat + 115)], fill=NAVY, width=8)
        d.ellipse([cx + wx - 14, seat + 105, cx + wx + 14, seat + 133], fill=(60, 60, 80))

def bubble(d, ko, vi, f):  # nag bubble from off-screen (top right): Korean navy + Vietnamese pink
    a = min(255, f * 40); x0, y0, x1, y1 = 560, 640, 935, 790
    d.rounded_rectangle([x0, y0, x1, y1], 30, fill=(255, 255, 255, a), outline=NAVY + (a,), width=5)
    d.polygon([(x0 + 40, y1 - 4), (x0 - 20, y1 + 50), (x0 + 95, y1 - 4)], fill=(255, 255, 255, a), outline=NAVY + (a,))
    d.line([(x0 + 42, y1 - 3), (x0 + 93, y1 - 3)], fill=(255, 255, 255, a), width=7)
    if ko:
        for txt, fsz, col, yy in ((ko, 40, NAVY, y0 + 22), (vi, 28, PINKTXT, y0 + 86)):
            sz = fsz
            while d.textlength(txt, font=F(sz)) > x1 - x0 - 40 and sz > 20: sz -= 2
            w = d.textlength(txt, font=F(sz)); d.text(((x0 + x1) / 2 - w / 2, yy), txt, font=F(sz), fill=col + (a,))
        return
    ln, sz = _fit(d, vi, [40, 36, 32, 28], x1 - x0 - 40)
    yy = (y0 + y1) / 2 - len(ln) * int(sz * 1.25) / 2 - 4
    for s in ln:
        w = d.textlength(s, font=F(sz)); d.text(((x0 + x1) / 2 - w / 2, yy), s, font=F(sz), fill=NAVY + (a,)); yy += int(sz * 1.25)

RED = (220, 70, 80); BLUE = (90, 120, 210)
def _heart(d, cx, cy, r, col, outline=NAVY):
    d.ellipse([cx - r, cy - r, cx, cy], fill=col, outline=outline, width=3); d.ellipse([cx, cy - r, cx + r, cy], fill=col, outline=outline, width=3)
    d.polygon([(cx - r + 2, cy - r * 0.35), (cx + r - 2, cy - r * 0.35), (cx, cy + r)], fill=col)

def circulation(d, cx, scl, phase, t):
    """Blood-flow diagram drawn over Vịt Xanh. phase: down | up | pool | pump"""
    s = SIZE * scl; top = BASE_Y + SIZE - s
    hx, hy = cx - 0.10 * s, top + 0.68 * s
    fl, fr = (cx - 0.17 * s, top + 0.95 * s), (cx + 0.17 * s, top + 0.95 * s)
    beat = 1 + 0.12 * max(0, math.sin(t * 8))
    art = [(hx - 5, hy + 25), (cx - 0.20 * s, top + 0.80 * s), fl]
    vein = [fr, (cx + 0.17 * s, top + 0.78 * s), (hx + 30, hy - 8)]
    d.line(art, fill=RED + (230,), width=12, joint="curve"); d.line(vein, fill=BLUE + (230,), width=12, joint="curve")
    def along(path, u):
        segs = [(path[i], path[i + 1]) for i in range(len(path) - 1)]
        L = [math.dist(a, b) for a, b in segs]; u *= sum(L)
        for (a, b), l in zip(segs, L):
            if u <= l: return a[0] + (b[0] - a[0]) * u / l, a[1] + (b[1] - a[1]) * u / l
            u -= l
        return path[-1]
    if phase in ("down", "up", "pump"):
        for k in range(5):
            x, y = along(art, (t * 1.2 + k / 5) % 1); d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=RED, outline=NAVY, width=3)
    if phase == "up":
        for k in range(3):
            u = (t * 0.18 + k / 3) % 1; x, y = along(vein, u)
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=BLUE, outline=NAVY, width=3)
            d.ellipse([x + 12, y - 30, x + 26, y - 10], fill=(140, 200, 250))
    if phase == "pool":
        r = 30 + 8 * math.sin(t * 2)
        for (x, y) in (fl, fr): d.ellipse([x - r * 1.6, y - r * 0.7, x + r * 1.6, y + r * 0.7], fill=(150, 90, 160, 200), outline=NAVY, width=3)
        for k in range(3):
            x, y = along(vein, 0.08 + 0.03 * math.sin(t * 3 + k)); d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=BLUE, outline=NAVY, width=3)
    if phase == "pump":
        sq = 1 - 0.25 * max(0, math.sin(t * 7))
        mx, my = cx + 0.17 * s, top + 0.86 * s
        d.ellipse([mx - 30 * sq, my - 44, mx + 30 * sq, my + 44], fill=(240, 150, 140, 230), outline=NAVY, width=5)
        lbl = "종아리 · bắp chân"; d.rounded_rectangle([mx + 45, my - 22, mx + 55 + d.textlength(lbl, font=F(28)), my + 20], 12, fill=(255, 255, 255, 235), outline=NAVY, width=3)
        d.text((mx + 50, my - 20), lbl, font=F(28), fill=NAVY)
        for v in (0.35, 0.65):
            x, y = along(vein, v); d.line([(x - 16, y + 10), (x, y - 6), (x + 16, y + 10)], fill=NAVY, width=5)
        for k in range(5):
            x, y = along(vein, (t * 1.1 + k / 5) % 1); d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=BLUE, outline=NAVY, width=3)
        if int(t * 7) % 2 == 0: d.text((mx - 20, my - 110), "bóp!", font=F(40), fill=NAVY)
    _heart(d, hx, hy, 34 * beat, RED)
    lbl = "심장 · tim"; tw = d.textlength(lbl, font=F(28)); lx = hx - 60 - tw
    d.rounded_rectangle([lx - 10, hy - 22, lx + tw + 10, hy + 20], 12, fill=(255, 255, 255, 235), outline=NAVY, width=3)
    d.text((lx, hy - 20), lbl, font=F(28), fill=NAVY)

def board(img, hl, t):
    """Comparison board (3h sitting): still leg vs fidgeting leg. hl: left | right | both"""
    d = ImageDraw.Draw(img, "RGBA"); x0, y0, x1, y1 = 430, 650, 935, 1170
    d.rounded_rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], 26, fill=(200, 150, 90), outline=NAVY, width=5)
    d.rounded_rectangle([x0, y0, x1, y1], 18, fill=(70, 120, 100), outline=NAVY, width=4)
    hdr = "3시간 앉은 후 · Sau 3 tiếng ngồi"; w = d.textlength(hdr, font=F(30)); d.text(((x0 + x1) / 2 - w / 2, y0 + 16), hdr, font=F(30), fill=(255, 250, 230))
    mid = (x0 + x1) / 2; d.line([(mid, y0 + 70), (mid, y1 - 50)], fill=(255, 250, 230, 160), width=3)
    cols = [(x0, mid, "가만히 둔 다리", "Chân để yên", "+2.6%", (255, 140, 140), True), (mid, x1, "떨어준 다리", "Chân rung", "+0.15%", (150, 240, 160), False)]
    for i, (a, b, ko, vi, pct, col, swollen) in enumerate(cols):
        on = hl == "both" or (hl == "left" and i == 0) or (hl == "right" and i == 1)
        al = 255 if on else 110; c = (a + b) / 2
        if on and hl != "both": d.rounded_rectangle([a + 8, y0 + 64, b - 8, y1 - 44], 14, outline=(255, 214, 90), width=5)
        for txt, fs, yy, cc in ((ko, 30, y0 + 78, (255, 250, 230)), (vi, 26, y0 + 116, (255, 225, 150))):
            w = d.textlength(txt, font=F(fs)); d.text((c - w / 2, yy), txt, font=F(fs), fill=cc + (al,))
        bw = 46 if swollen else 30; wob = 4 * math.sin(t * 4) if swollen else 0
        d.rounded_rectangle([c - bw / 2 - wob, y0 + 165, c + bw / 2 + wob, y0 + 290], 20, fill=(158, 211, 245, al), outline=NAVY + (al,), width=4)
        d.ellipse([c - bw / 2 - 25 - wob, y0 + 265, c + bw / 2 + 35 + wob, y0 + 310], fill=(245, 160, 60, al), outline=NAVY + (al,), width=4)
        w = d.textlength(pct, font=F(52)); d.text((c - w / 2, y0 + 318), pct, font=F(52), fill=col + (al,))
        sub = "붓기 · độ sưng"; w = d.textlength(sub, font=F(22)); d.text((c - w / 2, y0 + 372), sub, font=F(22), fill=(255, 250, 230, al))
        th = 8 if swollen else 22
        d.rounded_rectangle([c - 80, y0 + 445 - th / 2, c + 80, y0 + 445 + th / 2], th / 2, fill=RED + (al,), outline=NAVY + (al,), width=3)
    src = "Nguồn: Morishima et al., 2016 (Am J Physiol)"; w = d.textlength(src, font=F(20)); d.text(((x0 + x1) / 2 - w / 2, y1 - 34), src, font=F(20), fill=(220, 235, 225))

BGSTYLE = "party"  # "plain" = bỏ cờ dây + bóng bay (clip dạy học: nền theo chủ đề vẽ bằng fx)
YEL = (255, 214, 90); GREEN = (120, 200, 140)
def hook_card(d, hook, t):
    """HOOK (bắt buộc, câu đầu tiên): câu hỏi tiếng Việt chữ to + dòng Hàn nhỏ, hiện đủ ngay frame 0 (thumbnail)."""
    vi, ko = hook.get("vi", ""), hook.get("ko", ""); maxw = SAFE_R - SAFE_L - 70
    vl, vs = _fit(d, vi, [84, 76, 68, 62], maxw); kl, ks = _fit(d, ko, [44, 40, 36], maxw) if ko else ([], 0)
    h = 36 + len(vl) * int(vs * 1.2) + (14 + len(kl) * int(ks * 1.3) if kl else 0) + 30
    y0 = 235 + math.sin(t * 5) * 4; x0, x1 = SAFE_L, SAFE_R
    d.rounded_rectangle([x0 + 8, y0 + 10, x1 + 8, y0 + h + 10], 40, fill=(222, 190, 90, 255))
    d.rounded_rectangle([x0, y0, x1, y0 + h], 40, fill=YEL + (255,), outline=NAVY + (255,), width=7)
    yy = y0 + 30
    for s in vl: w = d.textlength(s, font=F(vs)); d.text((CX - w / 2, yy), s, font=F(vs), fill=NAVY); yy += int(vs * 1.2)
    yy += 14
    for s in kl: w = d.textlength(s, font=F(ks)); d.text((CX - w / 2, yy), s, font=F(ks), fill=(150, 70, 80)); yy += int(ks * 1.3)

PX0, PY0, PX1, PY1 = 470, 640, 935, 1170
def _panel(d, title):
    d.rounded_rectangle([PX0 + 7, PY0 + 9, PX1 + 7, PY1 + 9], 32, fill=(222, 206, 176))
    d.rounded_rectangle([PX0, PY0, PX1, PY1], 32, fill=(254, 251, 245), outline=NAVY, width=5)
    if title:
        ln, sz = _fit(d, title, [34, 30, 28], PX1 - PX0 - 40); yy = PY0 + 20
        for s in ln: w = d.textlength(s, font=F(sz)); d.text(((PX0 + PX1) / 2 - w / 2, yy), s, font=F(sz), fill=NAVY); yy += int(sz * 1.25)
        return yy + 10
    return PY0 + 24

def quiz_panel(img, arg, t):
    """fx "quiz:<tiêu đề>|<A>|<B>|<C>|<đáp án A/B/C hoặc để trống>" — bảng trắc nghiệm bên phải; có đáp án thì tô xanh + ✓."""
    d = ImageDraw.Draw(img, "RGBA"); p = arg.split("|") + [""] * 5
    title, opts, ans = p[0], p[1:4], p[4].strip().upper()
    y = _panel(d, title); rh = min(130, (PY1 - 24 - y) / 3 - 14)
    for k, o in enumerate(opts):
        L = "ABC"[k]; on = ans == L; dim = ans and not on
        fill = GREEN + (255,) if on else ((240, 236, 228, 255) if dim else (255, 255, 255, 255))
        d.rounded_rectangle([PX0 + 24, y, PX1 - 24, y + rh], 24, fill=fill, outline=NAVY, width=5 if on else 3)
        d.ellipse([PX0 + 40, y + rh / 2 - 30, PX0 + 100, y + rh / 2 + 30], fill=NAVY)
        w = d.textlength(L, font=F(38)); d.text((PX0 + 70 - w / 2, y + rh / 2 - 26), L, font=F(38), fill=WHITE)
        ln, sz = _fit(d, o, [46, 40, 34, 30], PX1 - PX0 - 190); yy = y + rh / 2 - len(ln) * sz * 0.62
        for s in ln: d.text((PX0 + 120, yy), s, font=F(sz), fill=NAVY + ((120,) if dim else (255,))); yy += int(sz * 1.2)
        if on: d.text((PX1 - 80, y + rh / 2 - 34), "✓", font=F(56), fill=NAVY)
        y += rh + 14

def recap_panel(img, arg, t):
    """fx "recap:<Hàn 1>=<Việt 1>|<Hàn 2>=<Việt 2>|<Hàn 3>=<Việt 3>" — màn tổng kết 3 cụm (người xem chụp/lưu)."""
    d = ImageDraw.Draw(img, "RGBA"); y = _panel(d, "저장 · Lưu lại 3 câu"); items = [s.partition("=") for s in arg.split("|")]
    rh = (PY1 - 20 - y) / max(1, len(items))
    for k, (ko, _, vi) in enumerate(items):
        if k: d.line([(PX0 + 25, y - 6), (PX1 - 25, y - 6)], fill=(225, 214, 195), width=3)
        d.ellipse([PX0 + 22, y + 6, PX0 + 72, y + 56], fill=NAVY); n = str(k + 1); w = d.textlength(n, font=F(32))
        d.text((PX0 + 47 - w / 2, y + 8), n, font=F(32), fill=WHITE)
        kl, ks = _fit(d, ko, [42, 38, 34, 30], PX1 - PX0 - 120); yy = y + 4
        for s in kl: d.text((PX0 + 88, yy), s, font=F(ks), fill=NAVY); yy += int(ks * 1.22)
        vl, vs = _fit(d, vi, [30, 27, 25], PX1 - PX0 - 120)
        for s in vl: d.text((PX0 + 88, yy + 2), s, font=F(vs), fill=PINKTXT); yy += int(vs * 1.25)
        y += rh

EXTRA = {}  # topic props: EXTRA["name"] = fn(img, arg, t, line) — called for fx "name" or "name:arg"
POP = 0.0  # 1.0 = soft pop on each scene change
ENV = None  # per-frame voice loudness when a voice track is given
T0 = 0.0
def load_env(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.abs(np.frombuffer(raw, np.int16).astype(float)); hop = 16000 // FPS
    e = np.array([x[i:i + hop].mean() for i in range(0, len(x), hop)])
    return e / (np.percentile(e, 95) + 1e-9)

def render_line(line, idx, bg, path):
    n = int(round(line.get("dur", 3) * FPS)); dur = n / FPS
    tmp = path[:-4] + ".part.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    sp = line.get("speaker"); box = line.get("box")
    for f in range(n):
        t = f / FPS; T = idx * 10 + t
        img = bg.copy(); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        if BGSTYLE != "plain": balloons(d, T)
        if line.get("hook"): hook_card(d, line["hook"], t)
        else: lay.alpha_composite(TITLE)
        for fx in line.get("fx", []):
            if fx == "chair": chair(d, pos_of("duck", line)[0])
        for who in CAST:  # shadows
            cx, sc_ = pos_of(who, line); d.ellipse([cx - SIZE * sc_ * 0.46, BASE_Y + SIZE - 38, cx + SIZE * sc_ * 0.46, BASE_Y + SIZE - 5], fill=(236, 214, 170, 255))
        img.alpha_composite(lay)
        for fx in line.get("fx", []):
            if fx.startswith("board"): board(img, fx.partition(":")[2] or "both", t)
            elif fx.startswith("quiz:"): quiz_panel(img, fx[5:], t)
            elif fx.startswith("recap:"): recap_panel(img, fx[6:], t)
            elif fx.partition(":")[0] in EXTRA: EXTRA[fx.partition(":")[0]](img, fx.partition(":")[2], t, line)
        for who in CAST:
            st = line.get(who, {}); act = st.get("action", "idle"); cx, scl = pos_of(who, line)
            talking = sp == who and t < dur - 0.35
            if ENV is not None:
                fi = int(round((T0 + t) * FPS)); v = ENV[fi] if fi < len(ENV) else 0
                talking = sp == who and v > 0.12
                mouth = talking and (v > 0.45 or int(t * 8) % 2 == 0)
            else:
                mouth = talking and int(t * 7) % 2 == 0
            blink = ((T + (0 if who == "duck" else 1.1)) % 2.8) < 0.12
            wing = (act == "wave" and int(t * 4) % 2 == 0) or act in ("thumbs", "point")
            spr = sprite(who, st.get("eyes", "open"), mouth, blink, wing, st.get("hold"), st.get("wear"))
            dy = math.sin(T * 3 + (0 if who == "duck" else 1.5)) * 6; dx = 0; rot = 0; sq = 1.0
            if talking: sq = 1 + 0.025 * math.sin(t * 14)
            if act == "eat":
                ph = math.sin(t * 9); rot = -6 - 8 * max(0, ph); dy += 4 + 10 * max(0, ph); dx = 30
            elif act == "jump": dy -= abs(math.sin(t * 5)) * 60
            elif act == "proud": rot = 5 + math.sin(t * 2) * 1.5
            elif act == "lunge": dx = 70 * min(1, t * 5); dy -= abs(math.sin(t * 7)) * 25
            elif act == "shake": dx = math.sin(t * 40) * 9
            elif act == "legshake": dy += abs(math.sin(t * 38)) * -7
            if f < 6 and st.get("pop"): sq *= 0.85 + 0.15 * f / 6
            s2 = spr if (sq == 1.0 and scl == 1.0) else spr.resize((int(SIZE * scl * (2 - sq)), int(SIZE * scl * sq)), Image.BILINEAR)
            if rot: s2 = s2.rotate(rot, resample=Image.BICUBIC, expand=True, center=(s2.width / 2, s2.height * 0.9))
            x0 = int(cx - s2.width / 2 + dx); y0 = int(BASE_Y + SIZE - s2.height + dy)
            if rot: y0 = int(BASE_Y + SIZE - s2.height + dy + (s2.height - SIZE) * 0.35)
            img.alpha_composite(s2, (x0, y0))
            fl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fd = ImageDraw.Draw(fl)
            for fx in st.get("fx", []):
                if fx == "sweat":
                    sx, sy = cx + 150, BASE_Y + 110 + (t * 40) % 30
                    fd.polygon([(sx, sy - 45), (sx - 25, sy + 8), (sx + 25, sy + 8)], fill=(140, 200, 250))
                    fd.ellipse([sx - 25, sy - 12, sx + 25, sy + 35], fill=(140, 200, 250))
                elif fx in ("exclaim", "question"):
                    fd.text((cx + 150, BASE_Y - 120 + math.sin(t * 6) * 10), "!" if fx == "exclaim" else "?", font=F(150), fill=(245, 160, 60))
                elif fx == "tear":
                    ph = (t * 0.9) % 1
                    for ex in (-60, 60):
                        tx, ty = cx + ex, BASE_Y + 270 + ph * 90
                        fd.ellipse([tx - 12, ty - 12, tx + 12, ty + 20], fill=(120, 190, 250, int(255 * (1 - ph))))
                elif fx == "wind":
                    for k in range(6):
                        ph = (t * 1.6 + k / 6) % 1; yy = BASE_Y + 60 + k * 62
                        xx = cx - 330 + ph * 300
                        fd.line([(xx, yy), (xx + 90, yy - 6)], fill=(150, 170, 200, int(220 * (1 - ph))), width=6)
                elif fx == "legshake":  # vibration marks beside the feet
                    if int(t * 12) % 2 == 0:
                        for side in (-1, 1):
                            fx0 = cx + side * SIZE * scl * 0.33; fy0 = BASE_Y + SIZE - 30
                            for k in range(2):
                                fd.arc([fx0 - 30 - k * 18, fy0 - 40 - k * 12, fx0 + 30 + k * 18, fy0 + 10 + k * 12], 300 if side > 0 else 120, 60 if side > 0 else 240, fill=NAVY, width=5)
                elif fx.startswith("circ"):
                    circulation(fd, cx, scl, fx.partition(":")[2], t)
                elif fx == "rumble":
                    wob = math.sin(t * 18) * 6
                    fd.text((cx + 175 + wob, BASE_Y + 300 - (t * 20) % 20), "꼬르륵~", font=F(46), fill=NAVY)
            img.alpha_composite(fl)
        top = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(top)
        if box:
            k = min(1.0, 0.6 + f / 8 * 0.4) if line.get("box_pop") else 1.0
            lunchbox(d, box, CX, BASE_Y + SIZE - 90, k * 0.94)
            if line.get("speaker") == "duck" and line.get("duck", {}).get("action") == "eat":
                for j in range(5):
                    ph = (t * 3 + j / 5) % 1
                    d.ellipse([CX - 70 + j * 12 - ph * 60, BASE_Y + 300 - ph * 120 + ph * ph * 160, CX - 58 + j * 12 - ph * 60, BASE_Y + 308 - ph * 120 + ph * ph * 160], fill=WHITE, outline=NAVY)
        for fx in line.get("fx", []):
            if fx == "hearts":
                for i in range(4):
                    ph = (t * 0.45 + i / 4) % 1
                    heart(d, CX + math.sin(i * 2.3 + t * 2) * 90, BASE_Y + 120 - ph * 380, 30, (240, 120, 140, int(255 * (1 - ph))))
            elif fx == "lightning":
                if int(t * 6) % 3 != 2:
                    for side in (-1, 1):
                        bx, by = CX + side * 350, 290
                        pts = [(bx, by), (bx - 30 * side, by + 70), (bx + 5 * side, by + 70), (bx - 35 * side, by + 160), (bx + 45 * side, by + 55), (bx + 8 * side, by + 55), (bx + 35 * side, by)]
                        d.polygon(pts, fill=(255, 205, 40), outline=NAVY)
                d.rectangle([0, 0, W, H], fill=(255, 240, 180, int(60 * max(0, math.sin(t * 9)))))
            elif fx == "title_sparkles":
                rnd = random.Random(9)
                for i in range(12):
                    tw = 0.5 + 0.5 * math.sin(t * 6 + i * 1.3)
                    star(d, rnd.uniform(CX - 330, CX + 330), rnd.uniform(270, 530), 10 + 14 * tw, (255, 196, 40, int(110 + 145 * tw)))
            elif fx == "icecream_drop":
                gx, gy = CHARS["chick"]["cx"] - 40, BASE_Y + SIZE - 15
                d.ellipse([gx - 85, gy - 18, gx + 85, gy + 22], fill=(250, 180, 200), outline=NAVY, width=4)
                d.polygon([(gx + 40, gy - 30), (gx + 150, gy - 5), (gx + 45, gy + 15)], fill=(225, 175, 110), outline=NAVY)
            elif fx.startswith("bubble:"):
                ko_, sep, vi_ = fx[7:].partition("|"); bubble(d, ko_ if sep else "", vi_ if sep else ko_, f)
            elif fx == "sparkles":
                rnd = random.Random(5)
                for i in range(10):
                    tw = 0.5 + 0.5 * math.sin(t * 6 + i * 1.7)
                    star(d, rnd.uniform(CX - 160, CX + 160), rnd.uniform(BASE_Y + 200, BASE_Y + 520), 10 + 12 * tw, (255, 196, 40, int(110 + 145 * tw)))
        ca = 255 if f >= 5 else int(255 * f / 5)
        caption(d, line, ca)
        img.alpha_composite(top)
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode != 0: sys.exit(f"ffmpeg failed on line {idx}")
    os.replace(tmp, path)

def music(lines, path, style="cute"):
    sr = 44100; dur = sum(round(l.get("dur", 3) * FPS) / FPS for l in lines); n = int(dur * sr); out = np.zeros(n)
    if style != "none":
        beat = 60 / 112; scale = [0, 2, 4, 7, 9, 12]; rnd = random.Random(3); prog = [0, -3, -7, -5]; t = 0.0; i = 0
        while t < dur:
            root = prog[int(t / (beat * 4)) % 4]
            for nn, amp, ln in [(72 + root + rnd.choice(scale), 0.2, beat * 0.9), (60 + root, 0.16 if i % 4 == 0 else 0, beat * 3.5)]:
                if not amp: continue
                fq = 440 * 2 ** ((nn - 69) / 12); m = int(ln * sr); tt = np.arange(m) / sr
                wv = (np.sin(2 * np.pi * fq * tt) + 0.3 * np.sin(4 * np.pi * fq * tt)) * np.exp(-tt * (5 if nn > 65 else 2)) * amp
                s0 = int(t * sr); out[s0:s0 + m] += wv[:max(0, n - s0)]
            t += beat / 2; i += 1
        t = 0.0
        for l in lines:
            m = int(0.12 * sr); tt = np.arange(m) / sr
            s0 = int(t * sr); out[s0:s0 + m] += (np.sin(2 * np.pi * (500 + 2500 * tt) * tt) * np.exp(-tt * 30) * 0.35 * POP)[:max(0, n - s0)]
            t += round(l.get("dur", 3) * FPS) / FPS
        fade = int(0.8 * sr); out[-fade:] *= np.linspace(1, 0, fade)
        out = out / (np.abs(out).max() + 1e-9) * 0.5
    pcm = (np.stack([out, out], 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

TITLE = None
def main(script, out, still=None):
    global TITLE, ENV, T0, CAST, BGSTYLE
    sc = json.load(open(script)); lines = sc["lines"]; CAST = tuple(sc.get("cast", ["duck", "chick"])); BGSTYLE = sc.get("bg", "party")
    wd = os.path.splitext(out)[0] + "_build"; os.makedirs(wd, exist_ok=True)
    bg, TITLE = static_bg(sc.get("title_ko", ""), sc.get("title_vi", ""))
    if still is not None:
        l = dict(lines[still]); l["dur"] = 1.0
        p = os.path.join(wd, "prev.mp4"); render_line(l, still, bg, p)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.04", "-i", p, "-frames:v", "1", out], check=True); return
    voice = sc.get("voice")
    if voice: ENV = load_env(voice)
    parts = []
    for i, l in enumerate(lines):
        p = os.path.join(wd, f"s{i:02d}.mp4"); render_line(l, i, bg, p); parts.append(p)
        T0 += round(l.get("dur", 3) * FPS) / FPS
    lst = os.path.join(wd, "list.txt"); open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    silent = os.path.join(wd, "video.mp4"); wav = os.path.join(wd, "bgm.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
    music(lines, wav, sc.get("bgm", "cute"))
    if voice:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-i", voice, "-filter_complex",
                        "[1:a]volume=0.22[m];[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0[v];[m][v]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    else:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    print("OK", out)

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], int(a[3]) if len(a) > 3 and a[2] == "--still" else None)
