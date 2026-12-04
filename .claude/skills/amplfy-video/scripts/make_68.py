#!/usr/bin/env python3
"""Style 68: beat slideshow. The customer's images cut on the beat of a song, each slide slowly zooming (in, then
out, alternating), a soft white flash on every cut, and an optional small Poppins caption chip at the top.
No talking clip, no words.json.

Usage (from the project root):
  python3 scripts/make_68.py --audio song.m4a --images my-photos [--content content/68.sample.json] [--out engine/e68.html]
--audio   a song file inside engine/ (any format ffmpeg reads). Video length = its duration, any length (no limit).
--images  a folder inside engine/ (e.g. "slides-test" or "engine/slides-test") with .jpg .jpeg .png .webp images,
          used in sorted file-name order. Fewer images than slides: they loop. Folder missing or empty (a note is
          printed): generated gradient placeholder slides are drawn instead. Images are cover-fit (cropped to fill).
--content optional; left out it is the same as {}.
Beats are found here, not in the browser: ffmpeg decodes the song to mono 22.05 kHz, numpy computes a spectral-flux
onset curve and picks peaks at least 0.35 s apart. Cuts are taken on every Nth beat ("cut_every") with every slide at
least 0.5 s long. Fewer than 4 beats found: a fixed tempo grid ("bpm") is used instead. The cut times are written into
the page as a data array (same frames on every render).

CONTENT FILE (content.json). Every field is optional; {} works (vertical, pink accent, cut on every beat, no chip).
{
  "accent": "#ff4d6d",         # colour of the caption chip and the placeholder slides (default pink)
  "title": "Koleksi Raya 2026", # small caption chip at the top (default none); cut to 36 characters with "…"
  "cut_every": 2,              # cut on every 1st, 2nd or 4th beat: 1 = fast, 4 = calm (default 1)
  "bpm": 120,                  # tempo for the fallback grid when the song has too few clear beats, 40-240 (default 120)
  "shape": "vertical"          # "vertical" 1080x1920 (default), "square" 1080x1080 or "wide" 1920x1080
}
"""
import argparse, colorsys, html, json, os, re, subprocess, sys
import numpy as np

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
SR, NFFT, HOP = 22050, 1024, 256
MIN_GAP, MIN_SLIDE, MAX_DUR = 0.35, 0.5, 1e9
SHAPES = {'vertical': (1080, 1920, 'portrait'), 'square': (1080, 1080, 'square'), 'wide': (1920, 1080, 'landscape')}
FIELDS = {'accent', 'title', 'cut_every', 'bpm', 'shape'}
IMG_EXT = ('.jpg', '.jpeg', '.png', '.webp')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'


