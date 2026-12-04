#!/usr/bin/env python3
"""Style 42: 3D Ikon Berkilat (glossy 3D icons). Silent 1:1 (1080x1080) explainer, no footage.
Look: a bright, airy candy-pastel studio (cream to lilac to sky) with a few soft colour blobs. Each scene has one
big glossy 3D app-style icon: a rounded tile with real thickness (a darker extruded edge and a back face), a wet
gloss highlight, an embossed white symbol and a soft floor shadow. Optional small icons float around it at other
depths. The text sits under the icon: the first line is the headline, the rest are supporting lines.
Motion (real CSS 3D): the hero icon shoots up from below and spins one and a half turns into place, a ring pulses
out as it lands, then it floats and sways so you see its thick edge; a light sheen sweeps over the gloss. Small
icons spin in after it and bob at their own pace, sparkles twinkle. Text lines flip up into place one by one and
a highlighter stroke paints under the highlight. Between scenes the icon flips away into the depth and the text
flips out; the next icon spins in.
Use for: app features, "apa yang app ni buat", benefits, one idea per scene.

Usage: python3 scripts/make_m42.py --content content.json [--out engine/m42.html]
Then: python3 scripts/make_offline.py engine/m42.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m42.html --start 0 --end <total> -o ../results/motion/42_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines       1-6 lines under the icon. With 2+ lines the FIRST is the headline (big, bold), the rest are
              supporting lines. A line is a string, or an object:                                     required
                text             the words (wraps, shrinks to fit)                                    required
                color            ink | grey | violet | pink | cyan | amber | mint | coral | blue | red |
                                 "#rrggbb" (light colours are darkened so they stay readable)        default ink
                highlight        a word/phrase inside text, underlined with a highlighter stroke     optional
                highlight_color  stroke colour (same names or hex)                                   default: scene accent
  icon        the big glossy icon (see list)                         default: rotates sparkle, idea, rocket, star, ...
  side_icons  0-4 small icons floating around the big one, e.g. ["heart","chat"]                default: none
  accent      icon colour (also the highlighter):
              violet | pink | cyan | amber | mint | coral | blue | "#rrggbb"         default: rotates per scene
  seconds     scene length, 2-15                      optional; default from the amount of text (reading speed)
  broll       an animated cutaway on a frosted white card under a small hero icon; lines become a compact
              title above it, +2.4 s default length; not together with side_icons:            optional
              {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
              {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
              (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Icons: idea | pen | chart_up | fire | users | cart | money | rocket | star | check | clock | target | heart |
       chat | phone | question | warning | gift | megaphone | search | sparkle | play
Example:
  {"scenes":[
    {"icon":"idea","side_icons":["star","pen"],"accent":"amber","lines":[
      {"text":"Idea setiap hari","highlight":"setiap hari"},
      "Tak perlu fikir lama"]},
    {"icon":"rocket","lines":["Cuba sekarang"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; each line keeps at most 2 rows and anything
that cannot fit at the minimum size is cut with "…" (comfortable: headline about 40 characters, other lines 70).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Poppins advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = {600: '24 35 36 89 65 83 78 20 49 49 52 67 25 58 26 49 65 36 57 60 66 64 64 55 64 63 26 32 58 74 57 54 105 72 64 77 72 53 53 77 72 28 57 66 46 90 74 79 61 79 64 61 58 70 71 102 69 64 58 50 76 50 68 79 27 68 68 60 68 62 35 68 66 28 28 58 28 105 66 64 68 68 40 55 39 66 60 84 54 61 48 51 31 51 59 70',
      800: '19 42 45 92 66 90 81 24 47 47 55 59 31 58 30 43 66 39 57 61 69 66 64 52 65 61 30 37 52 66 52 54 110 76 67 76 74 55 56 76 74 31 58 73 49 94 77 79 64 79 66 62 60 71 75 108 74 70 61 52 84 52 73 77 31 68 68 61 68 62 37 68 69 31 31 65 31 107 69 64 68 68 45 57 42 69 65 89 63 66 51 49 28 49 67 82'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}

INK, GREY = '#231c45', '#6e6890'
ACCENTS = {'violet': '#7b5cff', 'pink': '#ff4f9a', 'cyan': '#16b6dc', 'amber': '#ffaa12', 'mint': '#21c48c',
           'coral': '#ff6a4d', 'blue': '#3f73ff'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e5383b', white='#ffffff', purple='#7b5cff',
              green='#21c48c', orange='#ff8a1f', yellow='#f5c400')
ROTATE = ('violet', 'pink', 'cyan', 'amber', 'mint', 'coral', 'blue')
ICON_ROTATE = ('sparkle', 'idea', 'rocket', 'star', 'chart_up', 'heart')
ICONS = {
    'idea': '<path d="M24 6a12 12 0 0 0-7 21.8V33h14v-5.2A12 12 0 0 0 24 6Z"/><path d="M19 39h10M21 43h6"/>',
    'pen': '<path d="M8 40l4-12L32 8l8 8-20 20Z"/><path d="M28 12l8 8M8 40l10-2"/>',
    'chart_up': '<path d="M6 40h36"/><path d="M10 32l9-9 7 6 14-15"/><path d="M31 14h9v9"/>',
    'fire': '<path d="M24 44c-8 0-14-5-14-13 0-7 5-10 7-17 3 3 4 6 4 9 2-2 3-6 3-11 8 5 14 12 14 19 0 8-6 13-14 13Z"/>',
    'users': '<circle cx="18" cy="17" r="7"/><path d="M5 40c0-8 6-13 13-13s13 5 13 13"/><circle cx="34" cy="15" r="5"/><path d="M33 26c6 0 10 4 10 11"/>',
    'cart': '<path d="M4 8h6l5 22h22l5-15H13"/><circle cx="18" cy="38" r="3"/><circle cx="34" cy="38" r="3"/>',
    'money': '<rect x="4" y="13" width="40" height="24" rx="4"/><circle cx="24" cy="25" r="6"/><path d="M10 19h2M36 31h2"/>',
    'rocket': '<path d="M24 4c8 6 11 15 9 25H15C13 19 16 10 24 4Z"/><circle cx="24" cy="18" r="4"/><path d="M15 29l-6 7v6l8-5M33 29l6 7v6l-8-5M20 36l4 8 4-8"/>',
    'star': '<path d="M24 5l5.6 12.2 13.4 1.5-10 9 2.8 13.1L24 34.2 12.2 40.8 15 27.7l-10-9 13.4-1.5Z"/>',
    'check': '<path d="M10 25l9 9 19-20"/>',
    'clock': '<circle cx="24" cy="24" r="18"/><path d="M24 14v10l7 5"/>',
    'target': '<circle cx="24" cy="24" r="18"/><circle cx="24" cy="24" r="11"/><circle cx="24" cy="24" r="4"/>',
    'heart': '<path d="M24 41S6 30 6 17a9 9 0 0 1 18-3 9 9 0 0 1 18 3c0 13-18 24-18 24Z"/>',
    'chat': '<path d="M8 10h32v22H20l-9 7v-7H8Z"/><path d="M15 19h18M15 25h11"/>',
    'phone': '<rect x="14" y="4" width="20" height="40" rx="4"/><path d="M21 38h6"/>',
    'question': '<circle cx="24" cy="24" r="18"/><path d="M18.5 19a5.5 5.5 0 1 1 8 4.9c-1.6.9-2.5 2-2.5 3.8V29M24 34.5v.5"/>',
    'warning': '<path d="M24 6l20 36H4Z"/><path d="M24 20v10M24 36v1"/>',
    'gift': '<rect x="6" y="18" width="36" height="10" rx="2"/><path d="M9 28v14h30V28M24 18v24M24 18c-4-8-12-8-12-3s8 3 12 3c4 0 12 2 12-3s-8-5-12 3Z"/>',
    'megaphone': '<path d="M6 20v8h7l17 10V10L13 20Z"/><path d="M13 28l3 12h5l-2-10M36 18c3 2 3 10 0 12"/>',
    'search': '<circle cx="21" cy="21" r="13"/><path d="M31 31l11 11"/>',
    'sparkle': '<path d="M24 6c1.5 9 4 11.5 13 13-9 1.5-11.5 4-13 13-1.5-9-4-11.5-13-13 9-1.5 11.5-4 13-13Z"/><path d="M38 32c.6 3.4 1.6 4.4 5 5-3.4.6-4.4 1.6-5 5-.6-3.4-1.6-4.4-5-5 3.4-.6 4.4-1.6 5-5Z"/>',
    'play': '<circle cx="24" cy="24" r="18"/><path d="M20 16l12 8-12 8Z"/>',
}
# b-roll look (scripts/broll_lib.py): glossy candy tiles on the pastel studio
THEME = dict(font='"Poppins",sans-serif', ink=INK, accent=ACCENTS['violet'], accent2=ACCENTS['pink'], warm=ACCENTS['coral'],
             gold=ACCENTS['amber'], ok=ACCENTS['mint'], card='#ffffff', radius=.27, year_weight=800,
             shadow='0 14px 30px rgba(40,24,90,.18),inset 0 -6px 0 rgba(123,92,255,.14)',
             measure=lambda t, px, wt: width(t, px, 800 if wt >= 700 else 600))
LH = 1.18
TW = 940          # text width


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=600):
    return sum(W[wt].get(c, 64) for c in text) * px / 100 * 1.03


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple", "green", "orange", "yellow"))} or a hex like #7b5cff')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def pick_icon(v, where):
    if v is None: return None
    s = str(v).strip().lower().replace('-', '_').replace(' ', '_')
    if s not in ICONS: die(f'{where}: icon "{v}" must be one of {", ".join(ICONS)}')
    return s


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
        side = sc.get('side_icons') or []
        if isinstance(side, str): side = [side]
        if not isinstance(side, list) or len(side) > 4: die(f'{w}: "side_icons" must be a list of 0-4 icon names')
        side = [pick_icon(s, f'{w} side_icons') for s in side]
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
            ink = color(ln.get('color'), lw, 'color') or (INK if j == 1 or len(lines) == 1 else mix(INK, GREY, .55))
            if lum(ink) > 0.6: ink = mix(ink, '#000000', 0.45)
            items.append({'text': text, 'ink': ink, 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and side: die(f'{w}: use only one of "broll" or "side_icons"')
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'side': side, 'broll': broll,
                    'icon': pick_icon(sc.get('icon'), w) or ICON_ROTATE[(i - 1) % len(ICON_ROTATE)]})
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


def wrap(words, px, maxw, wt):
    rows, cur, cw = [], [], 0
    sp = width(' ', px, wt)
    for w_, hl in words:
        f = 800 if hl else wt
        ww = width(w_, px, f)
        if ww > maxw:
            while len(w_) > 1 and width(w_ + '…', px, f) > maxw: w_ = w_[:-1]
            w_ += '…'; ww = width(w_, px, f)
        if cur and cw + sp + ww > maxw:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([w_, hl])
    if cur: rows.append(cur)
    return rows


def cut(rows, cap, px, wt):
    if len(rows) <= cap: return rows
    rows = [list(r) for r in rows[:cap]]
    last = rows[-1]
    while len(last) > 1 and sum(width(w_, px, 800 if h_ else wt) for w_, h_ in last) + width(' …', px, wt) * len(last) > TW: last.pop()
    last[-1] = [last[-1][0].rstrip('.,;:!?…') + '…', last[-1][1]]
    return rows


def fit_block(items, avail, hmax=None):
    """Headline (first line, 800) + supporting lines (600). Returns (hpx, bpx, [rows per line], height)."""
    n = len(items)
    hmax = hmax or (92 if n == 1 else 80)
    h = hmax
    while True:
        b = round(h * 0.6)
        res = []
        for k, c in enumerate(items):
            px, wt = (h, 800) if k == 0 else (b, 600)
            res.append(wrap(words_of(c), px, TW, wt))
        hh = blk_h(res, h, b)
        if (all(len(r) <= 2 for r in res) and hh <= avail) or h <= 40: break
        h -= 2
    res = [cut(r, 2, h if k == 0 else b, 800 if k == 0 else 600) for k, r in enumerate(res)]
    return h, b, res, blk_h(res, h, b)


def blk_h(res, h, b):
    hh = 0
    for k, r in enumerate(res):
        px = h if k == 0 else b
        hh += len(r) * px * LH + (0 if k == 0 else (h * .32 if k == 1 else b * .38))
    return hh


def rows_html(rows, hlc, px):
    out = []
    for row in rows:
        parts, run = [], []
        for w_, hl in row + [['', False]]:
            if hl: run.append(html.escape(w_)); continue
            if run:
                parts.append(f'<b class="mk" style="background-image:linear-gradient({hlc},{hlc});background-size:0% {px * .3:.0f}px">{" ".join(run)}</b>'); run = []
            if w_: parts.append(html.escape(w_))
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


# ---------------------------------------------------------------- the glossy tile
def tile_html(S, acc, icon):
    T, N, R = S * 0.18, 7, S * 0.27
    lt, dk = mix(acc, '#ffffff', .5), mix(acc, '#14082e', .38)
    edge = mix(acc, '#14082e', .5)
    slabs = ''.join(f'<i class="lf sl" style="border-radius:{R:.0f}px;transform:translateZ({-T * k / N:.1f}px);'
                    f'background:{mix(edge, "#0a0418", .12 + .3 * k / N)}"></i>' for k in range(N, 0, -1))
    sides = ''.join(f'<i class="lf sl" style="left:{x - T / 2:.1f}px;top:{R:.0f}px;width:{T:.1f}px;height:{S - 2 * R:.0f}px;'
                    f'border-radius:0;transform:translateZ({-T / 2:.1f}px) rotateY(90deg);background:{mix(edge, "#0a0418", .25)}"></i>'
                    for x in (0, S))
    g = S * .5
    glyph = (f'<svg class="gs" viewBox="0 0 48 48" width="{g:.0f}" height="{g:.0f}" style="left:{(S - g) / 2:.0f}px;top:{(S - g) / 2 + S * .03:.0f}px" '
             f'fill="none" stroke="{dk}" stroke-opacity=".55" stroke-width="4.6" stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</svg>'
             f'<svg class="gs" viewBox="0 0 48 48" width="{g:.0f}" height="{g:.0f}" style="left:{(S - g) / 2:.0f}px;top:{(S - g) / 2:.0f}px" '
             f'fill="none" stroke="#fff" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</svg>')
    face_bg = f'background:linear-gradient(150deg,{lt} 0%,{acc} 48%,{dk} 100%);border-radius:{R:.0f}px;'
    bevel = f'box-shadow:inset 0 {S * .03:.0f}px {S * .05:.0f}px rgba(255,255,255,.6),inset 0 -{S * .05:.0f}px {S * .08:.0f}px {dk}aa'
    back = f'<div class="lf fc" style="{face_bg}{bevel};transform:translateZ({-T:.1f}px) rotateY(180deg)">{glyph}</div>'
    front = (f'<div class="lf fc" style="{face_bg}{bevel}"><div class="gloss" style="border-radius:{R * .8:.0f}px {R * .8:.0f}px 50% 50%"></div>'
             f'{glyph}<div class="sh"></div></div>')
    return f'<div class="tile" style="left:{-S / 2:.0f}px;top:{-S / 2:.0f}px;width:{S:.0f}px;height:{S:.0f}px">{slabs}{sides}{back}{front}</div>'


SPARK = '<svg viewBox="0 0 20 20" width="100%" height="100%"><path d="M10 0c.8 5.6 3.4 8.2 10 10-6.6 1.8-9.2 4.4-10 10-.8-5.6-3.4-8.2-10-10 6.6-1.8 9.2-4.4 10-10Z" fill="currentColor"/></svg>'


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 2.2 + chars / 14 + 0.3 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4242)
    js, html_sc, bcss = [], [], ''
    A = js.append
    # background blobs drift (3 only: many big gradient layers make the renderer capture black frames)
    for k, per in enumerate((7.0, 8.5, 6.2)):
        A(f'tl.fromTo("#b{k}",{{x:0,y:0}},{{x:{(-1) ** k * 70},y:{40 + k * 20},duration:{per},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')

    start = 0.0
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        acc, n = sc['accent'], len(sc['lines'])
        end = start + sc['dur']
        last = si == ns - 1
        sd = 1 if si % 2 == 0 else -1
        br = sc['broll']
        S = 150 if br else {1: 330, 2: 300, 3: 270, 4: 240}.get(n, 210)
        GAP = 50 if br else 96
        hpx, bpx, res, bh = fit_block(sc['lines'], 230, 60) if br else fit_block(sc['lines'], 1080 - 110 - S - GAP)
        comp = S + GAP + bh
        top = 45 if br else max(55, (1080 - comp) / 2)
        cy = top + S / 2
        ty = top + S + GAP
        # text block
        lines_html, y = [], ty
        for k, (c, rows) in enumerate(zip(sc['lines'], res)):
            px, wt = (hpx, 800) if k == 0 else (bpx, 600)
            if k: y += hpx * .32 if k == 1 else bpx * .38
            lines_html.append(f'<div class="ln" id="l{si}_{k}" style="top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;'
                              f'font-weight:{wt};color:{c["ink"]}">{rows_html(rows, c["hlc"], px)}</div>')
            y += len(rows) * px * LH
        # side icons, seeded positions in the band beside the hero
        sides, sjs = [], []
        for k, ic in enumerate(sc['side']):
            left = (k % 2 == 0) if sd > 0 else (k % 2 == 1)
            s2 = int(118 + rnd() * 34)
            x = (150 + rnd() * 110) if left else (930 - rnd() * 110)
            y2 = max(110, cy - S * .3 + (k // 2) * S * .5 + (rnd() - .5) * 40)
            z = int(-260 + rnd() * 280)
            sides.append(f'<div class="hero" id="sd{si}_{k}" style="left:{x:.0f}px;top:{y2:.0f}px;transform:translateZ({z}px) scale(0)">'
                         f'<div class="bob" id="sb{si}_{k}">{tile_html(s2, ACCENTS[ROTATE[(si + k + 2) % len(ROTATE)]], ic)}</div></div>')
            t0 = start + 0.75 + k * 0.18
            A(f'tl.fromTo("#sd{si}_{k}",{{scale:0,z:{z - 300},rotationY:{-sd * 400},y:120}},{{scale:1,z:{z},rotationY:0,y:0,duration:1.0,ease:"back.out(1.4)",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#sd{si}_{k} .lf",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{t0:.2f});')
            per = 1.6 + rnd() * 0.9
            rep = int((end - t0) / per) + 1
            A(f'tl.fromTo("#sb{si}_{k}",{{y:0,rotationY:{-22 * sd},rotationX:6}},{{y:-18,rotationY:{22 * sd},rotationX:-8,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{t0 + 1:.2f});')
            if not last:
                A(f'tl.fromTo("#sd{si}_{k}",{{scale:1,z:{z}}},{{scale:0,z:{z - 400},duration:.45,ease:"power2.in",immediateRender:false}},{end - 0.5 + k * .05:.2f});')
        # sparkles
        sparks = []
        for k in range(4):
            ang = (k / 4 + rnd() * .15) * 6.283
            r_ = S * (.68 + rnd() * .2)
            sx, sy = 540 + math.cos(ang) * r_ * 1.15, cy + math.sin(ang) * r_ * .8
            sz = 20 + rnd() * 18
            sparks.append(f'<div class="spk" id="k{si}_{k}" style="left:{sx - sz / 2:.0f}px;top:{sy - sz / 2:.0f}px;width:{sz:.0f}px;height:{sz:.0f}px;color:{mix(acc, "#ffffff", .25)}">{SPARK}</div>')
            per = .9 + rnd() * .7
            t0 = start + 1.2 + rnd() * .8
            rep = max(0, int((end - 0.4 - t0) / per) - 1)
            A(f'tl.fromTo("#k{si}_{k}",{{scale:0,rotation:0,opacity:1}},{{scale:1,rotation:90,opacity:1,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep | 1},immediateRender:false}},{t0:.2f});')

        bro = ''
        if br:   # flat frosted card under the title; the cutaway itself stays 2D
            by = ty + bh + 30
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 20, 900, 1040 - by - 40))
            bro = f'<div class="brc" id="bc{si}" style="top:{by:.0f}px;height:{1040 - by:.0f}px">{bh_}</div>'
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:60}},{{opacity:1,y:0,duration:.4,ease:"power3.out",immediateRender:false}},{start + .1:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#bc{si}",{{opacity:1,y:0}},{{opacity:0,y:80,duration:.4,ease:"power2.in",immediateRender:false}},{end - 0.5:.2f});')
        html_sc.append(
            f'<div class="sc" id="sc{si}">'
            f'<div class="shd" id="sh{si}" style="left:{540 - S * .42:.0f}px;top:{cy + S / 2 + 26:.0f}px;width:{S * .84:.0f}px;height:{S * .16:.0f}px"></div>'
            f'<div class="ring" id="r{si}" style="left:{540 - S * .6:.0f}px;top:{cy - S * .6:.0f}px;width:{S * 1.2:.0f}px;height:{S * 1.2:.0f}px;border-color:{acc}"></div>'
            + ''.join(sparks) + ''.join(sides) +
            f'<div class="hero" id="hp{si}" style="left:540px;top:{cy:.0f}px"><div class="bob" id="hb{si}">{tile_html(S, acc, sc["icon"])}</div></div>'
            + ''.join(lines_html) + bro + '</div>')

        # ---- timing: hero spins in
        t0 = start + (0.25 if si == 0 else 0.1)
        land = t0 + 1.25
        A(f'tl.fromTo("#hp{si}",{{y:560,z:-500,rotationY:{-sd * 540},rotationX:35,scale:.45}},{{y:0,z:0,rotationY:0,rotationX:0,scale:1,duration:1.25,ease:"power3.out",immediateRender:false}},{t0:.2f});')
        A(f'tl.fromTo("#hp{si} .lf",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{t0:.2f});')
        A(f'tl.fromTo("#sh{si}",{{opacity:0,scaleX:.2}},{{opacity:1,scaleX:1,duration:.8,ease:"power3.out",immediateRender:false}},{t0 + .15:.2f});')
        A(f'tl.fromTo("#r{si}",{{opacity:.8,scale:.55}},{{opacity:0,scale:1.5,duration:.9,ease:"power2.out",immediateRender:false}},{land - .35:.2f});')
        A(f'tl.fromTo("#hp{si} .sh",{{xPercent:0}},{{xPercent:520,duration:.9,ease:"power2.inOut",immediateRender:false}},{land - .3:.2f});')
        if end - land > 3.2:
            A(f'tl.fromTo("#hp{si} .sh",{{xPercent:0}},{{xPercent:520,duration:.9,ease:"power2.inOut",immediateRender:false}},{land + 2.2:.2f});')
        per = 1.9
        rep = int((end - land) / per) + 1
        A(f'tl.fromTo("#hb{si}",{{y:0,rotationY:{-20 * sd},rotationX:7}},{{y:-24,rotationY:{20 * sd},rotationX:-7,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{land - .25:.2f});')
        A(f'tl.fromTo("#sh{si}",{{scaleX:1,scaleY:1}},{{scaleX:.84,scaleY:.8,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{land - .25:.2f});')
        # text flips up line by line
        for k, c in enumerate(sc['lines']):
            tt = start + 0.85 + k * 0.16
            A(f'tl.fromTo("#l{si}_{k}",{{opacity:0,rotationX:-85,y:50}},{{opacity:1,rotationX:0,y:0,duration:.7,ease:"back.out(1.6)",immediateRender:false}},{tt:.2f});')
            if c['hl']:
                A(f'tl.fromTo("#l{si}_{k} .mk",{{backgroundSize:"0% {(hpx if k == 0 else bpx) * .3:.0f}px"}},{{backgroundSize:"100% {(hpx if k == 0 else bpx) * .3:.0f}px",duration:.5,ease:"power2.out",immediateRender:false}},{tt + .65:.2f});')
            if not last:
                A(f'tl.fromTo("#l{si}_{k}",{{opacity:1,rotationX:0,y:0}},{{opacity:0,rotationX:80,y:-40,duration:.4,ease:"power2.in",immediateRender:false}},{end - 0.5 + k * .04:.2f});')
        if not last:
            A(f'tl.fromTo("#hp{si}",{{y:0,z:0,rotationY:0,scale:1}},{{y:-260,z:-700,rotationY:{sd * 300},scale:0,duration:.6,ease:"power2.in",immediateRender:false}},{end - 0.45:.2f});')
            A(f'tl.fromTo("#sh{si}",{{opacity:1}},{{opacity:0,duration:.35,immediateRender:false}},{end - 0.45:.2f});')
        start = end

    if bcss: bcss += '.brc{position:absolute;left:60px;width:960px;border-radius:44px;background:rgba(255,255,255,.62);box-shadow:0 24px 50px rgba(40,24,90,.16),inset 0 2px 0 #fff}\n'
    page = PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{SCENES}', '\n'.join(html_sc)).replace('{JS}', '\n'.join(js))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Poppins:wght@600;800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#fbf4ff;font-family:"Poppins",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:linear-gradient(165deg,#fff7ee 0%,#f6efff 50%,#e8f2ff 100%);
 perspective:1150px;perspective-origin:50% 40%}
.blob{position:absolute;border-radius:50%}
.sc,.hero,.bob,.tile{position:absolute;transform-style:preserve-3d}
.sc{left:0;top:0;width:1080px;height:1080px}
.hero,.bob{left:0;top:0;width:0;height:0}
.lf{position:absolute;left:0;top:0;width:100%;height:100%;opacity:0;display:block}
.fc{overflow:hidden;backface-visibility:hidden}
.gloss{position:absolute;left:7%;top:4%;width:86%;height:44%;background:linear-gradient(180deg,rgba(255,255,255,.72),rgba(255,255,255,.08))}
.gs{position:absolute}
.sh{position:absolute;top:-10%;left:-40%;width:26%;height:120%;transform:skewX(-18deg);
 background:linear-gradient(90deg,transparent,rgba(255,255,255,.85),transparent)}
.shd{position:absolute;border-radius:50%;opacity:0;background:radial-gradient(ellipse at center,rgba(40,24,90,.32) 0%,rgba(40,24,90,.12) 45%,transparent 70%)}
.ring{position:absolute;border-radius:50%;border:6px solid;opacity:0}
.spk{position:absolute;transform:scale(0)}
.ln{position:absolute;left:0;width:1080px;text-align:center;white-space:nowrap;opacity:0;transform-origin:50% 100%;letter-spacing:-.01em}
.row{display:block}
.mk{font-weight:800;padding:0 4px;background-repeat:no-repeat;background-position:0 88%}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div class="blob" id="b0" style="left:-260px;top:-220px;width:760px;height:760px;background:radial-gradient(circle,rgba(255,170,205,.55),transparent 68%)"></div>
<div class="blob" id="b1" style="left:560px;top:-120px;width:720px;height:720px;background:radial-gradient(circle,rgba(150,200,255,.5),transparent 68%)"></div>
<div class="blob" id="b2" style="left:180px;top:560px;width:820px;height:700px;background:radial-gradient(circle,rgba(190,160,255,.4),transparent 68%)"></div>
{SCENES}
<div id="fade" style="position:absolute;inset:0;background:#fff7ee"></div>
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
    ap = argparse.ArgumentParser(description='Style 42 3D Ikon Berkilat (glossy 3D icons) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm42.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
