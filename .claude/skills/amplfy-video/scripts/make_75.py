#!/usr/bin/env python3
"""Style 75: podcast clip with waveform. Two rounded camera frames side by side (speaker A left, speaker B right) on a
clean dark background, name tags inside each frame, the frame of whoever is speaking lights up in that speaker's
colour while the other dims, a scrolling bar waveform under the frames moves with the voice, and Inter captions light
up word by word (the speaker's name sits above each caption). No audio is generated.

Usage (from the project root):
  python3 scripts/make_75.py --words assets/words.json --content content/75.sample.json \
      --clip talk-clip-sdr.mp4 [--clip2 cam2.mp4] [--out engine/e75.html]
--clip  a video inside engine/. Its ffprobe duration is the video length and ITS audio is the sound of the video;
        words.json belongs to that audio.
--clip2 optional second camera inside engine/ (same length as --clip; its audio is not used). With --clip2, frame A
        shows --clip and frame B shows --clip2, each filling its frame. Without --clip2, both frames come from --clip:
        with "split_crop": true (default) frame A shows the LEFT half of the picture and frame B the RIGHT half
        (one wide camera with both people); with "split_crop": false both frames show the whole picture.
Who speaks when comes ONLY from content "turns" (no audio diarization).
The waveform is precomputed here: ffmpeg decodes the audio of --clip, numpy takes the loudness of every 1/30 s, and the
numbers are written into the page as a data array (same frames on every render). A clip without audio gives a flat line.

CONTENT FILE (content.json). Every field is optional; {} gives both frames + waveform + captions, everything speaker A.
Word numbers ("from_word") are 0-based indexes into words.json "words".
{
  "shape": "portrait",                 # "portrait" = 1080x1920 (default) or "square" = 1080x1080
  "title": "Kenapa company hebat tutup",  # headline above the frames (default none); shrinks, then cut with "…"
  "split_crop": true,                  # single --clip only: true = left half / right half (default), false = whole picture
  "speakers": {                        # name tags (default: no tag) and colours
    "A": {"name": "Aiman", "role": "Host", "color": "#22d3ee"},      # name cut to 20 chars, role to 30
    "B": {"name": "Dr. Sarah", "role": "Pakar bisnes", "color": "#f472b6"}   # color default A cyan, B pink
  },
  "turns": [                           # who is speaking; each turn lasts until the next one starts
    {"from_word": 0, "speaker": "A"},  # speaker is "A" or "B"; from_word strictly increasing
    {"from_word": 19, "speaker": "B"}
  ]
}
Words before the first turn (or all words when "turns" is missing) belong to speaker A. A turn switches at the start
of its from_word. Captions never mix two speakers: a caption line breaks where a turn starts.
"""
import argparse, html, json, os, re, subprocess, sys
import numpy as np

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
FPS, SR, BARS, STEP = 30, 12000, 60, 2
DEFCOL = {'A': '#22d3ee', 'B': '#f472b6'}


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def dur_of(p): return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())


