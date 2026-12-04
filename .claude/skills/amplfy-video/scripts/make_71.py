#!/usr/bin/env python3
"""Style 71: news anchor lower third. Full-frame A-roll framed like a studio read: a small desk chip top-left, a
two-bar lower third (name on an accent bar with a cut corner, role on a white bar) that wipes in below the face,
Inter captions on a dark strip, and an optional scrolling headline ticker at the very bottom.
The look is generic and original: no real channel name, logo or on-air graphic is copied. No audio is generated.

Usage (from the project root):
  python3 scripts/make_71.py --words assets/words.json --content content/71.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e71.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives captions only.
Word numbers ("from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#1f6feb",                 # name bar, desk chip, ticker label and keywords (default deep blue)
  "desk": "Laporan khas",              # small chip top-left (default: no chip), cut to 22 characters
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "lower_thirds": [                    # in time order, no overlaps
    {"from_word": 0, "to_word": 20, "name": "Aiman Hakim", "title": "Penganalisis perniagaan"}   # to_word, title optional
  ],
  "ticker_label": "Terkini",           # label box of the ticker (default "Terkini"), cut to 12 characters
  "ticker": ["Headline satu", "Headline dua"]   # headlines that scroll at the bottom (default: no ticker)
}
A lower third shows from the start of from_word until the start of word to_word+1; without to_word it stays 5 s
(or until the next one). Minimum 1.5 s. name is cut to 32 characters, title to 48; both shrink to fit one line.
Each ticker headline is cut to 90 characters; the ticker scrolls at a fixed speed for the whole video.
"""
import argparse, html, json, math, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e71.html'))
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

    accent = CT.get('accent', '#1f6feb')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#1f6feb", got {accent!r}')
    desk = cut(CT.get('desk', ''), 22).upper()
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

    js = 'tl.set("#a-roll",{transformOrigin:"50% 32%",scale:1.02},0);\n'
    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 52, 1800, .56, 36), fit(max((w['w'] for w in p), key=len), 52, 900, .6, 26))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}"{" style=" + chr(34) + "color:" + accent + chr(34) if norm(w["w"]) in kw else ""}>'
                     f'{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        for k, w in enumerate(p):
            js += f'tl.set("#w{pi}_{k}",{{opacity:1}},{max(s, w["start"]):.2f});'
        js += '\n'

    # ---- lower thirds
    L = CT.get('lower_thirds', [])
    if not isinstance(L, list): fail('"lower_thirds" must be a list')
    spans, prev = [], -1
    for n, x in enumerate(L):
        w = f'lower_third {n}'
        if not isinstance(x, dict) or not str(x.get('name', '')).strip(): fail(f'{w}: needs "name"')
        if 'title' in x and not isinstance(x['title'], (str, int, float)): fail(f'{w}: "title" must be text')
        f = widx(x.get('from_word'), w + ' from_word')
        to = widx(x['to_word'], w + ' to_word') if x.get('to_word') is not None else None
        if to is not None and to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous lower third (from_word must be > {prev})')
        prev = to if to is not None else f
        spans.append([f, to, cut(x['name'], 32), cut(x.get('title', ''), 48)])
    lts = ''
    for n, (f, to, name, title) in enumerate(spans):
        s = round(RAW[f]['start'], 2)
        nxt = round(RAW[spans[n + 1][0]]['start'], 2) if n + 1 < len(spans) else DUR
        if to is None: e = min(s + 5, nxt)
        else: e = min(round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR, nxt)
        if e - s < 1.5: fail(f'lower_third {n}: lasts only {e - s:.1f}s; cover more words (min 1.5 s)')
        nfs = fit(name, 56, 840, .66, 30)
        tb = f'<div class="ti"><span style="font-size:{fit(title, 34, 840, .55, 22)}px">{esc(title)}</span></div>' if title else ''
        lts += (f'<div class="clip lt" id="lt{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                f'<div class="rule"></div><div class="nm"><span style="font-size:{nfs}px">{esc(name.upper())}</span></div>{tb}</div>\n')
        js += (f'tl.fromTo("#lt{n} .rule",{{scaleY:0}},{{scaleY:1,duration:.2,ease:"power2.out",immediateRender:false}},{s:.2f});'
               f'tl.fromTo("#lt{n} .nm",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.4,ease:"power3.out",immediateRender:false}},{s + .1:.2f});'
               f'tl.from("#lt{n} .nm span",{{x:-60,opacity:0,duration:.4,ease:"power3.out",immediateRender:false}},{s + .2:.2f});')
        if title:
            js += (f'tl.fromTo("#lt{n} .ti",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.35,ease:"power3.out",immediateRender:false}},{s + .3:.2f});')
        if e < DUR: js += f'tl.to("#lt{n}",{{x:-1100,duration:.3,ease:"power2.in"}},{max(s + .8, e - .3):.2f});'
        js += '\n'

    # ---- ticker
    T = CT.get('ticker', [])
    if isinstance(T, str): T = [T]
    if not isinstance(T, list) or not all(isinstance(x, (str, int, float)) for x in T): fail('"ticker" must be a list of headlines (text)')
    T = [cut(x, 90) for x in T if str(x).strip()]
    tk = ''
    if T:
        lab = cut(CT.get('ticker_label', 'Terkini'), 12).upper()
        unit = '   •   '.join(T) + '   •   '
        speed = 110
        dist = speed * DUR
        reps = math.ceil((1000 + dist) / max(len(unit) * 15, 1)) + 1
        tk = (f'<div class="tk"><div class="tkl">{esc(lab)}</div><div class="tkw"><div class="tkt" id="tkt">{esc(unit * reps)}</div></div></div>\n')
        js += f'tl.fromTo("#tkt",{{x:0}},{{x:{-dist:.0f},duration:{DUR:.2f},ease:"none"}},0);\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#cam{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}}
.desk{{position:absolute;left:56px;top:112px;display:flex;align-items:center;gap:14px;padding:12px 22px;background:rgba(10,12,16,.82);border-left:10px solid {accent};font-family:"Inter",sans-serif;font-weight:800;font-size:30px;letter-spacing:3px;color:#fff;white-space:nowrap}}
.lt{{position:absolute;left:48px;top:1236px;width:984px;height:190px}}
.rule{{position:absolute;left:0;top:0;width:10px;height:176px;background:#fff;transform-origin:50% 0}}
.nm{{position:absolute;left:22px;top:0;height:100px;padding:0 70px 0 30px;display:flex;align-items:center;background:{accent};clip-path:inset(0% 0% 0% 0%)}}
.nm::after{{content:"";position:absolute;right:0;top:0;width:44px;height:100px;background:linear-gradient(135deg,rgba(255,255,255,0) 50%,rgba(0,0,0,.35) 50%)}}
.nm span{{display:inline-block;font-family:"Inter",sans-serif;font-weight:800;color:#fff;letter-spacing:1px;white-space:nowrap}}
.ti{{position:absolute;left:22px;top:104px;height:72px;padding:0 30px;display:flex;align-items:center;background:#f4f5f7;clip-path:inset(0% 0% 0% 0%)}}
.ti span{{font-family:"Inter",sans-serif;font-weight:500;color:#15171c;white-space:nowrap}}
.cap{{position:absolute;left:0;top:1466px;width:1080px;height:220px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:940px;padding:14px 26px;background:rgba(10,12,16,.78);border-radius:6px;font-family:"Inter",sans-serif;font-weight:700;line-height:1.3;color:#fff}}
.w{{opacity:.5}}
.tk{{position:absolute;left:0;top:1790px;width:1080px;height:64px;display:flex;background:#0d0f13;border-top:3px solid {accent}}}
.tkl{{flex:none;display:flex;align-items:center;padding:0 24px;background:{accent};font-family:"Inter",sans-serif;font-weight:800;font-size:28px;letter-spacing:2px;color:#fff;white-space:nowrap;z-index:1}}
.tkw{{position:relative;flex:1;overflow:hidden}}
.tkt{{position:absolute;left:24px;top:0;height:61px;line-height:61px;font-family:"Inter",sans-serif;font-weight:600;font-size:28px;color:#e9ecf1;white-space:pre}}'''
    deskh = f'<div class="desk">{esc(desk)}</div>' if desk else ''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video></div>
<div style="position:absolute;left:0;top:1160px;width:1080px;height:760px;background:linear-gradient(rgba(0,0,0,0),rgba(0,0,0,.45))"></div>
{deskh}
{lts}{caps}{tk}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(spans)} lower thirds, ticker {"on" if T else "off"}')


if __name__ == '__main__':
    main()
