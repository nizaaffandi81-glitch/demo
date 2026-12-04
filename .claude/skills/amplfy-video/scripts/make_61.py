#!/usr/bin/env python3
"""Style 61: meme edit. Classic meme typography: uppercase Anton, white with a heavy black outline, bottom-text
captions (2-4 words), and "top text" above the head at the funny moments. Moments are either a sudden crash zoom onto
the face with a shake, or a freeze frame (the picture holds, near-still and black-and-white, with a crash zoom and a
FREEZE-style label, while the voice keeps running). Every keyword caption word also jolts the frame for a few frames.
Sound effects are NOT included (no audio is generated): the zooms, shakes and freezes are visual only.

Usage (from the project root):
  python3 scripts/make_61.py --words assets/words.json --content content/61.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e61.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives meme-style captions only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#3cff6e",                 # keyword colour and the freeze label (default green)
  "keywords": ["durian", "benci"],     # caption words in the accent colour; each one jolts the frame
  "moments": [                         # funny beats, in time order
    {"at_word": 12, "type": "zoom", "text": "harga naik lagi"},
    {"at_word": 37, "type": "freeze", "text": "bau tu...", "label": "diam sekejap"}
  ]
}
Moment fields: at_word (required), type "zoom" (default) or "freeze", text (optional top text above the head,
cut to 40 characters, shrinks to fit two lines), label (freeze only: small tag, default "FREEZE", cut to 18 characters).
A moment lasts from the start of at_word until the next moment starts, at most 1.4 s (zoom) or 1.2 s (freeze).
"""
import argparse, html, json, math, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
TYPES = ('zoom', 'freeze')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def jitter(i, k): return math.sin(i * 12.9898 + k * 78.233) * 43758.5453 % 1 * 2 - 1   # deterministic -1..1