def detect_beats(path, dur):
    """Spectral-flux onsets (seconds), peaks >= MIN_GAP apart, strongest kept first."""
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-t', f'{dur:.3f}', '-ac', '1', '-ar', str(SR),
                          '-f', 's16le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    if len(x) < NFFT * 4: return []
    n = 1 + (len(x) - NFFT) // HOP
    frames = np.lib.stride_tricks.as_strided(x, (n, NFFT), (x.strides[0] * HOP, x.strides[0]))
    mag = np.log1p(100 * np.abs(np.fft.rfft(frames * np.hanning(NFFT), axis=1)))
    flux = np.maximum(0, np.diff(mag, axis=0)).sum(axis=1)
    flux = np.convolve(flux, np.ones(3) / 3, mode='same')
    if flux.max() <= 1e-6: return []
    env = flux / flux.max()
    fps = SR / HOP
    w = int(.25 * fps)
    pad = np.pad(env, w, mode='edge')
    local = np.convolve(pad, np.ones(2 * w + 1) / (2 * w + 1), mode='same')[w:-w]
    r = max(1, int(.05 * fps))
    cand = [i for i in range(r, len(env) - r)
            if env[i] == env[i - r:i + r + 1].max() and env[i] > local[i] * 1.3 + .05]
    cand.sort(key=lambda i: (-env[i], i))
    kept = []
    for i in cand:
        t = (i + 1) * HOP / SR + NFFT / 2 / SR
        if all(abs(t - k) >= MIN_GAP for k in kept): kept.append(t)
    return sorted(kept)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audio', required=True); ap.add_argument('--images', required=True)
    ap.add_argument('--content'); ap.add_argument('--out', default=os.path.join(ENGINE, 'e68.html'))
    a = ap.parse_args()

    audio = os.path.basename(a.audio)
    if not os.path.exists(os.path.join(ENGINE, audio)): sys.exit(f'audio {audio} must be in engine/')
    full = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                          os.path.join(ENGINE, audio)]).decode().strip())
    DUR = round(min(full, MAX_DUR), 3)

    CT = json.load(open(a.content, encoding='utf-8')) if a.content else {}
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    extra = sorted(set(CT) - FIELDS)
    if extra: fail(f'unknown field {extra[0]!r}; allowed: {", ".join(sorted(FIELDS))}')
    accent = CT.get('accent', '#ff4d6d')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ff4d6d", got {accent!r}')
    title = CT.get('title', '')
    if not isinstance(title, str): fail('"title" must be text')
    title = cut(title, 36) if title.strip() else ''
    every = CT.get('cut_every', 1)
    if every not in (1, 2, 4) or isinstance(every, bool): fail(f'"cut_every" must be 1, 2 or 4, got {every!r}')
    bpm = CT.get('bpm', 120)
    if isinstance(bpm, bool) or not isinstance(bpm, (int, float)) or not 40 <= bpm <= 240:
        fail(f'"bpm" must be a number from 40 to 240, got {bpm!r}')
    shape = CT.get('shape', 'vertical')
    if shape not in SHAPES: fail(f'"shape" must be one of vertical, square, wide, got {shape!r}')
    W, H, RES = SHAPES[shape]

    # images: a folder inside engine/
    folder = a.images
    cand = [folder, os.path.join(ENGINE, folder)] if not os.path.isabs(folder) else [folder]
    folder = next((os.path.abspath(p) for p in cand if os.path.isdir(p)), None)
    imgs = []
    if folder and os.path.commonpath([folder, ENGINE]) == ENGINE:
        rel = os.path.relpath(folder, ENGINE)
        imgs = [os.path.join(rel, f).replace(os.sep, '/') for f in sorted(os.listdir(folder))
                if f.lower().endswith(IMG_EXT) and not f.startswith('.')]
    elif folder:
        print(f'note: images folder {a.images} is not inside engine/; drawing placeholder slides', file=sys.stderr)
    if not imgs: print(f'note: no images found in {a.images}; drawing placeholder slides', file=sys.stderr)

    # beats -> cuts
    beats = detect_beats(os.path.join(ENGINE, audio), DUR)
    source = 'detected'
    if len(beats) < 4:
        p = 60.0 / bpm
        beats = list(np.arange(p, DUR, p)); source = f'grid {bpm} bpm'
    cuts, last = [0.0], 0.0
    for t in beats[::every]:
        if t - last >= MIN_SLIDE and DUR - t >= MIN_SLIDE:
            cuts.append(round(float(t), 3)); last = t
    N = len(cuts)

    # slides
    z = 1.12
    slides = []
    for k in range(N):
        s0 = 1.0 if k % 2 == 0 else z
        vis = '' if k == 0 else 'visibility:hidden;opacity:0;'
        if imgs:
            inner = f'<img class="im" src="{esc(imgs[k % len(imgs)])}" alt="" style="transform:scale({s0})"/>'
        else:
            j = k % 6
            hr = int(accent[1:3], 16) / 255, int(accent[3:5], 16) / 255, int(accent[5:7], 16) / 255
            h0 = colorsys.rgb_to_hls(*hr)[0]
            def hsl(dh, l, s=.65):
                return '#%02x%02x%02x' % tuple(int(c * 255) for c in colorsys.hls_to_rgb((h0 + dh) % 1, l, s))
            c1, c2 = hsl(j * .09, .58), hsl(j * .09 + .12, .22)
            inner = (f'<div class="im ph" style="transform:scale({s0});background:linear-gradient({130 + j * 35}deg,{c1},{c2})">'
                     f'<div class="orb"></div><span>{j + 1:02d}</span></div>')
        slides.append(f'<div class="s" style="z-index:{k + 1};{vis}">{inner}</div>')

    chip = f'<div id="chip"><i style="background:{accent}"></i>{esc(title)}</div>' if title else ''
    fs = 34 if W == 1080 else 38
    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#000}}
