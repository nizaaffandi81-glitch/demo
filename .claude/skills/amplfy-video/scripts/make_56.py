#!/usr/bin/env python3
"""Style 56: product unboxing / review. Close-up feel (the talking head is pushed in to 110%), zoom
punches on chosen words, a product label, a price sticker (old price struck through, new price circled by a
hand-drawn ring) and feature cards that pop in above the head with the same circle highlight. Archivo captions,
keywords on a sticker-coloured block.

Usage (from the project root):
  python3 scripts/make_56.py --words assets/words.json --content content/56.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e56.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives the close-up framing + captions only.
Word numbers ("at_word", "until_word", "zoom_words") are 0-based indexes into words.json "words".
{
  "accent": "#ffd400",                 # sticker colour: price tag, keyword blocks, label (default yellow)
  "keywords": ["murah", "best"],       # caption words shown on an accent block (case/punctuation ignored)
  "product": "Smartwatch X2",          # product name in the label top-left, whole video
  "price": {"now": "RM149", "was": "RM299", "at_word": 20, "until_word": 40},
                                       # sticker top-right from at_word (default 0) until the start of word
                                       # until_word+1 (default: the end); "was" optional
  "features": [                        # cards above the head, in time order; each shows until the next one
    {"text": "Bateri 7 hari", "at_word": 12}      # (or ~3 s, or the end)
  ],
  "zoom_words": [27, 45]               # quick zoom punch on these words
}
Text rules: texts shrink to fit their box, then are cut with "…" (product 26, prices 9, feature 30 characters max).
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
RED = '#ff2d2d'


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def line(s): return ' '.join(str(s).split())


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3b30", got {v!r}')
    return v


def ring(rid, w, h, x, y):
    """Hand-drawn red ellipse (w x h) placed at x, y; revealed with a clip-path sweep."""
    return (f'<svg id="{rid}" class="ring" style="left:{x}px;top:{y}px" width="{w}" height="{h}" viewBox="0 0 100 60" preserveAspectRatio="none">'
            f'<path d="M58 4 C88 3 98 18 97 31 C96 47 74 57 48 56 C20 55 3 45 3 30 C3 14 24 5 52 5 C66 5 80 8 88 14" '
            f'fill="none" stroke="{RED}" stroke-width="3.2" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')


def reveal(rid, t):
    return (f'tl.set("#{rid}",{{clipPath:"inset(0 100% 0 0)"}},0);'
            f'tl.to("#{rid}",{{clipPath:"inset(0 0% 0 0)",duration:.35,ease:"power2.out"}},{t:.2f});')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e56.html'))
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

    accent = color(CT.get('accent'), 'accent', '#ffd400')
    kw = {norm(k) for k in lst('keywords')}

    # ---- close-up framing: pushed in to 110%, zoom punches to 120%
    js = 'tl.set("#a-roll",{transformOrigin:"50% 35%",scale:1.1},0);\n'
    for i in sorted({widx(v, 'zoom_words entry') for v in lst('zoom_words')}):
        t = wt(i)
        js += (f'tl.to("#a-roll",{{scale:1.2,duration:.1,ease:"power3.out"}},{t:.2f});'
               f'tl.to("#a-roll",{{scale:1.1,duration:.5,ease:"power2.inOut"}},{t + .45:.2f});\n')

    # ---- words -> phrases (max 4 words)
    ws = []
    for i, w in enumerate(RAW):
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
    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .35) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 68, 1800, .72, 40), fit(max((w['w'] for w in p), key=len), 68, 920, .76, 28))
        sp = ''.join((f'<span class="w k" style="background:{accent}">{esc(w["w"])}</span> ' if norm(w['w']) in kw
                      else f'<span class="w">{esc(w["w"])}</span> ') for w in p)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:1.25,opacity:0,duration:.14,ease:"power3.out"}},{s:.2f});\n'

    # ---- product label
    over = ''
    prod = cut(line(CT.get('product', '')), 26).upper()
    if prod:
        over += (f'<div id="lbl"><div class="l1" style="color:{accent}">UNBOXING</div>'
                 f'<div class="l2" style="font-size:{fit(prod, 44, 520, .78, 24)}px">{esc(prod)}</div></div>')
        js += 'tl.from("#lbl",{x:-600,duration:.45,ease:"power3.out"},.2);\n'

    # ---- price sticker
    pr = CT.get('price')
    if pr is not None:
        if not isinstance(pr, dict) or not line(pr.get('now', '')): fail('price: needs "now", e.g. {"now": "RM149"}')
        t = wt(widx(pr.get('at_word', 0), 'price at_word'))
        u = pr.get('until_word')
        e = DUR if u is None else (wt(widx(u, 'price until_word') + 1) if u + 1 < N else DUR)
        if e - t < 1.2: fail('price: shows less than 1.2 s; make until_word later')
        now, was = cut(line(pr['now']), 9).upper(), cut(line(pr.get('was', '')), 9).upper()
        nf = fit(now, 110, 330, .78, 40)
        body = ''
        if was:
            body += (f'<div class="was" style="font-size:{fit(was, 52, 300, .78, 28)}px"><span>{esc(was)}</span>'
                     f'<div class="strike" id="pstk"></div></div>')
        body += f'<div class="now" id="pnow" style="font-size:{nf}px;top:{150 if was else 110}px">{esc(now)}</div>'
        over += (f'<div class="clip tag" id="ptag" data-start="{t}" data-duration="{e - t:.2f}" data-track-index="3" '
                 f'style="background:{accent}"><div class="hole"></div>{body}</div>'
                 f'<div class="clip" id="pr" data-start="{t}" data-duration="{e - t:.2f}" data-track-index="5">'
                 + ring('prg', 440, 170, 610, 70 + (150 if was else 110) + nf // 2 - 85) + '</div>\n')
        js += f'tl.from("#ptag",{{y:-420,rotation:-30,duration:.6,ease:"back.out(1.4)"}},{t:.2f});'
        tn = t + .6
        if was:
            js += (f'tl.set("#pstk",{{clipPath:"inset(0 100% 0 0)"}},0);'
                   f'tl.to("#pstk",{{clipPath:"inset(0 0% 0 0)",duration:.25,ease:"power2.out"}},{t + .55:.2f});')
            tn = t + .9
        js += f'tl.from("#pnow",{{scale:0,duration:.3,ease:"back.out(2.2)"}},{tn:.2f});' + reveal('prg', tn + .3)
        if e < DUR: js += f'tl.to(["#ptag","#pr"],{{opacity:0,duration:.25}},{e - .25:.2f});'
        js += '\n'

    # ---- feature cards
    F = lst('features')
    times, prev = [], -1
    for n, f in enumerate(F):
        w = f'feature {n}'
        if not isinstance(f, dict) or not line(f.get('text', '')): fail(f'{w}: needs "text"')
        i = widx(f.get('at_word'), w + ' at_word')
        if i <= prev: fail(f'{w}: at_word must come after the previous feature')
        prev = i; times.append(wt(i))
    for n, f in enumerate(F):
        t = times[n]
        e = min(t + 3, DUR, times[n + 1] if n + 1 < len(F) else DUR)
        if e - t < .4: e = min(t + .4, DUR)
        txt = cut(line(f['text']), 30).upper()
        fs = fit(txt, 54, 420, .78, 30)
        if fs * .78 * len(txt) > 420: fs = fit(txt, 54, 820, .78, 30)            # two lines
        over += (f'<div class="clip ft" id="ft{n}" data-start="{t}" data-duration="{e - t:.2f}" data-track-index="4">'
                 f'<div class="fc" id="fc{n}"><span class="ck" style="background:{accent}">✓</span>'
                 f'<span class="fx" style="font-size:{fs}px">{esc(txt)}</span></div>'
                 + ring(f'frg{n}', 600, 200, -20, -20) + '</div>\n')
        js += (f'tl.from("#fc{n}",{{scale:.4,opacity:0,rotation:-6,duration:.3,ease:"back.out(2)"}},{t:.2f});'
               + reveal(f'frg{n}', t + .2) + '\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
.cap{position:absolute;left:0;top:1300px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:960px;font-family:"Archivo Black",sans-serif;line-height:1.2;color:#fff;text-transform:uppercase;-webkit-text-stroke:6px #000;paint-order:stroke fill;letter-spacing:1px}
.w{display:inline-block;margin:4px 6px;padding:0 4px}
.k{color:#000;-webkit-text-stroke:0;padding:0 14px;border-radius:8px;transform:rotate(-2deg)}
#lbl{position:absolute;left:44px;top:60px;padding:14px 26px 16px;background:#000;border-radius:10px;font-family:"Archivo Black",sans-serif;white-space:nowrap}
.l1{font-size:24px;letter-spacing:6px}.l2{color:#fff;line-height:1.1}
.tag{position:absolute;left:640px;top:70px;width:380px;height:310px;border-radius:26px 26px 26px 80px;transform:rotate(6deg);box-shadow:0 16px 36px rgba(0,0,0,.45);font-family:"Archivo Black",sans-serif;color:#000}
.hole{position:absolute;left:28px;top:28px;width:34px;height:34px;border-radius:50%;background:#1a1a1a;border:6px solid rgba(255,255,255,.7)}
.was{position:absolute;left:0;top:70px;width:380px;text-align:center;opacity:.7;white-space:nowrap}
.was span{position:relative}
.strike{position:absolute;left:15%;top:46%;width:70%;height:8px;border-radius:4px;background:#ff2d2d;transform:rotate(-8deg)}
.now{position:absolute;left:0;width:380px;text-align:center;line-height:1;white-space:nowrap}
.ring{position:absolute;overflow:visible}
.ft{position:absolute;left:44px;top:180px;width:560px;height:220px}
.fc{position:absolute;left:0;top:0;width:560px;min-height:120px;padding:20px 26px;background:#fff;border-radius:18px;display:flex;align-items:center;box-shadow:0 14px 30px rgba(0,0,0,.4)}
.ck{flex:none;width:64px;height:64px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:"Archivo Black",sans-serif;font-size:38px;color:#000;margin-right:20px}
.fx{font-family:"Archivo Black",sans-serif;color:#000;line-height:1.08;overflow-wrap:anywhere}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{over}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(F)} features, price {"yes" if pr else "no"}')


if __name__ == '__main__':
    main()
