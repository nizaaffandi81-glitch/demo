#!/usr/bin/env python3
"""Style 77: podcast audiogram. Audio only (no video): a square cover art on a soft blurred backdrop, show name and
episode title under it, a mirrored bar waveform that moves with the voice, Poppins captions that light up word by word,
and a progress bar with elapsed / total time at the bottom.

Usage (from the project root):
  python3 scripts/make_77.py --words words.json --content content/77.sample.json \
      --audio episode.m4a [--cover cover.jpg] [--out engine/e77.html]
--audio is a file inside engine/ (any format ffmpeg reads). Its ffprobe duration is the video length; words.json
        belongs to it.
--cover is an image inside engine/ (.jpg .jpeg .png .webp). Left out (or not found: a note is printed), a gradient
        cover is drawn from the accent colour with "cover_text" on it.
The waveform is precomputed here: ffmpeg decodes the audio, numpy takes the loudness of every 1/30 s, and the numbers
are written into the page as a data array (no WebAudio at render time, same frames on every render).

CONTENT FILE (content.json). Every field is optional; {} gives cover + waveform + captions.
{
  "accent": "#ff5e8a",                 # waveform, progress bar, generated cover and keywords (default pink)
  "show": "Borak Bisnes",              # podcast name above the title (default none), cut to 30 characters
  "title": "Kenapa company hebat tutup",  # episode title (default none); up to 2 lines, shrinks, then cut with "…"
  "cover_text": "BB",                  # big text on the generated cover (default: initials of "show", else "EP"),
                                       #   cut to 12 characters; ignored when --cover is used
  "keywords": ["tutup", "kos"]         # caption words shown in the accent colour (case/punctuation ignored)
}
"""
import argparse, html, json, os, re, subprocess, sys
import numpy as np

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
FPS, SR, BARS = 30, 12000, 41


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def tint(hexc, k):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(min(255, int(c * k)) for c in (r, g, b))


def envelope(path, dur):
    """Loudness per 1/30 s, 0..1 (95th percentile = 1), fast attack / slow release, 2 decimals."""
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    hop = SR // FPS
    n = max(1, int(round(dur * FPS)))
    x = np.pad(x, (0, max(0, n * hop - len(x))))[:n * hop]
    rms = np.sqrt((x.reshape(n, hop) ** 2).mean(axis=1))
    ref = np.percentile(rms, 95)
    v = np.clip(rms / ref, 0, 1) if ref > 1e-5 else np.zeros(n)
    out, prev = [], 0.0
    for s in v:
        prev = s if s > prev else prev * .78 + s * .22
        out.append(round(float(prev), 2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--audio', required=True); ap.add_argument('--cover')
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e77.html'))
    a = ap.parse_args()
    audio = os.path.basename(a.audio)
    if not os.path.exists(os.path.join(ENGINE, audio)): sys.exit(f'audio {audio} must be in engine/')
    DUR = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                         os.path.join(ENGINE, audio)]).decode().strip())
    cover = os.path.basename(a.cover) if a.cover else None
    if cover and (not os.path.exists(os.path.join(ENGINE, cover)) or
                  not cover.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))):
        print(f'note: cover {cover} not found in engine/ (or not .jpg/.png/.webp); drawing a gradient cover', file=sys.stderr)
        cover = None
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#ff5e8a')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ff5e8a", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    show = cut(CT.get('show', ''), 30)
    title = ' '.join(str(CT.get('title', '')).split())
    ctext = CT.get('cover_text')
    if ctext is None: ctext = ''.join(w[0] for w in show.split()[:3] if w[0].isalnum()).upper() or 'EP'
    ctext = cut(ctext, 12)

    # ---- words -> phrases (max 4 words)
    ws = []
    for w in RAW:
        if w['start'] >= DUR - .05: break
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 64, 1800, .58, 36), fit(max((w['w'] for w in p), key=len), 64, 940, .62, 26))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:20,opacity:0,duration:.18,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            col = accent if norm(w['w']) in kw else '#ffffff'
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{col}",duration:.06}},{max(s, w["start"]):.2f});\n'

    # ---- waveform + progress: one proxy over the whole duration; bar k looks back |k-mid| frames (ripple from centre)
    amp = envelope(os.path.join(ENGINE, audio), DUR)
    mid = BARS // 2
    bars = ''.join(f'<div class="bar" style="left:{k * 22}px"></div>' for k in range(BARS))
    tot = f'{int(DUR) // 60}:{int(DUR) % 60:02d}'
    js += (f'const AMP={json.dumps(amp, separators=(",", ":"))};\n'
           f'const BR=[...document.querySelectorAll(".bar")],PG=document.getElementById("pfill"),EL=document.getElementById("el");\n'
           f'const pv={{v:0}};const wave=()=>{{const f=Math.min(AMP.length-1,Math.floor(pv.v*{FPS}));'
           f'BR.forEach((b,k)=>{{const d=Math.abs(k-{mid});const a=AMP[Math.max(0,f-d)]*(1-d/{mid + 8});'
           f'b.style.transform="scaleY("+(0.06+0.94*a).toFixed(3)+")";}});'
           f'PG.style.transform="scaleX("+(pv.v/{DUR:.3f}).toFixed(4)+")";'
           f'const s=Math.floor(pv.v);EL.textContent=Math.floor(s/60)+":"+String(s%60).padStart(2,"0");}};\n'
           f'tl.to(pv,{{v:{DUR:.3f},duration:{DUR:.3f},ease:"none",onUpdate:wave}},0);\n')

    if cover:
        art = f'<img class="art" src="{esc(cover)}" alt=""/>'
        backdrop = f'<img id="bgimg" src="{esc(cover)}" alt=""/>'
    else:
        cf = fit(ctext, 260, 600, .62, 70)
        art = (f'<div class="art gen" style="background:linear-gradient(140deg,{tint(accent, 1.25)},{accent} 45%,{tint(accent, .35)})">'
               f'<div class="ring"></div><span style="font-size:{cf}px">{esc(ctext)}</span></div>')
        backdrop = ''
    meta = ''
    if show: meta += f'<div class="show" style="color:{accent}">{esc(show.upper())}</div>'
    if title:
        tf = fit(title, 58, 1760, .56, 38); title = cut(title, int(1760 / (tf * .56)))
        meta += f'<div class="title" style="font-size:{tf}px">{esc(title)}</div>'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#0c0c10}}