.s{{position:absolute;inset:0;overflow:hidden}}
.im{{position:absolute;inset:0;width:{W}px;height:{H}px;object-fit:cover;transform-origin:50% 50%}}
.ph{{display:flex;align-items:center;justify-content:center;overflow:hidden}}
.ph span{{position:relative;font-family:"Poppins",sans-serif;font-weight:800;font-size:{int(min(W, H) * .32)}px;color:rgba(255,255,255,.16);letter-spacing:-6px}}
.orb{{position:absolute;left:18%;top:22%;width:{int(min(W, H) * .7)}px;height:{int(min(W, H) * .7)}px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.28),rgba(255,255,255,0) 70%)}}
#shade{{position:absolute;left:0;top:0;width:{W}px;height:{int(H * .22)}px;z-index:{N + 2};background:linear-gradient(rgba(0,0,0,.38),rgba(0,0,0,0))}}
#fl{{position:absolute;inset:0;z-index:{N + 3};background:#fff;opacity:0}}
#chip{{position:absolute;left:0;top:{int(H * .06)}px;width:{W}px;z-index:{N + 4};text-align:center;font-family:"Poppins",sans-serif;font-weight:600;font-size:{fs}px;color:#fff;opacity:0;white-space:nowrap;text-shadow:0 2px 14px rgba(0,0,0,.45)}}
#chip i{{display:inline-block;width:{fs // 2}px;height:{fs // 2}px;border-radius:50%;margin-right:14px;vertical-align:middle;position:relative;top:-3px}}'''
    js = (f'const CUTS={json.dumps(cuts + [DUR], separators=(",", ":"))};\n'
          'const S=[...document.querySelectorAll(".s")],FL=document.getElementById("fl"),CH=document.getElementById("chip");\n'
          f'S.forEach((s,k)=>{{const t=CUTS[k],d=CUTS[k+1]-t,a=k%2?{z}:1,b=k%2?1:{z};\n'
          '  if(k>0){tl.set(s,{autoAlpha:1},t);tl.set(S[k-1],{autoAlpha:0},t+0.05);\n'
          '    tl.fromTo(FL,{opacity:0.22},{opacity:0,duration:0.15,ease:"none",immediateRender:false},t);}\n'
          '  tl.fromTo(s.firstElementChild,{scale:a},{scale:b,duration:d,ease:"none",immediateRender:false},t);});\n'
          'if(CH)tl.fromTo(CH,{opacity:0,y:-16},{opacity:1,y:0,duration:0.5,ease:"power2.out",immediateRender:false},0.2);\n')
    doc = f'''<!doctype html>
<html lang="ms" data-resolution="{RES}"><head><meta charset="UTF-8"/><meta name="viewport" content="width={W}, height={H}"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="{W}" data-height="{H}">
<audio id="song" src="{esc(audio)}" data-start="0" data-duration="{DUR}" data-track-index="0"></audio>
{chr(10).join(slides)}
<div id="shade"></div><div id="fl"></div>{chip}
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s {W}x{H}, {len(beats)} beats ({source}), {N} slides, '
          f'{len(imgs) or "placeholder"} images')


if __name__ == '__main__':
    main()
