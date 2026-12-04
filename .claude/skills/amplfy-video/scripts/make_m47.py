#!/usr/bin/env python3
"""Style 47: 3D Mockup Telefon (3D phone mockup). Silent 1:1 (1080x1080) app / PWA demo, no footage.
Look: a clean cool-grey studio. A generic modern phone (no brand, no logo) stands beside the text with a big flat
accent disc and a thin ring behind it and a soft floor shadow. The phone is a real 3D object: a dark glass front
with a pill notch and a glare, metal edges with thickness, and a back with a camera block. Its screen shows a
generic, wordless app interface (grey text bars, cards, icons) that changes every scene. The text sits on the
other side: the first line is the headline, the rest are supporting lines.
Motion (real CSS 3D): the phone rises in, tilted toward the text, and floats with a slow sway. Between scenes it
swings across to the other side of the frame while spinning a full turn (you see its edge and its back), and the
screen has changed when it faces you again; the disc slides and changes colour with it. On each screen the
interface animates by itself (cursor blinks, text bars write in, cards pop in, bars grow, notifications drop in,
a button pulses). Text lines turn in from the phone side; the highlight is coloured and underlined.
Use for: app demos, PWA walkthroughs, "macam mana app ni bantu", product steps.

Usage: python3 scripts/make_m47.py --content content.json [--out engine/m47.html]
Then: python3 scripts/make_offline.py engine/m47.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m47.html --start 0 --end <total> -o ../results/motion/47_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines beside the phone. With 2+ lines the FIRST is the headline (big, bold), the rest are
           supporting lines. A line is a string, or an object:                                        required
             text             the words (wraps, shrinks to fit)                                       required
             color            ink | grey | violet | pink | cyan | amber | mint | coral | blue | red |
                              "#rrggbb" (light colours are darkened so they stay readable)           default ink
             highlight        a word/phrase inside text, coloured and underlined                     optional
             highlight_color  colour for the highlight (same names or hex)                           default: scene accent
  screen   what the phone screen shows (generic, wordless):
             blank    an empty note with a blinking cursor and a question bubble (stuck, no idea)
             writing  text bars writing themselves in, a sparkle button pulses (writing, creating)
             ideas    a list of idea cards popping in (ideas, options)
             growth   a bar chart growing with hearts floating up (growth, reach)
             sales    notifications dropping in (cart, people, likes, money) and a big tick (results, sales)
             start    one big glowing button being tapped (start, call to action)
                                                         default: rotates blank, writing, ideas, growth, sales, start
  accent   scene colour (disc, screen, highlight): violet | pink | cyan | amber | mint | coral | blue | "#rrggbb"
                                                                                       default: rotates per scene
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat app-style card beside the phone (the phone screen still plays); lines
           become a compact title above the card, +2.4 s default length:                         optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"screen":"blank","accent":"coral","lines":[{"text":"Tak tahu nak tulis?","highlight":"tulis"},"Semua orang pernah"]},
    {"screen":"start","lines":["Cuba sekarang"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. The phone swaps sides every scene, so the text column is about 420 px
wide; text shrinks with length, each line keeps at most 3 rows and anything that cannot fit at the minimum size is
cut with "…" (comfortable: headline about 40 characters, other lines 80).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Inter advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = {600: '25 32 52 64 65 100 66 33 37 37 54 67 32 47 32 38 66 42 62 64 67 61 64 58 64 64 32 33 67 67 67 54 100 73 66 74 72 61 59 75 75 28 58 70 57 92 76 77 64 77 65 65 66 74 73 102 72 71 65 37 38 37 48 47 35 57 62 58 62 59 39 63 61 26 26 57 26 90 61 61 62 62 40 55 35 61 59 84 57 59 57 45 36 45 67 96',
      800: '22 36 59 66 66 103 68 35 38 38 58 69 35 47 35 40 69 44 64 66 69 63 66 59 66 66 35 36 69 69 69 58 104 77 66 74 72 61 59 75 75 29 59 74 57 94 77 77 65 78 66 66 68 73 77 106 76 75 68 38 40 38 49 48 38 59 64 60 64 60 41 64 64 28 28 59 28 93 64 62 64 64 42 57 38 64 62 86 59 62 58 49 39 49 69 106'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}

INK, GREY = '#141a2b', '#5d6578'
ACCENTS = {'violet': '#6d5cff', 'pink': '#ff4f8b', 'cyan': '#12b5d6', 'amber': '#f5a300', 'mint': '#16bf86',
           'coral': '#ff6448', 'blue': '#3b6dff'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e5383b', white='#ffffff', purple='#6d5cff',
              green='#16bf86', orange='#ff8a1f', yellow='#f5c400')
ROTATE = ('violet', 'coral', 'cyan', 'mint', 'pink', 'amber', 'blue')
SCREENS = ('blank', 'writing', 'ideas', 'growth', 'sales', 'start')
ICONS = {
    'idea': '<path d="M24 6a12 12 0 0 0-7 21.8V33h14v-5.2A12 12 0 0 0 24 6Z"/><path d="M19 39h10M21 43h6"/>',
    'chart_up': '<path d="M6 40h36"/><path d="M10 32l9-9 7 6 14-15"/><path d="M31 14h9v9"/>',
    'users': '<circle cx="18" cy="17" r="7"/><path d="M5 40c0-8 6-13 13-13s13 5 13 13"/><circle cx="34" cy="15" r="5"/><path d="M33 26c6 0 10 4 10 11"/>',
    'cart': '<path d="M4 8h6l5 22h22l5-15H13"/><circle cx="18" cy="38" r="3"/><circle cx="34" cy="38" r="3"/>',
    'money': '<rect x="4" y="13" width="40" height="24" rx="4"/><circle cx="24" cy="25" r="6"/><path d="M10 19h2M36 31h2"/>',
    'check': '<path d="M10 25l9 9 19-20"/>',
    'heart': '<path d="M24 41S6 30 6 17a9 9 0 0 1 18-3 9 9 0 0 1 18 3c0 13-18 24-18 24Z"/>',
    'question': '<circle cx="24" cy="24" r="18"/><path d="M18.5 19a5.5 5.5 0 1 1 8 4.9c-1.6.9-2.5 2-2.5 3.8V29M24 34.5v.5"/>',
    'sparkle': '<path d="M24 6c1.5 9 4 11.5 13 13-9 1.5-11.5 4-13 13-1.5-9-4-11.5-13-13 9-1.5 11.5-4 13-13Z"/><path d="M38 32c.6 3.4 1.6 4.4 5 5-3.4.6-4.4 1.6-5 5-.6-3.4-1.6-4.4-5-5 3.4-.6 4.4-1.6 5-5Z"/>',
}
LH = 1.16
TW = 420
PW, PH, PR, PT = 360, 730, 58, 34          # phone width, height, corner radius, thickness
SW, SH = PW - 28, PH - 28                  # screen
# b-roll look (scripts/broll_lib.py): white app cards with soft shadows, Inter
THEME = dict(font='"Inter",sans-serif', ink=INK, accent=ACCENTS['violet'], accent2=ACCENTS['cyan'], warm=ACCENTS['coral'],
             gold=ACCENTS['amber'], ok=ACCENTS['mint'], card='#ffffff', radius=.2, year_weight=800,
             shadow='0 8px 20px rgba(20,26,43,.1)', measure=lambda t, px, wt: width(t, px, 800 if wt >= 700 else 600))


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
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple", "green", "orange", "yellow"))} or a hex like #6d5cff')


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
        scr = sc.get('screen')
        if scr is None: scr = SCREENS[(i - 1) % len(SCREENS)]
        scr = str(scr).strip().lower()
        if scr not in SCREENS: die(f'{w}: "screen" must be one of {", ".join(SCREENS)}')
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
            ink = color(ln.get('color'), lw, 'color') or (INK if j == 1 or len(lines) == 1 else GREY)
            if lum(ink) > 0.6: ink = mix(ink, '#000000', 0.45)
            hlc = color(ln.get('highlight_color'), lw, 'highlight_color') or acc
            if lum(hlc) > 0.55: hlc = mix(hlc, '#000000', 0.3)
            items.append({'text': text, 'ink': ink, 'hl': hl, 'hlc': hlc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'screen': scr, 'broll': broll})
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
        ww = width(w_, px, wt)
        if ww > maxw:
            while len(w_) > 1 and width(w_ + '…', px, wt) > maxw: w_ = w_[:-1]
            w_ += '…'; ww = width(w_, px, wt)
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
    while len(last) > 1 and sum(width(w_ + ' ', px, wt) for w_, _ in last) + width('…', px, wt) > TW: last.pop()
    last[-1] = [last[-1][0].rstrip('.,;:!?…') + '…', last[-1][1]]
    return rows


def gap(k, h, b):
    return 0 if k == 0 else (h * .4 if k == 1 else b * .5)


def fit_block(items, avail, hmax=None):
    n = len(items)
    h = hmax or (76 if n == 1 else 66)
    while True:
        b = round(h * 0.6)
        res = [wrap(words_of(c), h if k == 0 else b, TW, 800 if k == 0 else 600) for k, c in enumerate(items)]
        hh = sum(len(r) * (h if k == 0 else b) * LH + gap(k, h, b) for k, r in enumerate(res))
        if (all(len(r) <= 3 for r in res) and hh <= avail) or h <= 34: break
        h -= 2
    res = [cut(r, 3, h if k == 0 else b, 800 if k == 0 else 600) for k, r in enumerate(res)]
    hh = sum(len(r) * (h if k == 0 else b) * LH + gap(k, h, b) for k, r in enumerate(res))
    return h, b, res, hh


def rows_html(rows, hlc, px):
    out = []
    for row in rows:
        parts, run = [], []
        for w_, hl in row + [['', False]]:
            if hl: run.append(html.escape(w_)); continue
            if run:
                parts.append(f'<b class="mk" style="color:{hlc};background-image:linear-gradient({hlc},{hlc});background-size:0% {max(4, px * .09):.0f}px">{" ".join(run)}</b>'); run = []
            if w_: parts.append(html.escape(w_))
        out.append('<span class="row">' + ' '.join(parts) + '</span>')
    return ''.join(out)


# ---------------------------------------------------------------- screens (generic, wordless UI)
def bar(x, y, w, h, col, extra='', cls='', id_=''):
    i = f' id="{id_}"' if id_ else ''
    return f'<div class="b {cls}"{i} style="left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;background:{col};border-radius:{min(h, w) / 2:.0f}px;{extra}"></div>'


def icon_svg(name, size, col='#fff', sw=4.2):
    return (f'<svg viewBox="0 0 48 48" width="{size:.0f}" height="{size:.0f}" fill="none" stroke="{col}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


def disc(x, y, d, col, inner, id_='', extra=''):
    i = f' id="{id_}"' if id_ else ''
    return f'<div class="dc"{i} style="left:{x:.0f}px;top:{y:.0f}px;width:{d:.0f}px;height:{d:.0f}px;background:{col};{extra}">{inner}</div>'


def card(x, y, w, h, inner='', id_='', extra=''):
    i = f' id="{id_}"' if id_ else ''
    return f'<div class="cd"{i} style="left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;{extra}">{inner}</div>'


def screen(si, kind, acc, t_on, t_end, A):
    """Return the screen HTML; push its own animation (starting at t_on) into A."""
    p = f'x{si}'
    soft = mix(acc, '#ffffff', .82)
    grey, grey2 = '#dfe3ec', '#eceff5'
    rep = lambda per, t0: max(1, int((t_end - t0) / per))
    # chrome: status bar + app bar
    h = (bar(30, 22, 44, 10, '#1b2133') + bar(SW - 76, 22, 22, 10, '#1b2133') + bar(SW - 48, 22, 20, 10, '#1b2133')
         + disc(22, 62, 44, acc, '') + bar(78, 70, 110, 12, '#2a3144') + bar(78, 90, 70, 9, grey)
         + bar(SW - 56, 70, 34, 26, soft, 'border-radius:9px'))
    if kind == 'blank':
        h += card(18, 136, SW - 36, 310, bar(24, 26, 150, 14, grey2) + bar(24, 76, 4, 40, acc, 'border-radius:2px', id_=f'{p}c'))
        h += disc(SW / 2 - 64, 478, 128, soft, icon_svg('question', 76, acc, 4), id_=f'{p}q')
        h += ''.join(disc(SW / 2 - 40 + k * 32, 636, 16, '#b7bdcc', '', id_=f'{p}d{k}') for k in range(3))
        A(f'tl.fromTo("#{p}c",{{opacity:1}},{{opacity:0,duration:.42,ease:"steps(1)",yoyo:true,repeat:{rep(.42, t_on)},immediateRender:false}},{t_on:.2f});')
        A(f'tl.fromTo("#{p}q",{{scale:0,rotation:-25}},{{scale:1,rotation:0,duration:.6,ease:"back.out(2.2)",immediateRender:false}},{t_on + .3:.2f});')
        A(f'tl.fromTo("#{p}q svg",{{y:0,rotation:-8}},{{y:-10,rotation:8,duration:1.1,ease:"sine.inOut",yoyo:true,repeat:{rep(1.1, t_on + .9)},immediateRender:false}},{t_on + .9:.2f});')
        for k in range(3):
            A(f'tl.fromTo("#{p}d{k}",{{scale:.6,opacity:.4}},{{scale:1.15,opacity:1,duration:.4,ease:"sine.inOut",yoyo:true,repeat:{rep(.4, t_on)},immediateRender:false}},{t_on + k * .15:.2f});')
    elif kind == 'writing':
        ws = [230, 250, 190, 240, 210, 140]
        h += card(18, 136, SW - 36, 400, ''.join(bar(24, 30 + k * 52, ws[k], 16, '#c9cfdc' if k else '#2a3144', 'transform-origin:0 50%', id_=f'{p}w{k}') for k in range(6)))
        h += card(18, 560, SW - 36, 74, disc(16, 13, 48, acc, icon_svg('sparkle', 28)) + bar(78, 24, 150, 14, grey) + bar(78, 46, 90, 10, grey2), id_=f'{p}btn')
        for k in range(6):
            A(f'tl.fromTo("#{p}w{k}",{{scaleX:0}},{{scaleX:1,duration:.45,ease:"power1.inOut",immediateRender:false}},{t_on + .2 + k * .42:.2f});')
        A(f'tl.fromTo("#{p}btn .dc",{{scale:1}},{{scale:1.18,duration:.5,ease:"sine.inOut",yoyo:true,repeat:{rep(.5, t_on)},immediateRender:false}},{t_on:.2f});')
    elif kind == 'ideas':
        for k in range(4):
            inner = disc(16, 18, 64, soft, icon_svg('idea', 36, acc, 4)) + bar(96, 30, 150 - k * 14, 14, '#2a3144') + bar(96, 56, 110 + k * 10, 10, grey)
            h += card(18, 140 + k * 128, SW - 36, 104, inner, id_=f'{p}i{k}', extra=f'border:3px solid {acc}' if k == 0 else '')
            A(f'tl.fromTo("#{p}i{k}",{{opacity:0,x:70,scale:.9}},{{opacity:1,x:0,scale:1,duration:.5,ease:"back.out(1.7)",immediateRender:false}},{t_on + .2 + k * .3:.2f});')
        A(f'tl.fromTo("#{p}i0 .dc",{{scale:1}},{{scale:1.15,duration:.55,ease:"sine.inOut",yoyo:true,repeat:{rep(.55, t_on + 1.6)},immediateRender:false}},{t_on + 1.6:.2f});')
    elif kind == 'growth':
        hs = [70, 105, 95, 150, 190, 250]
        inner = ''.join(bar(26 + k * 44, 300 - hs[k], 30, hs[k], f'linear-gradient(180deg,{acc},{mix(acc, "#ffffff", .45)})',
                            'border-radius:9px;transform-origin:50% 100%', id_=f'{p}g{k}') for k in range(6))
        inner += disc(SW - 36 - 82, 18, 64, soft, icon_svg('chart_up', 38, acc, 4.4), id_=f'{p}ar')
        h += card(18, 136, SW - 36, 330, inner)
        h += ''.join(card(18 + k * 102, 490, 90, 90, bar(18, 24, 54, 14, '#2a3144') + bar(18, 50, 40, 10, grey)) for k in range(3))
        for k in range(6):
            A(f'tl.fromTo("#{p}g{k}",{{scaleY:0}},{{scaleY:1,duration:.6,ease:"back.out(1.4)",immediateRender:false}},{t_on + .2 + k * .14:.2f});')
        A(f'tl.fromTo("#{p}ar",{{scale:0}},{{scale:1,duration:.5,ease:"back.out(2.4)",immediateRender:false}},{t_on + 1.1:.2f});')
        for k in range(4):
            hid = f'{p}h{k}'
            h += disc(40 + k * 70, 620, 44, 'transparent', icon_svg('heart', 34, acc, 4.4), id_=hid, extra='opacity:0')
            A(f'tl.fromTo("#{hid}",{{y:0,opacity:1,scale:.6}},{{y:-200,opacity:0,scale:1.2,duration:1.4,ease:"power1.out",repeat:{rep(1.4, t_on + .6 + k * .35)},immediateRender:false}},{t_on + .6 + k * .35:.2f});')
    elif kind == 'sales':
        for k, ic in enumerate(('cart', 'users', 'heart', 'money')):
            inner = disc(14, 14, 56, acc if k % 2 == 0 else mix(acc, '#1b2133', .35), icon_svg(ic, 30)) + bar(84, 22, 160 - k * 12, 13, '#2a3144') + bar(84, 46, 120, 10, grey)
            h += card(14, 132 + k * 98, SW - 28, 84, inner, id_=f'{p}n{k}')
            A(f'tl.fromTo("#{p}n{k}",{{opacity:0,y:-90,scale:.92}},{{opacity:1,y:0,scale:1,duration:.5,ease:"back.out(1.6)",immediateRender:false}},{t_on + .2 + k * .45:.2f});')
        h += disc(SW / 2 - 56, 540, 112, acc, icon_svg('check', 64, '#fff', 5.5), id_=f'{p}ok', extra=f'box-shadow:0 0 0 14px {soft}')
        A(f'tl.fromTo("#{p}ok",{{scale:0,rotation:-40}},{{scale:1,rotation:0,duration:.6,ease:"back.out(2.4)",immediateRender:false}},{t_on + 2.1:.2f});')
    else:  # start
        h += disc(SW / 2 - 100, 190, 200, f'linear-gradient(150deg,{mix(acc, "#ffffff", .35)},{acc})', icon_svg('sparkle', 110), id_=f'{p}hb',
                  extra=f'box-shadow:0 18px 40px {acc}55')
        h += disc(SW / 2 - 100, 190, 200, 'transparent', '', id_=f'{p}hr', extra=f'border:4px solid {acc};opacity:0')
        h += bar(70, 440, SW - 140, 16, '#2a3144') + bar(100, 472, SW - 200, 11, grey)
        h += bar(36, 560, SW - 72, 70, acc, f'box-shadow:0 10px 24px {acc}55', id_=f'{p}cta')
        h += bar(SW / 2 - 60, 589, 120, 12, 'rgba(255,255,255,.9)')
        h += disc(SW / 2 + 30, 575, 40, 'rgba(255,255,255,.55)', '', id_=f'{p}tap', extra='opacity:0')
        A(f'tl.fromTo("#{p}hb",{{scale:.4,rotation:-90}},{{scale:1,rotation:0,duration:.8,ease:"back.out(1.8)",immediateRender:false}},{t_on + .1:.2f});')
        A(f'tl.fromTo("#{p}hr",{{scale:1,opacity:.8}},{{scale:1.45,opacity:0,duration:1.2,ease:"power1.out",repeat:{rep(1.2, t_on + .8)},immediateRender:false}},{t_on + .8:.2f});')
        A(f'tl.fromTo("#{p}cta",{{scale:1}},{{scale:.94,duration:.35,ease:"power2.inOut",yoyo:true,repeat:{rep(.35, t_on + 1.2) | 1},immediateRender:false}},{t_on + 1.2:.2f});')
        A(f'tl.fromTo("#{p}tap",{{scale:.3,opacity:.9}},{{scale:2.4,opacity:0,duration:.7,ease:"power1.out",repeat:{rep(.7, t_on + 1.2)},immediateRender:false}},{t_on + 1.2:.2f});')
    return f'<div class="scr" id="sc{si}">{h}</div>'


def phone_html(screens):
    N = 8
    slabs = ''.join(f'<i class="pp" style="border-radius:{PR}px;transform:translateZ({-PT * k / N:.1f}px);background:{mix("#8a91a6", "#262a38", k / N)}"></i>'
                    for k in range(N, 0, -1))
    sides = ''.join(f'<i class="pp" style="left:{x - PT / 2:.1f}px;top:{PR}px;width:{PT}px;height:{PH - 2 * PR}px;border-radius:0;'
                    f'transform:translateZ({-PT / 2:.1f}px) rotateY(90deg);background:linear-gradient(90deg,#4a5064,#a9b0c4 45%,#4a5064)"></i>' for x in (0, PW))
    sides += ''.join(f'<i class="pp" style="left:{PR}px;top:{y - PT / 2:.1f}px;width:{PW - 2 * PR}px;height:{PT}px;border-radius:0;'
                     f'transform:translateZ({-PT / 2:.1f}px) rotateX(90deg);background:linear-gradient(180deg,#4a5064,#a9b0c4 45%,#4a5064)"></i>' for y in (0, PH))
    back = (f'<div class="pp fc" style="border-radius:{PR}px;transform:translateZ({-PT}px) rotateY(180deg);'
            f'background:linear-gradient(150deg,#6b7290 0%,#3a4058 55%,#262a3b 100%);box-shadow:inset 0 0 0 3px #8a91a6">'
            f'<div class="cam"><i style="left:16px;top:16px"></i><i style="left:66px;top:16px"></i><i style="left:16px;top:66px"></i>'
            f'<b style="left:74px;top:74px"></b></div><div class="sheen"></div></div>')
    front = (f'<div class="pp fc" style="border-radius:{PR}px;background:#0d1017;box-shadow:inset 0 0 0 3px #9aa1b6,inset 0 0 0 6px #0d1017">'
             f'<div class="screen" style="border-radius:{PR - 12}px">{screens}'
             f'<div class="notch"></div><div class="glare"></div><div class="sheen" id="fsh"></div></div></div>')
    return (f'<div id="ph"><div id="phb"><div id="phone" style="left:{-PW / 2}px;top:{-PH / 2}px;width:{PW}px;height:{PH}px">'
            f'{slabs}{sides}{back}{front}</div></div></div>')


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 2.4 + chars / 14 + 0.3 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(4, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    js, scr, texts, bcss = [], [], [], ''
    A = js.append
    ns = len(scenes)
    X = lambda si: -230 if si % 2 == 0 else 230           # phone offset from centre
    R = lambda si: 18 if si % 2 == 0 else 342             # resting turn toward the text (342 = -18 after a full spin)
    ZR = lambda si: -3 if si % 2 == 0 else 3
    # intro
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')
    A(f'tl.fromTo("#ph",{{x:{X(0)},y:760,z:-300,rotationY:-70,rotationX:30}},{{x:{X(0)},y:0,z:0,rotationY:{R(0)},rotationX:0,duration:1.4,ease:"power3.out",immediateRender:false}},0.1);')
    A(f'tl.fromTo("#disc",{{x:{X(0)},scale:0}},{{x:{X(0)},scale:1,duration:1,ease:"back.out(1.4)",immediateRender:false}},0.2);')
    A(f'tl.fromTo("#ring",{{x:{X(0)},scale:.5,rotation:0}},{{x:{X(0)},scale:1,rotation:40,duration:1.4,ease:"power3.out",immediateRender:false}},0.3);')
    A(f'tl.fromTo("#shd",{{x:{X(0)},opacity:0,scaleX:.3}},{{x:{X(0)},opacity:1,scaleX:1,duration:1.2,ease:"power3.out",immediateRender:false}},0.2);')
    per = 2.3
    A(f'tl.fromTo("#phb",{{y:0,rotationY:-5,rotationX:5}},{{y:-16,rotationY:5,rotationX:-2,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},1.5);')
    A(f'tl.fromTo("#fsh",{{xPercent:0}},{{xPercent:620,duration:1,ease:"power2.inOut",immediateRender:false}},1.2);')
    start = 0.0
    for si, sc in enumerate(scenes):
        acc, end = sc['accent'], start + sc['dur']
        last = si == ns - 1
        t_on = start + (1.2 if si == 0 else 0.5)
        scr.append(screen(si, sc['screen'], acc, t_on, end, A))
        if si == 0:
            A('tl.fromTo("#sc0",{opacity:0},{opacity:1,duration:.01,immediateRender:false},0);')
            A(f'tl.fromTo("#disc",{{backgroundColor:"{acc}"}},{{backgroundColor:"{acc}",duration:.01,immediateRender:false}},0);')
        else:
            p = si - 1
            b = start
            A(f'tl.fromTo("#ph",{{x:{X(p)},rotationY:{R(p)}}},{{x:{X(si)},rotationY:{R(si)},duration:1.1,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#phone",{{rotationZ:{ZR(p)},rotationX:6}},{{rotationZ:{ZR(si)},rotationX:6,duration:1.1,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#ph",{{z:0}},{{z:-260,duration:.55,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#sc{p}",{{opacity:1}},{{opacity:0,duration:.01,immediateRender:false}},{b:.2f});')
            A(f'tl.fromTo("#sc{si}",{{opacity:0}},{{opacity:1,duration:.01,immediateRender:false}},{b:.2f});')
            A(f'tl.fromTo("#disc",{{x:{X(p)},backgroundColor:"{scenes[p]["accent"]}"}},{{x:{X(si)},backgroundColor:"{acc}",duration:1.1,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#ring",{{x:{X(p)},rotation:{40 + p * 60}}},{{x:{X(si)},rotation:{40 + si * 60},duration:1.2,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#shd",{{x:{X(p)}}},{{x:{X(si)},duration:1.1,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});')
            A(f'tl.fromTo("#fsh",{{xPercent:0}},{{xPercent:620,duration:1,ease:"power2.inOut",immediateRender:false}},{b + .4:.2f});')
        # text column on the other side
        n = len(sc['lines'])
        br = sc['broll']
        hpx, bpx, res, bh = fit_block(sc['lines'], 300, 52) if br else fit_block(sc['lines'], 860)
        tx = 590 if si % 2 == 0 else 70
        y = (1080 - bh - (396 if br else 0)) / 2
        side = -1 if si % 2 == 0 else 1          # text turns in from the phone side
        if br:   # flat app card under the title (2D, beside the phone; enters after the phone has swung past)
            t_c = start + (.2 if si == 0 else .45)
            f, nb = t_c - start + .25, len(br['pts'])
            br['times'] = [f + (max(f + .5, .72 * sc['dur']) - f) * i / (nb - 1) for i in range(nb)]
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (20, 20, 480, 320))
            texts.append(f'<div class="brc" id="bc{si}" style="left:{tx - 50}px;top:{y + bh + 36:.0f}px">{bh_}</div>')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,x:{side * 80}}},{{opacity:1,x:0,duration:.6,ease:"power3.out",immediateRender:false}},{t_c:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#bc{si}",{{opacity:1,x:0}},{{opacity:0,x:{-side * 60},duration:.35,ease:"power2.in",immediateRender:false}},{end - .6:.2f});')
        for k, (c, rows) in enumerate(zip(sc['lines'], res)):
            px, wt = (hpx, 800) if k == 0 else (bpx, 600)
            y += gap(k, hpx, bpx)
            tid = f't{si}_{k}'
            dot = f'<i class="dot" style="background:{acc};top:{px * LH / 2 - 6:.0f}px"></i>' if k and n > 2 else ''
            texts.append(f'<div class="ln" id="{tid}" style="left:{tx}px;top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;'
                         f'font-weight:{wt};color:{c["ink"]};transform-origin:{"0" if side < 0 else "100%"} 50%">{dot}{rows_html(rows, c["hlc"], px)}</div>')
            y += len(rows) * px * LH
            t0 = start + (1.0 if si == 0 else 0.45) + k * 0.16
            A(f'tl.fromTo("#{tid}",{{opacity:0,x:{side * 80},rotationY:{side * -70}}},{{opacity:1,x:0,rotationY:0,duration:.7,ease:"power3.out",immediateRender:false}},{t0:.2f});')
            if c['hl']:
                A(f'tl.fromTo("#{tid} .mk",{{backgroundSize:"0% {max(4, px * .09):.0f}px"}},{{backgroundSize:"100% {max(4, px * .09):.0f}px",duration:.45,ease:"power2.out",immediateRender:false}},{t0 + .6:.2f});')
            if not last:
                A(f'tl.fromTo("#{tid}",{{opacity:1,x:0,rotationY:0}},{{opacity:0,x:{-side * 60},rotationY:{side * 50},duration:.35,ease:"power2.in",immediateRender:false}},{end - .6 + k * .04:.2f});')
        start = end

    if bcss: bcss += '.brc{position:absolute;width:520px;height:360px;border-radius:36px;background:#f5f7fb;box-shadow:0 24px 50px rgba(20,26,43,.14),inset 0 0 0 3px #fff}\n'
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{PHONE}', phone_html(''.join(scr))).replace('{TEXTS}', '\n'.join(texts))
            .replace('{JS}', '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@600;800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#eef1f6;font-family:"Inter",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse 90% 80% at 50% 35%,#ffffff 0%,#eef1f6 55%,#dde2eb 100%);
 perspective:1400px;perspective-origin:50% 45%}
#floor{position:absolute;left:0;top:820px;width:1080px;height:260px;background:linear-gradient(180deg,rgba(200,207,220,0),rgba(200,207,220,.55))}
#disc{position:absolute;left:250px;top:250px;width:580px;height:580px;border-radius:50%;transform:scale(0)}
#ring{position:absolute;left:200px;top:200px;width:680px;height:680px;border-radius:50%;border:3px dashed rgba(60,70,95,.28)}
#shd{position:absolute;left:390px;top:930px;width:300px;height:56px;border-radius:50%;opacity:0;
 background:radial-gradient(ellipse at center,rgba(20,26,43,.38) 0%,rgba(20,26,43,.12) 50%,transparent 72%)}
#ph,#phb,#phone{position:absolute;transform-style:preserve-3d}
#ph{left:540px;top:540px;width:0;height:0}
#phb{left:0;top:0;width:0;height:0}
#phone{transform:rotateX(6deg) rotateZ(-3deg)}
.pp{position:absolute;left:0;top:0;width:100%;height:100%;display:block}
.fc{overflow:hidden;backface-visibility:hidden}
.screen{position:absolute;left:14px;top:14px;width:332px;height:702px;overflow:hidden;background:#f5f7fb}
.scr{position:absolute;inset:0;opacity:0}
.b,.dc,.cd{position:absolute}
.dc{border-radius:50%;display:flex;align-items:center;justify-content:center}
.cd{background:#fff;border-radius:20px;box-shadow:0 6px 16px rgba(20,26,43,.08)}
.notch{position:absolute;left:118px;top:12px;width:96px;height:28px;border-radius:14px;background:#0d1017}
.glare{position:absolute;inset:0;background:linear-gradient(125deg,rgba(255,255,255,.28) 0%,rgba(255,255,255,0) 38%,rgba(255,255,255,0) 70%,rgba(255,255,255,.1) 100%)}
.sheen{position:absolute;top:-10%;left:-40%;width:22%;height:120%;transform:skewX(-16deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent)}
.cam{position:absolute;left:26px;top:26px;width:132px;height:132px;border-radius:34px;background:#1d2130;box-shadow:inset 0 0 0 2px #59607a}
.cam i{position:absolute;width:48px;height:48px;border-radius:50%;background:radial-gradient(circle at 40% 35%,#3c4566,#07080d 60%);box-shadow:0 0 0 4px #333a50}
.cam b{position:absolute;width:16px;height:16px;border-radius:50%;background:#e8e2c8}
.ln{position:absolute;width:420px;white-space:nowrap;opacity:0;letter-spacing:-.02em}
.row{display:block}
.dot{position:absolute;left:-26px;width:12px;height:12px;border-radius:50%}
.mk{background-repeat:no-repeat;background-position:0 100%;padding-bottom:2px}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="floor"></div>
<div id="ring"></div>
<div id="disc"></div>
<div id="shd"></div>
{PHONE}
{TEXTS}
<div id="fade" style="position:absolute;inset:0;background:#eef1f6"></div>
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
    ap = argparse.ArgumentParser(description='Style 47 3D Mockup Telefon (3D phone mockup) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm47.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
