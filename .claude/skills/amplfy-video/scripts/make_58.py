#!/usr/bin/env python3
"""Style 58: customer testimonial. Full-frame footage of the customer; a white review card drops in above the head:
gold stars pop in one by one, then the quote and the customer's name (initial avatar, optional detail line).
Warm Poppins captions at the bottom; words appear as they are spoken, keywords sit on a gold highlighter.

Usage (from the project root):
  python3 scripts/make_58.py --words assets/words.json --content content/58.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e58.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives full-frame video with captions only.
Word numbers ("from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#ffb800",                 # star and highlighter colour (default gold)
  "keywords": ["puas", "berbaloi"],    # caption words put on the highlighter (case/punctuation ignored)
  "reviews": [                         # review cards, in time order, no overlaps
    {"from_word": 0, "to_word": 14, "quote": "Memang berbaloi, saya puas hati!", "name": "Aina",
     "detail": "Pembeli dari Kedah", "stars": 5}       # detail optional; stars 1-5 (default 5)
  ]
}
A card shows from the start of from_word until the start of word to_word+1 (or the end), at least 1.5 s.
Text rules: the quote shrinks to fit two lines, then is cut with "…"; name is cut to 24 and detail to 36 characters.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
STAR = '<svg viewBox="0 0 24 24" width="66" height="66"><path d="M12 1.8l3.1 6.6 7.2.9-5.3 5 1.4 7.1L12 17.9l-6.4 3.5 1.4-7.1-5.3-5 7.2-.9z" fill="{c}"/></svg>'


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ffb800", got {v!r}')
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e58.html'))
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

    accent = color(CT.get('accent'), 'accent', '#ffb800')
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

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 70, 1800, .6, 42), fit(max((w['w'] for w in p), key=len), 70, 920, .64, 28))
        sp = ''.join(f'<span class="w{" hl" if norm(w["w"]) in kw else ""}" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        for k, w in enumerate(p):
            js += f'tl.fromTo("#w{pi}_{k}",{{opacity:0,y:18}},{{opacity:1,y:0,duration:.16,ease:"power2.out",immediateRender:false}},{max(s, w["start"]):.2f});\n'

    # ---- review cards
    R = CT.get('reviews', [])
    if not isinstance(R, list): fail('"reviews" must be a list')
    cards, prev = '', -1
    for n, rv in enumerate(R):
        w = f'review {n}'
        if not isinstance(rv, dict) or not str(rv.get('quote', '')).strip(): fail(f'{w}: needs "quote"')
        if not str(rv.get('name', '')).strip(): fail(f'{w}: needs "name"')
        f, to = widx(rv.get('from_word'), w + ' from_word'), widx(rv.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous review (from_word must be > {prev})')
        prev = to
        s = round(RAW[f]['start'], 2); e = round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR
        if e - s < 1.5: fail(f'{w}: lasts only {e - s:.1f}s; cover more words (min 1.5 s)')
        st = rv.get('stars', 5)
        if not isinstance(st, int) or isinstance(st, bool) or not 1 <= st <= 5: fail(f'{w}: "stars" must be a whole number 1-5')
        q = ' '.join(str(rv['quote']).split())
        qf = fit(q, 46, 1640, .56, 32)
        q = cut(q, int(1640 / (qf * .56)))
        name = cut(' '.join(str(rv['name']).split()), 24)
        det = cut(' '.join(str(rv.get('detail', '')).split()), 36)
        stars = ''.join(f'<span class="st" id="r{n}s{k}">{STAR.format(c=accent if k < st else "#d9d9de")}</span>' for k in range(5))
        cards += (f'<div class="clip card" id="r{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                  f'<div class="stars">{stars}<span class="sc">{st}.0</span></div>'
                  f'<div class="q" id="r{n}q" style="font-size:{qf}px">“{esc(q)}”</div>'
                  f'<div class="who" id="r{n}w"><div class="av" style="background:{accent}">{esc(name[0].upper())}</div>'
                  f'<div><div class="nm">{esc(name)}</div>' + (f'<div class="dt">{esc(det)}</div>' if det else '') + '</div></div></div>\n')
        js += (f'tl.from("#r{n}",{{y:-60,opacity:0,duration:.35,ease:"power3.out"}},{s:.2f});'
               + ''.join(f'tl.from("#r{n}s{k}",{{scale:0,rotation:-40,duration:.3,ease:"back.out(3)"}},{s + .3 + k * .14:.2f});' for k in range(5))
               + f'tl.from("#r{n} .sc",{{opacity:0,duration:.2}},{s + 1.0:.2f});'
               f'tl.from("#r{n}q",{{opacity:0,y:14,duration:.3,ease:"power2.out"}},{s + .5:.2f});'
               f'tl.from("#r{n}w",{{opacity:0,x:-30,duration:.3,ease:"power2.out"}},{s + .75:.2f});'
               + (f'tl.to("#r{n}",{{y:-40,opacity:0,duration:.25,ease:"power2.in"}},{e - .25:.2f});' if e < DUR else '') + '\n')

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
.cap{{position:absolute;left:0;top:1460px;width:1080px;height:280px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:940px;font-family:"Poppins",sans-serif;font-weight:700;line-height:1.25;color:#fff;text-shadow:0 3px 14px rgba(0,0,0,.55)}}
.w{{display:inline-block;margin:0 6px;padding:0 10px;border-radius:14px;opacity:0}}
.hl{{background:{accent};color:#1d1300;text-shadow:none}}
.card{{position:absolute;left:60px;top:90px;width:960px;height:340px;padding:28px 40px;border-radius:36px;background:#fff;box-shadow:0 18px 50px rgba(0,0,0,.35)}}
.stars{{display:flex;align-items:center;gap:6px;height:66px}}
.st{{display:inline-block;width:66px;height:66px}}
.sc{{margin-left:16px;font-family:"Poppins",sans-serif;font-weight:700;font-size:34px;color:#1f1f24}}
.q{{margin-top:14px;height:124px;overflow:hidden;font-family:"Poppins",sans-serif;font-weight:600;line-height:1.3;color:#1f1f24;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}}
.who{{position:absolute;left:40px;bottom:26px;display:flex;align-items:center;gap:18px}}
.av{{width:64px;height:64px;border-radius:50%;color:#fff;font-family:"Poppins",sans-serif;font-weight:800;font-size:32px;display:flex;align-items:center;justify-content:center}}
.nm{{font-family:"Poppins",sans-serif;font-weight:700;font-size:30px;color:#1f1f24;white-space:nowrap;line-height:1.15}}
.dt{{font-family:"Poppins",sans-serif;font-weight:500;font-size:24px;color:#6b6b75;white-space:nowrap}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
<div id="shade" style="position:absolute;left:0;top:1300px;width:1080px;height:620px;background:linear-gradient(transparent,rgba(0,0,0,.4))"></div>
{cards}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(R)} reviews')


if __name__ == '__main__':
    main()
