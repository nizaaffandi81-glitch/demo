#!/usr/bin/env python3
"""Style 41: 3D Bilik Isometrik (isometric low-poly room). Silent 1:1 (1080x1080) explainer, no footage.
Look: a clean pale-blue studio with one low-poly diorama room in near-isometric view: a thick floor slab with
tiles, two thick walls with a window and a frame, a rug, and flat-shaded low-poly props (every prop is built
from real 3D boxes: light top, mid front, dark side). The text sits above the room in Manrope ExtraBold, with
a painted marker underline for the highlight.
Motion (real CSS 3D): the camera orbits around the room: it swings in at the start, drifts slowly during each
scene and swings to a new angle between scenes, so you see the boxes from different sides. Each scene's props
drop into the room one by one with a bounce; at the end they lift out and the next set drops in. Text lines
slide up out of a mask one by one.
Use for: explaining a work setup, a process in one place, "apa ada dalam ...", simple systems.

Usage: python3 scripts/make_m41.py --content content.json [--out engine/m41.html]
Then: python3 scripts/make_offline.py engine/m41.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m41.html --start 0 --end <total> -o ../results/motion/41_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines above the room. A line is a string, or an object:                           required
             text             the words (wraps, shrinks to fit)                                    required
             color            ink | grey | teal | coral | amber | indigo | green | pink | red | "#rrggbb"
                              (light colours are darkened so they stay readable)                  default ink
             highlight        a word/phrase inside text, underlined with a marker                 optional
             highlight_color  marker colour (same names or hex)                                    default: scene accent
  props    1-4 low-poly props that drop into the room, e.g. ["pump","car","coins"]
           desk | laptop | chair | plant | lamp | shelf | pump | barrel | coins | car
                                                                   default: rotates a few work-room sets
  accent   prop + marker colour: teal | coral | amber | indigo | green | pink | "#rrggbb"   default: rotates
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat card that covers the room; the lines are joined into a compact title
           above it, +2.4 s default length; not together with "props":                       optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Harga"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2022", "label": "Subsidi"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"props":["pump","car"],"accent":"coral","lines":[{"text":"Kenapa petrol naik?","highlight":"naik"}]},
    {"lines":["Ikut harga dunia"],"broll":{"type":"timeline","points":[{"year":"2022","label":"Naik"},{"year":"2024","label":"Turun"}]}},
    {"props":["coins"],"lines":["Jimat setiap bulan"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; 1-3 lines keep up to 2 rows each, 4-6
lines 1 row each; anything that cannot fit at the minimum size is cut with "…" (comfortable: about 50
characters on one line, 35 per line with 6 lines). Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

INK, GREY = '#1e2a3f', '#5d6b82'
ACCENTS = {'teal': '#18a999', 'coral': '#f26b5b', 'amber': '#f4a52a', 'indigo': '#5466e8', 'green': '#4cae5b', 'pink': '#e7609b'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e0443e', blue='#3d7de6', orange='#f08a2c',
              yellow='#f4c12a', purple='#8a5ce8', white='#ffffff')
ROTATE = ('teal', 'coral', 'indigo', 'amber', 'green', 'pink')
LH = 1.28
THEME = dict(font='"Manrope",sans-serif', ink=INK, accent=ACCENTS['indigo'], accent2=ACCENTS['teal'], warm=ACCENTS['coral'],
             gold=ACCENTS['amber'], ok=ACCENTS['green'], card='#ffffff', radius=.1, year_weight=800,
             shadow='8px 8px 0 #cfd9e6', drop='drop-shadow(5px 5px 0 rgba(30,42,63,.18))')

# low-poly props: boxes (x, y, w, d, h, z0, colour key) in a 140x140 floor footprint
# A accent, W wood, D dark, M metal, L light, G leaf, Y gold, S screen
PROPS = {
    'desk': [(0, 0, 140, 90, 10, 60, 'W')] + [(x, y, 10, 10, 60, 0, 'D') for x in (4, 126) for y in (4, 76)],
    'laptop': [(30, 44, 80, 56, 6, 0, 'M'), (30, 40, 80, 5, 54, 6, 'D'), (36, 46, 68, 2, 42, 12, 'S')],
    'chair': [(x, y, 8, 8, 40, 0, 'D') for x in (36, 96) for y in (36, 96)] + [(34, 34, 72, 72, 10, 40, 'A'), (34, 34, 72, 10, 62, 50, 'A')],
    'plant': [(45, 45, 50, 50, 40, 0, 'A'), (32, 32, 76, 76, 48, 40, 'G'), (50, 50, 40, 40, 36, 88, 'G')],
    'lamp': [(50, 50, 40, 40, 8, 0, 'D'), (66, 66, 8, 8, 104, 8, 'M'), (44, 44, 52, 52, 32, 108, 'A')],
    'shelf': [(10, 10, 120, 50, 6, z, 'W') for z in (0, 56, 112)] + [(10, 10, 8, 50, 118, 0, 'W'), (122, 10, 8, 50, 118, 0, 'W'),
              (24, 16, 16, 36, 40, 6, 'A'), (44, 16, 12, 36, 34, 6, 'G'), (60, 16, 16, 36, 44, 6, 'D'), (30, 16, 22, 36, 30, 62, 'Y'), (80, 16, 30, 36, 36, 62, 'A')],
    'pump': [(30, 30, 84, 74, 8, 0, 'D'), (42, 40, 60, 54, 128, 8, 'A'), (50, 94, 44, 3, 34, 86, 'S'), (102, 56, 10, 22, 44, 60, 'D'), (40, 38, 64, 58, 10, 136, 'L')],
    'barrel': [(40, 40, 60, 60, 96, 0, 'A'), (37, 37, 66, 66, 7, 20, 'D'), (37, 37, 66, 66, 7, 66, 'D')],
    'coins': [(24, 24, 40, 40, 24, 0, 'Y'), (78, 30, 40, 40, 52, 0, 'Y'), (46, 82, 40, 40, 78, 0, 'Y')],
    'car': [(x, y, 24, 10, 24, 0, 'D') for x in (22, 98) for y in (34, 98)] + [(10, 42, 130, 58, 30, 12, 'A'), (40, 47, 62, 48, 28, 42, 'L')],
}
SETS = (('desk', 'laptop', 'chair', 'plant'), ('shelf', 'lamp'), ('pump', 'car', 'coins'), ('barrel', 'plant', 'laptop'))
SLOTS = {1: [(-70, -70)], 2: [(-190, -30), (40, -110)], 3: [(-195, -195), (40, -180), (-70, 50)],
         4: [(-200, -200), (40, -200), (-200, 40), (40, 40)]}


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    """Conservative Manrope 800 width (no measured table): em per character class."""
    em = sum(.3 if c in " .,:;!|il'`" else .94 if c in 'MWmw' else .74 if c.isupper() or c.isdigit() else .6 for c in text)
    return em * px * 1.05


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black"))} or a hex like #18a999')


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
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        acc = color(sc.get('accent'), w, 'accent') or ACCENTS[ROTATE[(i - 1) % len(ROTATE)]]
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())[:200]
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or INK
            if lum(ink) > 0.55: ink = mix(ink, '#000000', 0.5)
            items.append({'text': text, 'hl': hl, 'ink': ink, 'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        props = sc.get('props')
        if broll and props is not None: die(f'{w}: use only one of "broll" or "props"')
        if props is None: props = [] if broll else list(SETS[(i - 1) % len(SETS)])
        else:
            if isinstance(props, str): props = [props]
            if not isinstance(props, list) or not 1 <= len(props) <= 4 or any(str(p).strip().lower() not in PROPS for p in props):
                die(f'{w}: "props" must be a list of 1-4 of {", ".join(PROPS)}')
            props = [str(p).strip().lower() for p in props]
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'props': props, 'broll': broll})
    return out


# ---------------------------------------------------------------- text fit (same approach as make_m40.py)
def words_of(c):
    t, a, b = c['text'], -1, -1
    if c['hl']:
        a = t.lower().index(c['hl'].lower()); b = a + len(c['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px, maxw):
    rows, cur, cw = [], [], 0
    sp = width(' ', px)
    for wt, hl in words:
        ww = width(wt, px)
        if ww > maxw:
            while len(wt) > 1 and width(wt + '…', px) > maxw: wt = wt[:-1]
            wt += '…'; ww = width(wt, px)
        if cur and cw + sp + ww > maxw:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def cut(rows, cap, px, maxw):
    if len(rows) <= cap: return rows
    rows = [list(r) for r in rows[:cap]]
    last = rows[-1]
    while len(last) > 1 and width(' '.join(w_ for w_, _ in last) + ' …', px) > maxw: last.pop()
    last[-1] = [last[-1][0].rstrip('.,;:!?…') + '…', last[-1][1]]
    return rows


def fit(wordlists, maxw, avail, pmax, pmin, cap, gap):
    px = pmax
    while True:
        res = [wrap(w_, px, maxw) for w_ in wordlists]
        whole = all(width(w_, px) <= maxw for wl in wordlists for w_, _ in wl)
        hh = sum(len(r) * px * LH for r in res) + gap * px * (len(res) - 1)
        if (whole and all(len(r) <= cap for r in res) and hh <= avail) or px <= pmin: break
        px -= 2
    res = [cut(r, cap, px, maxw) for r in res]
    return px, res, sum(len(r) * px * LH for r in res) + gap * px * (len(res) - 1)


def rows_html(rows, hlc):
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run:
                parts.append(f'<b class="mk" style="background-image:linear-gradient({hlc},{hlc})">{" ".join(run)}</b>'); run = []
            if wt: parts.append(html.escape(wt))
        out.append('<span class="row"><span>' + ' '.join(parts) + '</span></span>')
    return ''.join(out)


# ---------------------------------------------------------------- low-poly boxes
def cub(x, y, w, d, h, z0, c, top=''):
    """A box on the floor plane: only the three faces the camera can see (top, +y front, +x side)."""
    return (f'<i class="f" style="left:{x}px;top:{y}px;width:{w}px;height:{d}px;transform:translateZ({z0 + h}px);background:{mix(c, "#ffffff", .18)};{top}"></i>'
            f'<i class="f" style="left:{x}px;top:{y + d - h}px;width:{w}px;height:{h}px;transform-origin:50% 100%;transform:translateZ({z0}px) rotateX(-90deg);background:{c}"></i>'
            f'<i class="f" style="left:{x + w - h}px;top:{y}px;width:{h}px;height:{d}px;transform-origin:100% 50%;transform:translateZ({z0}px) rotateY(90deg);background:{mix(c, "#0e1626", .28)}"></i>')


def room():
    wall, slab = '#e9eef6', '#c9d3e2'
    tiles = ('background-image:linear-gradient(rgba(30,42,63,.07) 2px,transparent 2px),linear-gradient(90deg,rgba(30,42,63,.07) 2px,transparent 2px);'
             'background-size:60px 60px;background-position:16px 16px')
    return (cub(-256, -256, 512, 512, 20, -20, slab, tiles.replace('background-image', 'background-color:#f3efe8;background-image'))
            + cub(-256, -256, 512, 16, 230, 0, wall) + cub(-256, -240, 16, 496, 230, 0, mix(wall, '#c6d2e6', .3))
            + cub(-150, -240, 170, 3, 110, 80, '#9fd3f2', 'background:#d7e6f2') + cub(-142, -237, 154, 2, 4, 132, '#ffffff')
            + cub(-240, -20, 3, 120, 90, 90, '#ffffff') + cub(-237, -10, 2, 100, 70, 100, '#cfe3d4')
            + '<i class="f" id="rug" style="left:-170px;top:-170px;width:380px;height:380px;border-radius:40px;transform:translateZ(1px);background:#dfe6f0"></i>')


def prop(name, acc):
    pal = {'A': acc, 'W': '#c98d5a', 'D': '#3a4458', 'M': '#a9b4c6', 'L': '#bfe3f5', 'G': '#55b86a', 'Y': '#f6c445', 'S': mix(acc, '#ffffff', .55)}
    return ''.join(cub(x, y, w, d, h, z0, pal[k]) for x, y, w, d, h, z0, k in PROPS[name])


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 1.8 + chars / 14 + 0.3 * len(sc['lines']) + 0.3 * len(sc['props']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    js, hide, texts, props, brs, bcss = [], [], [], [], [], ''
    A = js.append

    def ent(sel, frm, to, t):   # entrance tween; its from-state is also set up front so nothing flashes early
        hide.append(f'gsap.set("{sel}",{{{frm}}});')
        A(f'tl.fromTo("{sel}",{{{frm}}},{{{to},immediateRender:false}},{t:.2f});')

    A('tl.fromTo("#orbit",{rotationZ:95,z:-260},{rotationZ:33,z:0,duration:1.8,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')
    start, ns = 0.0, len(scenes)
    for si, sc in enumerate(scenes):
        acc, br, end, last = sc['accent'], sc['broll'], start + sc['dur'], si == ns - 1
        a0, a1 = (33, 41) if si % 2 == 0 else (60, 52)
        # camera: swing to this scene's angle, then a slow drift
        if si: A(f'tl.fromTo("#orbit",{{rotationZ:{(41 if si % 2 else 52)}}},{{rotationZ:{a0},duration:1.0,ease:"power2.inOut",immediateRender:false}},{start - .2:.2f});')
        h0 = start + (1.8 if si == 0 else .8)
        if end - h0 > .3: A(f'tl.fromTo("#orbit",{{rotationZ:{a0}}},{{rotationZ:{a1},duration:{end - .2 - h0:.2f},ease:"sine.inOut",immediateRender:false}},{h0:.2f});')
        words = [words_of(c) for c in sc['lines']]
        if br:
            px, res, hh = fit([sum(words, [])], 940, 160, 58, 30, 2, 0)
            top, res, lines = 40 + (170 - hh) / 2, res, sc['lines'][:1]
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 720))
            brs.append(f'<div class="brc" id="bc{si}" style="box-shadow:14px 14px 0 {mix(acc, "#1e2a3f", .25)},0 30px 60px rgba(30,42,63,.18)">{bh_}</div>')
            ent(f'#bc{si}', 'opacity:0,x:-60,y:40', 'opacity:1,x:0,y:0,duration:.5,ease:"power3.out"', start + .08)
            A(bj.rstrip('\n'))
            if not last: A(f'tl.fromTo("#bc{si}",{{opacity:1,x:0}},{{opacity:0,x:60,duration:.35,ease:"power2.in",immediateRender:false}},{end - .4:.2f});')
        else:
            n = len(words)
            px, res, hh = fit(words, 940, 280, {1: 84, 2: 70, 3: 58}.get(n, 48), 26, 2 if n <= 3 else 1, .22)
            top, lines = 50 + (280 - hh) / 2, sc['lines']
        blk, y = '', top
        for k, (c, rows) in enumerate(zip(lines, res)):
            blk += (f'<div class="ln" id="l{si}_{k}" style="top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">'
                    f'{rows_html(rows, c["hlc"] if not br else sc["lines"][0]["hlc"])}</div>')
            t = start + .25 + k * .14
            ent(f'#l{si}_{k} .row>span', 'yPercent:110', 'yPercent:0,duration:.55,ease:"power3.out",stagger:.06', t)
            if any(h_ for r in rows for _, h_ in r):
                A(f'tl.fromTo("#l{si}_{k} .mk",{{backgroundSize:"0% .3em"}},{{backgroundSize:"100% .3em",duration:.45,ease:"power2.out",immediateRender:false}},{t + .55:.2f});')
            if not last: A(f'tl.fromTo("#l{si}_{k} .row>span",{{yPercent:0}},{{yPercent:-110,duration:.35,ease:"power2.in",immediateRender:false}},{end - .4 + k * .04:.2f});')
            y += len(rows) * px * LH + .22 * px
        texts.append(f'<div class="sc" id="sc{si}">{blk}</div>')
        A(f'tl.set("#sc{si}",{{visibility:"visible"}},{start:.2f});')
        if not last: A(f'tl.set("#sc{si}",{{visibility:"hidden"}},{end:.2f});')
        # props drop in, bounce, lift out at the end
        for k, name in enumerate(sc['props']):
            x, yv = SLOTS[len(sc['props'])][k]
            props.append(f'<div class="pr" id="r{si}_{k}" style="left:{x}px;top:{yv}px">{prop(name, acc)}</div>')
            t = start + .3 + k * .18
            ent(f'#r{si}_{k}', 'z:900', 'z:0,duration:.8,ease:"bounce.out"', t)
            if not last: A(f'tl.fromTo("#r{si}_{k}",{{z:0}},{{z:1100,duration:.45,ease:"power2.in",immediateRender:false}},{end - .45 + k * .05:.2f});')
        if sc['props']:
            A(f'tl.fromTo("#rug",{{backgroundColor:"#dfe6f0"}},{{backgroundColor:"{mix(acc, "#ffffff", .72)}",duration:.5,ease:"power1.out",immediateRender:false}},{start + .2:.2f});')
        start = end

    if bcss: bcss += '.brc{position:absolute;left:60px;top:250px;width:960px;height:780px;border-radius:28px;background:#ffffff}\n'
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{ROOM}', room()).replace('{PROPS}', ''.join(props))
            .replace('{TEXT}', '\n'.join(texts)).replace('{BRS}', ''.join(brs)).replace('{JS}', '\n'.join(hide + js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#e6edf6;font-family:"Manrope",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse 75% 60% at 50% 66%,#f7f9fc 0%,#e4ebf5 60%,#d3deec 100%);perspective:2200px;perspective-origin:50% 60%}
#tilt{position:absolute;left:540px;top:730px;width:0;height:0;transform-style:preserve-3d;transform:rotateX(57deg)}
#orbit,.pr{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}
.f{position:absolute;display:block}
.sc{position:absolute;inset:0;visibility:hidden}
.ln{position:absolute;left:0;width:1080px;text-align:center;font-weight:800;white-space:nowrap;letter-spacing:-.02em}
.row{display:block;overflow:hidden}
.row>span{display:inline-block}
.mk{background-repeat:no-repeat;background-position:0 88%;background-size:0% .3em;padding:0 .08em}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="tilt"><div id="orbit">{ROOM}
{PROPS}
</div></div>
{TEXT}
{BRS}<div id="fade" style="position:absolute;inset:0;background:#eef3f9"></div>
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
    ap = argparse.ArgumentParser(description='Style 41 3D Bilik Isometrik (isometric low-poly room) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm41.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
