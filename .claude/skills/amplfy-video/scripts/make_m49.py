#!/usr/bin/env python3
"""Style 49: 3D Angkasa Neon (neon space). Silent 1:1 (1080x1080) explainer, no footage.
Look: deep space, a 3D starfield, a glowing magenta ringed planet and a small cyan moon far away, a neon grid
floor running into the distance. The lines sit on a dark glass panel with real thickness (neon edge layers),
glowing border and HUD corner brackets, text in Orbitron with a neon glow.
Motion (real CSS 3D): the camera dollies forward through the stars all the time; between scenes it warps ahead
(stars rush past, the planet comes closer), the old panel flies past the camera and the next panel comes in from
deep space, turning to face you. Lines flicker on one by one like neon tubes, the highlight lights up in a neon
pill. The panel floats and turns slowly; the planet ring spins; the grid floor scrolls toward you.
Use for: tech, AI, future, apps.

Usage: python3 scripts/make_m49.py --content content.json [--out engine/m49.html]
Then: python3 scripts/make_offline.py engine/m49.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m49.html --start 0 --end <total> -o ../results/motion/49_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 short lines on the glass panel. A line is a string, or an object:                required
             text             the words (wraps, shrinks to fit)                                required
             color            ink | grey | cyan | magenta | lime | violet | orange | blue | red | "#rrggbb"
                              (dark colours are lightened so they glow on black)              default ink (white)
             highlight        a word/phrase inside text, lit in a neon pill                   optional
             highlight_color  pill colour (same names or hex)                                 default: scene accent
  accent   neon colour of the panel edge, glow and pill: cyan | magenta | lime | violet | orange | blue | "#rrggbb"
                                                                                              default: rotates
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat neon glass card; the lines become a compact glowing title above it
           (highlights not shown), +2.4 s default length:                                     optional
           {"type": "icons", "items": [{"icon": "chart", "label": "Data"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Murah"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"accent":"cyan","lines":[{"text":"AI ubah cara kita kerja","highlight":"AI"}]},
    {"lines":["Dari idea ke hasil"],"broll":{"type":"icons","link":"arrow",
      "items":[{"icon":"idea","label":"Idea"},{"icon":"phone","label":"App"},{"icon":"chart","label":"Hasil"}]}},
    {"accent":"magenta","lines":["Mula hari ini"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length (Orbitron is wide); anything that cannot
fit at the minimum size is cut with "…" (comfortable: about 70 characters for one line, 30 per line with 6 lines).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK, GREY = '#eef6ff', '#9aa6c8'
ACCENTS = {'cyan': '#22e8ff', 'magenta': '#ff4fd8', 'lime': '#9dff3c', 'violet': '#a77bff', 'orange': '#ff9d2e', 'blue': '#4d8bff'}
COLORS = dict(ACCENTS, ink=INK, white=INK, grey=GREY, gray=GREY, red='#ff4d5e', black=INK)
ROTATE = ('cyan', 'magenta', 'lime', 'violet', 'orange', 'blue')
LH, GAP = 1.2, .3


def width(text, px):   # conservative em estimate for Orbitron Bold (a wide font)
    return sum(.34 if c in " .,:;!|il'`" else 1.06 if c in 'MWmw' else .88 if c.isupper() or c.isdigit() else .74 for c in text) * px


THEME = dict(font='"Orbitron",sans-serif', ink=INK, accent=ACCENTS['cyan'], accent2=ACCENTS['magenta'], warm=ACCENTS['orange'],
             gold='#ffe14f', ok=ACCENTS['lime'], card='#141a4a', radius=.18, icon_mode='glow', label_weight=700, year_weight=900,
             tracking='.02em', shadow='0 0 0 2px rgba(34,232,255,.35),0 0 26px rgba(34,232,255,.25)',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple"))} or a hex like #22e8ff')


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
            text = ' '.join(str(ln['text']).split())
            if len(text) > 200: text = text[:199].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or INK
            if lum(ink) < 0.35: ink = mix(ink, '#ffffff', 0.5)
            items.append({'text': text, 'ink': ink, 'hl': hl, 'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'broll': broll})
    return out


# ---------------------------------------------------------------- text fit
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
    return width(wt, px) + (16 if hl else 0)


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


def cut(rows, cap, px, maxw):
    if len(rows) <= cap: return rows
    rows = rows[:cap]; last = rows[-1]
    while len(last) > 1 and sum(wlen(w_, h_, px) for w_, h_ in last) + width(' …', px) * len(last) > maxw: last.pop()
    last[-1][0] = last[-1][0].rstrip('.,;:!?…') + '…'
    return rows


def fit_lines(items, mw, mh, pmax, pmin):
    """Largest size where every line wraps inside mw x mh; at the minimum, lines are cut with … -> (px, rows, height)."""
    words = [words_of(c) for c in items]
    hgt = lambda res, px: sum(len(r) for r in res) * px * LH + (len(res) - 1) * px * GAP
    px = pmax
    while True:
        res = [wrap(w_, px, mw) for w_ in words]
        if hgt(res, px) <= mh or px <= pmin: break
        px -= 2
    if hgt(res, px) > mh:
        cap = max(1, int((mh - (len(res) - 1) * GAP * px) / (len(res) * px * LH)))
        res = [cut(r, cap, px, mw) for r in res]
    return px, res, hgt(res, px)


def rows_html(rows, hlc, ink):
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run:
                parts.append(f'<b class="mk" style="background-image:linear-gradient({hlc},{hlc});color:{ink}">{" ".join(run)}</b>'); run = []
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


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 2.2 + chars / 13 + 0.3 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4949)
    js, stars, panels, flat, bcss = [], [], [], [], ''
    A = js.append
    rep = lambda per: int(total / per) + 1
    # ---- starfield: one block of stars repeated 2200px deeper, so moving the field by 2200px loops seamlessly
    for k in range(70):
        x, y, z = int(-900 + rnd() * 2880), int(-900 + rnd() * 2880), int(-1800 + rnd() * 2200)
        s = 2.5 + rnd() * 3.5
        col = ('#ffffff', '#9ff6ff', '#ffb8f1', '#ffffff')[k % 4]
        for b in (0, 2200):
            stars.append(f'<i style="left:{x}px;top:{y}px;width:{s:.1f}px;height:{s:.1f}px;background:{col};box-shadow:0 0 {s * 2:.0f}px {col};transform:translateZ({z - b}px)"></i>')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.8,ease:"power1.out",immediateRender:false},0);')
    A('tl.fromTo("#stars",{z:0},{z:2200,duration:1.1,ease:"power3.out",immediateRender:false},0);')
    A(f'tl.fromTo("#floor",{{backgroundPosition:"0px 0px"}},{{backgroundPosition:"0px {int(total * 260)}px",duration:{total},ease:"none",immediateRender:false}},0);')
    A(f'tl.fromTo("#ring",{{rotation:0}},{{rotation:360,duration:{max(total, 20)},ease:"none",immediateRender:false}},0);')
    A(f'tl.fromTo("#cam",{{rotationY:-4,rotationX:2}},{{rotationY:4,rotationX:-2,duration:6.5,ease:"sine.inOut",yoyo:true,repeat:{rep(6.5)},immediateRender:false}},0);')
    A(f'tl.fromTo("#planets",{{x:70,y:-10}},{{x:-70,y:20,duration:{total},ease:"sine.inOut",immediateRender:false}},0);')

    start = 0.0
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        acc, br, n = sc['accent'], sc['broll'], len(sc['lines'])
        end = start + sc['dur']
        last = si == ns - 1
        sd = 1 if si % 2 == 0 else -1
        arrive = start + (1.1 if si == 0 else .3)
        # ---- camera: creep forward while the scene holds, warp ahead into the next scene
        hold_end = end - .6 if not last else end
        if hold_end - arrive > .2:
            A(f'tl.fromTo("#stars",{{z:0}},{{z:260,duration:{hold_end - arrive:.2f},ease:"none",immediateRender:false}},{arrive:.2f});')
        if not last:
            A(f'tl.fromTo("#stars",{{z:260}},{{z:2200,duration:.9,ease:"power2.in",immediateRender:false}},{end - .6:.2f});')
            A(f'tl.fromTo("#planets",{{z:{si * 160},scale:1}},{{z:{(si + 1) * 160},scale:1,duration:.9,ease:"power2.inOut",immediateRender:false}},{end - .6:.2f});')
            A(f'tl.fromTo("#cam",{{rotationZ:0}},{{rotationZ:{sd * 3},duration:.45,ease:"sine.inOut",yoyo:true,repeat:1,immediateRender:false}},{end - .6:.2f});')
        if br:
            # ---- compact glowing title + flat neon glass card for the b-roll
            px, res, th = fit_lines([{'text': ' '.join(c['text'] for c in sc['lines']), 'hl': None}], 960, 132, 52, 26)
            flat.append(f'<div class="ttl" id="tt{si}" style="top:{36 + (132 - th) / 2:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;text-shadow:0 0 14px {acc},0 0 34px {acc}">'
                        f'{rows_html(res[0], acc, INK)}</div>')
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 740))
            flat.append(f'<div class="brc" id="bc{si}" style="border-color:{acc};box-shadow:0 0 30px {acc}66,inset 0 0 40px {acc}22">{bh_}</div>')
            A(f'tl.fromTo("#tt{si}",{{opacity:0}},{{opacity:1,duration:.35,ease:"steps(4)",immediateRender:false}},{start + .1:.2f});')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,scale:.9,y:40}},{{opacity:1,scale:1,y:0,duration:.5,ease:"power3.out",immediateRender:false}},{start + .08:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#tt{si},#bc{si}",{{opacity:1,scale:1}},{{opacity:0,scale:1.15,duration:.35,ease:"power2.in",immediateRender:false}},{end - .4:.2f});')
            start = end
            continue
        # ---- glass panel with neon edge layers, text flickers on line by line
        pad = 60
        pmax = 76 if n == 1 else 58 if n <= 3 else 46
        px, res, th = fit_lines(sc['lines'], 900 - 2 * pad, 820 - 2 * pad, pmax, 22)
        h = max(300, th + 2 * pad)
        y, lines = (h - th) / 2, []
        for k, (c, rows) in enumerate(zip(sc['lines'], res)):
            lines.append(f'<div class="ln" id="l{si}_{k}" style="top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]};text-shadow:0 0 12px {acc}">'
                         f'{rows_html(rows, c["hlc"], c["ink"])}</div>')
            y += len(rows) * px * LH + px * GAP
        slabs = ''.join(f'<div class="sl" style="transform:translateZ(-{k * 7}px);border-color:{mix(acc, "#05051a", k / 6)};background:{mix(acc, "#05051a", .7 + k / 20)}"></div>' for k in range(5, 0, -1))
        brk = ''.join(f'<b class="hud" style="{v}:18px;{hz}:18px;border-color:{acc};border-{"bottom" if v == "top" else "top"}:0;border-{"right" if hz == "left" else "left"}:0"></b>'
                      for v in ('top', 'bottom') for hz in ('left', 'right'))
        panels.append(f'<div class="pn" id="pn{si}" style="top:{540 - h / 2:.0f}px;height:{h:.0f}px"><div class="ph" id="ph{si}">{slabs}'
                      f'<div class="fc" style="border-color:{acc};box-shadow:0 0 34px {acc}88,inset 0 0 46px {acc}26">{brk}<i class="scan" id="sc{si}" style="background:linear-gradient(90deg,transparent,{acc},transparent)"></i>{"".join(lines)}</div></div></div>')
        A(f'tl.fromTo("#pn{si}",{{z:-2600,opacity:0,rotationY:{sd * 28},rotationX:10}},{{z:0,opacity:1,rotationY:{-sd * 7},rotationX:4,duration:1.0,ease:"power3.out",immediateRender:false}},{start + (.1 if si == 0 else -.3):.2f});')
        A(f'tl.fromTo("#sc{si}",{{y:0,opacity:.9}},{{y:{h - 8:.0f},opacity:0,duration:.9,ease:"power1.inOut",immediateRender:false}},{arrive - .2:.2f});')
        hold = end - arrive
        if hold > .5:
            A(f'tl.fromTo("#ph{si}",{{y:0,rotationY:0}},{{y:-12,rotationY:{sd * 5},duration:2,ease:"sine.inOut",yoyo:true,repeat:{int(hold / 2) + 1},immediateRender:false}},{arrive:.2f});')
        stg = min(.4, max(.12, (sc['dur'] * .5 - .6) / n))
        for k, c in enumerate(sc['lines']):
            t0 = arrive - .35 + k * stg
            A(f'tl.fromTo("#l{si}_{k}",{{opacity:0}},{{opacity:1,duration:.35,ease:"steps(4)",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#l{si}_{k}",{{x:-24}},{{x:0,duration:.45,ease:"power3.out",immediateRender:false}},{t0:.2f});')
            if c['hl']:
                hink = '#ffffff' if lum(c['hlc']) < 0.45 else '#06061a'
                A(f'tl.fromTo("#l{si}_{k} .mk",{{backgroundSize:"0% 100%",color:"{c["ink"]}"}},{{backgroundSize:"100% 100%",color:"{hink}",duration:.3,ease:"steps(3)",immediateRender:false}},{t0 + .4:.2f});')
        if not last:
            A(f'tl.fromTo("#pn{si}",{{z:0,opacity:1}},{{z:900,opacity:0,duration:.55,ease:"power2.in",immediateRender:false}},{end - .45:.2f});')
        start = end

    if bcss: bcss += ('.brc{position:absolute;left:60px;top:196px;width:960px;height:820px;border-radius:30px;border:3px solid;opacity:0;'
                      'background:linear-gradient(160deg,rgba(26,30,84,.88),rgba(8,10,36,.9))}\n'
                      '.ttl{position:absolute;left:60px;width:960px;text-align:center;color:#eef6ff;font-weight:700;white-space:nowrap;opacity:0}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{STARS}', ''.join(stars)).replace('{PANELS}', '\n'.join(panels))
            .replace('{FLAT}', '\n'.join(flat)).replace('{JS}', '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Orbitron:wght@700;900&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#03030d;font-family:"Orbitron",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;perspective:1000px;perspective-origin:50% 48%;
 background:radial-gradient(ellipse 80% 70% at 50% 40%,#1c1150 0%,#0b0b2c 50%,#03030d 100%)}
#cam,#stars,#planets{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-style:preserve-3d}
#stars i{position:absolute;border-radius:50%}
#floor{position:absolute;left:-1460px;top:-560px;width:4000px;height:3000px;transform:translateZ(-1300px) rotateX(90deg);
 background-image:linear-gradient(rgba(255,79,216,.55) 3px,transparent 3px),linear-gradient(90deg,rgba(34,232,255,.5) 3px,transparent 3px);
 background-size:200px 200px;
 -webkit-mask-image:radial-gradient(ellipse 45% 50% at 50% 50%,#000 0%,rgba(0,0,0,.5) 45%,transparent 75%);
 mask-image:radial-gradient(ellipse 45% 50% at 50% 50%,#000 0%,rgba(0,0,0,.5) 45%,transparent 75%)}
.pl{position:absolute;border-radius:50%;transform-style:preserve-3d}
#planet{left:700px;top:20px;width:380px;height:380px;transform:translateZ(-1500px);
 background:radial-gradient(circle at 34% 30%,#ffb3f0 0%,#ff4fd8 22%,#8a1fc9 58%,#1d0640 100%);box-shadow:0 0 90px rgba(255,79,216,.55)}
#ringw{position:absolute;left:-150px;top:-150px;width:680px;height:680px;transform:rotateZ(-16deg) rotateX(74deg);transform-style:preserve-3d}
#ring{position:absolute;inset:0;border-radius:50%;border:10px solid rgba(34,232,255,.85);box-shadow:0 0 30px #22e8ff,inset 0 0 30px #22e8ff;
 border-top-color:rgba(157,255,60,.85)}
#moon{left:40px;top:150px;width:150px;height:150px;transform:translateZ(-900px);
 background:radial-gradient(circle at 35% 30%,#d8fdff 0%,#22e8ff 30%,#0a5d8a 75%,#03203a 100%);box-shadow:0 0 50px rgba(34,232,255,.5)}
.pn{position:absolute;left:90px;width:900px;opacity:0;transform-style:preserve-3d}
.ph{position:absolute;inset:0;transform-style:preserve-3d}
.sl,.fc{position:absolute;inset:0;border-radius:26px;border:3px solid}
.fc{background:linear-gradient(160deg,rgba(30,34,96,.80),rgba(8,10,36,.86));overflow:hidden}
.hud{position:absolute;width:44px;height:44px;border:4px solid}
.scan{position:absolute;left:0;top:0;width:100%;height:6px;opacity:0}
.ln{position:absolute;left:60px;width:780px;text-align:center;font-weight:700;white-space:nowrap;opacity:0;letter-spacing:.02em}
.row{display:block}
.mk{border-radius:999px;padding:0 10px;margin:0 -2px;background-repeat:no-repeat;background-position:0 0;background-size:0% 100%;text-shadow:none}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="cam">
<div id="floor"></div>
<div id="planets"><div class="pl" id="moon"></div><div class="pl" id="planet"><div id="ringw"><div id="ring"></div></div></div></div>
<div id="stars">{STARS}</div>
{PANELS}
</div>
{FLAT}
<div id="fade" style="position:absolute;inset:0;background:#03030d"></div>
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
    ap = argparse.ArgumentParser(description='Style 49 3D Angkasa Neon (neon space) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm49.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
