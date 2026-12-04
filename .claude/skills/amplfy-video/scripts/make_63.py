#!/usr/bin/env python3
"""Style 63: split duet. Two videos side by side in rounded portrait panels, playing in sync from 0 s, a name label at
the foot of each panel, an optional title bar on top, and Inter captions underneath where each word lights up as it
is spoken. The side that is "in focus" gets an accent border; the other side dims a little.

Usage (from the project root):
  python3 scripts/make_63.py --words assets/words.json --content content/63.sample.json \
      --clip talk-clip-sdr.mp4 --clip2 other-clip.mp4 [--out engine/e63.html]
--clip  is the LEFT video, a file inside engine/. Its sound is the video's sound and words.json belongs to it.
--clip2 is the RIGHT video, a file inside engine/. It plays muted, in sync from 0 s.
Video length = the shorter of the two clips (ffprobe durations). Words after the end are dropped.

CONTENT FILE (content.json). Every field is optional; {} gives two synced panels + captions only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#7c5cff",                 # focus border, label dot and keywords (default violet)
  "title": "Reaksi: company tutup",    # text in the top bar (default none: no bar), shrinks to fit, then cut with "…"
  "left_label": "Saya",                # name tag on the left panel (default none), cut to 18 characters
  "right_label": "Kawan",              # name tag on the right panel (default none), cut to 18 characters
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "focus": [                           # who is in focus, in time order (default: both all the way)
    {"at_word": 0, "side": "left"},    # side: "left" | "right" | "both"; holds until the next focus entry
    {"at_word": 20, "side": "right"}
  ]
}
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
PX, PY, PW, PH = 36, 300, 498, 1180          # left panel box; right panel at 1080-PX-PW


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                          path]).decode().strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--clip2', required=True)
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e63.html'))
    a = ap.parse_args()
    clips = []
    for c in (a.clip, a.clip2):
        c = os.path.basename(c)
        if not os.path.exists(os.path.join(ENGINE, c)): sys.exit(f'clip {c} must be in engine/')
        clips.append(c)
    DUR = round(min(dur(os.path.join(ENGINE, c)) for c in clips), 3)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#7c5cff')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#7c5cff", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    title = ' '.join(str(CT.get('title', '')).split())
    labels = [cut(CT.get(k, ''), 18) for k in ('left_label', 'right_label')]

    # ---- focus changes
    F = CT.get('focus', [])
    if not isinstance(F, list): fail('"focus" must be a list')
    focus, prev = [], -1
    for n, fc in enumerate(F):
        w = f'focus {n}'
        if not isinstance(fc, dict): fail(f'{w}: must be an object like {{"at_word": 0, "side": "left"}}')
        i = widx(fc.get('at_word'), w + ' at_word')
        if i <= prev: fail(f'{w}: at_word must be after the previous focus entry ({prev})')
        side = fc.get('side')
        if side not in ('left', 'right', 'both'): fail(f'{w}: "side" must be one of left, right, both')
        prev = i
        t = 0.0 if not focus else round(RAW[i]['start'], 2)
        if t < DUR: focus.append((t, side))

    # ---- words -> phrases (max 4 words), dropped past the end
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
        fs = min(fit(text, 62, 1900, .56, 36), fit(max((w['w'] for w in p), key=len), 62, 960, .6, 26))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:24,opacity:0,duration:.18,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            col = accent if norm(w['w']) in kw else '#ffffff'
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{col}",duration:.08}},{max(s, w["start"]):.2f});\n'

    # ---- focus: border + dim
    def state(side, me):
        on = side in ('both', me)
        return f'{{borderColor:"{accent if on and side != "both" else "rgba(255,255,255,.18)"}",opacity:{1 if on else .55},duration:.25}}'
    js += 'tl.set(["#pl","#pr"],{borderColor:"rgba(255,255,255,.18)",opacity:1},0);\n'
    for t, side in focus:
        js += f'tl.to("#pl",{state(side, "left")},{t});tl.to("#pr",{state(side, "right")},{t});\n'

    top = ''
    if title:
        tf = fit(title, 58, 920, .56, 34); title = cut(title, int(920 / (tf * .56)))
        top = (f'<div class="tbar"><span class="tdot" style="background:{accent}"></span>'
               f'<span style="font-size:{tf}px">{esc(title)}</span></div>')
        js += 'tl.from(".tbar",{y:-40,opacity:0,duration:.4,ease:"power3.out",immediateRender:false},.1);\n'

    def panel(pid, x, clip, label, audio):
        snd = 'data-has-audio="true"' if audio else 'muted'
        lab = (f'<div class="lab"><span class="ldot" style="background:{accent}"></span>{esc(label)}</div>' if label else '')
        return (f'<div class="pan" id="{pid}" style="left:{x}px">'
                f'<video id="v{pid}" class="clip" src="{esc(clip)}" playsinline {snd} data-start="0" data-duration="{DUR}" '
                f'data-track-index="{0 if audio else 1}" style="position:absolute;left:0;top:0;width:100%;height:100%;'
                f'object-fit:cover;object-position:50% 35%"></video>{lab}</div>')

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#0d0d12}}
#bg{{position:absolute;inset:0;background:radial-gradient(900px 700px at 50% 0%,#24243a,#0d0d12 70%)}}
.pan{{position:absolute;top:{PY}px;width:{PW}px;height:{PH}px;border-radius:34px;overflow:hidden;border:6px solid rgba(255,255,255,.18);background:#000}}
.lab{{position:absolute;left:18px;bottom:18px;max-width:{PW - 36}px;padding:10px 20px;border-radius:999px;background:rgba(0,0,0,.66);display:flex;align-items:center;gap:12px;font-family:"Inter",sans-serif;font-weight:700;font-size:30px;color:#fff;white-space:nowrap}}
.ldot{{width:14px;height:14px;border-radius:50%;flex:none}}
.tbar{{position:absolute;left:0;top:150px;width:1080px;display:flex;justify-content:center;align-items:center;gap:18px;font-family:"Inter",sans-serif;font-weight:800;color:#fff;white-space:nowrap;letter-spacing:-.5px}}
.tdot{{width:20px;height:20px;border-radius:6px;flex:none}}
.cap{{position:absolute;left:0;top:{PY + PH + 50}px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:980px;font-family:"Inter",sans-serif;font-weight:800;line-height:1.25;color:#fff;letter-spacing:-.5px}}
.w{{display:inline-block;margin:0 6px;opacity:.38}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="bg"></div>
{top}
{panel("pl", PX, clips[0], labels[0], True)}
{panel("pr", 1080 - PX - PW, clips[1], labels[1], False)}
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(focus)} focus changes')


if __name__ == '__main__':
    main()
