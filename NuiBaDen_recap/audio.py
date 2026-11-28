"""Âm thanh: nhạc nền + SFX.

Ưu tiên file thật trong thư mục BGM/ và SFX/. Nếu thư mục không tồn tại / rỗng thì tự tổng hợp
(nhạc nền EDM-pop 120 BPM + whoosh/pop/ding/stamp/sparkle) bằng numpy để video vẫn có tiếng khớp nhịp.
"""
import glob
import os
import subprocess
import wave

import numpy as np

SR = 44100
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus")
KEYS = {
    "whoosh": ("whoosh", "swoosh", "swish", "transition", "sweep"),
    "pop": ("pop", "click", "bubble", "blip", "tap", "text"),
    "ding": ("ding", "bell", "chime", "success", "achievement", "win"),
    "stamp": ("stamp", "impact", "hit", "thud", "slam", "boom"),
    "sparkle": ("sparkle", "twinkle", "magic", "glitter", "shimmer"),
}
RNG = np.random.default_rng(2026)


# ------------------------------------------------------------ tiện ích DSP
def t_(dur):
    return np.arange(int(dur * SR)) / SR


def env_exp(n, decay):
    return np.exp(-np.arange(n) / SR * decay)


def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lp_fast(x, fc):
    """Lowpass nhanh bằng FFT (không dùng vòng lặp Python)."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / np.sqrt(1 + (f / fc) ** 4)
    return np.fft.irfft(X, n)


def hp_fast(x, fc):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X, n)


def stereo(x, pan=0.0):
    l = np.sqrt((1 - pan) / 2) * 1.414
    r = np.sqrt((1 + pan) / 2) * 1.414
    return np.stack([x * l, x * r], 1).astype(np.float32)


def add(buf, snd, at, gain=1.0):
    i = int(at * SR)
    if i >= len(buf) or i + len(snd) <= 0:
        return
    s0 = max(0, -i)
    e = min(len(snd), len(buf) - i)
    buf[i + s0:i + e] += snd[s0:e] * gain


# ---------------------------------------------------------------- SFX tổng hợp
def syn_whoosh(dur=0.75):
    n = int(dur * SR)
    noise = RNG.standard_normal(n)
    tt = np.linspace(0, 1, n)
    out = np.zeros(n)
    # quét băng thông: lọc nhiều dải rồi trộn theo đường cong tần số tăng-giảm
    bands = [(300, 900), (900, 2400), (2400, 6000), (6000, 12000)]
    centers = [0.25, 0.4, 0.55, 0.65]
    for (lo, hi), c in zip(bands, centers):
        b = hp_fast(lp_fast(noise, hi), lo)
        out += b * np.exp(-((tt - c) / 0.18) ** 2)
    env = np.sin(np.pi * np.clip(tt * 1.0, 0, 1)) ** 1.5
    out *= env
    out /= np.max(np.abs(out)) + 1e-9
    pan = np.linspace(-0.7, 0.7, n)
    l = out * np.sqrt((1 - pan) / 2) * 1.414
    r = out * np.sqrt((1 + pan) / 2) * 1.414
    return (np.stack([l, r], 1) * 0.8).astype(np.float32)


def syn_pop(dur=0.22):
    n = int(dur * SR)
    tt = t_(dur)
    f = 260 + 900 * np.exp(-tt * 38)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env_exp(n, 22) + 0.3 * np.sin(2 * ph) * env_exp(n, 40)
    x[:60] += np.linspace(0.6, 0, 60) * RNG.standard_normal(60) * 0.3
    return stereo(x * 0.9)


def syn_ding(dur=2.4):
    n = int(dur * SR)
    tt = t_(dur)
    f0 = 1318.5
    x = np.zeros(n)
    for k, (m, a, d) in enumerate([(1, 1, 2.2), (2.76, 0.5, 3.2), (5.4, 0.25, 5), (8.93, 0.12, 8), (0.5, 0.35, 1.8)]):
        x += a * np.sin(2 * np.pi * f0 * m * tt + k) * np.exp(-tt * d)
    x[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    l = x + 0.25 * np.roll(x, int(0.011 * SR))
    r = x + 0.25 * np.roll(x, int(0.017 * SR))
    return (np.stack([l, r], 1) * 0.55).astype(np.float32)


def syn_stamp(dur=0.9):
    n = int(dur * SR)
    tt = t_(dur)
    f = 40 + 110 * np.exp(-tt * 18)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 6)
    nz = hp_fast(RNG.standard_normal(n), 800) * env_exp(n, 40) * 0.8
    paper = lp_fast(RNG.standard_normal(n), 3000) * env_exp(n, 14) * 0.3
    return stereo((x * 1.1 + nz + paper) * 0.9)


def syn_sparkle(dur=1.3):
    n = int(dur * SR)
    out = np.zeros((n, 2), np.float32)
    notes = [2093, 2637, 3136, 3951, 3136, 4186, 5274]
    for k, f in enumerate(notes):
        tt = t_(0.5)
        s = np.sin(2 * np.pi * f * tt) * env_exp(len(tt), 9) * 0.35
        add(out, stereo(s, np.sin(k * 1.7) * 0.7), k * 0.07)
    return out


SYN = {"whoosh": syn_whoosh, "pop": syn_pop, "ding": syn_ding, "stamp": syn_stamp, "sparkle": syn_sparkle}


# ------------------------------------------------------------ nhạc nền tổng hợp
def _midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _kick():
    tt = t_(0.42)
    f = 48 + 120 * np.exp(-tt * 28)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
    x += 0.35 * hp_fast(RNG.standard_normal(len(tt)), 2000) * np.exp(-tt * 90)
    return x


def _clap():
    tt = t_(0.3)
    nz = hp_fast(lp_fast(RNG.standard_normal(len(tt)), 6500), 1100)
    env = np.exp(-tt * 22) + 0.7 * np.exp(-((tt - 0.012) % 0.02) * 150) * (tt < 0.05)
    return nz * env * 0.9


def _hat(open_=False):
    tt = t_(0.28 if open_ else 0.06)
    nz = hp_fast(RNG.standard_normal(len(tt)), 7500)
    return nz * np.exp(-tt * (14 if open_ else 70)) * 0.45


def _bass(f, dur):
    tt = t_(dur)
    x = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(4 * np.pi * f * tt) + 0.25 * np.sin(6 * np.pi * f * tt)
    env = np.minimum(tt / 0.01, 1) * np.exp(-tt * 3.5)
    return x * env * 0.55


def _pluck(f, dur=0.35):
    tt = t_(dur)
    x = sum(a * np.sin(2 * np.pi * f * h * tt) for h, a in ((1, 1), (2, 0.5), (3, 0.3), (4, 0.15)))
    return x * np.minimum(tt / 0.004, 1) * np.exp(-tt * 9) * 0.3


def _lead(f, dur):
    tt = t_(dur)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * tt) * np.minimum(tt * 3, 1)
    ph = 2 * np.pi * f * tt * vib
    x = np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph) + 0.1 * np.sin(5 * ph)
    env = np.minimum(tt / 0.012, 1) * np.exp(-np.maximum(tt - dur * 0.55, 0) * 9) * np.exp(-tt * 1.5)
    return x * env * 0.28


def _pad(freqs, dur):
    tt = t_(dur)
    x = sum(np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt) for f in freqs)
    env = np.minimum(tt / 0.35, 1) * np.minimum((dur - tt) / 0.25, 1)
    return x * env * 0.06


def _riser(dur):
    n = int(dur * SR)
    tt = np.linspace(0, 1, n)
    nz = RNG.standard_normal(n)
    x = hp_fast(nz, 600) * tt ** 2.2
    f = 200 + 2600 * tt ** 2
    x += 0.25 * np.sin(2 * np.pi * np.cumsum(f) / SR) * tt
    return x * 0.5


def _crash():
    tt = t_(2.2)
    return hp_fast(RNG.standard_normal(len(tt)), 3500) * np.exp(-tt * 2.6) * 0.7


CHORDS = [  # C - G - Am - F
    dict(root=48, tri=[60, 64, 67, 72]),
    dict(root=43, tri=[59, 62, 67, 71]),
    dict(root=45, tri=[57, 60, 64, 69]),
    dict(root=41, tri=[57, 60, 65, 69]),
]
MELODY = [
    [76, None, 79, None, 81, 79, 76, None],
    [74, None, 79, None, 79, 76, 74, None],
    [72, None, 76, None, 81, None, 79, 76],
    [72, None, 77, None, 81, 77, 76, None],
]


def synth_bgm(total, bpm, climax, cert_start, outro_start):
    beat = 60.0 / bpm
    bar = beat * 4
    n = int((total + 2.5) * SR)
    mix = np.zeros((n, 2), np.float32)
    duck = np.ones(n, np.float32)          # sidechain theo kick
    kick, clap, hat_c, hat_o = _kick(), _clap(), _hat(), _hat(True)
    nbars = int(np.ceil(total / bar)) + 1

    def sect(tb):
        if tb < 4 - 1e-6:
            return "intro"
        if tb < climax - bar - 1e-6:
            return "groove"
        if tb < climax - 1e-6:
            return "build"
        if tb < outro_start - 1e-6:
            return "drop"
        return "outro"

    for b in range(nbars):
        tb = b * bar
        if tb >= total:
            break
        ch = CHORDS[b % 4]
        s = sect(tb)
        pad_dur = bar + 0.1
        add(mix, stereo(_pad([_midi(m) for m in ch["tri"][:3]], pad_dur)), tb, 1.0 if s != "drop" else 1.4)
        for k in range(8):                                  # arpeggio 8 nốt/ô nhịp
            if s == "build" and k % 2:
                continue
            m = ch["tri"][[0, 1, 2, 3, 2, 1, 2, 3][k]] + (12 if s == "drop" else 0)
            add(mix, stereo(_pluck(_midi(m + 12 * (s == "intro")), 0.4), (k - 3.5) / 8), tb + k * beat / 2, 0.8 if s == "intro" else 0.65)
        if s in ("groove", "drop", "outro"):
            for k in range(8):                              # bass 8
                add(mix, stereo(_bass(_midi(ch["root"] + 12), beat / 2 * 0.9)), tb + k * beat / 2, 0.9 if s != "outro" else 0.6)
        if s in ("groove", "drop") or (s == "intro" and tb >= 2 - 1e-6) or (s == "outro" and tb < outro_start + bar * 2):
            for k in range(4):
                tk = tb + k * beat
                add(mix, stereo(kick), tk, 0.95 if s != "intro" else 0.5)
                i0 = int(tk * SR)
                m_ = min(int(beat * SR), n - i0)
                if m_ > 0:
                    duck[i0:i0 + m_] = np.minimum(duck[i0:i0 + m_], 1 - 0.55 * np.exp(-np.arange(m_) / SR * 7))
        if s in ("groove", "drop"):
            for k in (1, 3):
                add(mix, stereo(clap, 0.1), tb + k * beat, 0.7)
            for k in range(8):
                add(mix, stereo(hat_c if k % 2 == 0 else hat_o, 0.3 if k % 2 else -0.3), tb + k * beat / 2, 0.55 if k % 2 == 0 else 0.4)
            if s == "drop":
                for k in range(16):
                    add(mix, stereo(hat_c, (k % 4 - 1.5) / 3), tb + k * beat / 4, 0.25)
        if s == "build":                                     # snare-roll: 8 rồi 16 -> dồn lên cao trào
            hits = [i * beat / 2 for i in range(4)] + [2 * beat + i * beat / 4 for i in range(8)]
            for j, th in enumerate(hits):
                add(mix, stereo(clap), tb + th, 0.25 + 0.7 * j / (len(hits) - 1))
        if s in ("groove", "drop", "outro") and (b >= 2):
            mel = MELODY[b % 4]
            for k, m in enumerate(mel):
                if m is None:
                    continue
                if s == "groove" and tb < 8 - 1e-6:
                    continue
                if s == "outro" and tb > total - bar * 2:
                    continue
                add(mix, stereo(_lead(_midi(m), beat * 0.75), 0.15), tb + k * beat / 2, 0.8 if s != "drop" else 1.0)
                if s == "drop":
                    add(mix, stereo(_lead(_midi(m + 12), beat * 0.6), -0.2), tb + k * beat / 2, 0.35)
    add(mix, stereo(_riser(bar)), climax - bar, 0.8)
    add(mix, stereo(_crash()), climax, 0.9)
    add(mix, stereo(_crash()), outro_start, 0.45)
    # nốt kết (hợp âm C) + fade-out
    last = total - 2.2
    for m in (60, 64, 67, 72):
        add(mix, stereo(_pluck(_midi(m), 1.8) * 1.8), last, 0.9)
    # áp sidechain chỉ lên phần nền (xấp xỉ: nhân toàn mix với duck nhẹ)
    mix *= (0.65 + 0.35 * duck)[:, None]
    fade = np.ones(n, np.float32)
    f0 = int((total - 1.8) * SR)
    fade[f0:] = np.linspace(1, 0, n - f0) ** 1.5
    mix *= fade[:, None]
    return mix


# ------------------------------------------------------------------ pipeline
def _find(folder, exts=AUDIO_EXT):
    return sorted(p for p in glob.glob(os.path.join(folder, "**", "*"), recursive=True) if p.lower().endswith(exts))


def _decode(path, dur=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    return a if dur is None else a[: int(dur * SR)]


def estimate_bpm(a):
    """Ước lượng BPM + vị trí beat đầu tiên từ onset-envelope (thô; dùng khi BGM là file thật)."""
    x = a.mean(1)
    hop = 512
    fr = np.lib.stride_tricks.sliding_window_view(x, 1024)[::hop]
    spec = np.abs(np.fft.rfft(fr * np.hanning(1024), axis=1))
    flux = np.maximum(np.diff(np.log1p(spec * 10), axis=0), 0).sum(1)
    flux -= flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    idx = np.arange(len(ac))
    fps = SR / hop
    best, bs = 120.0, -1e18
    for bpm in np.arange(80, 160.1, 0.5):
        lag = fps * 60 / bpm
        v = (np.interp(lag, idx, ac) + 0.5 * np.interp(lag * 2, idx, ac)) * (1 - 0.002 * abs(bpm - 120))
        if v > bs:
            best, bs = float(bpm), v
    lag = fps * 60 / best
    k = np.arange(int(len(flux) / lag) - 1)
    sums = [flux[(k * lag + o).astype(int)].sum() for o in range(int(lag))]
    return best, float(np.argmax(sums)) / fps


def build_audio(plan, sfx_events, root, out_wav, log=print):
    """Trộn BGM + SFX -> out_wav (stereo 44.1k). Trả về (nguồn BGM, bpm)."""
    total = plan["total"]
    bgm_dir, sfx_dir = os.path.join(root, "BGM"), os.path.join(root, "SFX")
    bgm_files = _find(bgm_dir) if os.path.isdir(bgm_dir) else []
    sfx_files = _find(sfx_dir) if os.path.isdir(sfx_dir) else []
    n = int((total + 2.5) * SR)
    if bgm_files:
        pick = bgm_files[0]
        a = _decode(pick)
        while len(a) < n:
            a = np.concatenate([a, a])
        bgm = a[:n].copy() * 0.8
        f0 = int((total - 1.8) * SR)
        bgm[f0:] *= np.linspace(1, 0, len(bgm) - f0)[:, None]
        src = f"BGM thật: {os.path.basename(pick)}"
    else:
        bgm = synth_bgm(total, plan["bpm"], plan["climax"], plan["cert_start"], plan["outro_start"])
        src = "BGM tổng hợp (không có thư mục BGM/)"
    lib = {}
    for k, words in KEYS.items():
        m = [p for p in sfx_files if any(w in os.path.basename(p).lower() for w in words)]
        lib[k] = _decode(m[0], 3.0) if m else SYN[k]()
        if m:
            src += f" | SFX {k}: {os.path.basename(m[0])}"
    sfx = np.zeros((n, 2), np.float32)
    for t, name, g in sfx_events:
        add(sfx, lib[name], max(0, t), g)
    mix = bgm * 0.72 + sfx * 0.9
    # nhạc nền ducking nhẹ khi có SFX lớn
    peak = np.max(np.abs(mix)) + 1e-9
    mix = mix / peak * 0.89
    mix = mix[: int(total * SR)]
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return src