#bg{{position:absolute;inset:0;background:radial-gradient(1000px 900px at 50% 20%,{tint(accent, .45)},#0c0c10 72%)}}
#bgimg{{position:absolute;left:-120px;top:-120px;width:1320px;height:2160px;object-fit:cover;filter:blur(60px) brightness(.45)}}
.art{{position:absolute;left:190px;top:200px;width:700px;height:700px;border-radius:36px;object-fit:cover;box-shadow:0 40px 90px rgba(0,0,0,.6)}}
.gen{{display:flex;align-items:center;justify-content:center;overflow:hidden}}
.gen span{{position:relative;font-family:"Poppins",sans-serif;font-weight:800;color:#fff;letter-spacing:-4px;white-space:nowrap;text-shadow:0 10px 40px rgba(0,0,0,.35)}}
.ring{{position:absolute;left:-140px;top:-140px;width:980px;height:980px;border-radius:50%;background:repeating-radial-gradient(circle,rgba(255,255,255,.10) 0 3px,transparent 3px 46px)}}
#meta{{position:absolute;left:90px;top:950px;width:900px;text-align:center;font-family:"Poppins",sans-serif;color:#fff}}
.show{{font-weight:700;font-size:30px;letter-spacing:5px;margin-bottom:8px;white-space:nowrap}}
.title{{font-weight:700;line-height:1.2;max-height:2.4em;overflow:hidden}}
#wave{{position:absolute;left:{(1080 - (BARS * 22 - 8)) // 2}px;top:1150px;width:{BARS * 22 - 8}px;height:220px}}
.bar{{position:absolute;top:0;width:14px;height:220px;border-radius:7px;background:{accent};transform:scaleY(.06)}}
.cap{{position:absolute;left:0;top:1430px;width:1080px;height:230px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:960px;font-family:"Poppins",sans-serif;font-weight:700;line-height:1.25;color:#fff}}
.w{{display:inline-block;margin:0 6px;opacity:.35}}
#prog{{position:absolute;left:90px;top:1730px;width:900px;height:10px;border-radius:5px;background:rgba(255,255,255,.18);overflow:hidden}}
#pfill{{position:absolute;inset:0;background:{accent};transform-origin:0 50%;transform:scaleX(0)}}
.tm{{position:absolute;top:1756px;font-family:"Poppins",sans-serif;font-weight:600;font-size:28px;color:rgba(255,255,255,.7)}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<audio id="pod" src="{esc(audio)}" data-start="0" data-duration="{DUR}" data-track-index="0"></audio>
<div id="bg"></div>{backdrop}
{art}
<div id="meta">{meta}</div>
<div id="wave">{bars}</div>
{caps}<div id="prog"><div id="pfill"></div></div>
<div class="tm" id="el" style="left:90px">0:00</div><div class="tm" style="right:90px">{tot}</div>
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(amp)} waveform frames, cover {cover or "generated"}')


if __name__ == '__main__':
    main()
