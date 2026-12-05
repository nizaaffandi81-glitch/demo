"""Video motivasi: muzik instrumental asli + teks sinkron. Output: menegak (TikTok/Shorts) dan melintang (YouTube)."""
import subprocess, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.dirname(os.path.abspath(__file__))
SR, BPM = 44100, 120
BEAT = 60 / BPM; BAR = 4 * BEAT
DUR = 36.0
FPS = 30

# ---------------- MUZIK ----------------
def hz(n):  # nama nota -> frekuensi
    names = {'C':0,'C#':1,'D':2,'D#':3,'E':4,'F':5,'F#':6,'G':7,'G#':8,'A':9,'A#':10,'B':11}
    return 440 * 2 ** ((names[n[:-1]] + 12 * (int(n[-1]) + 1) - 69) / 12)

N = int(SR * DUR); t_all = np.arange(N) / SR
L = np.zeros(N); R = np.zeros(N)
def add(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR); j = min(N, i + len(sig))
    if i >= N: return
    s = sig[:j - i] * gain
    L[i:j] += s * (1 - pan) ** 0.5; R[i:j] += s * (1 + pan) ** 0.5

CHORDS = [('C', ['C', 'E', 'G']), ('G', ['G', 'B', 'D']), ('A', ['A', 'C', 'E']), ('F', ['F', 'A', 'C'])]
NBARS = 16
rng = np.random.default_rng(7)

def pad(freqs, dur):
    t = np.arange(int(dur * SR)) / SR
    s = sum(np.sin(2*np.pi*f*d*t + rng.random()*6) / k for f in freqs for d in (0.997, 1.003) for k in (1,) ) \
        + sum(0.3*np.sin(2*np.pi*f*2*t) for f in freqs)
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6)
    return s * env / len(freqs)

def pluck(f, dur=0.9, bright=1.0):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2*np.pi*f*t) + 0.5*bright*np.sin(4*np.pi*f*t)*np.exp(-t*6) + 0.25*bright*np.sin(6*np.pi*f*t)*np.exp(-t*9)
    return s * np.exp(-t * 3.5) * np.minimum(1, t / 0.004)

def bell(f, dur=1.6):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2*np.pi*f*t) + 0.35*np.sin(2*np.pi*f*2.0*t)*np.exp(-t*3) + 0.15*np.sin(2*np.pi*f*3.01*t)*np.exp(-t*5)
    return s * np.exp(-t * 2.2) * np.minimum(1, t / 0.01)

def kick():
    t = np.arange(int(0.45 * SR)) / SR
    f = 45 + 90 * np.exp(-t * 30)
    return np.sin(2*np.pi*np.cumsum(f)/SR) * np.exp(-t * 7)

def clap():
    t = np.arange(int(0.3 * SR)) / SR
    n = rng.standard_normal(len(t)); n = n - np.convolve(n, np.ones(6)/6, 'same')
    env = np.exp(-t * 18) + 0.6 * np.exp(-((t - 0.012) * 400) ** 2) + 0.6 * np.exp(-((t - 0.024) * 400) ** 2)
    return n * env

def hat():
    t = np.arange(int(0.08 * SR)) / SR
    n = rng.standard_normal(len(t)); n = np.diff(np.diff(n, prepend=0), prepend=0)
    return n * np.exp(-t * 60)

MELODY = [[('E5',1),('G5',1),('E5',1),('D5',1)], [('D5',2),('B4',1),('D5',1)],
          [('C5',1),('E5',1),('A5',1),('G5',1)], [('F5',1),('E5',1),('C5',2)]]
MELODY2 = [[('G5',1),('E5',1),('G5',1),('C6',1)], [('B5',2),('G5',1),('D5',1)],
           [('E5',1),('A5',1),('C6',1),('B5',1)], [('A5',1),('G5',1),('C5',2)]]

