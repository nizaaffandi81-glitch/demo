#!/usr/bin/env python3
"""Style 65: behind the scenes. Full-frame A-roll with a handheld feel (slow deterministic drift and tilt), snap cuts
at every new phrase (instant reframe + one-frame white flash), a generic REC timecode chip top-right, a small slate
chip top-left, small Space Mono label tags above the head, and mono captions on black label strips at the bottom.

Usage (from the project root):
  python3 scripts/make_65.py --words assets/words.json --content content/65.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e65.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives handheld + snap cuts + timecode + captions only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#ff3b30",                 # REC dot, tag edge and keywords (default red)
  "slate": "BTS",                      # short text in the top-left chip (default "BTS"), cut to 14 characters
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "tags": [                            # small label tags above the head, in time order
    {"at_word": 0, "text": "realiti market"}
  ]
}
A tag shows from the start of at_word until the next tag starts, at most 3 s. Tag text is cut to 28 characters.
"""
import argparse, html, json, math, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
FRAMES = [(1.07, 0, 0), (1.16, -26, -30), (1.11, 22, 10)]   # snap-cut framings (scale, x, y), cycled per phrase


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def jitter(i, k): return math.sin(i * 12.9898 + k * 78.233) * 43758.5453 % 1 * 2 - 1   # deterministic -1..1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e65.html'))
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

    accent = CT.get('accent', '#ff3b30')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ff3b30", got {accent!r}')
    slate = cut(CT.get('slate', 'BTS'), 14).upper()
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- words -> phrases (max 4 words; raw index kept)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    # ---- handheld drift: small tweens every 0.7 s on the wrapper (snap cuts scale the video itself)
    js = 'tl.set("#a-roll",{transformOrigin:"50% 36%",scale:1.07,x:0,y:0},0);tl.set("#cam",{x:0,y:0,rotation:0},0);\n'
    t, k = 0.0, 0
    while t < DUR:
        d = min(.7, DUR - t)
        js += (f'tl.to("#cam",{{x:{jitter(k, 1) * 11:.1f},y:{jitter(k, 2) * 8:.1f},rotation:{jitter(k, 3) * .5:.2f},'
               f'duration:{d:.2f},ease:"sine.inOut"}},{t:.2f});')
        t += .7; k += 1
    js += '\n'

    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 54, 1500, .6, 34), fit(max((w['w'] for w in p), key=len), 54, 900, .6, 24))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        for k, w in enumerate(p):
            col = accent if norm(w['w']) in kw else '#ffffff'
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{col}",duration:.01}},{max(s, w["start"]):.2f});\n'
        if pi:                                                                 # snap cut + flash
            sc, x, y = FRAMES[pi % len(FRAMES)]
            js += (f'tl.set("#a-roll",{{scale:{sc},x:{x},y:{y}}},{s:.2f});'
                   f'tl.set("#flash",{{opacity:.35}},{s:.2f});tl.set("#flash",{{opacity:0}},{s + .05:.2f});\n')

    # ---- label tags above the head
    T = CT.get('tags', [])
    if not isinstance(T, list): fail('"tags" must be a list')
    tags, prev = '', -1
    starts = []
    for n, tg in enumerate(T):
        w = f'tag {n}'
        if not isinstance(tg, dict) or not str(tg.get('text', '')).strip(): fail(f'{w}: needs "text"')
        i = widx(tg.get('at_word'), w + ' at_word')
        if i <= prev: fail(f'{w}: at_word must be after the previous tag ({prev})')
        prev = i; starts.append((round(RAW[i]['start'], 2), cut(tg['text'], 28).upper()))
    for n, (s, txt) in enumerate(starts):
        e = min(s + 3, starts[n + 1][0] if n + 1 < len(starts) else DUR, DUR)
        if e - s < .3: continue
        tags += (f'<div class="clip tag" id="tg{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                 f'<span class="tagin" style="border-left-color:{accent}">{esc(txt)}</span></div>\n')
        js += f'tl.from("#tg{n} .tagin",{{x:-40,opacity:0,duration:.08,ease:"none"}},{s:.2f});\n'

    js += (f'const tcv={{v:0}};tl.to(tcv,{{v:{DUR:.2f},duration:{DUR:.2f},ease:"none",onUpdate:()=>{{'
           'const f=Math.floor(tcv.v*25),p=n=>String(n).padStart(2,"0");'
           'document.getElementById("tc").textContent=p(Math.floor(f/90000))+":"+p(Math.floor(f/1500)%60)+":"+p(Math.floor(f/25)%60)+":"+p(f%25);'
           '}},0);\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#cam{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}
.cap{position:absolute;left:0;top:1480px;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:960px;font-family:"Space Mono",monospace;font-weight:700;line-height:1.5;color:#fff}
.w{display:inline-block;margin:0 2px 8px;padding:2px 12px;background:rgba(0,0,0,.82);opacity:.45}
.chip{position:absolute;top:110px;height:64px;padding:0 22px;display:flex;align-items:center;gap:14px;background:rgba(0,0,0,.7);border:2px solid rgba(255,255,255,.55);font-family:"Space Mono",monospace;font-weight:700;font-size:28px;color:#fff;letter-spacing:2px;white-space:nowrap}
.dot{width:18px;height:18px;border-radius:50%}
.tag{position:absolute;left:60px;top:250px;width:960px;height:80px}
.tagin{display:inline-block;padding:12px 20px;background:#fff;color:#111;border-left:10px solid;font-family:"Space Mono",monospace;font-weight:700;font-size:32px;letter-spacing:1px;white-space:nowrap}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&amp;display=block" rel="stylesheet"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video></div>
<div id="flash" style="position:absolute;left:0;top:0;width:1080px;height:1920px;background:#fff;opacity:0"></div>
<div class="chip" style="left:60px">{esc(slate)}</div>
<div class="chip" style="right:60px"><span class="dot" style="background:{accent}"></span>REC <span id="tc">00:00:00:00</span></div>
{tags}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(starts)} tags')


if __name__ == '__main__':
    main()
