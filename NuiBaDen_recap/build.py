#!/usr/bin/env python3
"""Travel Recap 9:16 (1080x1920 @60fps) - Núi Bà Đen 986m - Golden Lotus V².

Quy trình:  quét ảnh/video  ->  chuẩn hóa (HEIC->JPG, clip->60fps CFR)  ->  lập kịch bản theo nhịp
            ->  render song song bằng PIL + ffmpeg  ->  trộn BGM/SFX (loudnorm)  ->  MP4 H.264.

Chạy:  python3 NuiBaDen_recap/build.py            # xuất NuiBaDen_986m_GoldenLotus.mp4 ở thư mục gốc
       python3 NuiBaDen_recap/build.py --stills 1,6,14,22,30,42,45,50   # chỉ xuất ảnh kiểm tra
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import audio  # noqa: E402
from gfx import FPS, H, W  # noqa: E402

PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".avif")
VIDEO_EXT = (".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi")
OUT_NAME = "NuiBaDen_986m_GoldenLotus.mp4"
BPM = 120
BEAT = 60 / BPM
SKIP_DIRS = {".git", "node_modules", "cache", "netlify", "SFX", "BGM"}

# --------------------------------------------------------------------------
# KỊCH BẢN: xuất phát -> chân núi -> cáp treo -> trên núi/hồ sen vàng -> đỉnh 986m -> chứng nhận -> tổng kết
# photo = tiền tố tên file (9096.jpg / 9096.heic / 9096.webp đều khớp "9096"). beats = số nhịp (1 nhịp = 0.5s @120BPM)
# --------------------------------------------------------------------------
STORY = [
    dict(id="intro", kind="intro", beats=8, photo="8878", focus=(0.58, 0.44)),
    dict(id="s1", kind="full", photo="8878", beats=8, focus=(0.55, 0.50), focus_to=(0.59, 0.43), zoom=(1.0, 1.30),
         kicker="CHẶNG 1", flash=["XUẤT PHÁT"], sub="Sáng sớm bên bờ kênh", alt=30),
    dict(id="s2", kind="card", photo="8874", beats=8, fly="right", rot=-3.0, spin=-16, sub="Vẫy tay chào ngày mới", alt=80),
    dict(id="s3", kind="full", photo="9096", beats=12, focus=(0.50, 0.53), focus_to=(0.50, 0.50), zoom=(1.0, 1.16),
         kicker="CHẶNG 2", flash=["TẬP TRUNG", "CHÂN NÚI"], sub="Tạo dáng cực chất", alt=180),
    dict(id="s4", kind="card", photo="9082", beats=10, fly="left", rot=-2.5, spin=14,
         kicker="CHẶNG 3", flash=["CÁP TREO"], sub="Bay lên giữa trời xanh", alt=640),
    dict(id="s5", kind="full", photo="9086", beats=8, focus=(0.52, 0.45), focus_to=(0.52, 0.42), zoom=(1.0, 1.30),
         kicker="CHẶNG 4", flash=["TRÊN NÚI"], sub="Kem mát, check-in thôi!", alt=700),
    dict(id="s6", kind="card", photo="9094", beats=8, fly="bottom", rot=2.5, spin=10, cy=900, sub="Check-in cực chill", alt=760),
    dict(id="s7", kind="full", photo="9051", beats=8, focus=(0.255, 0.65), focus_to=(0.27, 0.68), zoom=(1.15, 1.6),
         kicker="KHÁM PHÁ", flash=["HỒ SEN VÀNG"], sub="Sen vàng giữa mây trời", alt=830),
    dict(id="s8", kind="card", photo="8955", beats=8, fly="right", rot=-2.5, spin=-12, sub="Vườn hoa trên cao", alt=920),
    dict(id="s9", kind="summit", photo="9014", beats=10, focus=(0.50, 0.52), focus_to=(0.49, 0.50), zoom=(1.0, 1.28),
         kicker="CHẶNG 5", flash=["CHINH PHỤC"], alt=986, climax_after_beats=6),
    dict(id="s10", kind="cert", photo="9014", beats=8, focus=(0.5, 0.5)),
    dict(id="s11", kind="outro", photo="9014", beats=14),
]
TILE_ORDER = ["8874", "8878", "9096", "9082", "9086", "9094", "9051", "8955", "9014"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ============================================================ 1. CHUẨN HÓA
def _walk(root, exts):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            if f.lower().endswith(exts) and f != OUT_NAME:
                out.append(os.path.join(dp, f))
    return sorted(out)


def _open_image(path):
    ext = path.lower().rsplit(".", 1)[-1]
    if ext in ("heic", "heif"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
            return Image.open(path)
        except ImportError:
            tmp = path + ".tmp.png"
            subprocess.run(["convert", path, tmp], check=True)       # ImageMagick (cần libheif)
            im = Image.open(tmp)
            im.load()
            os.remove(tmp)
            return im
    return Image.open(path)


def _exif_date(im):
    try:
        ex = im.getexif()
        v = ex.get_ifd(0x8769).get(36867) or ex.get(306)
        if v:
            return datetime.datetime.strptime(str(v)[:10], "%Y:%m:%d")
    except Exception:
        pass
    return None


def normalize_photos(root, cache):
    """Mọi ảnh (.heic/.webp/.png/...) -> JPG chất lượng cao, đã xoay đúng chiều. Trả về {tiền-tố: (đường dẫn, ngày chụp)}."""
    outdir = os.path.join(cache, "photos")
    os.makedirs(outdir, exist_ok=True)
    best = {}
    for p in _walk(root, PHOTO_EXT):
        stem = os.path.basename(p).split(".")[0]
        try:
            im = _open_image(p)
            date = _exif_date(im)
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception as e:
            log("  bỏ qua (không đọc được):", p, e)
            continue
        if stem in best and best[stem][2] >= im.width * im.height:
            continue
        dest = os.path.join(outdir, stem + ".jpg")
        im.save(dest, "JPEG", quality=96, subsampling=0, optimize=True)
        best[stem] = (dest, date, im.width * im.height, os.path.relpath(p, root), im.size)
    return best


def _probe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def normalize_videos(root, cache):
    """.mov/.mp4 -> H.264 60fps CFR, đã xoay đúng chiều, bỏ tiếng (tiếng gió ồn), cạnh dài <=1920."""
    outdir = os.path.join(cache, "clips")
    os.makedirs(outdir, exist_ok=True)
    clips = []
    for p in _walk(root, VIDEO_EXT):
        stem = os.path.basename(p).split(".")[0]
        dest = os.path.join(outdir, stem + ".mp4")
        if not os.path.exists(dest) or os.path.getmtime(dest) < os.path.getmtime(p):
            vf = f"fps={FPS},scale='if(gt(iw,ih),min(1920,iw),-2)':'if(gt(iw,ih),-2,min(1920,ih))'"
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-an", "-vf", vf, "-c:v", "libx264", "-crf", "16",
                                "-preset", "fast", "-pix_fmt", "yuv420p", dest])
            if r.returncode:
                log("  bỏ qua clip lỗi:", p)
                continue
        clips.append(dict(stem=stem, path=dest, dur=_probe_dur(dest), src=os.path.relpath(p, root)))
    return clips


def best_window(path, length):
    """Chọn đoạn 'đắt giá nhất' = nhiều chuyển động nhất (độ chênh khung hình ở 10fps, 64x114)."""
    dur = _probe_dur(path)
    if dur <= length + 0.2:
        return 0.0, max(0.5, dur - 0.05)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "fps=10,scale=64:114,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 114 * 64).astype(np.float32)
    mot = np.abs(np.diff(fr, axis=0)).mean(1)
    w = int(length * 10)
    if len(mot) <= w:
        return 0.0, dur
    cs = np.concatenate([[0], np.cumsum(mot)])
    sc = cs[w:] - cs[:-w]
    margin = int(0.4 * 10)
    sc[:margin] = 0
    sc[len(sc) - margin:] = 0
    return float(np.argmax(sc)) / 10, length


# ============================================================ 2. KỊCH BẢN
def make_plan(photos, clips):
    scenes = []
    extras = sorted(k for k in photos if k not in {s.get("photo") for s in STORY})
    for sc in STORY:
        if sc["kind"] != "intro" and sc["photo"] not in photos:
            log("  thiếu ảnh", sc["photo"], "-> bỏ cảnh", sc["id"])
        else:
            scenes.append(dict(sc))
        if sc["id"] == "s5":      # clip video: chen vào chương "Trên núi", tự cắt đoạn đắt giá + speed-ramp
            for n, c in enumerate(clips):
                out_len = 3.0
                s0, sl = best_window(c["path"], out_len * 1.5)
                scenes.append(dict(id=f"clip{n}", kind="clip", beats=6, clip=c["path"], src_start=s0, src_len=sl,
                                   sub=("Khoảnh khắc chuyển động" if n == 0 else "Thêm một chút năng lượng!"),
                                   alt=None))
        if sc["id"] == "s8":
            for n, k in enumerate(extras):
                scenes.append(dict(id=f"x{n}", kind="card", photo=k, beats=6, fly=["left", "right", "bottom"][n % 3],
                                   rot=2.0 * (1 if n % 2 else -1), spin=12, sub="Khoảnh khắc đáng nhớ", alt=None))
    # gán thời gian + đường dẫn ảnh
    t = 0.0
    for sc in scenes:
        sc["start"] = round(t, 4)
        t += sc["beats"] * BEAT
        sc["end"] = round(t, 4)
        if "photo" in sc:
            sc["photo"] = photos[sc["photo"]][0] if sc["photo"] in photos else photos[next(iter(photos))][0]
        if sc["id"] == "intro" and not os.path.exists(sc["photo"]):
            sc["photo"] = next(iter(photos.values()))[0]
    total = round(t, 4)
    by = {s["id"]: s for s in scenes}
    s9 = by["s9"]
    climax = round(s9["start"] + s9.get("climax_after_beats", 6) * BEAT, 4)
    # nội suy độ cao cho clip/ảnh phụ không khai báo
    ids = [s["id"] for s in scenes if s["kind"] in ("full", "card", "clip", "summit")]
    known = [(i, s) for i, s in enumerate(scenes) if s.get("alt") is not None]
    for i, s in enumerate(scenes):
        if s.get("alt") is None and s["kind"] in ("clip", "card"):
            prev = max((j for j, _ in known if j < i), default=None)
            nxt = min((j for j, _ in known if j > i), default=None)
            a0, a1 = scenes[prev]["alt"], scenes[nxt]["alt"]
            gap = nxt - prev
            s["alt"] = a0 + (a1 - a0) * 0.85 * (i - prev) / gap
    first = by["s1"]["start"]
    keys = [(first - BEAT * 2, 0.0), (first, 0.0)]
    for s in scenes:
        if s["kind"] in ("intro", "cert", "outro"):
            continue
        if s["id"] == "s9":
            keys += [(climax, 986.0), (s["end"], 986.0)]
        elif s.get("alt") is not None:
            keys.append((s["end"], float(s["alt"])))
    dates = [v[1] for v in photos.values() if v[1]]
    plan = dict(fps=FPS, bpm=BPM, total=total, scenes=scenes, climax=climax,
                cert_start=by["s10"]["start"], outro_start=by["s11"]["start"],
                cuts=[s["start"] for s in scenes[1:]], alt_keys=keys,
                hud=(first + 0.35, by["s10"]["start"] - 0.2),
                date=min(dates).strftime("%d.%m.%Y") if dates else "",
                tiles=[photos[k][0] for k in TILE_ORDER + extras if k in photos][:9])
    return plan


# ============================================================ 3. RENDER
_R = None


def _init(plan):
    global _R
    from scenes import Renderer
    _R = Renderer(plan)


def _render_chunk(args):
    i0, i1, path = args
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", "-level", "4.2", "-g", "60",
           "-threads", "1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(i0, i1):
        p.stdin.write(_R.frame(i))
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg lỗi ở chunk {i0}-{i1}")
    return i0


def render_video(plan, dest, workers, tmp):
    n = int(round(plan["total"] * FPS))
    step = 120
    os.makedirs(tmp, exist_ok=True)
    tasks = [(i, min(i + step, n), os.path.join(tmp, f"c{i:06d}.mp4")) for i in range(0, n, step)]
    t0 = time.time()
    done = 0
    with Pool(workers, initializer=_init, initargs=(plan,)) as pool:
        for _ in pool.imap_unordered(_render_chunk, tasks):
            done += 1
            el = time.time() - t0
            log(f"  render {done}/{len(tasks)} chunk  ({el:.0f}s, còn ~{el / done * (len(tasks) - done):.0f}s)")
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for _, _, p in tasks:
            f.write(f"file '{p}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dest], check=True)


# ============================================================ MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(HERE), help="thư mục chứa ảnh/video/SFX/BGM (mặc định: thư mục gốc repo)")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--stills", help="chỉ xuất ảnh kiểm tra tại các giây, vd 1,6,22")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    cache = os.path.join(HERE, "cache")
    os.makedirs(cache, exist_ok=True)

    log("1/5 Chuẩn hóa dữ liệu ...")
    photos = normalize_photos(root, cache)
    clips = normalize_videos(root, cache)
    log(f"  ảnh: {len(photos)} ({', '.join(sorted(photos))}) | video: {len(clips)} | "
        f"BGM/: {os.path.isdir(os.path.join(root, 'BGM'))} | SFX/: {os.path.isdir(os.path.join(root, 'SFX'))}")
    if not photos:
        sys.exit("Không tìm thấy ảnh nào.")

    log("2/5 Lập kịch bản theo nhịp ...")
    plan = make_plan(photos, clips)
    with open(os.path.join(cache, "plan.json"), "w") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    for s in plan["scenes"]:
        log(f"  {s['start']:6.2f}-{s['end']:6.2f}  {s['id']:6s} {s['kind']:7s} {os.path.basename(s.get('photo', s.get('clip', '')))}")
    log(f"  tổng {plan['total']}s | cao trào 986m @ {plan['climax']}s")

    if a.stills:
        from scenes import Renderer
        from PIL import Image as I
        R = Renderer(plan)
        os.makedirs(os.path.join(cache, "stills"), exist_ok=True)
        for sec in a.stills.split(","):
            i = int(round(float(sec) * FPS))
            im = I.frombytes("RGB", (W, H), R.frame(i))
            fp = os.path.join(cache, "stills", f"t{float(sec):06.2f}.png")
            im.save(fp)
            print(fp)
        return

    log("3/5 Tạo âm thanh (BGM + SFX) ...")
    from scenes import sfx_events
    wav = os.path.join(cache, "mix.wav")
    src = audio.build_audio(plan, sfx_events(plan), root, wav)
    log("  ", src)
    norm = os.path.join(cache, "mix_norm.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000", norm], check=True)

    log(f"4/5 Render {int(round(plan['total'] * FPS))} khung hình {W}x{H}@{FPS}fps, {a.workers} tiến trình ...")
    tmp = os.path.join(cache, "chunks")
    shutil.rmtree(tmp, ignore_errors=True)
    silent = os.path.join(cache, "video_silent.mp4")
    render_video(plan, silent, a.workers, tmp)

    log("5/5 Ghép tiếng + xuất file ...")
    out = a.out or os.path.join(root, OUT_NAME)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", norm, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "256k", "-t", str(plan["total"]), "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    log("XONG ->", out, f"({os.path.getsize(out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
