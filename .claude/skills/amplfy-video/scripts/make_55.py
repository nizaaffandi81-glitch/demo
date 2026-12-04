#!/usr/bin/env python3
"""Style 55: vlog aesthetic. Warm film colour over the talking head, moving film grain and a soft vignette,
Playfair Display Italic captions, whip-pan transitions into chapters (with an italic chapter title above the
head), a small vlog tag in the corner and polaroid cards that drop in above the head as b-roll.

Usage (from the project root):
  python3 scripts/make_55.py --words assets/words.json --content content/55.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e55.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives the warm film look + captions only.
Word numbers ("at_word", "from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#ffb86b",                 # warm colour of keywords, chapter numbers, polaroid photo (default amber)
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "tag": "hari biasa · KL",            # small label top-left for the whole video (optional)
  "chapters": [                        # whip transition + chapter title on that word, in time order
    {"at_word": 32, "title": "Dua tiga tahun lepas", "small": "bab dua"}     # "small" optional
  ],
  "polaroids": [                       # b-roll: a polaroid above the head, in time order, no overlaps
    {"from_word": 53, "to_word": 60, "big": "Gah", "caption": "dari luar"}   # "caption" optional
  ]
}
A chapter title shows ~2.2 s (less if the next chapter or a polaroid comes first).
A polaroid shows from the start of from_word until the start of word to_word+1 (or the end), at least 1 s.
Text rules: every text shrinks to fit its line, then is cut with "…" (tag 28, small 30, caption 24 characters max).
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
FILM = 'sepia(.3) saturate(1.18) contrast(1.06) brightness(1.02) hue-rotate(-6deg) blur({}px)'
GRAIN = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='256' height='256'><filter id='n'>"
         "<feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/>"
         "<feColorMatrix values='0 0 0 0 .5 0 0 0 0 .45 0 0 0 0 .4 0 0 0 1.4 -.2'/></filter>"
         "<rect width='100%' height='100%' filter='url(%23n)'/></svg>\")")


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def line(s): return ' '.join(str(s).split())


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3b30", got {v!r}')
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e55.html'))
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

    def wt(i): return round(RAW[i]['start'], 2)
    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    def lst(k):
        v = CT.get(k, [])
        if not isinstance(v, list): fail(f'"{k}" must be a list')
        return v

    accent = color(CT.get('accent'), 'accent', '#ffb86b')
    kw = {norm(k) for k in lst('keywords')}

    # ---- words -> phrases (max 6 words, up to two lines)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 6): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)
    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 68, 1800, .5, 44), fit(max((w['w'] for w in p), key=len), 68, 940, .52, 30))
        sp = ''.join(f'<span class="w" style="color:{accent if norm(w["w"]) in kw else "#fff4e2"}">{esc(w["w"])}</span> ' for w in p)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:14,opacity:0,filter:"blur(6px)",duration:.3,ease:"power2.out"}},{s:.2f});\n'

    # ---- polaroids (b-roll above the head)
    pol, polt, prev = '', [], -1
    for n, po in enumerate(lst('polaroids')):
        w = f'polaroid {n}'
        if not isinstance(po, dict) or not line(po.get('big', '')): fail(f'{w}: needs "big" (the word on the photo)')
        f, to = widx(po.get('from_word'), w + ' from_word'), widx(po.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous polaroid (from_word must be > {prev})')
        prev = to
        s = wt(f); e = wt(to + 1) if to + 1 < N else DUR
        if e - s < 1: fail(f'{w}: lasts only {e - s:.1f}s; cover more words (min 1 s)')
        polt.append(s)
        big = line(po['big']); bf = fit(big, 120, 300, .5, 44); big = cut(big, int(300 / (bf * .5)))
        capt = cut(line(po.get('caption', '')), 24); cf = fit(capt, 40, 320, .46, 26)
        rot = -4 if n % 2 == 0 else 4
        pol += (f'<div class="clip po" id="po{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="3" style="transform:rotate({rot}deg)">'
                f'<div class="ph" style="background:radial-gradient(circle at 30% 25%,{accent},#3a2416 85%)">'
                f'<div class="pb" style="font-size:{bf}px">{esc(big)}</div></div>'
                f'<div class="pc" style="font-size:{cf}px">{esc(capt)}</div><div class="fl" id="pf{n}"></div></div>\n')
        js += (f'tl.from("#po{n}",{{y:-520,rotation:{rot * 4},duration:.55,ease:"back.out(1.2)"}},{s:.2f});'
               f'tl.fromTo("#pf{n}",{{opacity:1}},{{opacity:0,duration:.5,immediateRender:false}},{s + .4:.2f});'
               f'tl.set("#pf{n}",{{opacity:1}},{s:.2f});'
               + (f'tl.to("#po{n}",{{y:-520,opacity:0,duration:.3,ease:"power2.in"}},{e - .3:.2f});' if e < DUR else '') + '\n')

    # ---- chapters: whip pan + title
    chs, prev_t = '', -1
    C = lst('chapters')
    times = []
    for n, c in enumerate(C):
        w = f'chapter {n}'
        if not isinstance(c, dict) or not line(c.get('title', '')): fail(f'{w}: needs "title"')
        t = wt(widx(c.get('at_word'), w + ' at_word'))
        if t <= prev_t: fail(f'{w}: at_word must come after the previous chapter')
        prev_t = t; times.append(t)
    for n, c in enumerate(C):
        t = times[n]
        e = min([t + 2.4, DUR] + [x for x in times[n + 1:] + polt if x > t])
        if e - t < .5: continue                                   # a polaroid takes the spot right away
        title = line(c['title']); tf = fit(title, 104, 960, .48, 56); title = cut(title, int(960 / (tf * .48)))
        sm = cut(line(c.get('small', '')), 30) or f'{n + 1:02d}'
        chs += (f'<div class="clip ch" id="ch{n}" data-start="{t}" data-duration="{e - t:.2f}" data-track-index="4">'
                f'<div class="cs" style="color:{accent}">— {esc(sm)} —</div><div class="ct" style="font-size:{tf}px">{esc(title)}</div></div>\n')
        js += (f'tl.to("#a-roll",{{x:-240,filter:"{FILM.format(16)}",duration:.12,ease:"power2.in"}},{max(0, t - .12):.2f});'
               f'tl.set("#a-roll",{{x:240}},{t:.2f});'
               f'tl.to("#a-roll",{{x:0,filter:"{FILM.format(0)}",duration:.2,ease:"power3.out"}},{t:.2f});'
               f'tl.fromTo("#streak",{{x:-1700,opacity:1}},{{x:1200,duration:.32,ease:"power1.inOut",immediateRender:false}},{max(0, t - .12):.2f});'
               f'tl.from("#ch{n} .ct",{{x:120,opacity:0,duration:.45,ease:"power3.out"}},{t + .12:.2f});'
               f'tl.from("#ch{n} .cs",{{opacity:0,duration:.3}},{t + .05:.2f});'
               + (f'tl.to("#ch{n}",{{opacity:0,duration:.25}},{e - .25:.2f});' if e < DUR else '') + '\n')

    tag = cut(line(CT.get('tag', '')), 28)
    tagh = (f'<div id="tag"><span class="dot" style="background:{accent}"></span>{esc(tag)}</div>' if tag else '')
    steps = max(1, int(DUR * 12))                                  # grain moves 12x per second, deterministic
    js = ('tl.set("#streak",{x:-1700},0);tl.set("#a-roll",{x:0,filter:"' + FILM.format(0) + '"},0);'
          f'tl.to("#grain",{{backgroundPosition:"{steps * 173}px {steps * 97}px",duration:{DUR},ease:"steps({steps})"}},0);\n') + js
    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#120b06}}
#a-roll{{position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover;filter:{FILM.format(0)}}}
#warm{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(255,150,60,.22),rgba(255,190,120,.05) 45%,rgba(120,50,20,.28));mix-blend-mode:soft-light}}
#vig{{position:absolute;inset:0;background:radial-gradient(ellipse 75% 60% at 50% 42%,transparent 55%,rgba(30,12,4,.55))}}
#grain{{position:absolute;inset:0;background-image:{GRAIN};background-size:256px 256px;opacity:.32;mix-blend-mode:overlay}}
#streak{{position:absolute;left:0;top:0;width:1600px;height:1920px;background:linear-gradient(90deg,transparent,rgba(255,214,160,.65),rgba(255,245,225,.9),rgba(255,214,160,.65),transparent);filter:blur(30px)}}
#tag{{position:absolute;left:56px;top:70px;font-family:"Playfair Display",serif;font-style:italic;font-weight:500;font-size:34px;color:#fff4e2;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.5)}}
.dot{{display:inline-block;width:16px;height:16px;border-radius:50%;margin-right:14px;vertical-align:middle}}
.cap{{position:absolute;left:0;top:1450px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:960px;font-family:"Playfair Display",serif;font-style:italic;font-weight:500;line-height:1.18;text-shadow:0 3px 16px rgba(40,15,0,.75),0 1px 3px rgba(0,0,0,.6)}}
.w{{display:inline-block;margin:0 8px}}
.ch{{position:absolute;left:0;top:160px;width:1080px;height:270px;text-align:center;font-family:"Playfair Display",serif;text-shadow:0 3px 18px rgba(40,15,0,.7)}}
.cs{{font-size:32px;font-weight:500;letter-spacing:6px;margin-bottom:10px;white-space:nowrap}}
.ct{{font-style:italic;font-weight:500;color:#fff4e2;white-space:nowrap;line-height:1.1}}
.po{{position:absolute;left:340px;top:20px;width:400px;height:410px;background:#fbf6ec;padding:20px 20px 0;box-shadow:0 18px 40px rgba(0,0,0,.45)}}
.ph{{position:relative;width:360px;height:310px;overflow:hidden;display:flex;align-items:center;justify-content:center}}
.pb{{font-family:"Playfair Display",serif;font-weight:900;color:#fff4e2;white-space:nowrap;text-shadow:0 4px 16px rgba(0,0,0,.4)}}
.pc{{height:80px;display:flex;align-items:center;justify-content:center;font-family:"Playfair Display",serif;font-style:italic;font-weight:500;color:#3a2416;white-space:nowrap}}
.fl{{position:absolute;left:0;top:0;width:400px;height:410px;background:#fff;opacity:0}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" data-has-audio="true"></video>
<div id="warm"></div><div id="vig"></div><div id="streak"></div>
{tagh}{pol}{chs}{caps}<div id="grain"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(C)} chapters, {len(polt)} polaroids')


if __name__ == '__main__':
    main()
