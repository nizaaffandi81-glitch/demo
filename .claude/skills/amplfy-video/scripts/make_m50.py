#!/usr/bin/env python3
"""Style 50: 3D Blok Mainan (toy building blocks). Silent 1:1 (1080x1080) explainer, no footage.
Look: a warm sunny playroom (cream to apricot with soft polka dots). A green toy baseplate with studs sits on
the floor; every line is a chunky plastic toy brick with real thickness: a glossy front face carrying the text
(Bungee, all caps), a lighter top with round studs and a darker side. Highlights are printed as a sticker on the
brick. Colours are classic toy-box primaries (red, blue, yellow, green, orange, purple).
Motion (real CSS 3D): bricks drop from above one by one, land on the stack with a squash-and-snap bounce and the
stack dips under the weight; the camera slowly orbits so you see studs and sides. Between scenes the bricks are
knocked off the plate sideways, tumbling, and the next stack drops in.
The FIRST line is the bottom brick (the foundation) and the stack grows upward, so it reads like building up:
good for steps ("bina bisnes step"), reasons, layers.

Usage: python3 scripts/make_m50.py --content content.json [--out engine/m50.html]
Then: python3 scripts/make_offline.py engine/m50.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m50.html --start 0 --end <total> -o ../results/motion/50_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines; each line is ONE brick (first line = bottom brick). A string, or an object:    required
             text             the brick text (wraps and shrinks to fit)                          required
             color            the BRICK colour (text turns white or dark by itself):
                              red | blue | yellow | green | orange | purple | pink | teal | white | black |
                              "#rrggbb"                                                       default: rotates
             highlight        a word/phrase inside text, printed on a sticker                   optional
             highlight_color  sticker colour (same names or hex)                 default yellow (white on yellow)
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat white toy plate instead of the stack; the lines are joined into one
           compact title brick above it, +2.4 s default length:                               optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Modal"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Mula"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"lines":["Idea",{"text":"Produk pertama","highlight":"pertama"},{"text":"Pelanggan","color":"blue"}]},
    {"lines":["3 langkah mula"],"broll":{"type":"icons","link":"arrow","items":[
      {"icon":"idea","label":"Idea"},{"icon":"cart","label":"Jual"},{"icon":"coin","label":"Untung"}]}},
    {"lines":["Mula hari ini"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 60 characters on a brick in a stack of 3, 30 in a stack of 6).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

INK = '#1b1b2f'
BRICKS = {'red': '#e3342f', 'blue': '#1f6fd6', 'yellow': '#ffc414', 'green': '#23a24d', 'orange': '#ff7b1c',
          'purple': '#7b4ddb', 'pink': '#ff5c9e', 'teal': '#14a8a0', 'white': '#f4f1ea', 'black': '#2e2e3a'}
COLORS = dict(BRICKS, ink=INK, grey='#8a8a96', gray='#8a8a96')
ROTATE = ('red', 'blue', 'yellow', 'green', 'orange', 'purple')
D, FLOOR = 120, 880          # brick depth, baseplate surface y
LH = 1.08


def width(text, px, wt=400):     # Bungee (renders caps), conservative em estimate
    return sum(.28 if c == ' ' else .36 if c in ".,:;!'|`iIl1" else .94 if c in 'MWmw' else .76 for c in text) * px * 1.04


# b-roll look (scripts/broll_lib.py): white toy tiles with a moulded bottom lip
THEME = dict(font='"Bungee",sans-serif', ink=INK, accent=BRICKS['red'], accent2=BRICKS['blue'], warm=BRICKS['orange'],
             gold=BRICKS['yellow'], ok=BRICKS['green'], card='#ffffff', radius=.14, label_weight=400, year_weight=400,
             tracking='0', shadow='inset 0 -10px 0 rgba(0,0,0,.08),0 8px 0 #ddd5c3', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k != "gray")} or a hex like #e3342f')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines (one brick each)')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        cards = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 200: text = text[:199].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            col = color(ln.get('color'), lw, 'color') or BRICKS[ROTATE[(i + j - 2) % len(ROTATE)]]
            hlc = color(ln.get('highlight_color'), lw, 'highlight_color') or (BRICKS['white'] if col == BRICKS['yellow'] else BRICKS['yellow'])
            cards.append({'text': text, 'col': col, 'hl': hl, 'hlc': hlc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'cards': cards, 'seconds': secs, 'broll': broll})
    return out


# ---------------------------------------------------------------- text fit (from make_m45)
def words_of(c):
    t, a, b = c['text'], -1, -1
    if c['hl']:
        a = t.lower().index(c['hl'].lower()); b = a + len(c['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wlen(wt, hl, px):
    return width(wt, px) + (24 if hl else 0)


def wrap(words, px, maxw):
    rows, cur, cw = [], [], 0
    sp = width(' ', px)
    for wt, hl in words:
        ww = wlen(wt, hl, px)
        if ww > maxw:
            while len(wt) > 1 and wlen(wt + '…', hl, px) > maxw: wt = wt[:-1]
            wt += '…'; ww = wlen(wt, hl, px)
        if cur and cw + sp + ww > maxw:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def fit_body(c, tw, th, pmax, pmin=22):
    words = words_of(c)
    px = pmax
    while True:
        rows = wrap(words, px, tw)
        whole = all(wlen(wt, hl, px) <= tw for wt, hl in words)
        if (len(rows) * px * LH <= th and whole) or px <= pmin: break
        px -= 2
    maxrows = max(1, int(th / (px * LH)))
    if len(rows) > maxrows:
        rows = rows[:maxrows]
        last = rows[-1]
        sp = width(' ', px)
        while len(last) > 1 and sum(wlen(w_, h_, px) for w_, h_ in last) + sp * (len(last) - 1) + width('…', px) > tw: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?…') + '…'
    return px, rows


def rows_html(rows, hlc):
    hink = INK if lum(hlc) > .55 else '#ffffff'
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run:
                parts.append(f'<b class="mk" style="background:{hlc};color:{hink}">{" ".join(run)}</b>'); run = []
            if wt: parts.append(html.escape(wt))
        out.append('<span class="row">' + ' '.join(parts) + '</span>')
    return ''.join(out)


def prng(seed):
    s = seed & 0xffffffff
    def r():
        nonlocal s
        s = (s + 0x6D2B79F5) & 0xffffffff
        t = s
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xffffffff
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xffffffff)) & 0xffffffff
        return ((t ^ (t >> 14)) & 0xffffffff) / 4294967296
    return r


# ---------------------------------------------------------------- bricks
def studs(w, top, col):
    k = max(2, int((w - 24) / 76)); x0 = (w - (k - 1) * 76) / 2
    base, cap = mix(col, '#000000', .3), f'background:{top};box-shadow:inset 7px 7px 0 {mix(top, "#ffffff", .35)},inset -4px -4px 0 {mix(col, "#000000", .08)}'
    return ''.join(f'<i class="sd" style="left:{x0 + q * 76 - 25:.0f}px;top:{y - 25}px;background:{base}"></i>'
                   f'<i class="sd sn" style="left:{x0 + q * 76 - 25:.0f}px;top:{y - 25}px;{cap}"></i>'
                   for y in (D * .3, D * .72) for q in range(k))


def brick_html(bid, c, w, h, pmax):
    col = c['col']; top = mix(col, '#ffffff', .2); side = mix(col, '#000000', .28)
    dark = lum(col) > .55
    px, rows = fit_body(c, w - 70, h - 34, pmax)
    sh = '0 2px 0 rgba(255,255,255,.45)' if dark else f'0 4px 0 {mix(col, "#000000", .35)}'
    return (f'<div class="sq" id="q{bid}">'
            f'<div class="f sdf" style="width:{D}px;height:{h:.0f}px;left:{w:.0f}px;background:linear-gradient(180deg,{side},{mix(side, "#000000", .15)})"></div>'
            f'<div class="f tp" style="width:{w:.0f}px;background:{top}">{studs(w, top, col)}</div>'
            f'<div class="f fr" style="width:{w:.0f}px;height:{h:.0f}px;background:linear-gradient(180deg,{mix(col, "#ffffff", .14)},{col} 45%,{mix(col, "#000000", .1)})">'
            f'<div class="txt" style="font-size:{px}px;line-height:{px * LH:.0f}px;color:{INK if dark else "#ffffff"};text-shadow:{sh}">{rows_html(rows, c["hlc"])}</div></div></div>')


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        br = sc['broll']
        chars = sum(len(c['text']) for c in sc['cards'])
        nat = 1.8 + chars / 14 + 0.35 * len(sc['cards']) + (2.4 if br else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(5050)
    js, pre, stacks, flats, bcss = [], [], [], [], ''
    A = js.append
    hide = lambda sel, props: pre.append(f'gsap.set("{sel}",{props});tl.set("{sel}",{props},0);')

    # intro camera swings in
    A('tl.fromTo("#cam",{rotationX:-40,rotationY:-62,z:-520},{rotationX:-16,rotationY:-30,z:-60,duration:1.5,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')

    start, ns = 0.0, len(scenes)
    for si, sc in enumerate(scenes):
        d, br, last = sc['dur'], sc['broll'], si == ns - 1
        end = start + d
        # camera: slow orbit + push, alternating direction so scenes join without a jump
        r0, r1, z0, z1 = (-30, -18, -60, 20) if si % 2 == 0 else (-18, -30, 20, -60)
        c0 = 1.5 if si == 0 else start
        if end - c0 > .3:
            A(f'tl.fromTo("#cam",{{rotationX:-16,rotationY:{r0},z:{z0}}},{{rotationX:-16,rotationY:{r1},z:{z1},duration:{end - c0:.2f},ease:"sine.inOut",immediateRender:false}},{c0:.2f});')
        if br:   # compact 2D title brick + flat toy plate with the cutaway
            c = {'text': ' '.join(x['text'] for x in sc['cards']), 'hl': None}
            col = sc['cards'][0]['col']
            px, rows = fit_body(c, 860, 104, 56)
            dark = lum(col) > .55
            bh_, bcss, bj = render_broll(br, si, start, d, THEME, (30, 40, 900, 830 - 80))
            k = 12
            nubs = ''.join(f'<i style="left:{40 + q * (880 / (k - 1)) - 22:.0f}px;background:{mix(col, "#ffffff", .2)};box-shadow:inset 0 -5px 0 {mix(col, "#000000", .25)}"></i>' for q in range(k))
            flats.append(f'<div class="tb" id="tb{si}"><div class="nub">{nubs}</div><div class="tbf" style="background:linear-gradient(180deg,{mix(col, "#ffffff", .14)},{col} 45%,{mix(col, "#000000", .1)});'
                         f'box-shadow:12px 12px 0 {mix(col, "#000000", .3)}"><div class="txt" style="font-size:{px}px;line-height:{px * LH:.0f}px;color:{INK if dark else "#ffffff"}">'
                         f'{rows_html(rows, col)}</div></div></div>'
                         f'<div class="brc" id="bc{si}">{bh_}</div>')
            for sel, t0 in ((f'#bc{si}', start), (f'#tb{si}', start + .08)):
                hide(sel, '{y:-1200}')
                A(f'tl.fromTo("{sel}",{{y:-1200,rotation:-4}},{{y:0,rotation:0,duration:.42,ease:"back.out(1.4)",immediateRender:false}},{t0:.2f});')
                if not last:
                    A(f'tl.fromTo("{sel}",{{y:0,rotation:0}},{{y:1300,rotation:{6 if sel[1] == "b" else -6},duration:.45,ease:"power2.in",immediateRender:false}},{end - .42:.2f});')
            A(bj.rstrip('\n'))
            start = end
            continue
        n = len(sc['cards'])
        h = min(240, 700 / n)
        pmax = min(84, int(h * .5))
        stg = min(.55, max(.12, (.68 * d - .7) / max(1, n - 1)))
        bricks = []
        for i, c in enumerate(sc['cards']):
            w = max(460, min(860, width(c['text'], pmax) + 120 + (24 if c['hl'] else 0)))
            room = (920 - w) / 2
            cx = 540 + (rnd() * 2 - 1) * min(50, room)
            y = FLOOR - (i + 1) * h
            bid = f'{si}_{i}'
            bricks.append(f'<div class="bk" id="b{bid}" style="left:{cx - w / 2:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px">{brick_html(bid, c, w, h, pmax)}</div>')
            off = y + h + 140
            t0 = start + .2 + i * stg
            land = t0 + .5
            rz = (rnd() * 2 - 1) * 10
            hide(f'#b{bid}', f'{{y:{-off:.0f}}}')
            A(f'tl.fromTo("#b{bid}",{{y:{-off:.0f},rotationZ:{rz:.1f}}},{{y:0,rotationZ:0,duration:.5,ease:"power2.in",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#q{bid}",{{scaleY:.8,scaleX:1.07}},{{scaleY:1,scaleX:1,duration:.5,ease:"back.out(4)",immediateRender:false}},{land:.2f});')
            if i:
                A(f'tl.fromTo("#st{si}",{{y:8}},{{y:0,duration:.3,ease:"power2.out",immediateRender:false}},{land:.2f});')
            if c['hl']:
                hide(f'#b{bid} .mk', '{scale:0}')
                A(f'tl.fromTo("#b{bid} .mk",{{scale:0,rotation:-14}},{{scale:1,rotation:-2,duration:.45,ease:"back.out(3)",immediateRender:false}},{land + .25:.2f});')
            if not last:   # knocked off the plate, tumbling
                sd = 1 if (i + si) % 2 == 0 else -1
                A(f'tl.fromTo("#b{bid}",{{x:0,y:0,rotationZ:0,rotationX:0}},{{x:{sd * (1300 + rnd() * 300):.0f},y:{-(80 + rnd() * 260):.0f},'
                  f'rotationZ:{sd * (40 + rnd() * 80):.0f},rotationX:{(rnd() * 2 - 1) * 90:.0f},duration:.6,ease:"power2.in",immediateRender:false}},{end - .45 + (n - 1 - i) * .03:.2f});')
        stacks.append(f'<div class="st" id="st{si}">{"".join(bricks)}</div>')
        start = end

    if bcss: bcss += ('.brc{position:absolute;left:60px;top:210px;width:960px;height:830px;border-radius:30px;background:#ffffff;'
                      'box-shadow:inset 0 -14px 0 rgba(0,0,0,.07),14px 16px 0 rgba(150,100,40,.22)}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{STACKS}', '\n'.join(stacks))
            .replace('{FLATS}', '\n'.join(flats)).replace('{JS}', ''.join(pre) + '\n' + '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bungee&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#ffe2a6;font-family:"Bungee",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse 90% 75% at 50% 30%,#fff8e4 0%,#ffe8b6 50%,#ffcf8c 100%);
 perspective:1500px;perspective-origin:50% 40%}
#dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.6) 4px,transparent 4.5px);background-size:60px 60px}
#cam,.st,.bk,.sq,.tp,.pl{transform-style:preserve-3d}
#cam,.st{position:absolute;left:0;top:0;width:1080px;height:1080px}
#cam{transform-origin:540px 620px}
.bk{position:absolute}
.sq{position:absolute;left:0;top:0;width:100%;height:100%;transform-origin:50% 100%}
.f{position:absolute;left:0;top:0}
.fr{display:flex;align-items:center;justify-content:center;border-radius:8px;transform:translateZ(60px);
 box-shadow:inset 0 -7px 0 rgba(0,0,0,.13),inset 0 5px 0 rgba(255,255,255,.28)}
.tp{top:-120px;height:120px;transform-origin:50% 100%;transform:translateZ(60px) rotateX(90deg)}
.sdf{transform-origin:0 50%;transform:translateZ(60px) rotateY(90deg)}
.sd{position:absolute;width:50px;height:50px;border-radius:50%}
.sn{transform:translateZ(12px)}
.pl{position:absolute;left:40px;top:460px;width:1000px;height:420px;transform-origin:50% 100%;transform:translateZ(210px) rotateX(90deg);
 border-radius:10px;background-color:#38a547;background-image:radial-gradient(circle,#62cc70 0 13px,#2a8a38 14px 17px,transparent 18px);background-size:50px 50px}
.plf{position:absolute;left:40px;top:880px;width:1000px;height:40px;transform:translateZ(210px);background:linear-gradient(180deg,#2c8f3a,#1f6e2b);border-radius:0 0 10px 10px}
.psh{position:absolute;left:60px;top:120px;width:880px;height:190px;border-radius:50%;background:radial-gradient(ellipse,rgba(10,50,15,.45),transparent 70%)}
.txt{white-space:nowrap;text-align:center}
.row{display:block}
.mk{display:inline-block;padding:0 12px;border-radius:10px;font-weight:400;box-shadow:0 4px 0 rgba(0,0,0,.18)}
.tb{position:absolute;left:60px;top:36px;width:960px;height:150px}
.nub{position:absolute;left:0;top:0;width:960px;height:26px}
.nub i{position:absolute;top:0;width:44px;height:26px;border-radius:8px 8px 3px 3px}
.tbf{position:absolute;left:0;top:20px;width:948px;height:124px;border-radius:12px;display:flex;align-items:center;justify-content:center;
 box-shadow:inset 0 -7px 0 rgba(0,0,0,.13)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="dots"></div>
<div id="cam">
<div class="pl"><div class="psh"></div></div><div class="plf"></div>
{STACKS}
</div>
{FLATS}
<div id="fade" style="position:absolute;inset:0;background:#fff8e4"></div>
</div>
</div>
<script>
window.__timelines=window.__timelines||{};
const tl=gsap.timeline({paused:true});
{JS}
tl.to({},{duration:.01},{TOTAL}-.01);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 50 3D Blok Mainan (toy building blocks) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm50.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
