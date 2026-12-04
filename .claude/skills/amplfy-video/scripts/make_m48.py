#!/usr/bin/env python3
"""Style 48: 3D Lipatan Kertas (folded paper). Silent 1:1 (1080x1080) explainer, no footage.
Look: a warm kraft-paper desk with faint creases and little two-tone origami triangles floating at different
depths. Each scene is a sheet of cream card stock folded like an accordion: one paper strip per line, coloured
paper on the back (the scene accent), soft shadows in every crease. A single line is a greeting card whose
coloured cover flap opens upward. Real CSS 3D: strips are hinged to each other (nested preserve-3d), the
sheet hangs tilted and slowly turns so you see the folds and the coloured back of the paper.
Motion: the folded packet drops in and settles, then the folds open one by one, each strip swinging down on its
crease while its shadow fades and its text appears; a marker paints the highlight. The sheet sways gently and is
swept off to the side when the scene ends; the next packet drops in. Origami bits parallax behind.
Use for: invitations, promos, step lists, friendly explainers.

Usage: python3 scripts/make_m48.py --content content.json [--out engine/m48.html]
Then: python3 scripts/make_offline.py engine/m48.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m48.html --start 0 --end <total> -o ../results/motion/48_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 short lines; each line is one folded paper strip. A line is a string, or an object:   required
             text             the words (wraps, shrinks to fit)                                required
             color            ink | grey | coral | teal | mustard | sky | pink | plum | red | "#rrggbb"
                              (light colours are darkened so they stay readable)              default ink
             highlight        a word/phrase inside text, painted on a marker                  optional
             highlight_color  marker colour (same names or hex)                               default: scene accent
  accent   colour of the paper back / cover flap / marker:
           coral | teal | mustard | sky | pink | plum | "#rrggbb"                             default: rotates
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat taped paper card; the lines become a compact title on a paper ribbon
           above it (highlights not shown), +2.4 s default length:                            optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Duit"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Murah"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"accent":"coral","lines":[{"text":"Jemputan istimewa","highlight":"istimewa"}]},
    {"lines":["Langkah 1: daftar","Langkah 2: datang","Langkah 3: menang"]},
    {"lines":["Jadual"],"broll":{"type":"timeline","points":[{"year":"9 pg","label":"Daftar"},{"year":"10 pg","label":"Mula"}]}}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 90 characters for one line, 40 per strip with 6 strips).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK, GREY = '#3a2e2a', '#7d6f66'
ACCENTS = {'coral': '#ff7a5c', 'teal': '#1fa39a', 'mustard': '#efae22', 'sky': '#4a90e2', 'pink': '#ff6fa8', 'plum': '#8a5cd6'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e5383b', white='#ffffff')
ROTATE = ('coral', 'teal', 'mustard', 'sky', 'pink', 'plum')
THEME = dict(font='"Fredoka",sans-serif', ink=INK, accent=ACCENTS['coral'], accent2=ACCENTS['teal'], warm=ACCENTS['mustard'],
             gold='#f7c948', ok=ACCENTS['teal'], card='#fffaf0', radius=.1, label_weight=600, year_weight=700,
             shadow='4px 6px 0 rgba(58,46,42,.16)', drop='drop-shadow(3px 5px 0 rgba(58,46,42,.18))')
LH, GAP = 1.14, .28


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):   # conservative em estimate for Fredoka SemiBold
    return sum(.3 if c in " .,:;!|il'`" else .92 if c in 'MWmw' else .74 if c.isupper() or c.isdigit() else .6 for c in text) * px * 1.02


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple"))} or a hex like #a173ff')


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
            if lum(ink) > 0.6: ink = mix(ink, '#000000', 0.45)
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
        nat = 2.2 + chars / 14 + 0.35 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4848)
    js, init, space, sheets, flat, bcss = [], [], [], [], [], ''
    A = js.append
    rep = lambda per: int(total / per) + 1
    # ---- origami bits floating at depth
    for k in range(12):
        acc = ACCENTS[ROTATE[k % 6]]
        z, s = int(-900 + rnd() * 800), int(46 + rnd() * 50)
        x, y = int(-120 + rnd() * 1320), int(-80 + rnd() * 1160)
        space.append(f'<div class="ori" id="o{k}" style="left:{x}px;top:{y}px;width:{s}px;height:{s}px;transform:translateZ({z}px)">'
                     f'<svg viewBox="0 0 60 52" width="100%" height="100%"><polygon points="0,0 30,0 30,52" fill="{acc}"/>'
                     f'<polygon points="30,0 60,0 30,52" fill="{mix(acc, "#3a2e2a", .25)}"/></svg></div>')
        per = 4 + rnd() * 4
        r0 = rnd() * 360
        A(f'tl.fromTo("#o{k}",{{rotation:{r0:.0f},rotationY:-40,y:0}},{{rotation:{r0 + 70:.0f},rotationY:40,y:{(rnd() - .5) * 120:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep(per)},immediateRender:false}},0);')
    A(f'tl.fromTo("#cam",{{rotationY:-3,x:-15}},{{rotationY:3,x:15,duration:7,ease:"sine.inOut",yoyo:true,repeat:{rep(7)},immediateRender:false}},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')

    start = 0.0
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        acc, br, n = sc['accent'], sc['broll'], len(sc['lines'])
        end = start + sc['dur']
        last = si == ns - 1
        sd = 1 if si % 2 == 0 else -1
        back = f'linear-gradient(180deg,{mix(acc, "#ffffff", .15)},{acc} 55%,{mix(acc, "#3a2e2a", .18)})'
        if br:
            # ---- compact title on a paper ribbon + flat taped paper card for the b-roll
            px, res, th = fit_lines([{'text': ' '.join(c['text'] for c in sc['lines']), 'hl': None}], 760, 108, 60, 30)
            sheets.append(f'<div class="bn" id="bn{si}" style="background:{back}"><div class="bt" style="top:{(140 - th) / 2:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px">'
                          f'{rows_html(res[0], acc, "#fffaf0")}</div><i class="cr2"></i></div>')
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 740))
            flat.append(f'<div class="brc" id="bc{si}">{bh_}<i class="tp" style="left:70px"></i><i class="tp" style="right:70px;transform:rotate(6deg)"></i></div>')
            A(f'tl.fromTo("#bn{si}",{{opacity:0,rotationX:-95}},{{opacity:1,rotationX:0,duration:.6,ease:"back.out(1.4)",immediateRender:false}},{start + .1:.2f});')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:60,rotation:-2}},{{opacity:1,y:0,rotation:0,duration:.5,ease:"power3.out",immediateRender:false}},{start + .08:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#bn{si},#bc{si}",{{opacity:1,y:0}},{{opacity:0,y:-50,duration:.3,ease:"power2.in",immediateRender:false}},{end - .3:.2f});')
            start = end
            continue
        # ---- the folded sheet: one hinged strip per line (nested), a cover flap for a single line
        if n == 1: h, top = 330, 420
        else: h = min(250, 860 / n); top = 120 + (860 - n * h) / 2
        pad, vpad = 44, max(14, h * .13)
        mw, mh = 860 - 2 * pad, h - 2 * vpad
        pmax = 84 if n == 1 else 64 if n <= 3 else 52
        px = min(fit_lines([c], mw, mh, pmax, 24)[0] for c in sc['lines'])
        cap = max(1, int(mh / (px * LH)))
        res = [cut(wrap(words_of(c), px, mw), cap, px, mw) for c in sc['lines']]
        inner = ''
        if n == 1:
            inner = (f'<div class="flw"><div class="st" id="fl{si}" style="top:0;height:{h}px">'
                     f'<div class="pf" style="height:{h}px;background:{back}">{STAR}<i class="cr"></i></div>'
                     f'<div class="pb" style="height:{h}px;background:#fffaf0"></div></div></div>')
        for k in reversed(range(n)):
            c, rows = sc['lines'][k], res[k]
            th = len(rows) * px * LH
            inner = (f'<div class="st" id="st{si}_{k}" style="top:{0 if k == 0 else h:.0f}px;height:{h:.0f}px">'
                     f'<div class="pb" style="height:{h:.0f}px;background:{back}"></div>'
                     f'<div class="pf" style="height:{h:.0f}px"><div class="tx" id="x{si}_{k}" style="top:{(h - th) / 2:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">'
                     f'{rows_html(rows, c["hlc"], c["ink"])}</div><i class="cr" id="c{si}_{k}"></i></div>{inner}</div>')
        sheets.append(f'<div class="sw" id="sw{si}" style="top:{top:.0f}px;height:{n * h:.0f}px"><div class="dp" id="dp{si}"></div>'
                      f'<div class="sk" id="sk{si}">{inner}</div></div>')
        # ---- timing: drop in, sway, unfold strip by strip, swept away
        A(f'tl.fromTo("#sw{si}",{{opacity:0,y:-700,rotationZ:{-sd * 14},rotationX:50}},{{opacity:1,y:0,rotationZ:0,rotationX:0,duration:.65,ease:"power3.out",immediateRender:false}},{start + .02:.2f});')
        A(f'tl.fromTo("#sk{si}",{{rotationX:14,rotationY:{-sd * 9}}},{{rotationX:6,rotationY:{sd * 9},duration:{sc["dur"]:.2f},ease:"sine.inOut",immediateRender:false}},{start:.2f});')
        stg = min(.7, max(.25, (sc['dur'] * .55 - .5) / max(1, n - 1)))
        hinge = [start + .5 + (k - 1) * stg for k in range(n)]   # hinge[k] opens strip k (k >= 1)
        if n == 1:
            A(f'tl.fromTo("#fl{si}",{{rotationX:0}},{{rotationX:160,duration:.8,ease:"power2.inOut",immediateRender:false}},{start + .45:.2f});')
            reveal = [start + .75]
        else:
            init.append((f'#dp{si}', f'{{scaleY:{1 / n:.4f}}}'))
            for k in range(1, n):
                a = 172 if k % 2 else -172
                init.append((f'#st{si}_{k}', f'{{rotationX:{a}}}'))
                A(f'tl.fromTo("#st{si}_{k}",{{rotationX:{a}}},{{rotationX:0,duration:.6,ease:"power2.inOut",immediateRender:false}},{hinge[k]:.2f});')
                A(f'tl.fromTo("#dp{si}",{{scaleY:{k / n:.4f}}},{{scaleY:{(k + 1) / n:.4f},duration:.6,ease:"power2.inOut",immediateRender:false}},{hinge[k]:.2f});')
            reveal = [hinge[max(k, 1)] + .3 for k in range(n)]
        for k, c in enumerate(sc['lines']):
            A(f'tl.fromTo("#x{si}_{k}",{{opacity:0}},{{opacity:1,duration:.35,ease:"power1.out",immediateRender:false}},{reveal[k]:.2f});')
            A(f'tl.fromTo("#c{si}_{k}",{{opacity:1}},{{opacity:.3,duration:.6,ease:"power1.out",immediateRender:false}},{reveal[k] - .2:.2f});')
            if c['hl']:
                hink = '#ffffff' if lum(c['hlc']) < 0.62 else INK
                A(f'tl.fromTo("#x{si}_{k} .mk",{{backgroundSize:"0% 100%",color:"{c["ink"]}"}},{{backgroundSize:"100% 100%",color:"{hink}",duration:.4,ease:"power2.out",immediateRender:false}},{reveal[k] + .35:.2f});')
        if not last:
            A(f'tl.fromTo("#sw{si}",{{x:0,rotationY:0,opacity:1}},{{x:{-sd * 1250},rotationY:{-sd * 55},opacity:0,duration:.45,ease:"power2.in",immediateRender:false}},{end - .45:.2f});')
        start = end

    if bcss: bcss += ('.brc{position:absolute;left:60px;top:206px;width:960px;height:800px;border-radius:10px;opacity:0;box-shadow:6px 9px 0 rgba(58,46,42,.16);'
                      'background:linear-gradient(90deg,transparent 49.6%,rgba(90,60,30,.10) 50%,transparent 50.4%),linear-gradient(170deg,#fffdf6,#fbf2e0)}\n'
                      '.tp{position:absolute;top:-18px;width:150px;height:40px;background:rgba(255,246,214,.75);transform:rotate(-5deg);box-shadow:0 1px 2px rgba(58,46,42,.15)}\n'
                      '.bn{position:absolute;left:90px;top:44px;width:900px;height:140px;opacity:0;transform-origin:50% 0;'
                      'clip-path:polygon(0 0,100% 0,96% 50%,100% 100%,0 100%,4% 50%)}\n'
                      '.bt{position:absolute;left:70px;width:760px;text-align:center;color:#fffaf0;font-weight:700;white-space:nowrap}\n'
                      '.cr2{position:absolute;inset:0;background:linear-gradient(90deg,transparent 30%,rgba(0,0,0,.12) 50%,transparent 70%)}\n')
    hide = ''.join(f'gsap.set("{s}",{v});tl.set("{s}",{v},0);' for s, v in init)
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{SPACE}', '\n'.join(space)).replace('{SHEETS}', '\n'.join(sheets))
            .replace('{FLAT}', '\n'.join(flat)).replace('{JS}', hide + '\n' + '\n'.join(js)))
    return total, page


STAR = ('<svg class="star" viewBox="0 0 100 100" width="150" height="150"><polygon points="50,6 62,38 96,38 68,58 79,92 50,72 21,92 32,58 4,38 38,38" '
        'fill="#fffaf0" stroke="rgba(58,46,42,.25)" stroke-width="3" stroke-linejoin="round"/><path d="M50 6 L50 72 M4 38 L68 58 M96 38 L32 58" stroke="rgba(58,46,42,.18)" stroke-width="2"/></svg>')

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#e9d3b0;font-family:"Fredoka",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;perspective:1300px;perspective-origin:50% 40%;
 background:linear-gradient(32deg,transparent 49.8%,rgba(120,80,40,.10) 50%,transparent 50.3%),
  linear-gradient(-58deg,transparent 49.8%,rgba(255,255,255,.22) 50%,transparent 50.3%),
  repeating-linear-gradient(115deg,rgba(120,80,40,.035) 0 2px,transparent 2px 9px),
  radial-gradient(ellipse 75% 70% at 50% 42%,#f7e7cc 0%,#ecd5b0 60%,#d9b98c 100%)}
#cam,#space{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-style:preserve-3d}
.ori{position:absolute;opacity:.85}
.sw{position:absolute;left:110px;width:860px;opacity:0;transform-origin:50% 0;transform-style:preserve-3d}
.sk{position:absolute;left:0;top:0;width:860px;height:100%;transform-origin:50% 30%;transform-style:preserve-3d}
.dp{position:absolute;left:30px;top:30px;width:800px;height:100%;transform-origin:50% 0;transform:translateZ(-70px);border-radius:8px;
 background:rgba(90,60,30,.22);box-shadow:0 0 40px 24px rgba(90,60,30,.18)}
.st,.flw{position:absolute;left:0;width:860px;transform-origin:50% 0;transform-style:preserve-3d}
.flw{top:0;transform:translateZ(4px)}
.pf,.pb{position:absolute;left:0;top:0;width:860px;border-radius:6px;backface-visibility:hidden;-webkit-backface-visibility:hidden}
.pf{transform:translateZ(1.5px);background:linear-gradient(175deg,#fffdf7 0%,#fbf3e2 100%);box-shadow:inset 0 0 0 1px rgba(90,60,30,.10)}
.pb{transform:rotateX(180deg) translateZ(1.5px)}
.cr{position:absolute;inset:0;border-radius:6px;background:linear-gradient(180deg,rgba(80,50,20,.42) 0%,rgba(80,50,20,.08) 22%,transparent 55%,rgba(80,50,20,.14) 100%)}
.star{position:absolute;left:355px;top:90px}
.tx{position:absolute;left:44px;width:772px;text-align:center;font-weight:600;white-space:nowrap;opacity:0}
.row{display:block}
.mk{font-weight:700;border-radius:4px;padding:0 8px;margin:0 -2px;background-repeat:no-repeat;background-position:0 0;background-size:0% 100%}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="cam">
<div id="space">
{SPACE}
</div>
{SHEETS}
</div>
{FLAT}
<div id="fade" style="position:absolute;inset:0;background:#ecd5b0"></div>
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
    ap = argparse.ArgumentParser(description='Style 48 3D Lipatan Kertas (folded paper) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm48.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
