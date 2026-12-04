#!/usr/bin/env python3
"""Style 62: cinematic story. Letterbox bars glide in over a teal-and-orange graded A-roll (CSS grade + soft-light
colour wash + vignette), the frame breathes with slow push-ins that change direction at every chapter, chapters open
with a soft dip to black, and the video fades up from and down to black. Text is Cormorant Garamond italic: an
opening title and roman-numeral chapter titles in the top bar, quiet one-line subtitles that fade in the bottom bar.
"Slow-mo" is suggested by the slow camera drift only: the clip itself always plays at normal speed so the lips stay
in sync. Sound effects/music are NOT included. Only the italic cut of Cormorant Garamond is bundled, so all text is italic.

Usage (from the project root):
  python3 scripts/make_62.py --words assets/words.json --content content/62.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e62.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives letterbox + grade + slow push + subtitles only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#e9a46a",                 # numerals, rules and keywords (default warm amber)
  "title": "Tanpa Durian",             # opening title in the top bar, cut to 32 characters
  "subtitle": "sebuah kisah",          # small spaced line under the title, cut to 36 characters
  "keywords": ["durian", "sayang"],    # subtitle words shown in the accent colour (case/punctuation ignored)
  "chapters": [                        # chapter titles in the top bar, in time order; numbered I, II, III...
    {"at_word": 7, "title": "Harga"}
  ]
}
The title shows from the start until the first chapter (at most 4 s). A chapter title shows from the start of
at_word until the next chapter, at most 4 s; it is cut to 32 characters. Titles shrink to fit one line.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
BAR_T, BAR_B = 300, 1540       # letterbox: top bar 0..BAR_T, bottom bar BAR_B..1920 (face sits ~450-1160)
PUSH = [('50% 34%', 1.0, 1.07), ('42% 38%', 1.07, 1.02), ('58% 36%', 1.02, 1.08)]   # (origin, from, to) per section


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def roman(n):
    out = ''
    for v, r in ((10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
        while n >= v: out += r; n -= v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e62.html'))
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

    def text_field(k, n):
        v = CT.get(k)
        if v is None: return None
        if not isinstance(v, str) or not v.strip(): fail(f'"{k}" must be a non-empty text (or leave it out)')
        return cut(v, n)

    accent = CT.get('accent', '#e9a46a')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#e9a46a", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    title, subtitle = text_field('title', 32), text_field('subtitle', 36)

    C = CT.get('chapters', [])
    if not isinstance(C, list): fail('"chapters" must be a list')
    chs, prev = [], -1
    for n, c in enumerate(C):
        wh = f'chapter {n}'
        if not isinstance(c, dict) or not str(c.get('title', '')).strip(): fail(f'{wh}: needs "title"')
        i = widx(c.get('at_word'), wh + ' at_word')
        if i <= prev: fail(f'{wh}: at_word must be after the previous chapter ({prev})')
        prev = i; chs.append(dict(s=round(RAW[i]['start'], 2), title=cut(c['title'], 32)))

    # ---- words -> one-line phrases (max 6 words); whisper splits "2-3"
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .35 or cur[-1]['brk'] or len(cur) >= 6
                    or len(' '.join(x['w'] for x in cur + [w])) > 34): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    # ---- opening: fade from black, bars glide in; closing: fade to black
    js = (f'tl.set("#a-roll",{{transformOrigin:"50% 34%",scale:1}},0);'
          f'tl.fromTo("#bar-t",{{y:-{BAR_T}}},{{y:0,duration:1.4,ease:"power2.inOut"}},0);'
          f'tl.fromTo("#bar-b",{{y:{1920 - BAR_B}}},{{y:0,duration:1.4,ease:"power2.inOut"}},0);'
          f'tl.fromTo("#black",{{opacity:1}},{{opacity:0,duration:.9,ease:"sine.out"}},0);'
          f'tl.to("#black",{{opacity:1,duration:.8,ease:"sine.in"}},{max(DUR - .8, .9):.2f});\n')

    # ---- slow push per section (sections split at chapters), soft dip at each chapter
    cuts = [0.0] + [c['s'] for c in chs if .5 < c['s'] < DUR - .5] + [DUR]
    for k in range(len(cuts) - 1):
        s, e = cuts[k], cuts[k + 1]
        org, f, t = PUSH[k % len(PUSH)]
        js += (f'tl.set("#a-roll",{{transformOrigin:"{org}",scale:{f}}},{s:.2f});'
               f'tl.to("#a-roll",{{scale:{t},duration:{e - s:.2f},ease:"sine.inOut"}},{s:.2f});')
        if k: js += (f'tl.to("#black",{{opacity:.6,duration:.25,ease:"sine.in"}},{max(s - .25, 0):.2f});'
                     f'tl.to("#black",{{opacity:0,duration:.45,ease:"sine.out"}},{s:.2f});')
    js += '\n'

    top = ''
    def top_card(cid, s, e, kicker, big, small=None):
        nonlocal top, js
        fs = fit(big, 76, 960, .42, 40)
        top += (f'<div class="clip tc" id="{cid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="4">'
                + (f'<div class="kick" style="color:{accent}"><span class="rule" style="background:{accent}"></span>{esc(kicker)}'
                   f'<span class="rule" style="background:{accent}"></span></div>' if kicker else '')
                + f'<div class="big" style="font-size:{fs}px">{esc(big)}</div>'
                + (f'<div class="small">{esc(small)}</div>' if small else '') + '</div>\n')
        js += (f'tl.from("#{cid}",{{opacity:0,y:14,duration:.7,ease:"sine.out"}},{s:.2f});'
               f'tl.to("#{cid}",{{opacity:0,duration:.5,ease:"sine.in"}},{max(e - .5, s + .7):.2f});\n')

    if title:
        e = min(4.0, chs[0]['s'] if chs else DUR, DUR)
        if e >= 1.2: top_card('ttl', 0.0, e, None, title, subtitle.upper() if subtitle else None)
    for n, c in enumerate(chs):
        e = min(c['s'] + 4, chs[n + 1]['s'] if n + 1 < len(chs) else DUR, DUR)
        if e - c['s'] >= 1.2: top_card(f'ch{n}', c['s'], e, roman(n + 1), c['title'])

    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .5) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = fit(text, 58, 940, .4, 34)
        sp = ' '.join(f'<span style="color:{accent};font-weight:700">{esc(w["w"])}</span>' if norm(w['w']) in kw
                      else esc(w['w']) for w in p)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="line" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .line",{{opacity:0,duration:{min(.3, (e - s) / 2):.2f},ease:"sine.out"}},{s:.2f});\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#cam{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}}
#grade{{position:absolute;left:0;top:0;width:1080px;height:1920px;mix-blend-mode:soft-light;background:linear-gradient(180deg,rgba(0,120,140,.8) 0%,rgba(0,100,120,.45) 30%,rgba(255,140,50,.55) 52%,rgba(0,90,110,.7) 100%)}}
#vig{{position:absolute;left:0;top:0;width:1080px;height:1920px;background:radial-gradient(ellipse 70% 55% at 50% 42%,rgba(0,0,0,0) 55%,rgba(0,15,20,.6) 100%)}}
.bar{{position:absolute;left:0;width:1080px;background:#050607}}
#bar-t{{top:0;height:{BAR_T}px}}
#bar-b{{top:{BAR_B}px;height:{1920 - BAR_B}px}}
.tc{{position:absolute;left:0;top:70px;width:1080px;height:{BAR_T - 90}px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;font-family:"Cormorant Garamond",serif;font-style:italic;color:#f4ecdc}}
.kick{{display:flex;align-items:center;gap:22px;font-weight:700;font-size:34px;letter-spacing:6px}}
.rule{{display:inline-block;width:90px;height:2px}}
.big{{font-weight:500;line-height:1.1;white-space:nowrap;letter-spacing:1px}}
.small{{margin-top:8px;font-weight:500;font-size:26px;letter-spacing:9px;color:rgba(244,236,220,.7);white-space:nowrap}}
.cap{{position:absolute;left:0;top:{BAR_B + 70}px;width:1080px;height:160px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.line{{font-family:"Cormorant Garamond",serif;font-style:italic;font-weight:500;line-height:1.2;color:#f4ecdc;white-space:nowrap;letter-spacing:.5px}}
#black{{position:absolute;left:0;top:0;width:1080px;height:1920px;background:#000;opacity:1}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover;filter:contrast(1.14) saturate(1.22) sepia(.1) brightness(.95)" data-has-audio="true"></video></div>
<div id="grade"></div><div id="vig"></div><div id="black"></div>
<div id="bar-t" class="bar"></div><div id="bar-b" class="bar"></div>
{top}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(chs)} chapters')


if __name__ == '__main__':
    main()