for b in range(NBARS + 1):
    t0 = b * BAR; root, notes = CHORDS[b % 4]
    last = b == NBARS
    # pad sepanjang lagu
    add(pad([hz(n + '4') for n in notes] + [hz(root + '3')], BAR + (2.5 if last else 0.15)), t0, gain=0.22)
    if last:
        add(bell(hz('C6'), 3.5), t0, gain=0.25); add(pluck(hz('C3'), 3), t0, gain=0.5)
        break
    # arpeggio piano dari bar 1
    if b >= 1:
        seq = [notes[0]+'4', notes[1]+'4', notes[2]+'4', notes[0]+'5'] * 2
        for k, n in enumerate(seq):
            add(pluck(hz(n), bright=0.7), t0 + k * BEAT / 2, pan=0.35 * (1 if k % 2 else -1), gain=0.16 if b < 6 else 0.13)
    # bass dari bar 5
    if b >= 5:
        for k in range(8):
            add(pluck(hz(root + '2'), 0.45, 0.3), t0 + k * BEAT / 2, gain=0.42 if k % 2 == 0 else 0.25)
    # melodi dari bar 6
    if b >= 6:
        mel = (MELODY if b < 10 else MELODY2)[b % 4]; tt = t0
        for n, d in mel:
            add(bell(hz(n)), tt, pan=0.1, gain=0.2); tt += d * BEAT
    # dram
    if b >= 6:
        for k in range(4): add(kick(), t0 + k * BEAT, gain=0.75)
    if b >= 8:
        for k in (1, 3): add(clap(), t0 + k * BEAT, pan=0.05, gain=0.22)
    if b >= 10:
        for k in range(4): add(hat(), t0 + k * BEAT + BEAT / 2, pan=0.4, gain=0.25)

# riser sebelum dram masuk (bar 4-5)
rs, re_ = 4 * BAR, 6 * BAR
t = np.arange(int((re_ - rs) * SR)) / SR
nz = rng.standard_normal(len(t)); nz = np.convolve(nz, np.ones(4)/4, 'same')
add(nz * (t / t[-1]) ** 3 * 0.12, rs)

