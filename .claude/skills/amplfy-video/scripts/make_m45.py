#!/usr/bin/env python3
"""Style 45: 3D Kad Terapung (floating 3D cards). Silent 1:1 (1080x1080) explainer, no footage.
Look: a soft dark-to-violet space with blurred light orbs and tiny specks at different depths and a faint grid
floor fading into the distance. Every line is a glossy rounded card with real thickness (a coloured edge you
see when it tilts), a bright top rim and a soft floor shadow. Each card has a round badge with an icon (or its
number), an optional short card title and the text. An optional scene heading floats above the cards.
Motion (real CSS 3D): cards fly in one by one from deep in the space, land tilted slightly toward the camera and
hover gently while their shadow breathes; a light sheen sweeps over each card as it lands, highlights are
painted in. The camera slowly pushes in during a scene; between scenes it pulls back and swings, the old stack
recedes up and away into the depth and the next stack comes forward, the orbs parallax at their own depth.
Layouts (automatic): 1 card = one big hero card; 2-3 cards = a staggered column; 4-6 cards = a two-column grid.
Use for: tip lists, "3 cara", reasons, steps, features.

Usage: python3 scripts/make_m45.py --content content.json [--out engine/m45.html]
Then: python3 scripts/make_offline.py engine/m45.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m45.html --start 0 --end <total> -o ../results/motion/45_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines; each line is ONE floating card. A line is a string, or an object:          required
             text             the card text (wraps and shrinks to fit)                       required
             title            short bold card heading above the text, e.g. "Tip 1"           optional
             icon             icon in the card badge (see list below)                         default: the scene icon,
                                                                                              else the card number
             color            text colour: ink | grey | violet | pink | cyan | amber | mint | coral | blue | red |
                              "#rrggbb" (light colours are darkened so they stay readable)   default ink
             highlight        a word/phrase inside text, painted on a marker                  optional
             highlight_color  marker colour (same names or hex)                               default: scene accent
  title    heading floating above the cards, e.g. "3 sebab content tak naik"     optional
  icon     default badge icon for every card of this scene                       optional
  accent   scene colour (badges, card edges, card titles, markers):
           violet | pink | cyan | amber | mint | coral | blue | "#rrggbb"           default: rotates per scene
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on one flat glass card instead of the floating cards; the lines are joined into
           the floating heading (their title/icon/highlight are not shown), +2.4 s default length;
           not together with the scene "title":                                       optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Icons: idea | pen | chart_up | fire | users | cart | money | rocket | star | check | clock | target | heart |
       chat | phone | question | warning | gift | megaphone | search | sparkle | play
Example:
  {"scenes":[
    {"title":"3 tip content naik","accent":"pink","lines":[
      {"title":"Hook","text":"Mula dengan soalan yang buat orang berhenti","icon":"question"},
      {"text":"Satu idea satu video","highlight":"Satu idea"},
      "Post setiap hari"]},
    {"icon":"rocket","lines":["Cuba hari ini"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 120 characters on a hero card, 70 in a column of 3, 45 in a grid of 6).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Outfit advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = {600: '20 27 44 65 59 67 68 25 30 30 49 56 28 46 30 39 66 37 55 55 59 55 57 51 56 57 28 28 56 56 56 50 75 68 63 66 75 60 58 79 72 28 47 67 56 85 73 81 61 82 63 55 60 70 67 97 66 64 57 34 39 34 46 49 31 59 59 48 59 54 35 58 56 25 31 53 25 87 56 57 59 59 42 44 34 53 51 75 50 51 47 33 29 33 56 80',
      800: '18 30 47 67 61 70 70 25 32 32 49 57 29 46 30 38 67 39 58 57 61 57 58 52 57 58 30 29 57 57 57 50 77 71 65 67 76 63 60 80 74 30 51 70 57 87 75 82 63 82 65 58 63 71 69 99 68 66 59 35 38 35 47 52 34 60 60 49 60 55 37 59 58 28 34 56 28 88 58 58 60 60 43 47 36 55 53 78 53 52 50 35 31 35 57 87'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}

INK, GREY = '#1d1640', '#6b6488'
ACCENTS = {'violet': '#7c5cff', 'pink': '#ff4f9a', 'cyan': '#14b8d9', 'amber': '#f5a300', 'mint': '#1fbf8a',
           'coral': '#ff6648', 'blue': '#4672ff'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e5383b', white='#ffffff', purple='#7c5cff',
              green='#1fbf8a', orange='#ff8a1f', yellow='#f5c400')
ROTATE = ('violet', 'pink', 'cyan', 'amber', 'mint', 'coral', 'blue')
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
# b-roll look (scripts/broll_lib.py): glossy white tiles with violet edges on the glass card
THEME = dict(font='"Outfit",sans-serif', ink=INK, accent=ACCENTS['violet'], accent2=ACCENTS['pink'], warm=ACCENTS['coral'],
             gold=ACCENTS['amber'], ok=ACCENTS['mint'], card='#ffffff', radius=.24, year_weight=800,
             shadow='0 12px 28px rgba(36,20,102,.22),inset 0 -6px 0 rgba(124,92,255,.18)',
             measure=lambda t, px, wt: width(t, px, 800 if wt >= 700 else 600))
LH = 1.16


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=600):
    return sum(W[wt].get(c, 62) for c in text) * px / 100 * 1.04


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple", "green", "orange", "yellow"))} or a hex like #7c5cff')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def short(v, where, name, n):
    if v is None: return ''
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


def pick_icon(v, where):
    if v is None: return None
    s = str(v).strip().lower().replace('-', '_').replace(' ', '_')
    if s not in ICONS: die(f'{where}: "icon" must be one of {", ".join(ICONS)}')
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
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines (one card each)')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        acc = color(sc.get('accent'), w, 'accent') or ACCENTS[ROTATE[(i - 1) % len(ROTATE)]]
        sicon = pick_icon(sc.get('icon'), w)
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
            ink = color(ln.get('color'), lw, 'color') or INK
            if lum(ink) > 0.6: ink = mix(ink, '#000000', 0.45)
            cards.append({'text': text, 'title': short(ln.get('title'), lw, 'title', 60),
                          'icon': pick_icon(ln.get('icon'), lw) or sicon, 'ink': ink, 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        title = short(sc.get('title'), w, 'title', 90)
        if broll and title: die(f'{w}: use only one of "broll" or "title" (with broll the lines become the heading)')
        if broll: title = ' '.join(c['text'] for c in cards)
        out.append({'cards': cards, 'seconds': secs, 'accent': acc, 'title': title, 'broll': broll})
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
    return width(wt, px, 800 if hl else 600) + (16 if hl else 0)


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


def fit_body(c, tw, th, pmax, pmin=24):
    words = words_of(c)
    px = pmax
    while True:
        rows = wrap(words, px, tw)
        whole = all(wlen(wt, hl, px) <= tw for wt, hl in words)
        if (len(rows) * px * LH <= th and whole) or px <= pmin: break
        px -= 2
    maxrows = max(1, int(th / (px * LH)))
    if 1 < len(rows) <= maxrows:      # balance: narrowest width that keeps the same number of rows
        lo, hi = max([tw * 0.5] + [wlen(wt, hl, px) for wt, hl in words]), tw
        for _ in range(12):
            mid = (lo + hi) / 2
            if len(wrap(words, px, mid)) <= len(rows): hi = mid
            else: lo = mid
        rows = wrap(words, px, hi)
    if len(rows) > maxrows:
        rows = rows[:maxrows]
        last = rows[-1]
        sp = width(' ', px)
        while len(last) > 1 and sum(wlen(w_, h_, px) for w_, h_ in last) + sp * (len(last) - 1) + width('…', px) > tw: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?…') + '…'
    return px, rows


def fit_line(text, maxw, pmax, pmin, wt=800):
    px = pmax
    while px > pmin and width(text, px, wt) > maxw: px -= 1
    while width(text, px, wt) > maxw and len(text) > 2: text = text[:-2].rstrip() + '…'
    return px, text


def rows_html(rows, hlc, ink):     # marker text starts in the body ink; the timeline turns it white/dark as the marker paints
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


# ---------------------------------------------------------------- layout
def layout(n, top, bottom):
    H = bottom - top
    boxes = []   # (cx, cy, w, h)
    if n == 1:
        h = min(560, H - 40); boxes = [(540, top + H / 2, 820, h)]
    elif n in (2, 3):
        gap = 56 if n == 2 else 40
        h = min(340 if n == 2 else 252, (H - (n - 1) * gap) / n)
        y0 = top + (H - (n * h + (n - 1) * gap)) / 2
        for i in range(n):
            boxes.append((540 + (-28 if i % 2 == 0 else 28), y0 + h / 2 + i * (h + gap), 800, h))
    else:
        r = (n + 1) // 2
        gap = 44
        h = min(360, (H - (r - 1) * gap) / r)
        y0 = top + (H - (r * h + (r - 1) * gap)) / 2
        for i in range(n):
            row, col = divmod(i, 2)
            cx = 540 if (n % 2 and i == n - 1) else (318 if col == 0 else 762)
            boxes.append((cx, y0 + h / 2 + row * (h + gap), 420, h))
    return boxes


def card_html(si, li, c, box, acc, num, n, bottom_row):
    cx, cy, w, h = box
    pad = 44 if n == 1 else 30
    stacked = n == 1 or n >= 4                  # badge in a header row; else badge on the left, text beside it
    pmax = 88 if n == 1 else 60 if n == 2 else 52 if n == 3 else 46
    if n == 1: B = 112
    elif stacked: B = int(max(54, min(78, h * 0.3)))
    else: B = int(max(64, min(120, h - 2 * pad)))
    tpx_max = 40 if n == 1 else 32
    # text area
    if stacked:
        if c['title']:
            hx, hw = pad + B + 18, w - 2 * pad - B - 18
            tpx, ttl = fit_line(c['title'], hw, min(tpx_max, int(B * 0.55)), 20)
            title_html = f'<div class="ct" style="left:{hx}px;top:{pad}px;width:{hw}px;height:{B}px;line-height:{B}px;font-size:{tpx}px">{html.escape(ttl)}</div>'
            bx, by, bw, bh = pad, pad + B + 14, w - 2 * pad, h - 2 * pad - B - 14
        else:
            title_html = ''
            bx, by, bw, bh = pad + B + 22, pad, w - 2 * pad - B - 22, h - 2 * pad
        badge_xy = (pad, pad)
    else:
        bx, bw = pad + B + 30, w - 2 * pad - B - 30
        title_html, by, bh = '', pad, h - 2 * pad
        if c['title']:
            tpx, ttl = fit_line(c['title'], bw, tpx_max, 20)
            tH = int(tpx * 1.25)
            title_html = f'<div class="ct" style="left:{bx}px;top:{pad}px;width:{bw}px;height:{tH}px;line-height:{tH}px;font-size:{tpx}px">{html.escape(ttl)}</div>'
            by, bh = pad + tH + 4, h - 2 * pad - tH - 4
        badge_xy = (pad, (h - B) / 2)
    px, rows = fit_body(c, bw, bh, pmax)
    th = len(rows) * px * LH
    if not stacked and c['title']:      # centre title + body together vertically
        tH = by - pad - 4
        blk = tH + 4 + th
        off = max(0, (h - 2 * pad - blk) / 2)
        title_html = title_html.replace(f'top:{pad}px', f'top:{pad + off:.0f}px')
        by, bh = pad + off + tH + 4, th
    body = (f'<div class="cb" style="left:{bx:.0f}px;top:{by:.0f}px;width:{bw:.0f}px;height:{bh:.0f}px;color:{c["ink"]}">'
            f'<div class="txt" style="font-size:{px}px;line-height:{px * LH:.0f}px">{rows_html(rows, c["hlc"], c["ink"])}</div></div>')
    if c['icon']:
        inner = (f'<svg viewBox="0 0 48 48" width="{B * .56:.0f}" height="{B * .56:.0f}" fill="none" stroke="#fff" stroke-width="4" '
                 f'stroke-linecap="round" stroke-linejoin="round">{ICONS[c["icon"]]}</svg>')
    else:
        inner = f'<span style="font-size:{B * .4:.0f}px">{num:02d}</span>'
    dk = mix(acc, '#1a0f45', 0.45)
    badge = (f'<div class="bub" style="left:{badge_xy[0]:.0f}px;top:{badge_xy[1]:.0f}px;width:{B}px;height:{B}px;'
             f'background:linear-gradient(155deg,{mix(acc, "#ffffff", .45)} 0%,{acc} 45%,{dk} 100%);'
             f'box-shadow:0 {B * .08:.0f}px {B * .2:.0f}px {acc}66,inset 0 -{B * .06:.0f}px 0 {dk}">{inner}</div>')
    edge = mix(acc, '#241466', 0.5)
    slabs = ''.join(f'<div class="slab lf" style="width:{w:.0f}px;height:{h:.0f}px;transform:translateZ(-{k * 7}px);'
                    f'background:{mix(edge, "#0b0626", k / 9):s}"></div>' for k in range(6, 0, -1))
    title_html = title_html.replace('class="ct" style="', f'class="ct" style="color:{mix(acc, "#1a0f45", .3)};')
    face = (f'<div class="face lf" style="width:{w:.0f}px;height:{h:.0f}px;box-shadow:0 0 0 3px {acc}55,inset 0 3px 0 #ffffff,'
            f'inset 0 -8px 18px {acc}2e,inset 7px 0 0 {acc}">'
            f'<div class="gl"></div>{badge}{title_html}{body}</div>')
    shadow = f'<div class="shd lf" style="{"" if bottom_row else "--s:.45;"}left:{w * .16:.0f}px;top:{h + 40:.0f}px;width:{w * .68:.0f}px;height:{min(40, h * .14):.0f}px"></div>'
    return (f'<div class="slot" id="s{si}_{li}" style="left:{cx - w / 2:.0f}px;top:{cy - h / 2:.0f}px;width:{w:.0f}px;height:{h:.0f}px">{shadow}'
            f'<div class="card" id="c{si}_{li}"><div class="hov" id="h{si}_{li}">{slabs}{face}</div></div></div>')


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
        br = sc['broll']
        chars = sum(len(c['text']) + len(c['title']) for c in sc['cards']) + (0 if br else len(sc['title']))
        nat = 1.8 + chars / 14 + 0.35 * len(sc['cards']) + (2.4 if br else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4545)
    js, groups, heads, brs, bcss = [], [], [], [], ''
    A = js.append
    # ---- background depth: orbs + specks (seeded, static positions), drift is tweened
    orbs = []
    ocols = ['#8f6bff', '#ff5fb0', '#3fd0ff', '#b48cff', '#6f7bff']
    for k in range(10):     # few on purpose: many blur/gradient layers make the renderer capture black frames
        front = k < 2
        z = int(120 + rnd() * 220) if front else int(-1900 + rnd() * 1600)
        if front:
            x = int((rnd() * 140 - 120) if k % 2 == 0 else (1060 + rnd() * 140))
            y = int(160 + rnd() * 760)
        else:
            x, y = int(-500 + rnd() * 2080), int(-400 + rnd() * 1700)
        size = int(140 + rnd() * 320) if not front else int(180 + rnd() * 140)
        op = (.32 + rnd() * .3) if not front else .35
        col = ocols[k % len(ocols)]
        orbs.append(f'<div class="orb" id="o{k}" style="left:{x - size / 2:.0f}px;top:{y - size / 2:.0f}px;width:{size}px;height:{size}px;'
                    f'transform:translateZ({z}px);opacity:{op:.2f};background:radial-gradient(circle,{col} 0%,{col}66 30%,{col}22 50%,transparent 70%)"></div>')
        per = 5 + rnd() * 4
        A(f'tl.fromTo("#o{k}",{{y:0,x:0}},{{y:{(rnd() - .5) * 120:.0f},x:{(rnd() - .5) * 80:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,'
          f'repeat:{int(total / per) + 1},immediateRender:false}},0);')
    for k in range(56):
        z = int(-2200 + rnd() * 2100)
        x, y = int(-700 + rnd() * 2480), int(-500 + rnd() * 1900)
        s = 3 + rnd() * 4
        op = .35 + rnd() * .6
        orbs.append(f'<div class="spk" id="p{k}" style="left:{x}px;top:{y}px;width:{s:.1f}px;height:{s:.1f}px;transform:translateZ({z}px);opacity:{op:.2f}"></div>')
        if k % 3 == 0:
            per = 1.4 + rnd() * 2
            A(f'tl.fromTo("#p{k}",{{opacity:{op:.2f}}},{{opacity:.08,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},{rnd() * 1.5:.2f});')

    # ---- intro camera
    A('tl.fromTo("#dolly",{z:-700},{z:-30,duration:2.2,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#cam",{rotationX:16,rotationY:-18,x:0},{rotationX:4,rotationY:-5,x:20,duration:2.2,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.8,ease:"power1.out",immediateRender:false},0);')

    start = 0.0
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        sd = 1 if si % 2 == 0 else -1
        acc = sc['accent']
        br = sc['broll']
        n = 0 if br else len(sc['cards'])
        top = 214 if sc['title'] else 80
        if br:   # one flat glass card under the heading; outside the 3D camera so the cutaway stays crisp
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 1016 - 236 - 60))
            brs.append(f'<div class="brc" id="bc{si}" style="top:236px;height:{1016 - 236}px;box-shadow:0 0 0 3px {acc}55,0 30px 60px rgba(4,0,18,.5),inset 0 3px 0 #fff,inset 7px 0 0 {acc}">{bh_}</div>')
        else:
            boxes = layout(n, top, 1016)
            ymax = max(b[1] for b in boxes)
            cards = ''.join(card_html(si, li, c, boxes[li], acc, li + 1, n, boxes[li][1] > ymax - 1) for li, c in enumerate(sc['cards']))
            groups.append(f'<div class="grp" id="g{si}">{cards}</div>')
        if sc['title']:
            t = sc['title']
            px = 64
            while px > 40 and width(t, px, 800) > 940: px -= 2
            if width(t, px, 800) <= 940:
                rows = [t]
            else:     # two rows, smaller; cut below the minimum
                words = [[x, False] for x in t.split(' ')]
                px = 50
                while len(wrap(words, px, 900)) > 2 and px > 34: px -= 2
                ws = wrap(words, px, 900)
                if len(ws) > 2:
                    ws = ws[:2]; ws[1][-1][0] = ws[1][-1][0].rstrip('.,;:!?…') + '…'
                rows = [' '.join(w_ for w_, _ in r) for r in ws]
            hy = 64 if len(rows) == 1 else 40
            heads.append(f'<div class="head" id="hd{si}" style="top:{hy}px;font-size:{px}px;line-height:{px * 1.12:.0f}px;'
                         f'text-shadow:0 0 28px {acc}aa,0 4px 0 {mix(acc, "#120a33", .6)}">'
                         + ''.join(f'<span class="row">{html.escape(r)}</span>' for r in rows)
                         + f'<i style="background:linear-gradient(90deg,transparent,{acc},transparent)"></i></div>')

        # ---- timing
        end = start + sc['dur']
        last = si == ns - 1
        if si > 0:
            # camera: pull back + swing to this scene's pose, then forward
            A(f'tl.fromTo("#dolly",{{z:40}},{{z:-280,duration:.55,ease:"power2.inOut",immediateRender:false}},{start - 0.25:.2f});')
            A(f'tl.fromTo("#dolly",{{z:-280}},{{z:-30,duration:1.0,ease:"power3.out",immediateRender:false}},{start + 0.3:.2f});')
            A(f'tl.fromTo("#cam",{{rotationX:2,rotationY:{-sd * 3},x:{sd * 15}}},{{rotationX:4,rotationY:{-sd * 5},x:{sd * 20},duration:1.3,ease:"power2.inOut",immediateRender:false}},{start - 0.25:.2f});')
        # slow push-in + drift while the scene holds
        hold0 = start + (2.2 if si == 0 else 1.3)
        cam0 = start + (2.2 if si == 0 else 1.05)
        hold1 = end - 0.25 if not last else end
        if hold1 - hold0 > 0.3:
            A(f'tl.fromTo("#dolly",{{z:-30}},{{z:40,duration:{hold1 - hold0:.2f},ease:"none",immediateRender:false}},{hold0:.2f});')
        if hold1 - cam0 > 0.3:
            A(f'tl.fromTo("#cam",{{rotationX:4,rotationY:{-sd * 5},x:{sd * 20}}},{{rotationX:2,rotationY:{sd * 3},x:{-sd * 15},duration:{hold1 - cam0:.2f},ease:"sine.inOut",immediateRender:false}},{cam0:.2f});')
        # heading
        lead = 0.35 if si == 0 else 0.25
        if sc['title']:
            A(f'tl.fromTo("#hd{si}",{{opacity:0,z:-600,rotationX:-70,y:-40}},{{opacity:1,z:40,rotationX:0,y:0,duration:.9,ease:"power3.out",immediateRender:false}},{start + lead:.2f});')
            A(f'tl.fromTo("#hd{si} i",{{scaleX:0}},{{scaleX:1,duration:.6,ease:"power2.out",immediateRender:false}},{start + lead + 0.5:.2f});')
            lead += 0.25
        if br:
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:140,scale:.86}},{{opacity:1,y:0,scale:1,duration:.6,ease:"power3.out",immediateRender:false}},{start + .1:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#bc{si}",{{opacity:1,y:0,scale:1}},{{opacity:0,y:-260,scale:.7,duration:.6,ease:"power2.in",immediateRender:false}},{end - 0.3:.2f});')
            boxes = []
        # cards fly in from depth
        fly = min(1.15, max(0.7, sc['dur'] - 1.4))
        stg = max(0.06, min(0.2, (sc['dur'] - lead - fly - 0.6) / max(1, n)))
        for li, (cx, cy, w, h) in enumerate(boxes):
            t0 = start + lead + li * stg
            land = t0 + fly
            dx, dy = cx - 540, cy - 560
            ty, tx = -dx * 0.028 + sd * 2, dy * 0.012 + 3
            cid = f'#c{si}_{li}'
            fx = (-sd * 260 if dx == 0 else (dx * 0.9 - sd * 120))
            A(f'tl.fromTo("{cid}",{{x:{fx:.0f},y:{160 + dy * 0.4:.0f},z:-1600,rotationX:38,rotationY:{-sd * 42 + ty:.1f},rotationZ:{sd * 10}}},'
              f'{{x:0,y:0,z:0,rotationX:{tx:.1f},rotationY:{ty:.1f},rotationZ:0,duration:{fly:.2f},ease:"power3.out",immediateRender:false}},{t0:.2f});')
            sid = f'#s{si}_{li}'
            A(f'tl.fromTo("{sid} .lf",{{opacity:0}},{{opacity:1,duration:.35,ease:"power1.out",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("{sid} .shd",{{z:-60,scaleX:.3}},{{z:-60,scaleX:1,duration:{fly:.2f},ease:"power3.out",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("{cid} .bub",{{scale:.25,rotation:-30}},{{scale:1,rotation:0,duration:.55,ease:"back.out(2.4)",immediateRender:false}},{land - 0.45:.2f});')
            A(f'tl.fromTo("{cid} .gl",{{xPercent:0}},{{xPercent:560,duration:.95,ease:"power2.inOut",immediateRender:false}},{land - 0.35:.2f});')
            if sc['cards'][li]['hl']:
                c = sc['cards'][li]
                hink = '#ffffff' if lum(c['hlc']) < 0.62 else INK
                A(f'tl.fromTo("{cid} .mk",{{backgroundSize:"0% 100%",color:"{c["ink"]}"}},{{backgroundSize:"100% 100%",color:"{hink}",duration:.45,ease:"power2.out",immediateRender:false}},{land:.2f});')
            # gentle hover until the scene leaves
            per = 1.5 + rnd() * 0.8
            rest = (end + 0.9 if not last else end) - land
            if rest > 0.4:
                rep = max(0, int(rest / per))
                A(f'tl.fromTo("#h{si}_{li}",{{y:0,rotationY:0,rotationX:0}},{{y:-16,rotationY:{(rnd() - .5) * 6:.1f},rotationX:{1 + rnd() * 2:.1f},'
                  f'duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{land:.2f});')
                A(f'tl.fromTo("{sid} .shd",{{z:-60,scaleX:1,scaleY:1}},{{z:-60,scaleX:.84,scaleY:.8,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{land:.2f});')
        # exit: the stack recedes up and away into depth
        if not last and not br:
            A(f'tl.fromTo("#g{si}",{{x:0,y:0,z:0,rotationX:0,rotationY:0}},{{x:{sd * 260},y:-380,z:-1100,rotationX:-18,rotationY:{-sd * 22},duration:1.05,ease:"power2.inOut",immediateRender:false}},{end - 0.3:.2f});')
            A(f'tl.fromTo("#g{si} .lf",{{opacity:1}},{{opacity:0,duration:.55,ease:"power1.in",immediateRender:false}},{end + 0.1:.2f});')
        if not last:
            if sc['title']:
                A(f'tl.fromTo("#hd{si}",{{opacity:1,z:40,rotationX:0,y:0}},{{opacity:0,z:-500,rotationX:55,y:-120,duration:.6,ease:"power2.in",immediateRender:false}},{end - 0.3:.2f});')
        start = end

    if bcss: bcss += '.brc{position:absolute;left:60px;width:960px;border-radius:34px;background:linear-gradient(160deg,#ffffff 0%,#f6f3ff 45%,#e7e0ff 100%)}\n'
    page = (PAGE.replace('{BCSS}', bcss).replace('{BRS}', ''.join(brs)).replace('{TOTAL}', str(total)).replace('{SPACE}', '\n'.join(orbs)).replace('{GROUPS}', '\n'.join(groups))
            .replace('{HEADS}', '\n'.join(heads)).replace('{JS}', '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#0a0620;font-family:"Outfit",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;
 background:radial-gradient(ellipse 80% 70% at 50% 38%,#4a2a9a 0%,#2a1766 38%,#130b36 70%,#07041a 100%);
 perspective:1300px;perspective-origin:50% 44%}
#glow{position:absolute;left:-10%;width:120%;top:640px;height:600px;
 background:radial-gradient(ellipse 50% 45% at 50% 20%,rgba(160,110,255,.32),transparent 70%)}
#dolly,#cam,#space,.grp,.slot,.card,.hov{position:absolute;transform-style:preserve-3d}
#dolly,#cam,#space,.grp{left:0;top:0;width:1080px;height:1080px}
.floor{position:absolute;left:-1460px;top:-140px;width:4000px;height:2400px;
 transform:translateZ(-1100px) rotateX(90deg);
 background-image:linear-gradient(rgba(176,146,255,.22) 2px,transparent 2px),linear-gradient(90deg,rgba(176,146,255,.22) 2px,transparent 2px);
 background-size:160px 160px;
 -webkit-mask-image:radial-gradient(ellipse 40% 50% at 50% 50%,#000 0%,rgba(0,0,0,.55) 45%,transparent 75%);
 mask-image:radial-gradient(ellipse 40% 50% at 50% 50%,#000 0%,rgba(0,0,0,.55) 45%,transparent 75%)}
.orb{position:absolute;border-radius:50%}
.spk{position:absolute;border-radius:50%;background:#e6dcff;box-shadow:0 0 6px #c8b6ff}
.slot,.card,.hov{left:0;top:0}
.slot{position:absolute}
.card,.hov{width:100%;height:100%}
.slab,.face{position:absolute;left:0;top:0;border-radius:34px;opacity:0}
.face{overflow:hidden;background:linear-gradient(160deg,#ffffff 0%,#f6f3ff 45%,#e7e0ff 100%)}
.gl{position:absolute;top:0;left:-45%;width:30%;height:100%;
 background:linear-gradient(105deg,transparent 15%,rgba(255,255,255,.9) 50%,transparent 85%)}
.shd{position:absolute;border-radius:50%;opacity:0;transform:translateZ(-60px);
 background:rgba(4,0,18,calc(.4*var(--s,1)));box-shadow:0 0 36px 26px rgba(4,0,18,calc(.4*var(--s,1)))}
.bub{position:absolute;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:800}
.ct{position:absolute;font-weight:800;white-space:nowrap;letter-spacing:.01em}
.cb{position:absolute;display:flex;align-items:center}
.txt{font-weight:600;white-space:nowrap}
.row{display:block}
.mk{font-weight:800;border-radius:12px;padding:0 8px;margin:0 -2px;background-repeat:no-repeat;background-position:0 0;background-size:0% 100%}
.head{position:absolute;left:0;width:1080px;text-align:center;color:#fff;font-weight:800;opacity:0;letter-spacing:-.01em}
.head i{display:block;width:420px;height:5px;margin:14px auto 0;border-radius:3px;transform:scaleX(0)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="glow"></div>
<div id="dolly"><div id="cam">
<div id="space"><div class="floor"></div>
{SPACE}
</div>
{GROUPS}
{HEADS}
</div></div>
{BRS}<div id="fade" style="position:absolute;inset:0;background:#07041a"></div>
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
    ap = argparse.ArgumentParser(description='Style 45 3D Kad Terapung (floating 3D cards) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm45.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