def envelope(path, dur):
    """Loudness per 1/30 s, 0..1 (95th percentile = 1), fast attack / slow release, 2 decimals."""
    n = max(1, int(round(dur * FPS)))
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
    if r.returncode or not r.stdout:
        print('note: --clip has no readable audio; the waveform stays flat', file=sys.stderr); return [0] * n
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768
    hop = SR // FPS
    x = np.pad(x, (0, max(0, n * hop - len(x))))[:n * hop]
    rms = np.sqrt((x.reshape(n, hop) ** 2).mean(axis=1))
    ref = np.percentile(rms, 95)
    v = np.clip(rms / ref, 0, 1) if ref > 1e-5 else np.zeros(n)
    out, prev = [], 0.0
    for s in v:
        prev = s if s > prev else prev * .7 + s * .3
        out.append(round(float(prev), 2))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--clip2')
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e75.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    clip2 = os.path.basename(a.clip2) if a.clip2 else None
    if clip2 and not os.path.exists(os.path.join(ENGINE, clip2)): sys.exit(f'clip2 {clip2} must be in engine/')
    DUR = dur_of(os.path.join(ENGINE, clip))
    if clip2 and abs(dur_of(os.path.join(ENGINE, clip2)) - DUR) > .5:
        print('note: --clip2 length differs from --clip; the video follows --clip', file=sys.stderr)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    shape = CT.get('shape', 'portrait')
    if shape not in ('portrait', 'square'): fail(f'"shape" must be "portrait" or "square", got {shape!r}')
    H = 1920 if shape == 'portrait' else 1080
    split_crop = CT.get('split_crop', True)
    if not isinstance(split_crop, bool): fail('"split_crop" must be true or false')
    if 'title' in CT and not isinstance(CT['title'], (str, int, float)): fail('"title" must be text')
    title = ' '.join(str(CT.get('title', '')).split())

    # ---- speakers + turns
    SPK = CT.get('speakers', {})
    if not isinstance(SPK, dict): fail('"speakers" must be an object like {"A": {"name": "..."}, "B": {...}}')
    for k in SPK:
        if k not in ('A', 'B'): fail(f'speakers: only "A" and "B" are allowed, got {k!r}')
    name, role, col = {}, {}, {}
    for k in ('A', 'B'):
        s = SPK.get(k, {})
        if not isinstance(s, dict): fail(f'speakers.{k} must be an object like {{"name": "Aiman", "role": "Host"}}')
        for f in ('name', 'role'):
            if f in s and not isinstance(s[f], (str, int, float)): fail(f'speakers.{k}.{f} must be text')
        name[k] = cut(s.get('name', ''), 20); role[k] = cut(s.get('role', ''), 30)
        c = s.get('color', DEFCOL[k])
        if not isinstance(c, str) or not HEX.match(c): fail(f'speakers.{k}.color must look like "#22d3ee", got {c!r}')
        col[k] = c
    TR = CT.get('turns', [])
    if not isinstance(TR, list): fail('"turns" must be a list like [{"from_word": 0, "speaker": "A"}]')
    spk, prev = ['A'] * N, -1
    for n, t in enumerate(TR):
        if not isinstance(t, dict): fail(f'turn {n}: must be an object like {{"from_word": 0, "speaker": "A"}}')
        f = t.get('from_word')
        if not isinstance(f, int) or isinstance(f, bool) or not 0 <= f < N: fail(f'turn {n}: from_word must be a word number 0..{N - 1}, got {f!r}')
        if f <= prev: fail(f'turn {n}: from_word must be greater than the previous turn\'s ({prev})')
        if t.get('speaker') not in ('A', 'B'): fail(f'turn {n}: speaker must be "A" or "B", got {t.get("speaker")!r}')
        for i in range(f, N): spk[i] = t['speaker']
        prev = f
    SEG = []                                         # (start_s, speaker), merged, first at 0
    for i in range(N):
        if RAW[i]['start'] >= DUR - .05: break
        if not SEG: SEG.append((0.0, spk[i]))
        elif spk[i] != SEG[-1][1]: SEG.append((round(RAW[i]['start'], 2), spk[i]))
    if not SEG: SEG = [(0.0, 'A')]

    # ---- words -> phrases (max 4 words; break at turn changes)
    ws = []
    for i, w in enumerate(RAW):
        if w['start'] >= DUR - .05: break
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t) and ws[-1]['spk'] == spk[i]:   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, spk=spk[i], start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4 or w['spk'] != cur[-1]['spk']): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    # ---- layout
    sq = shape == 'square'
    FW, FH, FT = 500, (500 if sq else 720), (150 if sq else 380)
    WY, WH = (680, 120) if sq else (1160, 200)
    CY = 840 if sq else 1430
    FX = {'A': 30, 'B': 550}

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        k = p[0]['spk']
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 60, 1800, .56, 34), fit(max((w['w'] for w in p), key=len), 60, 940, .6, 24))
        sp = ''.join(f'<span class="w" id="w{pi}_{j}">{esc(w["w"])}</span> ' for j, w in enumerate(p))
        lab = f'<div class="who" style="color:{col[k]}">{esc(name[k].upper())}</div>' if name[k] else ''
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'{lab}<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi}",{{y:16,opacity:0,duration:.18,ease:"power2.out"}},{s:.2f});\n'
        for j, w in enumerate(p):
            js += f'tl.set("#w{pi}_{j}",{{opacity:1}},{max(s, w["start"]):.2f});'
        js += '\n'

    # ---- speaker highlight: active frame ring on + undimmed, other dimmed; waveform takes the speaker's colour
    for n, (t, k) in enumerate(SEG):
        o = 'B' if k == 'A' else 'A'
        d = 0 if n == 0 else .25
        js += (f'tl.fromTo("#ring{k}",{{opacity:0}},{{opacity:1,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#dim{k}",{{opacity:.55}},{{opacity:0,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#ring{o}",{{opacity:1}},{{opacity:0,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#dim{o}",{{opacity:0}},{{opacity:.55,duration:{d},immediateRender:false}},{t});'
               f'tl.set("#wave",{{color:"{col[k]}"}},{t});\n')

    # ---- scrolling waveform: rightmost bar = now, each bar to the left is STEP frames older
    amp = envelope(os.path.join(ENGINE, clip), DUR)
    bars = ''.join(f'<div class="bar" style="left:{k * 16}px;opacity:{.25 + .75 * k / (BARS - 1):.2f}"></div>' for k in range(BARS))
    js += (f'const AMP={json.dumps(amp, separators=(",", ":"))};\n'
           f'const BR=[...document.querySelectorAll(".bar")];const pv={{v:0}};\n'
           f'const wave=()=>{{const f=Math.min(AMP.length-1,Math.floor(pv.v*{FPS}));'
           f'BR.forEach((b,k)=>{{const i=f-({BARS - 1}-k)*{STEP};const a=i<0?0:AMP[i];'
           f'b.style.transform="scaleY("+(0.05+0.95*a).toFixed(3)+")";}});}};\n'
           f'tl.to(pv,{{v:{DUR:.3f},duration:{DUR:.3f},ease:"none",onUpdate:wave}},0);\n')

    # ---- frames
    frames = ''
    for k in ('A', 'B'):
        if clip2:
            src, vl, vw = (clip if k == 'A' else clip2), 0, FW
        elif split_crop:
            src, vl, vw = clip, (0 if k == 'A' else -FW), FW * 2
        else:
            src, vl, vw = clip, 0, FW
        audio = 'data-has-audio="true"' if k == 'A' else 'muted data-has-audio="false"'
        tag = ''
        if name[k] or role[k]:
            tag = (f'<div class="tag"><div class="nm"><span class="dot" style="background:{col[k]}"></span>{esc(name[k])}</div>'
                   + (f'<div class="rl">{esc(role[k])}</div>' if role[k] else '') + '</div>')
        frames += (f'<div class="frame" style="left:{FX[k]}px">'
                   f'<video id="v{k}" class="clip" src="{esc(src)}" playsinline data-start="0" data-duration="{DUR}" '
                   f'data-track-index="{0 if k == "A" else 1}" {audio} style="position:absolute;left:{vl}px;top:0;width:{vw}px;'
                   f'height:{FH}px;object-fit:cover;object-position:50% 35%"></video>'
                   f'<div class="shade"></div>{tag}<div class="dim" id="dim{k}"></div>'
                   f'<div class="ring" id="ring{k}" style="border-color:{col[k]};box-shadow:inset 0 0 40px {col[k]}66"></div></div>\n')

    head = ''
    if title:
        tf = fit(title, 56 if sq else 64, 960 if sq else 1880, .56, 34)
        lines = 1 if sq else 2
        title = cut(title, int(960 / (tf * .56)) * lines)
        head = f'<div class="title" style="font-size:{tf}px;max-height:{1.2 * lines:.1f}em">{esc(title)}</div>'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:{H}px;overflow:hidden;background:#0b0c10}}
