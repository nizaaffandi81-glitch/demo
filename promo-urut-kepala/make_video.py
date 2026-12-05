"""Promo video 9:16 (1080x1920) untuk TikTok & Shopee - Alat Urut Kepala.

Usage: python3 make_video.py <foto_produk.jpg> <output_dir>
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
W, H, FPS = 1080, 1920, 30
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
PINK, YELLOW, WHITE, DARK = (255, 64, 129), (255, 212, 0), (255, 255, 255), (30, 20, 30)

# --- foto: buang watermark telefon di bawah, potong ke 9:16 ---
photo = Image.open(SRC).convert("RGB")
pw = photo.width
photo = photo.crop((0, 0, pw, int(pw * 16 / 9)))  # 1159x2060, watermark (y>2300) terbuang
PH = photo.height


def font(size):
    return ImageFont.truetype(BOLD, size)


_emoji_cache = {}


def emoji(ch, size):
    key = (ch, size)
    if key not in _emoji_cache:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        im = im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)
        _emoji_cache[key] = im
    return _emoji_cache[key]


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):  # back-out overshoot for "pop" animations
    t = max(0.0, min(1.0, t))
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def label(text, size, fg=WHITE, bg=PINK, pad=(36, 22), radius=28, emo=None, stroke=0):
    """Rounded pill with text (and optional emoji in front). Returns RGBA image."""
    f = font(size)
    lines = text.split("\n")
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    boxes = [d0.textbbox((0, 0), ln, font=f, stroke_width=stroke) for ln in lines]
    lh = int(size * 1.22)
    tw = max(b[2] - b[0] for b in boxes)
    ew = int(size * 1.35) if emo else 0
    w = tw + ew + pad[0] * 2
    h = lh * len(lines) + pad[1] * 2
    im = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((12, 20, w + 12, h + 20), radius, fill=(0, 0, 0, 110))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(im)
    if bg:
        d.rounded_rectangle((12, 12, w + 12, h + 12), radius, fill=bg)
    if emo:
        e = emoji(emo, int(size * 1.0))
        im.alpha_composite(e, (12 + pad[0], 12 + pad[1] + (lh * len(lines) - e.height) // 2))
    for i, ln in enumerate(lines):
        b = boxes[i]
        x = 12 + pad[0] + ew + (tw - (b[2] - b[0])) // 2 - b[0]
        y = 12 + pad[1] + i * lh + (lh - size) // 2 - int(size * 0.08)
        d.text((x, y), ln, font=f, fill=fg, stroke_width=stroke, stroke_fill=DARK)
    return im


def place(frame, img, cx, cy, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    if abs(scale - 1) > 0.001:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if alpha < 1:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img = img.copy()
        img.putalpha(a)
    frame.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def bg_frame(z0, z1, c0, c1, t, dim=0.0):
    """Ken Burns on the photo: zoom z0->z1, centre c0->c1 (fractions of photo)."""
    e = ease(t) * 0.6 + t * 0.4
    z = z0 + (z1 - z0) * e
    cx = (c0[0] + (c1[0] - c0[0]) * e) * pw
    cy = (c0[1] + (c1[1] - c0[1]) * e) * PH
    cw, ch = pw / z, PH / z
    x0 = min(max(cx - cw / 2, 0), pw - cw)
    y0 = min(max(cy - ch / 2, 0), PH - ch)
    im = photo.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert("RGBA")
    if dim > 0:
        im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * dim))))
    return im


# --- pre-render labels ---
L = {
    "hook1": label("Kepala berat?\nStres kerja?", 92, bg=(0, 0, 0, 170), emo="😩"),
    "hook2": label("Cuba ni 2 minit je!", 70, bg=PINK),
    "name": label("ALAT URUT KEPALA", 84, bg=PINK),
    "name2": label("Jari urut fleksibel\nmuat semua saiz kepala", 54, bg=(255, 255, 255, 235), fg=DARK),
    "ball": label("Hujung bebola besi", 70, bg=PINK, emo="✨"),
    "ball2": label("Rasa 'tingle' yang\nmenenangkan!", 60, bg=(0, 0, 0, 175)),
    "b1": label("Legakan tegang & stres", 54, bg=(255, 255, 255, 240), fg=DARK, emo="✅"),
    "b2": label("Tak perlu bateri / cas", 54, bg=(255, 255, 255, 240), fg=DARK, emo="✅"),
    "b3": label("Ringan, senang dibawa", 54, bg=(255, 255, 255, 240), fg=DARK, emo="✅"),
    "b4": label("Hadiah best untuk family", 54, bg=(255, 255, 255, 240), fg=DARK, emo="🎁"),
    "btitle": label("KENAPA RAMAI SUKA?", 72, bg=PINK),
    "cta1": label("TEKAN BEG KUNING", 70, bg=YELLOW, fg=DARK, emo="🛒"),
    "cta2": label("atau cari di SHOPEE", 64, bg=(238, 77, 45), emo="🧡"),
    "cta3": label("Stok terhad - order sekarang!", 52, bg=(0, 0, 0, 180), emo="🔥"),
}

# --- scenes: (start, end) seconds ---
SCENES = [
    (0.0, 3.85, "hook"),   # disegerakkan dengan suara latar ElevenLabs
    (3.85, 9.7, "name"),
    (9.7, 16.1, "ball"),
    (16.1, 21.35, "benefit"),
    (21.35, 27.5, "cta"),
]
DUR = SCENES[-1][1]


def render(t):
    for s, e, name in SCENES:
        if s <= t < e or (name == "cta" and t >= s):
            lt, ld = t - s, e - s
            break
    p = lt / ld
    if name == "hook":
        f = bg_frame(1.0, 1.25, (0.5, 0.5), (0.5, 0.45), p, dim=0.35)
        shake = math.sin(lt * 40) * 6 * max(0, 1 - lt / 0.6)
        place(f, L["hook1"], W / 2 + shake, 700, pop(lt / 0.45))
        place(f, L["hook2"], W / 2, 1450, pop((lt - 2.85) / 0.4))
    elif name == "name":
        f = bg_frame(1.35, 1.05, (0.45, 0.35), (0.5, 0.5), p, dim=0.1)
        place(f, L["name"], W / 2, 260, pop(lt / 0.4))
        place(f, L["name2"], W / 2, 1620, 1, ease((lt - 0.7) / 0.4))
    elif name == "ball":
        f = bg_frame(1.45, 1.75, (0.45, 0.5), (0.32, 0.53), p, dim=0.05)
        place(f, L["ball"], W / 2, 300, pop(lt / 0.4))
        place(f, L["ball2"], W / 2, 1600, 1, ease((lt - 0.8) / 0.4))
    elif name == "benefit":
        f = bg_frame(1.1, 1.3, (0.5, 0.55), (0.5, 0.5), p, dim=0.45)
        place(f, L["btitle"], W / 2, 330, pop(lt / 0.4))
        for i, k in enumerate(["b1", "b2", "b3", "b4"]):
            tt = (lt - 0.4 - i * 1.0) / 0.35
            slide = (1 - ease(tt)) * 700
            place(f, L[k], W / 2 + slide, 700 + i * 220, 1, ease(tt))
    else:  # cta
        f = bg_frame(1.0, 1.15, (0.5, 0.5), (0.5, 0.45), min(p, 1), dim=0.3)
        pulse = 1 + 0.06 * math.sin(lt * 7) if lt > 0.5 else pop(lt / 0.45)
        place(f, L["cta1"], W / 2, 620, pulse)
        place(f, L["cta2"], W / 2, 900, pop((lt - 0.6) / 0.4))
        place(f, L["cta3"], W / 2, 1500, 1, ease((lt - 1.2) / 0.4))
        # arrow pointing down to the TikTok basket area (bottom-left)
        a = emoji("👇", 140)
        if lt > 1.6:
            place(f, a, 170, 1700 + 25 * math.sin(lt * 8))
    # quick white flash at scene cuts
    for s, _, _ in SCENES[1:]:
        if 0 <= t - s < 0.12:
            f.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(160 * (1 - (t - s) / 0.12)))))
    return f.convert("RGB")


def music(path, dur, bpm=112, sr=44100):
    """Simple royalty-free upbeat loop (kick, hat, plucked chords)."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    beat = 60 / bpm
    chords = [[261.6, 329.6, 392.0], [220.0, 261.6, 329.6], [174.6, 220.0, 261.6], [196.0, 246.9, 293.7]]
    nb = int(dur / beat) + 1
    for b in range(nb):
        st = int(b * beat * sr)
        # kick
        L_ = int(0.25 * sr)
        tt = np.arange(L_) / sr
        k = np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 12)
        seg = out[st:st + L_]
        seg += 0.6 * k[:len(seg)]
        # off-beat hat
        hs = int((b + 0.5) * beat * sr)
        Lh = int(0.05 * sr)
        hat = np.random.randn(Lh) * np.exp(-np.arange(Lh) / sr * 80)
        seg = out[hs:hs + Lh]
        seg += 0.12 * hat[:len(seg)]
        # pluck chord on each beat
        ch = chords[(b // 4) % 4]
        Lp = int(beat * sr)
        tp = np.arange(Lp) / sr
        pl = sum(np.sin(2 * np.pi * fq * tp) + 0.3 * np.sin(4 * np.pi * fq * tp) for fq in ch) * np.exp(-tp * 6)
        seg = out[st:st + Lp]
        seg += 0.12 * pl[:len(seg)]
    fade = np.minimum(1, np.minimum(t / 0.3, (dur - t) / 1.2))
    out = out * fade
    out = out / np.max(np.abs(out)) * 0.7
    data = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, "music.wav")
    music(wav, DUR)
    silent = os.path.join(OUT, "promo_tanpa_muzik.mp4")
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", silent],
        stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        ff.stdin.write(render(i / FPS).tobytes())
        if i == int(13 * FPS):
            render(i / FPS).save(os.path.join(OUT, "preview_13s.jpg"), quality=85)
    ff.stdin.close()
    ff.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                    os.path.join(OUT, "promo_urut_kepala.mp4")], check=True)
    vo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voiceover.mp3")
    if os.path.exists(vo):  # versi dengan suara latar + muzik perlahan di belakang
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", vo, "-i", wav,
                        "-filter_complex",
                        "[1:a]adelay=200|200,volume=1.6[v];[2:a]volume=0.18[m];"
                        "[v][m]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-shortest", "-movflags", "+faststart",
                        os.path.join(OUT, "promo_urut_kepala_suara.mp4")], check=True)
    for ts in (3.2, 7.0, 12.0, 20.0, 25.0):
        render(ts).save(os.path.join(OUT, f"frame_{ts:04.1f}.jpg"), quality=80)
