#!/usr/bin/env python3
"""Style 74: "news in 60 seconds" motion graphic (no footage, silent), 1:1 1080x1080.
Red and white, Bebas Neue. A red header carries a countdown ring that ticks the remaining seconds of the whole
video down to zero. Each scene is one numbered story: a huge red story number, a short uppercase headline whose
lines pop in with an overshoot, and an optional figure in a red block that slams in. A slanted red panel wipes
across between stories.

Usage: python3 scripts/make_m74.py --content content.json [--out engine/m74.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m74.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"title": ..., "scenes": [...]} or a bare list of scenes.
Top level (optional, only with the {"scenes": ...} form):
  title    header text, an invented name (never a real programme)         default "BERITA PANTAS"
Each scene (one story):
  lines         1-6 short lines: the headline (shown in capitals)          required
  seconds       scene length, 2-15                                         optional; default from text amount
  number        a figure that slams in a red block, e.g. "RM3.47", "+12%", "3 JUTA"   optional
  number_label  a few words beside the figure, e.g. "seliter"              optional
  broll         an animated cutaway in the red-white look (white tiles, red frames with a hard black offset shadow,
                Bebas Neue labels) filling the lower frame; the headline shrinks into the space beside the big story
                number; adds 2.4 s to the default length. It takes the area of the number block, so a scene has
                "broll" OR "number", not both. Same shape as style 14:
                {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4
                {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                2-5
                {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5
                  icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                         clock globe cart phone idea  (details: scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                required
  color            black | red | grey | blue | green | orange | white | "#rrggbb"   default black
  highlight        a word/phrase inside text, printed white on a highlight_color block
  highlight_color  colour of that block                                    default red
Example:
  {"title": "BERITA PANTAS",
   "scenes": [
    {"lines": ["Harga petrol", {"text": "naik lagi", "highlight": "naik"}], "number": "RM3.47", "number_label": "seliter"},
    {"lines": ["Minyak dunia", "melonjak"]},
    {"lines": ["Siapa untung"], "broll": {"type": "icons", "items": [{"icon": "coin", "label": "Syarikat"}, {"icon": "people", "label": "Rakyat"}]}}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the frame;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'black': '#111111', 'red': '#e10600', 'grey': '#6d6d6d', 'gray': '#6d6d6d', 'blue': '#1e4fd8',
          'green': '#118a3e', 'orange': '#f26b00', 'white': '#ffffff', 'yellow': '#f2c200', 'navy': '#14254d'}
BLACK, RED = '#111111', '#e10600'

# Bebas Neue advance widths at 100px, chars 32..126 (measured in Chromium; lowercase renders as capitals)
_C = ''.join(chr(i) for i in range(32, 127))
_T = '16 21 34 41 40 59 42 19 28 28 42 40 19 27 19 39 40 40 40 40 40 40 40 40 40 40 19 19 40 40 40 36 70 40 40 38 41 36 34 39 42 19 27 41 34 54 43 40 39 40 40 37 36 40 38 56 41 39 36 28 39 28 40 30 50 40 40 38 41 36 34 39 42 19 27 41 34 54 43 40 39 40 40 37 36 40 38 56 41 39 36 28 50 28 40'
W = dict(zip(_C, map(int, _T.split())))


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): white tiles in red frames with a hard black offset shadow, black Bebas labels, red accents
THEME = dict(font='"Bebas Neue",sans-serif', ink=BLACK, accent=RED, accent2='#ff6a5c', warm='#f26b00', gold='#f2c200', ok='#118a3e',
             card='#ffffff', card_line=RED, line='#d9d4cf', muted=BLACK, paper='#ffffff', paper_dot='#f3c9c6', paper_line=RED,
             wave='#e9a29d', shadow='10px 10px 0 #111111', drop='drop-shadow(4px 4px 0 #111111)', radius=0, stroke=1.2,
             label_weight=400, year_weight=400, tracking='.03em', ease_in='back.out(2.4)', measure=lambda t, px, wt: width(t, px))


def width(text, px, track=0.0):
    return (sum(W.get(c, 45) for c in text) * px / 100 + track * px * len(text)) * 1.03


def fit(text, maxw, best, minimum, track=0.0):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, track), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, track) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #e10600")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


def parse(data):
    top = data if isinstance(data, dict) else {}
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    title = short(top.get('title'), '"title"', 40) or 'BERITA PANTAS'
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15): die(f'{w}: "seconds" must be a number from 2 to 15')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs non-empty "text"')
            items.append({'text': ' '.join(str(ln['text']).split()).upper(), 'color': color(ln.get('color'), lw) or BLACK,
                          'hl': ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or RED})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and sc.get('number') is not None: die(f'{w}: use only one of "broll" or "number"')
        out.append({'lines': items, 'seconds': secs, 'broll': broll, 'num': short(sc.get('number'), f'{w} "number"', 16),
                    'numlab': short(sc.get('number_label'), f'{w} "number_label"', 40)})
    return title, out


def line_html(l, px, lid):
    t, hl = l['text'], l['hl']
    k = t.find(hl) if hl else -1
    if k < 0:
        inner = html.escape(t)
    else:
        a, b, c = t[:k], t[k:k + len(hl)], t[k + len(hl):]
        inner = (html.escape(a) + f'<span class="hl" style="background:{l["hlc"]}">' + html.escape(b) + '</span>' + html.escape(c))
    return f'<div class="ln" id="{lid}" style="font-size:{px}px;color:{l["color"]}">{inner}</div>'


TW = 920     # text width (x 80..1000), highlight padding included in the fit
BHEAD = ' style="left:380px;width:620px;top:176px;height:186px;justify-content:flex-end"'   # b-roll scenes: beside the number


def build(title, scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (6 if sc['num'] else 0)
        sc['dur'] = sc['seconds'] or round(min(10.0, max(3.0, 1.8 + chars / 14 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        k = min(1.0, (d - .4) / 1.6)
        T = lambda x: round(s + x * k, 2)
        lines, n = sc['lines'], len(sc['lines'])
        br = sc['broll']   # b-roll: headline beside the story number (x 380..1000, y 176..362), cutaway below the bar
        tw = 600 if br else TW - 20
        budget = 186 if br else 340 if sc['num'] else 540
        auto = {1: 240, 2: 190, 3: 146, 4: 118, 5: 100, 6: 86}
        for l in lines:
            pad = .3 if l['hl'] else 0          # the highlight block adds ~.15em each side
            l['text'], l['px'] = fit(l['text'], tw, auto[n], 30 if br else 54, pad / max(len(l['text']), 1))
        common = min(l['px'] for l in lines)
        for l in lines:
            l['text'] = fit(l['text'], tw, common, common)[0]
            if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
        common = min(common, int(budget / (n * .98)))
        inner = (f'<div class="idx" id="{p}x">{si + 1:02d}<i>/{N:02d}</i></div><div class="bar" id="{p}b"></div>'
                 f'<div class="head{" up" if sc["num"] else ""}"{BHEAD if br else ""}>' + ''.join(line_html(l, common, f'{p}t{j}') for j, l in enumerate(lines)) + '</div>')
        if sc['num']:
            nt, npx = fit(sc['num'], 510 if sc['numlab'] else 900, 170, 70, .02)   # leave the label room
            lab = ''
            if sc['numlab']:
                lt, lpx = fit(sc['numlab'].upper(), TW - width(nt, npx, .02) - 110, 64, 32)
                lab = f'<div class="nl" id="{p}l" style="font-size:{lpx}px">{html.escape(lt)}</div>'
            inner += f'<div class="num"><div class="nv" id="{p}n" style="font-size:{npx}px">{html.escape(nt)}</div>{lab}</div>'
        if br:
            bh, bcss, bjs = render_broll(br, si, s, d, THEME, (80, 400, 920, 640))
            inner += bh; js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">{inner}</div>\n')
        js += f'tl.fromTo("#{p}x",{{x:-140,opacity:0}},{{x:0,opacity:1,duration:.35,ease:"power4.out",immediateRender:false}},{T(.12)});\n'
        js += f'tl.fromTo("#{p}b",{{scaleX:0}},{{scaleX:1,duration:{d - .3:.2f},ease:"none",immediateRender:false}},{T(.15)});\n'
        for j in range(n):
            js += f'tl.fromTo("#{p}t{j}",{{scale:1.6,opacity:0,rotation:{-4 if j % 2 else 3}}},{{scale:1,opacity:1,rotation:0,duration:.32,ease:"back.out(2.4)",immediateRender:false}},{T(.3 + .16 * j)});\n'
        if sc['num']:
            tn = T(.45 + .16 * n)
            js += f'tl.fromTo("#{p}n",{{scale:2.4,opacity:0,rotation:-12}},{{scale:1,opacity:1,rotation:-3,duration:.3,ease:"power4.in",immediateRender:false}},{tn});\n'
            js += f'tl.fromTo("#{p}",{{x:0}},{{x:8,duration:.05,yoyo:true,repeat:3,ease:"none",immediateRender:false}},{round(tn + .3, 2)});\n'
            if sc['numlab']:
                js += f'tl.fromTo("#{p}l",{{x:-30,opacity:0}},{{x:0,opacity:1,duration:.3,ease:"power3.out",immediateRender:false}},{round(tn + .35, 2)});\n'
        if si:   # slanted red panel wipes across the cut
            js += f'tl.fromTo("#wipe",{{x:-1900}},{{x:1900,duration:.6,ease:"power2.inOut",immediateRender:false}},{round(s - .3, 2)});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    tt, tpx = fit(title.upper(), 640, 84, 44, .04)
    T0 = int(-(-total // 1))
    ticks = ''.join(f'tl.set("#sec",{{textContent:"{T0 - i}"}},{max(0.0, total - T0 + i):.2f});' for i in range(1, T0 + 1))
    return total, PAGE.format(total=total, body=body, js=js, bcss=bcss, title=html.escape(tt), tpx=tpx, T0=T0, ticks=ticks)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#f6f4f1;font-family:"Bebas Neue",sans-serif}}
#bg{{position:absolute;inset:0;background:repeating-linear-gradient(-60deg,rgba(225,6,0,.045) 0 22px,transparent 22px 60px);
  -webkit-mask:linear-gradient(200deg,#000,transparent 45%);mask:linear-gradient(200deg,#000,transparent 45%)}}
.hdr{{position:absolute;left:0;top:0;width:1080px;height:150px;background:#e10600;z-index:30}}
.hdr:after{{content:"";position:absolute;left:0;right:0;bottom:-14px;height:14px;background:#111}}
.ttl{{position:absolute;left:80px;top:0;height:150px;line-height:160px;color:#fff;letter-spacing:.04em;white-space:nowrap}}
.ttl b{{display:inline-block;width:.32em;height:.32em;border-radius:50%;background:#fff;margin-right:.3em;vertical-align:.12em}}
.ring{{position:absolute;right:66px;top:17px;width:116px;height:116px;border-radius:50%;--p:1;
  background:conic-gradient(#fff calc(var(--p)*1turn),rgba(255,255,255,.28) 0);
  -webkit-mask:radial-gradient(circle,transparent 46px,#000 47px);mask:radial-gradient(circle,transparent 46px,#000 47px)}}
.sec{{position:absolute;right:66px;top:17px;width:116px;height:116px;line-height:124px;text-align:center;color:#fff;font-size:62px}}
.lab{{position:absolute;right:196px;top:44px;color:rgba(255,255,255,.85);font-size:28px;letter-spacing:.12em;line-height:1.1;text-align:right}}
.scene{{position:absolute;inset:0}}
.idx{{position:absolute;left:72px;top:176px;font-size:200px;line-height:1;color:#e10600;letter-spacing:.01em}}
.idx i{{font-style:normal;font-size:64px;color:#111;margin-left:10px}}
.bar{{position:absolute;left:80px;top:372px;width:920px;height:10px;background:#111;transform-origin:left}}
.head{{position:absolute;left:80px;width:920px;top:410px;height:560px;display:flex;flex-direction:column;justify-content:center}}
.head.up{{height:340px}}
.ln{{line-height:.98;white-space:nowrap;letter-spacing:.01em;transform-origin:left center;padding-top:.04em}}
.hl{{color:#fff;padding:0 .15em;margin:0 -.02em}}
.num{{position:absolute;left:80px;width:920px;bottom:70px;height:220px;display:flex;align-items:center;gap:40px}}
.nv{{background:#e10600;color:#fff;padding:.08em .22em 0;line-height:1;white-space:nowrap;box-shadow:12px 12px 0 #111;transform-origin:50% 50%}}
.nl{{color:#111;line-height:1;white-space:nowrap;letter-spacing:.03em}}
#wipe{{position:absolute;left:-200px;top:-100px;width:1480px;height:1280px;background:#e10600;transform:skewX(-14deg);z-index:20;
  box-shadow:-40px 0 0 #111,40px 0 0 #fff}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div>
<div class="hdr"><div class="ttl" style="font-size:{tpx}px"><b></b>{title}</div><div class="lab">BAKI<br/>SAAT</div><div class="ring" id="ring"></div><div class="sec" id="sec">{T0}</div></div></div>
{body}<div id="wipe" class="clip" data-start="0" data-duration="{total}" data-track-index="90"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
gsap.set("#wipe",{{x:-1900}});
// countdown: the ring empties and the number ticks down to 0 over the whole video (seek-safe: no callbacks)
tl.fromTo("#ring",{{"--p":1}},{{"--p":0,duration:{total},ease:"none",immediateRender:false}},0);
{ticks}
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 74 news-in-60-seconds from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm74.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
