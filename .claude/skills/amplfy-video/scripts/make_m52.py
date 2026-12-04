#!/usr/bin/env python3
"""Style 52: 3D Diorama Kedai (miniature shop diorama). Silent 1:1 (1080x1080) explainer, no footage.
Look: a tilt-shift miniature: a little corner shop built as a real 3D box (mint plaster facade, terracotta roof,
side wall with a door) on a wooden diorama plinth with a paved sidewalk, a grass strip, a tree, a street lamp and
a planter. A striped 3D awning sticks out over a big shop window. The distant town behind and the flowers in
front are out of focus (tilt-shift blur), so the shop reads as a toy-sized model. Font: Nunito.
Text lives on the shop: the FIRST line is painted on the hanging signboard above the awning; the other lines are
painted on the shop window glass. Highlights get a painted underline.
Motion (real CSS 3D): the camera flies in and keeps zooming slowly into the shop; at each new scene it pulls back
and swings to a new angle while the signboard flips over (like a split-flap board) to the next text and the
window lettering wipes away and is painted in line by line.
Use for: shop stories, "cerita kedai online", small-business explainers, offers.

Usage: python3 scripts/make_m52.py --content content.json [--out engine/m52.html]
Then: python3 scripts/make_offline.py engine/m52.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m52.html --start 0 --end <total> -o ../results/motion/52_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines: line 1 on the signboard, lines 2-6 on the shop window. A string, or an object:    required
             text             the words (wraps and shrinks to fit)                                  required
             color            text colour: brown | red | green | blue | orange | yellow | white | "#rrggbb"
                              (kept readable: darkened on the sign, lightened on the window)
                                                                             default brown (sign), cream (window)
             highlight        a word/phrase inside text, in colour with a painted underline         optional
             highlight_color  same names or hex                                default red (sign), yellow (window)
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat notice board that swings down in front of the shop; the lines are
           joined into one compact title on the signboard, +2.4 s default length:                optional
           {"type": "icons", "items": [{"icon": "cart", "label": "Order"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Buka"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"lines":[{"text":"Kedai Kak Ani","highlight":"Kak Ani"},"Dari dapur ke 1000 order","Semua bermula online"]},
    {"lines":["Macam mana order sampai"],"broll":{"type":"route","points":[
      {"label":"Dapur"},{"label":"Kurier"},{"label":"Pelanggan"}]}},
    {"lines":["Jom singgah"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 40 characters on the sign, 35 per window line with 5 window lines).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

INK, CREAM = '#3b2a1a', '#fffaf0'
COLORS = {'brown': INK, 'red': '#e2513a', 'green': '#2f9e6f', 'blue': '#2d6fc4', 'orange': '#f08a2c', 'yellow': '#ffd23f',
          'white': '#ffffff', 'cream': CREAM, 'ink': INK, 'black': '#222222', 'pink': '#ef6f9a', 'teal': '#2a9d8f'}
PL = 820          # plinth surface y
LH = 1.12


def width(text, px, wt=900):     # Nunito Black, conservative em estimate
    return sum(.26 if c == ' ' else .3 if c in ".,:;!'|`iIl1" else .9 if c in 'MWmw' else .72 if c.isupper() or c.isdigit() else .58
               for c in text) * px * 1.04


# b-roll look (scripts/broll_lib.py): cream paper tiles with a soft drop, like cards pinned on a shop notice board
THEME = dict(font='"Nunito",sans-serif', ink=INK, accent=COLORS['red'], accent2=COLORS['teal'], warm='#f4a261', gold='#e9c46a',
             ok='#43aa8b', card='#fffaf0', card_line='#ead9bd', radius=.18, label_weight=800, year_weight=900,
             shadow='0 8px 0 #e3cfae,0 14px 24px rgba(80,50,20,.18)', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(COLORS)} or a hex like #e2513a')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def readable(c, on_sign):
    if on_sign: return mix(c, '#000000', .45) if lum(c) > .6 else c
    return mix(c, '#ffffff', .55) if lum(c) < .4 else c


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
            sign = j == 1
            cards.append({'text': text, 'hl': hl,
                          'ink': readable(color(ln.get('color'), lw, 'color') or (INK if sign else CREAM), sign),
                          'hlc': readable(color(ln.get('highlight_color'), lw, 'highlight_color') or (COLORS['red'] if sign else COLORS['yellow']), sign)})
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
    return width(wt, px)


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
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run: parts.append(f'<b class="mk" style="color:{hlc};background-image:linear-gradient({hlc},{hlc})">{" ".join(run)}</b>'); run = []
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


# ---------------------------------------------------------------- diorama
def box(x, y, zf, w, h, d, front, top, side, inner='', side_inner=''):
    """3D cuboid: front face at z=zf, top and right side going back d px."""
    return (f'<div class="bx" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
            f'<div class="f" style="width:{w}px;height:{h}px;transform:translateZ({zf}px);background:{front}">{inner}</div>'
            f'<div class="f" style="top:{-d}px;width:{w}px;height:{d}px;transform-origin:50% 100%;transform:translateZ({zf}px) rotateX(90deg);background:{top}"></div>'
            f'<div class="f" style="left:{w}px;width:{d}px;height:{h}px;transform-origin:0 50%;transform:translateZ({zf}px) rotateY(90deg);background:{side}">{side_inner}</div></div>')


STRIPES = 'repeating-linear-gradient(90deg,#e2513a 0 46px,#fff4dc 46px 92px)'


def diorama(windows):
    pave = ('linear-gradient(0deg,#86c26a 0 64px,transparent 64px),repeating-linear-gradient(90deg,rgba(90,70,40,.10) 0 2px,transparent 2px 58px),'
            'repeating-linear-gradient(0deg,rgba(90,70,40,.10) 0 2px,transparent 2px 58px),#ece4d3')
    facade = ('<div class="corn"></div><div class="win"><div class="shelf" style="top:70px"></div><div class="shelf" style="top:160px"></div>'
              '<div class="refl"></div>' + windows + '</div>')
    door = '<div class="door"><i></i></div>'
    return (box(90, PL, 230, 900, 70, 460, 'linear-gradient(180deg,#a26b45,#7a4a2c)', pave, 'linear-gradient(180deg,#8a5735,#5f381f)')
            + box(160, 220, 30, 760, 600, 260, 'repeating-linear-gradient(0deg,rgba(255,255,255,.08) 0 3px,transparent 3px 40px),#9fd8c4',
                  'repeating-linear-gradient(90deg,#c9542f 0 30px,#d9653d 30px 60px)', 'linear-gradient(90deg,#7fbfa9,#6aa894)', facade, door)
            + '<div class="aw"></div><div class="av"></div>'
            # tree (back left), street lamp (front left), planter (front right)
            + '<div class="tr" style="left:96px;top:520px;transform:translateZ(-150px)"><i class="tk"></i><i class="cr"></i></div>'
            + '<div class="lp" style="left:118px;top:560px;transform:translateZ(190px)"><i class="po"></i><i class="hd"></i></div>'
            + box(900, PL - 50, 200, 80, 50, 60, '#b5653f', '#5a3a24', '#8f4c2e', '', '')
            + '<div class="bu" style="left:890px;top:700px;transform:translateZ(175px)"></div>')


def town(rnd):
    cols = ('#f6c9a8', '#cfe3f5', '#f3e2a9', '#d8cdf0', '#bfe3cf', '#f5b9b9')
    x, out = -20, []
    while x < 1100:
        w, h = int(90 + rnd() * 110), int(140 + rnd() * 260)
        out.append(f'<rect x="{x}" y="{520 - h}" width="{w}" height="{h}" fill="{cols[len(out) % len(cols)]}"/>')
        out += [f'<rect x="{x + 16 + q * 34}" y="{540 - h + r * 46}" width="18" height="24" fill="#ffffff" opacity=".6"/>'
                for r in range(int(h / 46) - 1) for q in range(int((w - 20) / 34))]
        x += w + int(rnd() * 20)
    bokeh = ''.join(f'<i style="left:{int(rnd() * 1080) - 60}px;top:{int(rnd() * 120)}px;width:{s}px;height:{s}px;background:{c}"></i>'
                    for s, c in ((int(80 + rnd() * 90), ('#ff9fb2', '#ffd36e', '#8fd18a', '#ffffff', '#ff7a6b')[k % 5]) for k in range(14)))
    return ''.join(out), bokeh


# ---------------------------------------------------------------- build
WX, WY, WW, WH = 30, 305, 700, 275     # window inside the facade


def build(scenes):
    for sc in scenes:
        br = sc['broll']
        chars = sum(len(c['text']) for c in sc['cards'])
        nat = 1.8 + chars / 14 + 0.35 * len(sc['cards']) + (2.4 if br else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(5252)
    js, pre, signs, wins, cards, bcss = [], [], [], [], [], ''
    A = js.append
    hide = lambda sel, props: pre.append(f'gsap.set("{sel}",{props});tl.set("{sel}",{props},0);')

    A('tl.fromTo("#cam",{rotationX:-38,rotationY:-52,z:-900},{rotationX:-18,rotationY:-28,z:-260,duration:1.6,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.7,ease:"power1.out",immediateRender:false},0);')

    start, ns, zprev = 0.0, len(scenes), None
    for si, sc in enumerate(scenes):
        d, br, last = sc['dur'], sc['broll'], si == ns - 1
        end = start + d
        # camera: zoom into the shop; pull back + swing at the scene change
        r0 = -28 if si % 2 == 0 else -14
        r1 = r0 + (6 if si % 2 == 0 else -6)
        z1 = -200 if br else 40
        if si:
            A(f'tl.fromTo("#cam",{{rotationX:-18,rotationY:{rprev},z:{zprev}}},{{rotationX:-18,rotationY:{r0},z:-260,duration:.6,ease:"power2.inOut",immediateRender:false}},{start - .3:.2f});')
        p0, p1 = (1.6 if si == 0 else start + .3), (end if last else end - .3)
        if p1 - p0 > .2:
            A(f'tl.fromTo("#cam",{{rotationX:-18,rotationY:{r0},z:-260}},{{rotationX:-18,rotationY:{r1},z:{z1},duration:{p1 - p0:.2f},ease:"sine.inOut",immediateRender:false}},{p0:.2f});')
        rprev, zprev = r1, z1
        # signboard: line 1 (or the joined title with broll), flips in like a split-flap board
        c0 = sc['cards'][0]
        if br: c0 = dict(c0, text=' '.join(x['text'] for x in sc['cards']), hl=None)
        px, rows = fit_body(c0, 620, 108, 84)
        slabs = ''.join(f'<div class="sgs" style="transform:translateZ({z}px)"></div>' for z in (40, 44, 48))
        signs.append(f'<div class="sg" id="sg{si}">{slabs}<div class="sgf"><div class="txt" style="font-size:{px}px;line-height:{px * LH:.0f}px;color:{c0["ink"]}">'
                     f'{rows_html(rows, c0["hlc"])}</div></div></div>')
        hide(f'#sg{si}', '{rotationX:100}')
        A(f'tl.fromTo("#sg{si}",{{rotationX:100}},{{rotationX:0,duration:.75,ease:"back.out(1.6)",immediateRender:false}},{start + .12:.2f});')
        if c0['hl']:
            A(f'tl.fromTo("#sg{si} .mk",{{backgroundSize:"0% 9%"}},{{backgroundSize:"100% 9%",duration:.45,ease:"power2.out",immediateRender:false}},{start + .85:.2f});')
        if not last:
            A(f'tl.fromTo("#sg{si}",{{rotationX:0}},{{rotationX:-100,duration:.4,ease:"power2.in",immediateRender:false}},{end - .32:.2f});')
        if br:   # flat notice board swinging down over the lower half
            bh_, bcss, bj = render_broll(br, si, start, d, THEME, (24, 24, 912 - 48, 600 - 48))
            cards.append(f'<div class="brc" id="bc{si}">{bh_}</div>')
            hide(f'#bc{si}', '{rotationX:-95}')
            A(f'tl.fromTo("#bc{si}",{{rotationX:-95}},{{rotationX:0,duration:.6,ease:"back.out(1.3)",immediateRender:false}},{start + .02:.2f});')
            if not last:
                A(f'tl.fromTo("#bc{si}",{{opacity:1,y:0}},{{opacity:0,y:80,duration:.35,ease:"power2.in",immediateRender:false}},{end - .38:.2f});')
            A(bj.rstrip('\n'))
        elif len(sc['cards']) > 1:   # window lettering, painted in line by line
            ws = sc['cards'][1:]
            m = len(ws)
            lh = (WH - 60) / m
            stg = min(.5, max(.1, (.66 * d - .6) / max(1, m - 1)))
            for j, c in enumerate(ws):
                px, rows = fit_body(c, WW - 70, lh, min(64, int(lh * .8)))
                wins.append(f'<div class="wl" id="w{si}_{j}" style="top:{30 + j * lh:.0f}px;height:{lh:.0f}px"><div class="txt" style="font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">'
                            f'{rows_html(rows, c["hlc"])}</div></div>')
                t0 = start + .6 + j * stg
                hide(f'#w{si}_{j}', '{opacity:0}')
                A(f'tl.fromTo("#w{si}_{j}",{{opacity:0,x:-40,skewX:-12}},{{opacity:1,x:0,skewX:0,duration:.5,ease:"power3.out",immediateRender:false}},{t0:.2f});')
                if c['hl']:
                    A(f'tl.fromTo("#w{si}_{j} .mk",{{backgroundSize:"0% 9%"}},{{backgroundSize:"100% 9%",duration:.45,ease:"power2.out",immediateRender:false}},{t0 + .45:.2f});')
                if not last:
                    A(f'tl.fromTo("#w{si}_{j}",{{opacity:1,x:0}},{{opacity:0,x:60,duration:.3,ease:"power2.in",immediateRender:false}},{end - .35:.2f});')
        start = end

    far, bokeh = town(rnd)
    if bcss: bcss += ('.brc{position:absolute;left:84px;top:430px;width:912px;height:600px;border-radius:26px;background:#fffaf0;'
                      'border:12px solid #8a5a3b;box-shadow:0 26px 50px rgba(60,35,15,.35);transform-origin:50% 0;backface-visibility:hidden}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{FAR}', far).replace('{BOKEH}', bokeh)
            .replace('{DIORAMA}', diorama(''.join(wins))).replace('{SIGNS}', '\n'.join(signs)).replace('{CARDS}', '\n'.join(cards))
            .replace('{JS}', ''.join(pre) + '\n' + '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nunito:wght@800;900&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#cfeaff;font-family:"Nunito",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:linear-gradient(180deg,#a9dcff 0%,#d9f0ff 45%,#fff1d8 75%,#f6dcb8 100%);
 perspective:1300px;perspective-origin:50% 38%}
#far{position:absolute;left:0;top:180px;filter:blur(7px)}
#near{position:absolute;left:0;top:930px;width:1080px;height:200px;filter:blur(14px)}
#near i{position:absolute;border-radius:50%;opacity:.85}
#tsv{position:absolute;inset:0;background:linear-gradient(180deg,rgba(255,255,255,.35) 0%,transparent 24%,transparent 80%,rgba(255,236,210,.35) 100%)}
#cam,.bx,.sg{transform-style:preserve-3d}
#cam{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-origin:540px 600px}
.bx{position:absolute}
.f{position:absolute;left:0;top:0}
.corn{position:absolute;left:0;top:0;width:760px;height:22px;background:#fff1d6;box-shadow:0 6px 0 rgba(0,0,0,.08)}
.win{position:absolute;left:30px;top:305px;width:700px;height:275px;border:12px solid #fff1d6;border-radius:8px;overflow:hidden;
 background:linear-gradient(180deg,#1f5d63,#17454b 60%,#123a3f);box-shadow:inset 0 0 0 4px rgba(0,0,0,.18)}
.shelf{position:absolute;left:0;width:100%;height:10px;background:rgba(255,255,255,.07)}
.refl{position:absolute;left:-20%;top:-40%;width:22%;height:180%;transform:rotate(24deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.12),transparent)}
.wl{position:absolute;left:0;width:676px;display:flex;align-items:center;justify-content:center;text-shadow:0 2px 0 rgba(0,0,0,.25)}
.door{position:absolute;left:70px;top:300px;width:120px;height:300px;border-radius:60px 60px 0 0;background:linear-gradient(180deg,#9a5a34,#6e3d22);border:8px solid #fff1d6;border-bottom:0}
.door i{position:absolute;right:16px;top:150px;width:14px;height:14px;border-radius:50%;background:#ffd23f}
.aw{position:absolute;left:175px;top:380px;width:730px;height:100px;transform-origin:50% 0;transform:translateZ(32px) rotateX(50deg);background:''' + STRIPES + ''';
 box-shadow:inset 0 -10px 0 rgba(0,0,0,.12)}
.av{position:absolute;left:175px;top:444px;width:730px;height:28px;transform:translateZ(109px);background:''' + STRIPES + ''';border-radius:0 0 16px 16px}
.tr,.lp,.bu{position:absolute}
.tk{position:absolute;left:34px;top:150px;width:22px;height:150px;background:#7a4a2c;border-radius:6px}
.cr{position:absolute;left:-30px;top:0;width:150px;height:170px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#a6dd7a,#5ea845 60%,#3f8a33)}
.po{position:absolute;left:10px;top:30px;width:10px;height:230px;background:#2f3a40;border-radius:4px}
.hd{position:absolute;left:-6px;top:0;width:42px;height:38px;border-radius:12px 12px 6px 6px;background:#2f3a40;box-shadow:inset 0 -14px 0 #ffe9a3}
.bu{width:100px;height:80px;border-radius:50% 50% 40% 40%;background:#5ea845;box-shadow:inset -10px -12px 0 #3f8a33,inset 8px 8px 0 #8fd068}
.sg{position:absolute;left:200px;top:236px;width:680px;height:130px;transform-origin:50% 50%}
.sgs,.sgf{position:absolute;left:0;top:0;width:680px;height:130px;border-radius:14px;backface-visibility:hidden}
.sgs{background:#5a3520}
.sgf{transform:translateZ(52px);background:#fff4dc;border:8px solid #6b4226;display:flex;align-items:center;justify-content:center;
 box-shadow:inset 0 -6px 0 rgba(107,66,38,.15)}
.txt{white-space:nowrap;text-align:center;font-weight:900;letter-spacing:-.005em}
.row{display:block}
.mk{background-repeat:no-repeat;background-position:0 94%;background-size:0% 9%}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<svg id="far" width="1080" height="540">{FAR}</svg>
<div id="cam">
{DIORAMA}
{SIGNS}
</div>
<div id="near">{BOKEH}</div>
<div id="tsv"></div>
{CARDS}
<div id="fade" style="position:absolute;inset:0;background:#fff8ec"></div>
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
    ap = argparse.ArgumentParser(description='Style 52 3D Diorama Kedai (miniature shop diorama) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm52.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