def top_text(text):
    """Meme top text: one line if short, else two balanced lines; returns (html, font size)."""
    t = text.upper(); ws = t.split()
    if len(t) <= 16 or len(ws) < 2: return esc(t), fit(t, 150, 980, .47, 56)
    best = min(((' '.join(ws[:k]), ' '.join(ws[k:])) for k in range(1, len(ws))), key=lambda p: max(len(p[0]), len(p[1])))
    return esc(best[0]) + '<br/>' + esc(best[1]), fit(max(best, key=len), 120, 980, .47, 50)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e61.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    DUR = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                         os.path.join(ENGINE, clip)]).decode().strip())
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#3cff6e')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#3cff6e", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- moments
    M = CT.get('moments', [])
    if not isinstance(M, list): fail('"moments" must be a list')
    moms, prev = [], -1
    for n, m in enumerate(M):
        wh = f'moment {n}'
        if not isinstance(m, dict): fail(f'{wh}: must be an object like {{"at_word": 5, "type": "zoom"}}')
        i = widx(m.get('at_word'), wh + ' at_word')
        if i <= prev: fail(f'{wh}: at_word must be after the previous moment ({prev})')
        typ = m.get('type', 'zoom')
        if typ not in TYPES: fail(f'{wh}: "type" must be one of {", ".join(TYPES)}, got {typ!r}')
        txt = m.get('text')
        if txt is not None and not str(txt).strip(): fail(f'{wh}: "text" is empty (leave it out instead)')
        prev = i; moms.append(dict(s=round(RAW[i]['start'], 2), type=typ, text=cut(txt, 40) if txt else None,
                                   label=cut(m.get('label') or 'FREEZE', 18).upper()))
    for n, m in enumerate(moms):
        m['e'] = min(m['s'] + (1.4 if m['type'] == 'zoom' else 1.2), moms[n + 1]['s'] if n + 1 < len(moms) else DUR, DUR)
    moms = [m for m in moms if m['e'] - m['s'] >= .3]

    def in_moment(t): return any(m['s'] <= t < m['e'] for m in moms)

    # ---- words -> phrases (max 4 words; raw index kept); whisper splits "2-3"
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    js = 'tl.set("#a-roll",{transformOrigin:"50% 38%",scale:1,x:0,y:0},0);tl.set("#cam",{x:0,y:0,rotation:0},0);\n'
    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p).upper()
        fs = min(fit(text, 92, 1900, .47, 50), fit(max((w['w'] for w in p), key=len).upper(), 92, 960, .5, 40))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"].upper())}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="line" style="font-size:{fs}px">{sp}</div></div>\n')
        for k, w in enumerate(p):
            t = max(s, w['start']); hit = norm(w['w']) in kw
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{accent if hit else "#ffffff"}",duration:.01}},{t:.2f});\n'
            if hit and not in_moment(t):                      # keyword jolt: 3 quick offsets, back to rest
                for j in range(3):
                    js += f'tl.set("#cam",{{x:{jitter(pi * 7 + k, j) * 22:.0f},y:{jitter(pi * 7 + k, j + 3) * 16:.0f}}},{t + j * .04:.2f});'
                js += f'tl.set("#cam",{{x:0,y:0}},{t + .12:.2f});\n'

    # ---- moments: crash zoom + shake, or freeze frame; meme top text
    over = ''
    for n, m in enumerate(moms):
        s, e = m['s'], m['e']
        if m['type'] == 'zoom':
            js += f'tl.to("#a-roll",{{scale:1.3,duration:.07,ease:"power4.out"}},{s:.2f});'
            t, j = s + .07, 0
            while t < min(s + .6, e - .05):
                js += f'tl.set("#cam",{{x:{jitter(n * 31 + j, 1) * 26:.0f},y:{jitter(n * 31 + j, 2) * 20:.0f},rotation:{jitter(n * 31 + j, 3) * 2:.1f}}},{t:.2f});'
                t += .05; j += 1
            js += f'tl.set("#cam",{{x:0,y:0,rotation:0}},{t:.2f});tl.set("#a-roll",{{scale:1}},{e:.2f});\n'
        else:
            over += (f'<video id="fzv{n}" class="clip" src="{esc(clip)}" muted playsinline data-start="{s:.2f}" data-duration="{e - s:.2f}" '
                     f'data-media-start="{s:.2f}" data-playback-rate="0.1" data-track-index="3" data-has-audio="false" '
                     f'style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover;filter:grayscale(1) contrast(1.35)"></video>\n'
                     f'<div class="clip frz" id="fz{n}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="2"><div class="vig"></div><div class="lbl" style="background:{accent}">{esc(m["label"])}</div></div>\n')
            js += (f'tl.set("#fzv{n}",{{transformOrigin:"50% 38%",scale:1}},0);'
                   f'tl.to("#fzv{n}",{{scale:1.3,duration:.08,ease:"power4.out"}},{s:.2f});'
                   f'tl.set("#flash",{{opacity:.85}},{s:.2f});tl.set("#flash",{{opacity:0}},{s + .05:.2f});'
                   f'tl.from("#fz{n} .lbl",{{scale:2.2,rotation:-20,opacity:0,duration:.1,ease:"back.out(2)"}},{s + .05:.2f});\n')
        if m['text']:
            inner, fs = top_text(m['text'])
            over += (f'<div class="clip top" id="tt{n}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="5">'
                     f'<div class="tt" style="font-size:{fs}px">{inner}</div></div>\n')
            js += f'tl.from("#tt{n} .tt",{{scale:.4,duration:.08,ease:"back.out(3)"}},{s:.2f});\n'

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#cam{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}
.frz{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}
.vig{position:absolute;left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse at 50% 42%,rgba(0,0,0,0) 45%,rgba(0,0,0,.7) 100%)}
.lbl{position:absolute;left:60px;top:1300px;padding:8px 22px 12px;font-family:"Anton",sans-serif;font-size:54px;color:#000;transform:rotate(-6deg);border:5px solid #000;white-space:nowrap}
.top{position:absolute;left:0;top:110px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.tt{font-family:"Anton",sans-serif;line-height:1.05;color:#fff;-webkit-text-stroke:12px #000;paint-order:stroke fill;white-space:nowrap}
.cap{position:absolute;left:0;top:1440px;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.line{max-width:1000px;font-family:"Anton",sans-serif;line-height:1.1;color:#fff;-webkit-text-stroke:11px #000;paint-order:stroke fill}
.w{display:inline-block;opacity:0}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{over}</div>
<div id="flash" style="position:absolute;left:0;top:0;width:1080px;height:1920px;background:#fff;opacity:0"></div>
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(moms)} moments')


if __name__ == '__main__':
    main()