#bg{{position:absolute;inset:0;background:radial-gradient(900px 700px at 50% {FT + FH // 2}px,#1a1d26,#0b0c10 75%)}}
.title{{position:absolute;left:60px;top:{40 if sq else 150}px;width:960px;height:{80 if sq else 180}px;display:flex;align-items:center;justify-content:center;text-align:center;font-family:"Inter",sans-serif;font-weight:800;line-height:1.2;color:#fff;overflow:hidden;letter-spacing:-1px}}
.frame{{position:absolute;top:{FT}px;width:{FW}px;height:{FH}px;border-radius:30px;overflow:hidden;background:#000}}
.shade{{position:absolute;left:0;bottom:0;width:100%;height:200px;background:linear-gradient(rgba(0,0,0,0),rgba(0,0,0,.75))}}
.tag{{position:absolute;left:28px;bottom:26px;width:{FW - 56}px;font-family:"Inter",sans-serif;color:#fff;white-space:nowrap;overflow:hidden}}
.nm{{font-weight:700;font-size:32px;display:flex;align-items:center;gap:12px}}
.dot{{width:14px;height:14px;border-radius:50%;flex:none}}
.rl{{font-weight:500;font-size:24px;color:rgba(255,255,255,.75);margin-top:4px;padding-left:26px}}
.dim{{position:absolute;inset:0;background:#05060a;opacity:.55}}
.ring{{position:absolute;inset:0;border:6px solid;border-radius:30px;opacity:0}}
#wave{{position:absolute;left:{(1080 - (BARS * 16 - 6)) // 2}px;top:{WY}px;width:{BARS * 16 - 6}px;height:{WH}px;color:{col[SEG[0][1]]}}}
.bar{{position:absolute;top:0;width:10px;height:{WH}px;border-radius:5px;background:currentColor;transform:scaleY(.05)}}
.cap{{position:absolute;left:0;top:{CY}px;width:1080px;height:{200 if sq else 260}px;display:flex;flex-direction:column;align-items:center;text-align:center}}
.who{{font-family:"Inter",sans-serif;font-weight:700;font-size:26px;letter-spacing:4px;margin-bottom:10px;white-space:nowrap}}
.box{{max-width:960px;font-family:"Inter",sans-serif;font-weight:700;line-height:1.22;color:#fff}}
.w{{opacity:.35}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="{shape}"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height={H}"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="{H}">
<div id="bg"></div>
{head}
{frames}<div id="wave">{bars}</div>
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {shape} {DUR:.2f}s, {len(ph)} phrases, turns {[(t, k) for t, k in SEG]}, '
          f'frames from {"--clip + --clip2" if clip2 else ("--clip halves" if split_crop else "--clip whole")}')


if __name__ == '__main__':
    main()
