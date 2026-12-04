#!/usr/bin/env python3
"""Style 57: screen-recording tutorial. The clip (a screen recording or a talking clip) plays full-frame; a generated
mouse cursor glides to a region, clicks (ripple rings), a highlight box frames the region and the frame zooms in on
it, then zooms back out (video and the #stage overlay get the same transform, so cursor/box zoom with it). Numbered step badges (top-left) follow the steps of the tutorial. Clean Inter captions in
a dark pill at the bottom; the word being spoken gets an accent highlight.

Usage (from the project root):
  python3 scripts/make_57.py --words assets/words.json --content content/57.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e57.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word") are 0-based indexes into words.json "words".
{
  "accent": "#3b82f6",               # highlight box, click ripples, step numbers, spoken-word highlight (default blue)
  "keywords": ["setting", "save"],   # caption words always shown in the accent colour (case/punctuation ignored)
  "steps": [                         # numbered badges, numbered 1, 2, 3... in order; each stays until the next one
    {"at_word": 0, "text": "Buka menu tetapan"}
  ],
  "zooms": [                         # cursor clicks a region, box + zoom in, held until word to_word ends
    {"from_word": 4, "to_word": 11, "region": "top-right"}
  ]
}
region: one cell of a 3x3 grid over the frame: "top-left", "top", "top-right", "left", "center", "right",
"bottom-left", "bottom", "bottom-right" (default "center"). Zooms are in time order, no overlaps, each at least 1 s
(from the start of from_word until the start of word to_word+1, or the end of the clip).
Text rules: step text shrinks to fit one line, then is cut with "…". Steps must be in increasing at_word order.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
REGIONS = {'top-left': (0, 0), 'top': (1, 0), 'top-right': (2, 0), 'left': (0, 1), 'center': (1, 1), 'right': (2, 1),
           'bottom-left': (0, 2), 'bottom': (1, 2), 'bottom-right': (2, 2)}      # (column, row) of a 3x3 grid
ZOOM = 1.8
CURSOR = ('<svg width="64" height="64" viewBox="0 0 24 24"><path d="M3 2 L3 19 L7.5 15 L10.5 22 L13.5 20.8 L10.6 14 L17 14 Z" '
          'fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#3b82f6", got {v!r}')
    return v


def region(v, where):
    v = 'center' if v is None else str(v).strip().lower()
    if v not in REGIONS: fail(f'{where}: "region" must be one of {", ".join(REGIONS)}')
    return REGIONS[v]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e57.html'))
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

    accent = color(CT.get('accent'), 'accent', '#3b82f6')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- words -> phrases (max 5 words; raw index kept)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 5): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 60, 1700, .58, 38), fit(max((w['w'] for w in p), key=len), 60, 900, .62, 28))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}"' + (f' style="color:{accent}"' if norm(w['w']) in kw else '')
                     + f'>{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:16,opacity:0,duration:.15,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            ws_ = max(s, w['start']); we = p[k + 1]['start'] if k + 1 < len(p) else e
            js += (f'tl.to("#w{pi}_{k}",{{backgroundColor:"{accent}",color:"#ffffff",duration:.05}},{ws_:.2f});'
                   f'tl.to("#w{pi}_{k}",{{backgroundColor:"rgba(0,0,0,0)",color:"{accent if norm(w["w"]) in kw else "#ffffff"}",duration:.05}},{max(ws_ + .05, we - .05):.2f});\n')

    # ---- zooms: cursor glide -> click ripple -> highlight box -> zoom in -> zoom out
    Z = CT.get('zooms', [])
    if not isinstance(Z, list): fail('"zooms" must be a list')
    stage, prev, prev_e, cx, cy = '', -1, 0.0, 760, 1250   # cursor starts lower right
    if Z: js += f'tl.set("#cur",{{x:{cx},y:{cy},opacity:0}},0);\n'
    for n, z in enumerate(Z):
        w = f'zoom {n}'
        if not isinstance(z, dict): fail(f'{w}: must be an object like {{"from_word": 4, "to_word": 11, "region": "top"}}')
        f, to = widx(z.get('from_word'), w + ' from_word'), widx(z.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous zoom (from_word must be > {prev})')
        prev = to
        s = round(RAW[f]['start'], 2); e = round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR
        if e - s < 1: fail(f'{w}: lasts only {e - s:.1f}s; cover more words (min 1 s)')
        c, r = region(z.get('region'), w)
        bx, by, bw, bh = c * 360 + 30, r * 640 + 50, 300, 540
        tx, ty = bx + bw // 2, by + bh // 2
        stage += (f'<div class="hb" id="hb{n}" style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;border-color:{accent};box-shadow:0 0 28px {accent}"></div>'
                  + ''.join(f'<div class="rp" id="rp{n}_{k}" style="left:{tx - 60}px;top:{ty - 60}px;border-color:{accent}"></div>' for k in (0, 1)))
        t0 = max(prev_e, s - .6)
        if n == 0: js += f'tl.to("#cur",{{opacity:1,duration:.15}},{t0:.2f});'
        js += (f'tl.to("#cur",{{x:{tx},y:{ty},duration:{max(.15, s - .05 - t0):.2f},ease:"power2.inOut"}},{t0:.2f});'
               f'tl.to("#cur",{{scale:.82,duration:.07,yoyo:true,repeat:1}},{s:.2f});'
               + ''.join(f'tl.fromTo("#rp{n}_{k}",{{scale:.2,opacity:.9}},{{scale:2.2,opacity:0,duration:.55,ease:"power2.out",immediateRender:false}},{s + k * .12:.2f});' for k in (0, 1))
               + f'tl.fromTo("#hb{n}",{{scale:1.15,opacity:0}},{{scale:1,opacity:1,duration:.25,ease:"back.out(2)",immediateRender:false}},{s + .1:.2f});'
               f'tl.set(["#a-roll","#stage"],{{transformOrigin:"{c * 50}% {r * 50}%"}},{s:.2f});'
               f'tl.to(["#a-roll","#stage"],{{scale:{ZOOM},duration:.5,ease:"power2.inOut"}},{s + .15:.2f});\n')
        if e < DUR:
            js += (f'tl.to(["#a-roll","#stage"],{{scale:1,duration:.4,ease:"power2.inOut"}},{e - .4:.2f});'
                   f'tl.to("#hb{n}",{{opacity:0,duration:.2}},{e - .4:.2f});\n')
        prev_e = e

    # ---- step badges
    S = CT.get('steps', [])
    if not isinstance(S, list): fail('"steps" must be a list')
    steps, last = '', -1
    for n, st in enumerate(S):
        w = f'step {n + 1}'
        if not isinstance(st, dict) or not str(st.get('text', '')).strip(): fail(f'{w}: needs "text"')
        i = widx(st.get('at_word'), w + ' at_word')
        if i <= last: fail(f'{w}: at_word must be larger than the previous step\'s at_word ({last})')
        last = i
        s = round(RAW[i]['start'], 2)
        nxt = S[n + 1].get('at_word') if n + 1 < len(S) and isinstance(S[n + 1], dict) else None
        e = round(RAW[nxt]['start'], 2) if isinstance(nxt, int) and not isinstance(nxt, bool) and i < nxt < N else DUR
        txt = ' '.join(str(st['text']).split())
        fs = fit(txt, 46, 740, .56, 32)
        txt = cut(txt, int(740 / (fs * .56)))
        steps += (f'<div class="clip sb" id="sb{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                  f'<div class="num" style="background:{accent}">{n + 1}</div><div class="lbl"><div class="k" style="color:{accent}">LANGKAH {n + 1}</div>'
                  f'<div class="t" style="font-size:{fs}px">{esc(txt)}</div></div></div>\n')
        js += (f'tl.from("#sb{n}",{{x:-80,opacity:0,duration:.3,ease:"power3.out"}},{s:.2f});'
               f'tl.from("#sb{n} .num",{{scale:0,duration:.3,ease:"back.out(2.5)"}},{s + .1:.2f});\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#stage{position:absolute;left:0;top:0;width:1080px;height:1920px}
.hb{position:absolute;border:7px solid;border-radius:22px;opacity:0}
.rp{position:absolute;width:120px;height:120px;border:8px solid;border-radius:50%;opacity:0}
#cur{position:absolute;left:0;top:0;width:64px;height:64px;transform-origin:0 0;filter:drop-shadow(0 4px 6px rgba(0,0,0,.45))}
.cap{position:absolute;left:0;top:1500px;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:960px;padding:16px 24px;border-radius:24px;background:rgba(17,24,39,.86);font-family:"Inter",sans-serif;font-weight:700;line-height:1.3;color:#fff}
.w{display:inline-block;padding:0 8px;margin:2px 0;border-radius:10px}
.sb{position:absolute;left:50px;top:130px;height:120px;display:flex;align-items:center;gap:22px}
.num{width:96px;height:96px;border-radius:50%;color:#fff;font-family:"Inter",sans-serif;font-weight:800;font-size:52px;display:flex;align-items:center;justify-content:center;box-shadow:0 8px 20px rgba(0,0,0,.35)}
.lbl{background:#fff;border-radius:20px;padding:12px 26px;max-width:820px;box-shadow:0 8px 20px rgba(0,0,0,.3)}
.k{font-family:"Inter",sans-serif;font-weight:800;font-size:22px;letter-spacing:3px}
.t{font-family:"Inter",sans-serif;font-weight:700;color:#111827;white-space:nowrap;line-height:1.2}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
<div id="stage">{stage}{f'<div id="cur">{CURSOR}</div>' if Z else ''}
</div>
{steps}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(Z)} zooms, {len(S)} steps')


if __name__ == '__main__':
    main()
