#!/usr/bin/env python3
"""Style 25: classic flat-vector explainer (no footage, silent), 1:1 1080x1080. Made for explaining a service.
Solid-colour scenes with flat shapes and no outlines. A flat character (woman or man) stands on one half of the
frame and acts out each scene (wave, point, present, phone, laptop, carry a box...), while the lines slide in on
the other half in Poppins. Between scenes the character WALKS across to the other side (legs and arms swing) and
the next colour floods in as a circle from where they stand. Up to 3 icons pop up in white badges around the
character's head and float gently.

Usage: python3 scripts/make_m25.py --content content.json [--out engine/m25.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m25.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines      1-6 short lines (strings or objects, see below)                                 required
  seconds    scene length, 2-15                                                              optional; default from text
  character  woman | man (if it changes, one walks off and the other walks in)               optional; default woman
  action     stand | wave | point | present | think | celebrate | phone | laptop | explain | walk | box
             (phone = looking at a phone, laptop = holding an open laptop, box = carrying a parcel,
              walk = walking on the spot)                                                    optional; rotates
  icons      0-3 icon names popping up around the head: money | fuel | car | up | down | clock | phone | mail |
             cart | truck | home | shield | gear | globe | leaf | idea | check | star | people | chat | pin |
             durian | warning | heart                                                        optional; rotates
  side       left | right: where the character stands (text takes the other half)            optional; alternates
  label      a short tag above the text, e.g. "LANGKAH 1", "SEBAB 2"                         optional
  broll      an animated cutaway in this style's flat look (white badge tiles, no outlines): optional
             lines become a compact title across the top (1-2 lines), the character shrinks on its side
             (still acting) and the cutaway fills the other side. It takes the place of the icon badges, so a
             scene has icons OR broll, not both. +2.4 s on the default scene length.
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                    clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                                 required
  color            white | dark | yellow | blue | red | green | orange | "#rrggbb"           default white
  highlight        a word/phrase inside text, shown on a solid colour block                  optional
  highlight_color  same colour names or hex                                                  default yellow
Example:
  {"scenes": [
    {"lines": ["Kenapa harga", {"text": "petrol naik?", "highlight": "petrol"}], "action": "think", "icons": ["fuel", "up"]},
    {"lines": ["Harga minyak dunia mahal"], "action": "present", "icons": ["globe"], "label": "SEBAB 1"}]}
Rules: any total length (no limit). Text sits in the half the character is not on (about 470 px wide), each line wraps to
at most 2 rows; size is computed from the measured widths; below the minimum size the 2nd row is cut with "…".
Malay by default; any Latin script.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COL = {'white': '#ffffff', 'dark': '#22263a', 'yellow': '#ffd23f', 'blue': '#2d8cf0', 'red': '#ff5b5b',
       'green': '#2ecc71', 'orange': '#ff9f1c'}
ACTIONS = ('stand', 'wave', 'point', 'present', 'think', 'celebrate', 'phone', 'laptop', 'explain', 'walk', 'box')
ICONS = ('money', 'fuel', 'car', 'up', 'down', 'clock', 'phone', 'mail', 'cart', 'truck', 'home', 'shield', 'gear',
         'globe', 'leaf', 'idea', 'check', 'star', 'people', 'chat', 'pin', 'durian', 'warning', 'heart')
# scene palettes: background, floor, big shapes, text-highlight default
PAL = [('#16a596', '#118a7e', '#1fbfae'), ('#2b3f7a', '#203265', '#34508f'), ('#ff6f59', '#e85a45', '#ff8a77'),
       ('#6c5ce7', '#5847d4', '#8073ef'), ('#1f8fe0', '#1878c2', '#3aa3ee'), ('#f39c25', '#dd8614', '#f7b14f')]
_C = ''.join(chr(i) for i in range(32, 127))
_W = dict(zip(_C, map(int, ('21 39 41 90 66 87 80 22 48 48 53 63 29 58 28 45 65 38 57 61 68 65 64 54 65 62 28 35 55 70 54 54 108 74 66 76 73 54 55 76 73 30 58 70 48 92 75 79 62 79 65 62 59 71 73 105 72 67 60 51 80 51 71 78 29 68 68 61 68 62 36 68 67 30 29 62 30 106 67 64 68 68 43 56 41 67 63 87 59 63 50 50 29 50 64').split())))
TEXT_W, TEXT_T, TEXT_H = 460, 130, 760
MAXPX, MINPX = 92, 34
FLOOR = 905
HOME = {'left': 250, 'right': 830}
DARK = '#22263a'
SMALL = .62   # character scale (about the feet) in b-roll scenes
THEME = dict(font='"Poppins",sans-serif', ink=DARK, accent='#2d8cf0', accent2='#7cc4ff', warm='#ff6b5b', gold='#ffc845',
             ok='#2ecc71', card='#ffffff', card_line='#ffffff', line='#e3e8f2', shadow='0 10px 0 rgba(0,0,0,.14)',
             radius=.5, ease_in='back.out(2.2)', label_weight=700, year_weight=800, measure=lambda t, px, wt: tw(t, px))
# labels sit on the saturated scene colour: white (dark again on the light route panel)
BR_CSS = '.br-tlab,.br-v{color:#fff}.br-ty{color:#ffd23f}.br-track.br-fill{background:#ffd23f}.br-panel~.br-v{color:#22263a}.br-panel~.br-ty{color:#2d8cf0}\n'


def die(msg):
    sys.exit('content error: ' + msg)


def tw(text, px):
    return sum(_W.get(c, 64) for c in text) * px / 100 * 1.01


def cut(text, maxw, px):
    if tw(text, px) <= maxw: return text
    while len(text) > 1 and tw(text + '…', px) > maxw: text = text[:-1]
    return text.rstrip() + '…'


def wrap(text, px, maxw):
    rows, cur = [], ''
    for w in text.split(' '):
        t = (cur + ' ' + w).strip()
        if cur and tw(t, px) > maxw: rows.append(cur); cur = w
        else: cur = t
    rows.append(cur)
    return rows


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COL: return COL[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: colour '{v}' must be one of {', '.join(COL)} or a hex like #2d8cf0")


def pick(sc, key, allowed, where):
    v = sc.get(key)
    if v is None: return None
    v = str(v).strip().lower()
    if v not in allowed: die(f'{where}: "{key}" must be one of {", ".join(allowed)}')
    return v


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or '#ffffff',
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), f'{lw} highlight_color') or COL['yellow']})
        icons = sc.get('icons')
        if icons is not None:
            if isinstance(icons, str): icons = [icons]
            if not isinstance(icons, list) or len(icons) > 3: die(f'{w}: "icons" must be a list of 0-3 icon names')
            icons = [str(x).strip().lower() for x in icons]
            for x in icons:
                if x not in ICONS: die(f'{w}: icon "{x}" must be one of {", ".join(ICONS)}')
        label = sc.get('label')
        if label is not None and (not isinstance(label, str) or not label.strip()): die(f'{w}: "label" must be a short non-empty string like "LANGKAH 1"')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and icons: die(f'{w}: use only one of "icons" or "broll" (the b-roll replaces the icon badges)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'char': pick(sc, 'character', ('woman', 'man'), w),
                    'action': pick(sc, 'action', ACTIONS, w), 'icons': icons, 'side': pick(sc, 'side', ('left', 'right'), w),
                    'label': ' '.join(label.split())[:24] if label else None, 'broll': broll})
    return out


# ---------------------------------------------------------------- flat icons (120x120 box, no outlines)
B, Y, R, G, D, L = '#2d8cf0', '#ffc845', '#ff6b5b', '#2ecc71', DARK, '#e3e8f2'


def icon_svg(n):
    if n == 'money':
        g = (f'<rect x="10" y="30" width="86" height="52" rx="8" fill="{G}"/><circle cx="53" cy="56" r="15" fill="#27ae60"/><rect x="18" y="38" width="10" height="10" rx="3" fill="#27ae60"/>'
             f'<circle cx="88" cy="82" r="24" fill="{Y}"/><circle cx="88" cy="82" r="15" fill="#f0b323"/>')
    elif n == 'fuel':
        g = (f'<rect x="22" y="16" width="52" height="90" rx="10" fill="{R}"/><rect x="31" y="27" width="34" height="26" rx="5" fill="#fff"/>'
             f'<rect x="14" y="100" width="68" height="12" rx="5" fill="{D}"/><path d="M74 40h12a8 8 0 0 1 8 8v36a6 6 0 0 0 12 0V44L94 30" fill="none" stroke="{D}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<path d="M48 64c-7 10-9 14-9 18a9 9 0 0 0 18 0c0-4-2-8-9-18z" fill="{Y}"/>')
    elif n == 'car':
        g = (f'<path d="M8 84V68c0-6 4-9 9-10l12-2 14-18c3-4 7-5 12-5h22c5 0 9 1 12 5l13 18 8 2c5 1 7 5 7 10v16z" fill="{B}"/>'
             f'<path d="M45 56l9-12c2-2 4-3 7-3h8v15zM77 41h6c3 0 5 1 7 3l8 12H77z" fill="#bfe1ff"/>'
             f'<circle cx="34" cy="86" r="13" fill="{D}"/><circle cx="34" cy="86" r="5" fill="{L}"/><circle cx="90" cy="86" r="13" fill="{D}"/><circle cx="90" cy="86" r="5" fill="{L}"/>')
    elif n in ('up', 'down'):
        hs = (34, 54, 76) if n == 'up' else (76, 54, 34)
        g = ''.join(f'<rect x="{16 + k * 32}" y="{108 - h}" width="24" height="{h}" rx="4" fill="{c}"/>' for k, (h, c) in enumerate(zip(hs, ('#9fd0ff', '#5aaeff', B))))
        c = G if n == 'up' else R
        g += (f'<path d="M12 70L46 42l18 12 42-38" fill="none" stroke="{c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><path d="M84 14h24v24" fill="none" stroke="{c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
              if n == 'up' else
              f'<path d="M12 18l34 28 18-12 42 38" fill="none" stroke="{c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><path d="M84 74h24V50" fill="none" stroke="{c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>')
    elif n == 'clock':
        g = (f'<circle cx="60" cy="60" r="48" fill="{Y}"/><circle cx="60" cy="60" r="38" fill="#fff"/>'
             f'<path d="M60 60V34M60 60l18 10" stroke="{D}" stroke-width="7" stroke-linecap="round"/><circle cx="60" cy="60" r="5" fill="{R}"/>')
    elif n == 'phone':
        g = (f'<rect x="32" y="8" width="56" height="104" rx="12" fill="{D}"/><rect x="38" y="20" width="44" height="76" rx="4" fill="#7cc4ff"/>'
             f'<rect x="44" y="30" width="32" height="8" rx="3" fill="#fff"/><rect x="44" y="44" width="22" height="8" rx="3" fill="#fff"/><circle cx="60" cy="104" r="4" fill="#555a72"/>')
    elif n == 'mail':
        g = f'<rect x="10" y="26" width="100" height="70" rx="8" fill="{R}"/><path d="M12 32l48 36 48-36" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>'
    elif n == 'cart':
        g = (f'<path d="M8 22h16l14 54h56l12-40H32" fill="none" stroke="{D}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<path d="M34 40h68l-9 30H42z" fill="{Y}"/><circle cx="44" cy="96" r="9" fill="{D}"/><circle cx="88" cy="96" r="9" fill="{D}"/>')
    elif n == 'truck':
        g = (f'<rect x="6" y="28" width="66" height="52" rx="5" fill="{R}"/><path d="M72 44h22l18 18v18H72z" fill="{B}"/><path d="M80 50h12l10 12H80z" fill="#bfe1ff"/>'
             f'<circle cx="28" cy="84" r="12" fill="{D}"/><circle cx="90" cy="84" r="12" fill="{D}"/><circle cx="28" cy="84" r="4" fill="{L}"/><circle cx="90" cy="84" r="4" fill="{L}"/>')
    elif n == 'home':
        g = (f'<path d="M60 12L110 56H96v50H24V56H10z" fill="{B}"/><path d="M60 12L110 56H10z" fill="{R}"/>'
             f'<rect x="48" y="70" width="24" height="36" rx="3" fill="{Y}"/><rect x="30" y="64" width="12" height="12" fill="#bfe1ff"/><rect x="78" y="64" width="12" height="12" fill="#bfe1ff"/>')
    elif n == 'shield':
        g = f'<path d="M60 8l44 16v30c0 28-20 48-44 58C36 102 16 82 16 54V24z" fill="{B}"/><path d="M60 8l44 16v30c0 28-20 48-44 58z" fill="#1f73c9"/><path d="M40 58l14 14 28-28" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
    elif n == 'gear':
        teeth = ''.join(f'<rect x="52" y="6" width="16" height="22" rx="4" fill="#8a93ad" transform="rotate({k * 45} 60 60)"/>' for k in range(8))
        g = f'{teeth}<circle cx="60" cy="60" r="38" fill="#8a93ad"/><circle cx="60" cy="60" r="16" fill="#fff"/>'
    elif n == 'globe':
        g = (f'<circle cx="60" cy="60" r="50" fill="{B}"/><path d="M30 34c10-8 24-6 28 2s-6 16-14 18-8 10-16 6-8-18 2-26z" fill="{G}"/>'
             f'<path d="M74 24c12 4 22 14 26 26-6 4-14-2-18 4s-2 14-10 16-12-12-6-22 0-20 8-24z" fill="{G}"/><path d="M52 84c8-3 18 0 20 6s-4 14-12 14-14-16-8-20z" fill="{G}"/>')
    elif n == 'leaf':
        g = f'<path d="M20 104C14 50 50 14 108 12c2 58-34 94-88 92z" fill="{G}"/><path d="M20 104C44 76 64 56 92 30" fill="none" stroke="#1e9e55" stroke-width="7" stroke-linecap="round"/>'
    elif n == 'idea':
        g = (f'<path d="M42 80c0-12-18-20-18-40a36 36 0 0 1 72 0c0 20-18 28-18 40z" fill="{Y}"/><rect x="42" y="82" width="36" height="12" rx="3" fill="#a7afc4"/>'
             f'<rect x="46" y="96" width="28" height="12" rx="5" fill="#8a93ad"/><path d="M52 34a12 12 0 0 1 12-10" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round"/>')
    elif n == 'check':
        g = f'<circle cx="60" cy="60" r="50" fill="{G}"/><path d="M36 62l16 16 34-34" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>'
    elif n == 'star':
        pts = ' '.join(f'{60 + (50 if k % 2 == 0 else 21) * math.sin(math.pi * k / 5):.1f},{64 - (50 if k % 2 == 0 else 21) * math.cos(math.pi * k / 5):.1f}' for k in range(10))
        g = f'<polygon points="{pts}" fill="{Y}" stroke="{Y}" stroke-width="8" stroke-linejoin="round"/>'
    elif n == 'people':
        g = (f'<circle cx="38" cy="40" r="16" fill="#f1b48f"/><path d="M12 100c0-22 12-36 26-36s26 14 26 36z" fill="{B}"/>'
             f'<circle cx="82" cy="34" r="18" fill="#c68863"/><path d="M52 104c0-26 14-40 30-40s30 14 30 40z" fill="{R}"/>')
    elif n == 'chat':
        g = (f'<path d="M10 22a10 10 0 0 1 10-10h56a10 10 0 0 1 10 10v34a10 10 0 0 1-10 10H40L24 80V66h-4a10 10 0 0 1-10-10z" fill="{B}"/>'
             f'<path d="M50 52a10 10 0 0 1 10-10h40a10 10 0 0 1 10 10v28a10 10 0 0 1-10 10h-2v12L84 90H60a10 10 0 0 1-10-10z" fill="{Y}"/>'
             f'<circle cx="68" cy="66" r="4" fill="{D}"/><circle cx="80" cy="66" r="4" fill="{D}"/><circle cx="92" cy="66" r="4" fill="{D}"/>')
    elif n == 'pin':
        g = f'<path d="M60 112C34 80 22 62 22 44a38 38 0 0 1 76 0c0 18-12 36-38 68z" fill="{R}"/><circle cx="60" cy="44" r="15" fill="#fff"/>'
    elif n == 'durian':
        sp = ''.join(f'<path d="M{60 + 40 * math.cos(a) - 6 * math.sin(a):.1f} {64 + 44 * math.sin(a) + 6 * math.cos(a):.1f}L{60 + 52 * math.cos(a):.1f} {64 + 56 * math.sin(a):.1f}L{60 + 40 * math.cos(a) + 6 * math.sin(a):.1f} {64 + 44 * math.sin(a) - 6 * math.cos(a):.1f}Z" fill="#7da32c"/>'
                     for a in (2 * math.pi * k / 16 for k in range(16)))
        tex = ''.join(f'<path d="M{x - 5} {y + 3}l5-7 5 7" fill="none" stroke="#6c8f22" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>' for x, y in ((46, 50), (72, 48), (60, 70), (42, 82), (78, 80)))
        g = f'{sp}<ellipse cx="60" cy="64" rx="42" ry="46" fill="#9cc43c"/>{tex}<path d="M60 18V4" stroke="#7a4e2a" stroke-width="7" stroke-linecap="round"/>'
    elif n == 'warning':
        g = f'<path d="M60 10L112 104H8z" fill="{Y}" stroke="{Y}" stroke-width="10" stroke-linejoin="round"/><path d="M60 42v32" stroke="{D}" stroke-width="11" stroke-linecap="round"/><circle cx="60" cy="90" r="7" fill="{D}"/>'
    else:   # heart
        g = f'<path d="M60 106C28 84 10 64 10 44C10 26 24 14 40 14C50 14 56 20 60 28C64 20 70 14 80 14C96 14 110 26 110 44C110 64 92 84 60 106Z" fill="{R}"/>'
    return f'<svg viewBox="0 0 120 120" width="96" height="96">{g}</svg>'


# ---------------------------------------------------------------- flat characters (origin = feet centre, facing right)
LOOKS = {'woman': dict(skin='#c98a64', skin2='#b07552', hair='#2a1d1a', shirt='#ffc845', shirt2='#e9ae2a', pants='#2f3a66', pants2='#25305a', shoe='#ff6b5b'),
         'man': dict(skin='#f1bc95', skin2='#dc9f77', hair='#3b2a22', shirt='#ffffff', shirt2='#dfe5ef', pants='#2b2f44', pants2='#20243a', shoe='#3a2c26')}


def character(kind):
    c = LOOKS[kind]
    k = kind[0]
    if kind == 'woman':
        back_hair = f'<path d="M16 60C10 20 40 4 66 6C96 8 116 30 112 70L118 168C96 176 70 172 52 160L34 168C22 140 18 100 16 60Z" fill="{c["hair"]}"/>'
        top_hair = f'<path d="M8 74C4 30 34 4 66 6C98 8 122 30 114 66C100 52 84 40 70 34C62 46 44 56 26 58C22 62 14 68 8 74Z" fill="{c["hair"]}"/>'
        extra = ''
    else:
        back_hair = ''
        top_hair = f'<path d="M8 76C2 34 30 6 64 6C92 6 118 18 122 40C112 40 108 36 100 30C96 40 80 44 60 42C46 42 34 46 28 56C22 58 18 66 16 80Z" fill="{c["hair"]}"/>'
        extra = f'<path d="M-10 -388L0 -360L10 -388L4 -394L-4 -394Z" fill="#2d8cf0"/><path d="M-6 -362L0 -296L6 -362Z" fill="#2d8cf0"/>'
    def arm(side, col):
        return (f'<div class="pa" id="{k}u{side}" style="left:-15px;top:-376px;width:30px;height:104px;background:{col};border-radius:15px;transform-origin:15px 15px">'
                f'<div class="pa" id="{k}f{side}" style="left:3px;top:84px;width:24px;height:96px;background:{c["skin"]};border-radius:12px;transform-origin:12px 12px">'
                f'<i class="hand" style="background:{c["skin"]}"></i>' + (PHONE.format(k=k) if side == 'F' else '') + '</div></div>')
    return f'''<div class="who" id="{k}x" style="left:0;top:{FLOOR}px"><div id="{k}flip"><div id="{k}bob">
<div class="shadow"></div>
<div class="pa" id="{k}lB" style="left:-22px;top:-206px;width:38px;height:206px;background:{c["pants2"]};border-radius:16px;transform-origin:19px 14px"><i class="shoe" style="background:{c["shoe"]}"></i></div>
{arm('B', c['shirt2'])}
<div class="pa" id="{k}lF" style="left:-14px;top:-206px;width:38px;height:206px;background:{c["pants"]};border-radius:16px;transform-origin:19px 14px"><i class="shoe" style="background:{c["shoe"]}"></i></div>
<div class="pa" style="left:-60px;top:-398px;width:120px;height:210px;background:{c["shirt"]};border-radius:48px 48px 20px 20px"></div>
<div class="pa" style="left:-60px;top:-398px;width:44px;height:210px;background:{c["shirt2"]};border-radius:48px 0 0 20px;opacity:.7"></div>
<div class="pa" style="left:-15px;top:-420px;width:30px;height:34px;background:{c["skin2"]};border-radius:0 0 12px 12px"></div>
<svg class="pa" style="left:-30px;top:-400px;overflow:visible" width="60" height="40"><path d="M14 0L30 26L46 0Z" fill="{c["skin"]}"/></svg>
<svg class="pa" style="left:0;top:0;overflow:visible" width="1" height="1">{extra}</svg>
{LAPTOP}{BOX}
<div class="pa" id="{k}h" style="left:-64px;top:-548px;width:130px;height:140px;transform-origin:64px 130px">
<svg width="130" height="180" viewBox="0 0 130 180" style="position:absolute;left:0;top:0;overflow:visible">{back_hair}
<ellipse cx="64" cy="76" rx="54" ry="62" fill="{c["skin"]}"/><ellipse cx="22" cy="82" rx="10" ry="14" fill="{c["skin2"]}"/>
{top_hair}<path d="M112 76c8 4 10 12 4 18" fill="{c["skin2"]}"/>
<path d="M78 62h16M100 62h12" stroke="{c["hair"]}" stroke-width="5" stroke-linecap="round"/>
<path id="{k}sm" d="M84 106Q96 116 108 104" fill="none" stroke="#5a2a22" stroke-width="5" stroke-linecap="round"/>
<ellipse cx="72" cy="96" rx="8" ry="5" fill="#ff8a77" opacity=".55"/></svg>
<div class="eyes" id="{k}e" style="left:80px;top:68px;width:34px;height:14px;transform-origin:17px 7px"><b style="left:0"></b><b style="left:22px"></b></div>
<div class="omouth" id="{k}o" style="left:88px;top:100px"></div>
</div>
{arm('F', c['shirt'])}
</div></div></div>'''


PHONE = '<div class="prop" id="{k}phone" style="left:-6px;top:78px;width:30px;height:50px;background:#22263a;border-radius:7px;transform:rotate(90deg)"><i style="position:absolute;left:4px;top:5px;right:4px;bottom:9px;background:#7cc4ff;border-radius:3px"></i></div>'
LAPTOP = ('<svg class="prop lap" width="190" height="150" style="left:6px;top:-420px;overflow:visible">'
          '<rect x="22" y="4" width="150" height="100" rx="8" fill="#22263a"/><rect x="31" y="13" width="132" height="80" rx="3" fill="#7cc4ff"/>'
          '<path d="M44 78l26-22 18 12 30-28 30 18" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
          '<path d="M10 104h174l-14 16H24z" fill="#a7afc4"/></svg>')
BOX = ('<div class="prop bx" style="left:44px;top:-386px;width:136px;height:108px;background:#c98f55;border-radius:6px">'
       '<i style="position:absolute;left:54px;top:0;width:28px;height:108px;background:#e8c08a"></i><i style="position:absolute;left:0;top:0;width:136px;height:16px;background:#b77d45;border-radius:6px 6px 0 0"></i></div>')

# arm angles (upperB, foreB, upperF, foreF); 0 = hanging, negative = forward (towards the text)
POSE = {'stand': (6, 0, -6, 0), 'wave': (6, 0, -122, -34), 'point': (8, 0, -88, -4), 'present': (10, 0, -50, -50),
        'think': (8, 0, -69, -154), 'celebrate': (128, 24, -136, -24), 'phone': (8, 0, -20, -80), 'laptop': (-24, -66, -30, -70),
        'explain': (-30, -40, -62, -30), 'walk': (6, 0, -6, 0), 'box': (-52, -38, -58, -32)}


def yoyo(sel, prop, a, b, period, t0, t1, ease='sine.inOut'):
    n = int((t1 - t0) / period)
    if n < 2: return ''
    if n % 2: n -= 1
    return f'tl.fromTo("{sel}",{{{prop}:{a}}},{{{prop}:{b},duration:{period:.2f},ease:"{ease}",yoyo:true,repeat:{n - 1},immediateRender:false}},{t0:.2f});\n'


def walk_cycle(k, t0, t1):
    """legs + arms swing while moving."""
    js = ''
    js += yoyo(f'#{k}lF', 'rotation', -24, 24, .3, t0, t1)
    js += yoyo(f'#{k}lB', 'rotation', 24, -24, .3, t0, t1)
    js += yoyo(f'#{k}uF', 'rotation', 22, -22, .3, t0, t1)
    js += yoyo(f'#{k}uB', 'rotation', -22, 22, .3, t0, t1)
    js += yoyo(f'#{k}bob', 'y', 0, -12, .15, t0, t1)
    for sel in ('lF', 'lB', 'uF', 'uB', 'fF', 'fB'):   # settle to standing
        js += f'tl.to("#{k}{sel}",{{rotation:0,duration:.15,ease:"power1.out"}},{t1:.2f});\n'
    return js


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(11.0, max(4.0, 2.6 + chars / 13)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    # per character state: x (None = off stage), facing (1 right / -1 left), arm pose
    st = {'w': {'x': None, 'face': 1, 'pose': POSE['stand'], 'prop': None}, 'm': {'x': None, 'face': 1, 'pose': POSE['stand'], 'prop': None}}
    for k in 'wm':
        js += f'gsap.set("#{k}x",{{x:-400}});gsap.set("#{k}flip",{{scaleX:1}});\n'
    default_action = ['wave', 'present', 'point', 'phone', 'explain', 'think', 'laptop', 'celebrate']
    default_icons = [['idea'], ['chat', 'check'], ['star'], ['phone', 'heart'], ['gear'], ['check', 'star', 'heart']]
    prev_char, prev_side, prev_bg = None, None, None
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        ck = (sc['char'] or (prev_char and {'w': 'woman', 'm': 'man'}[prev_char]) or 'woman')[0]
        side = sc['side'] or ('left' if prev_side is None else ('right' if prev_side == 'left' else 'left'))
        action = sc['action'] or default_action[si % len(default_action)]
        br = sc['broll']
        icons = [] if br else sc['icons'] if sc['icons'] is not None else default_icons[si % len(default_icons)]
        pal = PAL[si % len(PAL)]
        hx = HOME[side]
        face = 1 if side == 'left' else -1

        # ---- movement: outgoing character leaves, current walks to its spot
        W = 0.0
        if prev_char and prev_char != ck and st[prev_char]['x'] is not None:
            o = st[prev_char]
            ox = o['x']; out_x = -260 if ox < 540 else 1340
            of = -1 if out_x < 0 else 1
            js += f'tl.fromTo("#{prev_char}flip",{{scaleX:{o["face"]}}},{{scaleX:{of},duration:.15,immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{prev_char}x",{{x:{ox}}},{{x:{out_x},duration:1.0,ease:"none",immediateRender:false}},{s:.2f});\n'
            js += walk_pose_reset(prev_char, o, s)
            js += walk_cycle(prev_char, s + .05, s + 1.0)
            o['x'], o['face'], o['pose'] = None, of, (0, 0, 0, 0)
        c = st[ck]
        if c['x'] is None:   # enter from the outside edge of its side
            ex = -260 if side == 'left' else 1340
            c['face'] = 1 if side == 'left' else -1
            js += f'tl.set("#{ck}flip",{{scaleX:{c["face"]}}},{s:.2f});\n'
            c['x'] = ex
        if c['x'] != hx:
            W = 1.05
            mf = 1 if hx > c['x'] else -1
            js += walk_pose_reset(ck, c, s)
            if c['face'] != mf:
                js += f'tl.fromTo("#{ck}flip",{{scaleX:{c["face"]}}},{{scaleX:{mf},duration:.15,immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{ck}x",{{x:{c["x"]}}},{{x:{hx},duration:{W - .1:.2f},ease:"power1.inOut",immediateRender:false}},{s + .05:.2f});\n'
            js += walk_cycle(ck, s + .05, s + W)
            c['face'], c['x'], c['pose'] = mf, hx, (0, 0, 0, 0)
        if c['face'] != face:
            js += f'tl.fromTo("#{ck}flip",{{scaleX:{c["face"]}}},{{scaleX:{face},duration:.18,ease:"power2.out",immediateRender:false}},{s + W:.2f});\n'
            c['face'] = face
        ta = s + W + .05
        if bool(br) != c.get('small', False):   # shrink about the feet while a b-roll owns the other side
            a, b = (1, SMALL) if br else (SMALL, 1)
            js += f'tl.fromTo("#{ck}x",{{scale:{a},transformOrigin:"0 0"}},{{scale:{b},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{(s + .05 if si else 0):.2f});\n'
            c['small'] = bool(br)
        # ---- action pose
        pose = POSE[action]
        for q, sel in enumerate(('uB', 'fB', 'uF', 'fF')):
            js += f'tl.fromTo("#{ck}{sel}",{{rotation:{c["pose"][q]}}},{{rotation:{pose[q]},duration:.4,ease:"back.out(1.5)",immediateRender:false}},{ta:.2f});\n'
        c['pose'] = pose
        prop = {'phone': 'phone', 'laptop': 'lap', 'box': 'bx'}.get(action)
        for pr in ('phone', 'lap', 'bx'):
            sel = f'#{ck}phone' if pr == 'phone' else f'#{ck}flip .{pr}'
            on = pr == prop
            was = c['prop'] == pr
            if on != was:
                js += f'tl.fromTo("{sel}",{{opacity:{1 if was else 0},scale:{1 if was else .3}}},{{opacity:{1 if on else 0},scale:{1 if on else .3},duration:.3,ease:"back.out(2)",immediateRender:false}},{ta + .1:.2f});\n'
        c['prop'] = prop
        L0, L1 = ta + .5, s + d - .35
        if action == 'wave':
            js += yoyo(f'#{ck}fF', 'rotation', -34, 10, .3, L0, L1)
        elif action == 'point':
            js += yoyo(f'#{ck}uF', 'rotation', -88, -80, .45, L0, L1)
        elif action == 'present':
            js += yoyo(f'#{ck}fF', 'rotation', -50, -36, .6, L0, L1)
        elif action == 'think':
            js += yoyo(f'#{ck}h', 'rotation', 0, -6, .9, L0, L1)
        elif action == 'celebrate':
            js += yoyo(f'#{ck}bob', 'y', 0, -46, .28, L0, L1, 'power1.out')
            js += yoyo(f'#{ck}fF', 'rotation', -24, -50, .28, L0, L1)
        elif action == 'phone':
            js += f'tl.fromTo("#{ck}h",{{rotation:0}},{{rotation:10,duration:.4,ease:"power2.out",immediateRender:false}},{ta:.2f});\n'
            js += f'tl.to("#{ck}h",{{rotation:0,duration:.3}},{s + d - .4:.2f});\n'
            js += yoyo(f'#{ck}fF', 'rotation', -80, -74, .5, L0, L1)
        elif action == 'laptop':
            js += yoyo(f'#{ck}h', 'rotation', 4, 8, .8, L0, L1)
        elif action == 'explain':
            js += yoyo(f'#{ck}fF', 'rotation', -30, -60, .55, L0, L1)
            js += yoyo(f'#{ck}fB', 'rotation', -40, -18, .7, L0, L1)
        elif action == 'walk':
            js += walk_cycle(ck, L0 - .3, L1)
        elif action == 'box':
            js += yoyo(f'#{ck}bob', 'y', 0, -6, .4, L0, L1)
        if action == 'celebrate':
            js += f'tl.set("#{ck}o",{{opacity:1}},{ta:.2f});tl.set("#{ck}sm",{{opacity:0}},{ta:.2f});tl.set("#{ck}o",{{opacity:0}},{s + d:.2f});tl.set("#{ck}sm",{{opacity:1}},{s + d:.2f});\n'
        if action != 'walk':
            js += yoyo(f'#{ck}bob', 'y', 0, -5, 1.0, L0, L1) if action not in ('celebrate', 'box') else ''

        # ---- background flood from the character's spot
        bx = hx if prev_bg is None else prev_bg
        if si > 0:
            js += f'tl.fromTo("#{p}bg",{{clipPath:"circle(0px at {bx}px 640px)"}},{{clipPath:"circle(1500px at {bx}px 640px)",duration:.8,ease:"power2.inOut",immediateRender:false}},{s:.2f});\n'
        prev_bg = hx
        deco = (f'<div class="blob" style="left:{60 if side == "right" else 620}px;top:90px;width:420px;height:420px;background:{pal[2]}"></div>'
                f'<div class="blob" style="left:{hx - 260}px;top:300px;width:520px;height:520px;background:{pal[2]};opacity:.55"></div>'
                f'<div class="floor" style="background:{pal[1]}"></div>'
                + ''.join(f'<i class="dot" style="left:{x}px;top:{y}px"></i>' for x, y in ((70 + si * 37 % 200, 70), (990 - si * 53 % 160, 150), (520, 46 + si * 29 % 60))))
        body += f'<div class="clip" id="{p}bgc" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="bg" id="{p}bg" style="background:{pal[0]}">{deco}</div></div>\n'

        # ---- text in the free half
        tx0 = 60 if br else 560 if side == 'left' else 60
        TW, TT, TH, MX = (960, 36, 170, 76) if br else (TEXT_W, TEXT_T, TEXT_H, MAXPX)   # b-roll: compact title on top
        lines = sc['lines']
        best = None
        for px in range(MX, MINPX - 1, -2):
            rows = [wrap(l['text'], px, TW) for l in lines]
            if any(tw(w, px) > TW for l in lines for w in l['text'].split(' ')) and px > MINPX: continue
            h = sum(len(r) for r in rows) * px * 1.2 + (len(lines) - 1) * px * .25 + (70 if sc['label'] else 0)
            if all(len(r) <= 2 for r in rows) and h <= TH:
                best = (px, rows); break
        if best is None:
            px = MINPX
            rows = []
            for l in lines:
                r = wrap(l['text'], px, TW)
                if len(r) > 2: r = [r[0], ' '.join(r[1:])]
                rows.append([cut(x, TW, px) for x in r])
            best = (px, rows)
        px, rows = best
        lh = px * 1.2
        h = sum(len(r) for r in rows) * lh + (len(lines) - 1) * px * .25 + (70 if sc['label'] else 0)
        y = TT + (TH - h) / 2
        txt, tj = '', ''
        tt = ta + .1
        if sc['label']:
            txt += f'<div class="label" id="{p}lab" style="left:{tx0}px;top:{y:.0f}px;color:{pal[0]}">{html.escape(sc["label"])}</div>'
            tj += f'tl.fromTo("#{p}lab",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power3.out",immediateRender:false}},{tt:.2f});\n'
            y += 70; tt += .2
        else:
            txt += f'<div class="bar" id="{p}bar" style="left:{tx0}px;top:{y - 34:.0f}px"></div>'
            tj += f'tl.fromTo("#{p}bar",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power3.out",immediateRender:false}},{tt:.2f});\n'
        ri = 0
        dirx = 70 if side == 'left' else -70
        for j, (l, rr) in enumerate(zip(lines, rows)):
            joined = ' '.join(rr)
            hl = l['hl'] if l['hl'] and l['hl'].lower() in joined.lower() else None
            hk = joined.lower().find(hl.lower()) if hl else -1
            pos = 0
            for r in rr:
                words = r.split(' ')
                inner, run, run_id = '', [], None
                parts = []
                for wi, wd in enumerate(words):
                    a = joined.lower().find(wd.lower(), pos) if wd else pos
                    pos = a + len(wd)
                    on = hk >= 0 and a < hk + len(hl) and a + len(wd) > hk
                    parts.append((wd, on))
                # group consecutive highlighted words
                gi = 0
                while gi < len(parts):
                    if parts[gi][1]:
                        gj = gi
                        while gj + 1 < len(parts) and parts[gj + 1][1]: gj += 1
                        hid = f'{p}h{ri}_{gi}'
                        dark = DARK if l['hlc'].lower() in ('#ffd23f', '#ffffff', '#2ecc71', '#ff9f1c') else '#ffffff'
                        inner += (' ' if gi else '') + (f'<span class="hl" style="color:{dark}"><i id="{hid}" style="background:{l["hlc"]}"></i>'
                                                        f'{html.escape(" ".join(w for w, _ in parts[gi:gj + 1]))}</span>')
                        tj += f'tl.fromTo("#{hid}",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power3.out",immediateRender:false}},{tt + .12:.2f});\n'
                        gi = gj + 1
                    else:
                        inner += (' ' if gi else '') + html.escape(parts[gi][0]); gi += 1
                txt += (f'<div class="row" id="{p}r{ri}" style="left:{tx0}px;top:{y:.0f}px;height:{lh:.0f}px;line-height:{lh:.0f}px;'
                        f'font-size:{px}px;color:{l["color"]}">{inner}</div>')
                tj += f'tl.fromTo("#{p}r{ri}",{{x:{dirx},opacity:0}},{{x:0,opacity:1,duration:.45,ease:"power3.out",immediateRender:false}},{tt:.2f});\n'
                if si < N - 1:
                    tj += f'tl.to("#{p}r{ri}",{{x:{-dirx / 2:.0f},opacity:0,duration:.25,ease:"power2.in"}},{s + d - .35:.2f});\n'
                y += lh; ri += 1; tt += .12
            y += px * .25; tt += .08

        # ---- icons around the head (art half), mirrored with the side
        spots = [(410, 300), (245, 180), (88, 320)][:len(icons)]
        if len(icons) == 1: spots = [(400, 270)]
        ic = ''
        for q, (name, (ix, iy)) in enumerate(zip(icons, spots)):
            ix = ix if side == 'left' else 1080 - ix
            ic += f'<div class="badge" id="{p}i{q}" style="left:{ix - 75}px;top:{iy - 75}px"><i></i>{icon_svg(name)}</div>'
            tj += f'tl.fromTo("#{p}i{q}",{{scale:0,rotation:-25}},{{scale:1,rotation:0,duration:.5,ease:"back.out(2.2)",immediateRender:false}},{ta + .35 + q * .22:.2f});\n'
            tj += yoyo(f'#{p}i{q} svg', 'y', 0, -8, .9 + q * .15, ta + 1.0, s + d - .4)
            if si < N - 1:
                tj += f'tl.to("#{p}i{q}",{{scale:0,duration:.25,ease:"back.in(2)"}},{s + d - .35 + q * .04:.2f});\n'
        bh, bc, bjs = render_broll(br, si, s, d, THEME, (380 if side == 'left' else 40, 215, 660, 440))
        bcss = bcss or (bc and bc + BR_CSS)
        body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="3">{txt}{ic}{bh}</div>\n'
        js += tj + bjs
        if br and si < N - 1:
            js += f'tl.to("#br{si}_",{{opacity:0,duration:.25}},{s + d - .3:.2f});\n'
        prev_char, prev_side = ck, side
        start += d

    # blinks for both characters
    seed = 11
    for k in 'wm':
        t = 1.2 + (seed % 7) * .2
        while t < total - .3:
            js += f'tl.fromTo("#{k}e",{{scaleY:1}},{{scaleY:.1,duration:.07,ease:"none",yoyo:true,repeat:1,immediateRender:false}},{t:.2f});\n'
            seed = (seed * 1103515245 + 12345) % 2147483648
            t += 2.4 + (seed % 1000) / 650
    seen, sets = set(), ''
    for sel, frm in re.findall(r'tl\.fromTo\("(#s\d+[^"]*)",(\{[^{}]*\})', js):
        if sel not in seen:
            seen.add(sel); sets += f'tl.set("{sel}",{frm},0);'
    js = sets + '\n' + js
    return total, PAGE.format(total=total, bg0=PAL[0][0], body=body, cast=character('woman') + character('man'), js=js, bcss=bcss)


def walk_pose_reset(k, c, t):
    """bring arms back to hanging before a walk."""
    js = ''
    for q, sel in enumerate(('uB', 'fB', 'uF', 'fF')):
        js += f'tl.fromTo("#{k}{sel}",{{rotation:{c["pose"][q]}}},{{rotation:0,duration:.05,immediateRender:false}},{t:.2f});\n'
    if c.get('prop'):
        sel = f'#{k}phone' if c['prop'] == 'phone' else f'#{k}flip .{c["prop"]}'
        js += f'tl.fromTo("{sel}",{{opacity:1}},{{opacity:0,duration:.1,immediateRender:false}},{t:.2f});\n'
        c['prop'] = None
    return js


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800&display=swap" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:{bg0}}}
.bg{{position:absolute;inset:0;overflow:hidden}}
.blob{{position:absolute;border-radius:50%}}
.floor{{position:absolute;left:0;top:{floor}px;width:1080px;height:200px}}
.dot{{position:absolute;width:18px;height:18px;border-radius:50%;background:rgba(255,255,255,.35)}}
.who{{position:absolute;width:0;height:0}}
.who div,.who svg,.who i{{position:absolute}}
.shadow{{left:-100px;top:-12px;width:200px;height:24px;border-radius:50%;background:rgba(0,0,0,.16)}}
.shoe{{left:-4px;bottom:-8px;width:62px;height:24px;border-radius:14px 14px 6px 6px}}
.hand{{left:-4px;bottom:-14px;width:32px;height:32px;border-radius:50%}}
.eyes b{{position:absolute;top:0;width:11px;height:14px;border-radius:50%;background:#22263a}}
.omouth{{position:absolute;width:22px;height:18px;border-radius:50%;background:#5a2a22;opacity:0}}
.prop{{opacity:0}}
.scene{{position:absolute;inset:0}}
.row{{position:absolute;width:{textw}px;white-space:nowrap;font-family:"Poppins",sans-serif;font-weight:700;letter-spacing:-.01em}}
.hl{{position:relative;display:inline-block;z-index:0;padding:0 .14em}}
.hl i{{position:absolute;left:0;right:0;top:.12em;bottom:.04em;z-index:-1;border-radius:.16em;transform-origin:0 50%}}
.bar{{position:absolute;width:86px;height:12px;border-radius:6px;background:#ffd23f;transform-origin:0 50%}}
.label{{position:absolute;height:50px;line-height:50px;padding:0 22px;border-radius:25px;background:#fff;font-family:"Poppins",sans-serif;font-weight:800;font-size:28px;letter-spacing:.06em;transform-origin:0 50%;white-space:nowrap}}
.badge{{position:absolute;width:150px;height:150px}}
.badge i{{position:absolute;inset:0;border-radius:50%;background:#fff;box-shadow:0 10px 0 rgba(0,0,0,.14)}}
.badge svg{{position:absolute;left:27px;top:27px}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0" style="position:absolute;inset:0;background:{bg0}"></div>
{body}<div id="cast" class="clip" data-start="0" data-duration="{total}" data-track-index="2" style="position:absolute;inset:0">{cast}</div>
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{floor}', str(FLOOR)).replace('{textw}', str(TEXT_W + 40))


def main():
    ap = argparse.ArgumentParser(description='Style 25 flat-vector explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm25.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