# reverb ringkas
def reverb(x, secs=1.8, mix=0.25):
    ir_t = np.arange(int(secs * SR)) / SR
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2); ir[0] = 0
    n = len(x) + len(ir); nfft = 1 << (n - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    wet /= np.max(np.abs(wet)) + 1e-9
    return x + mix * wet * np.max(np.abs(x))
L, R = reverb(L), reverb(R)
fade = np.clip((DUR - t_all) / 3.0, 0, 1) * np.clip(t_all / 1.0, 0, 1)
L *= fade; R *= fade
st = np.stack([L, R], 1); st = np.tanh(st / np.max(np.abs(st)) * 1.3) * 0.89
wav = os.path.join(OUT, 'muzik_semangat.wav')
import wave
with wave.open(wav, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype('<i2').tobytes())

# ---------------- VIDEO ----------------
LINES = [  # (mula, tamat, teks)
    (4, 8, "Bersangka baik\ndengan ujian."),
    (8, 12, "Ada hikmah\ndi sebalik dugaan."),
    (12, 16, "Kuatkan\nsemangat."),
    (16, 20, "Teruskan\nusaha."),
    (20, 26, "Ada sinar\nmenanti..."),
    (26, 33.5, "...buat mereka yang\ntidak berputus asa."),
]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT2 = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

def lerp(a, b, k): return a + (b - a) * k
def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

NIGHT_TOP, NIGHT_BOT = np.array([8, 10, 35]), np.array([40, 25, 70])
DAWN_TOP, DAWN_BOT = np.array([60, 110, 190]), np.array([255, 170, 90])

def render(W, H, path):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gy = (yy / H)[..., None]
    scale = min(W, H) / 1080
    fsize = int(92 * scale) if H > W else int(84 * scale)
    font = ImageFont.truetype(FONT, fsize)
    # pra-render lapisan teks (dengan bayang lembut)
    layers = []
    for s, e, txt in LINES:
        f = font if len(txt) < 30 else ImageFont.truetype(FONT, int(fsize * 0.85))
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.multiline_text((W/2, H*0.40), txt, font=f, anchor='mm', align='center', spacing=int(20*scale), fill=(0,0,0,200))
        lay = lay.filter(ImageFilter.GaussianBlur(14 * scale))
        d = ImageDraw.Draw(lay)
        d.multiline_text((W/2, H*0.40), txt, font=f, anchor='mm', align='center', spacing=int(20*scale), fill=(255,255,255,255))
        layers.append(np.asarray(lay).astype(np.float32) / 255)
    tag = Image.new('RGBA', (W, H), (0,0,0,0)); ImageDraw.Draw(tag).text((W/2, H*0.40 + (260 if H > W else 190)*scale), "#JanganBerputusAsa", font=ImageFont.truetype(FONT2, int(40*scale)), anchor='mm', fill=(255,255,255,170))
    tag = np.asarray(tag).astype(np.float32) / 255

    NP = 140
    pr = np.random.default_rng(3)
    px, py0 = pr.random(NP) * W, pr.random(NP) * H
    pspd, psz, pph = pr.uniform(30, 120, NP) * scale, pr.uniform(2, 6, NP) * scale, pr.random(NP) * 6.28

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', wav, '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', path], stdin=subprocess.PIPE)
    nfr = int(DUR * FPS)
    for fi in range(nfr):
        tm = fi / FPS
        dawn = smooth((tm - 2) / 26)
        top = lerp(NIGHT_TOP, DAWN_TOP, dawn); bot = lerp(NIGHT_BOT, DAWN_BOT, dawn)
        img = lerp(top, bot, gy ** 1.3)
        # matahari terbit
        sy = lerp(H * 1.08, H * 0.70, smooth((tm - 3) / 25)); sx = W / 2
        dist = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2) / (min(W, H))
        beat_pulse = 0.0
        if tm >= 12 and tm < 33:
            ph = (tm % BEAT) / BEAT; beat_pulse = 0.12 * np.exp(-ph * 6)
        glow = (0.35 + 0.65 * dawn + beat_pulse) * np.exp(-(dist / 0.45) ** 2)
        core = np.clip((0.13 - dist) / 0.01, 0, 1) * smooth((tm - 3) / 6)
        # sinar cahaya berputar
        if tm > 14:
            ang = np.arctan2(yy - sy, xx - sx)
            rays = (0.5 + 0.5 * np.sin(ang * 14 + tm * 0.4)) ** 6 * np.exp(-dist / 0.6) * 0.35 * smooth((tm - 14) / 6)
        else: rays = 0
        light = 0.7 * (glow + rays)[..., None] * np.array([255, 210, 140]) + core[..., None] * np.array([255, 245, 220])
        img = img + light * (1 - core[..., None] * 0.5)
        # zarah cahaya naik
        pyy = (py0 - pspd * tm) % H
        for k in range(NP):
            x0, y0, r = int(px[k] + 20 * scale * np.sin(tm + pph[k])), int(pyy[k]), psz[k]
            a = 0.5 + 0.5 * np.sin(tm * 3 + pph[k])
            x1, x2, y1, y2 = max(0, x0 - int(3*r)), min(W, x0 + int(3*r) + 1), max(0, y0 - int(3*r)), min(H, y0 + int(3*r) + 1)
            if x2 <= x1 or y2 <= y1: continue
            dd = ((xx[y1:y2, x1:x2] - x0) ** 2 + (yy[y1:y2, x1:x2] - y0) ** 2) / (r * r)
            img[y1:y2, x1:x2] += (np.exp(-dd) * 200 * a)[..., None]
        img = 255 * (1 - np.exp(-img / 255 * 1.1)) / (1 - np.exp(-1.1))  # tone-map lembut
        img = np.clip(img, 0, 255)
        # teks
        for (s, e, _), lay in zip(LINES, layers):
            if s - 0.1 <= tm <= e:
                a = smooth((tm - s) / 0.6) * smooth((e - tm) / 0.5)
                off = int((1 - smooth((tm - s) / 0.8)) * 40 * scale)
                l = np.roll(lay, off, axis=0) if off else lay
                al = l[..., 3:4] * a
                img = img * (1 - al) + l[..., :3] * 255 * al
        ta = smooth((tm - 2) / 1.5) * smooth((DUR - 0.5 - tm) / 1.5)
        img = img * (1 - tag[..., 3:4] * ta) + tag[..., :3] * 255 * tag[..., 3:4] * ta
        # fade masuk/keluar
        img *= min(1, tm / 1.0, max(0, (DUR - tm) / 1.5))
        ff.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
        if fi % 150 == 0: print(path, fi, '/', nfr, flush=True)
    ff.stdin.close(); ff.wait()

which = sys.argv[1:] or ['tiktok', 'youtube']
if 'tiktok' in which: render(1080, 1920, os.path.join(OUT, 'semangat_tiktok_9x16.mp4'))
if 'youtube' in which: render(1920, 1080, os.path.join(OUT, 'semangat_youtube_16x9.mp4'))
