#!/usr/bin/env python3
"""Style 33: travel-map explainer (no footage, silent), 1:1 1080x1080.
A hand-drawn-looking illustrated map (sea, coastline, fields, trees, hills, a lake, waves) generated from a seed.
Each scene is one stop on a journey: a vehicle drives to the next pin while a dotted route draws itself behind it and
the camera pans along; the pin drops in with its place name, and a card at the bottom shows the lines. The last stop
ends with the camera pulling back to show the whole route. Nunito font, warm paper colours, compass in the corner.
Map (top) and card (bottom) are separate zones, so text never sits on the art.

Usage: python3 scripts/make_m33.py --content content.json [--out engine/m33.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m33.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"title": ..., "scenes": [...]} or a bare list of scenes.
Top level (optional, only with the {"scenes": ...} form):
  title     small map title in a ribbon, top-left, e.g. "Perjalanan Petrol"            optional; none if left out
  seed      a whole number to get a different map layout                               optional; default 7
Each scene (one stop):
  lines     1-6 short lines shown on the card                                           required
  seconds   stop length, 2-15                                                           optional; default from text amount
  place     the name on the pin, e.g. "Telaga minyak"                                   optional; default "Hentian 1", "Hentian 2"...
  pin       icon in the pin: home | shop | factory | oil | ship | farm | tree | flag | star | money | school | food |
            fuel | question | heart | mountain                                         optional; default rotates
  vehicle   what travels TO this stop: car | truck | ship | plane | bike | walk | train   optional; default car
            (the first stop has no travel; its vehicle is the one shown waiting there)
  badge     a short sticker on the card, e.g. "+20 sen", "3 hari", "2,000 km"            optional
  broll     an animated cutaway on the card, in the map's own look (paper card, ink outlines, the map's drop pins
            and red dotted route): the card grows to the lower half, the lines (1-2) become a compact title on it,
            and the map with this stop's pin stays visible above. It follows the card in, after the travel.
            +2.4 s on the default stop length.                                           optional
            {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
            {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
            {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
            (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
A line is a string, or an object:
  text             the words                                                            required
  color            ink | red | blue | orange | green | purple | grey | white | "#rrggbb"   default ink (dark navy)
  highlight        a word/phrase inside text, marked with a highlighter stroke behind it
  highlight_color  colour of that stroke                                                default yellow
Example:
  {"title": "Dari telaga ke tangki",
   "scenes": [
    {"lines": ["Minyak mentah", "digali di laut"], "place": "Pelantar minyak", "pin": "oil", "vehicle": "ship"},
    {"lines": ["Ditapis jadi", {"text": "petrol", "highlight": "petrol"}], "place": "Kilang", "pin": "factory", "vehicle": "ship", "badge": "+3 hari"},
    {"lines": ["Sampai ke stesen"], "place": "Stesen minyak", "pin": "fuel", "vehicle": "truck"}]}
A scene with only "lines" still gets a pin icon (rotating), a place name and a car.
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the card;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'ink': '#1f2a44', 'black': '#1f2a44', 'red': '#e2553f', 'blue': '#2b7de9', 'orange': '#f08a1c', 'green': '#2fa36b',
          'purple': '#8e5bd8', 'grey': '#7a8194', 'gray': '#7a8194', 'white': '#ffffff', 'yellow': '#ffd84a'}
INK = '#1f2a44'
PINS = ['home', 'shop', 'factory', 'oil', 'ship', 'farm', 'tree', 'flag', 'star', 'money', 'school', 'food', 'fuel', 'question', 'heart', 'mountain']
DEFAULT_PINS = ['flag', 'home', 'shop', 'farm', 'factory', 'star', 'tree', 'money']
VEHICLES = ['car', 'truck', 'ship', 'plane', 'bike', 'walk', 'train']
PIN_COLORS = ['#e2553f', '#2b7de9', '#f2a516', '#2fa36b', '#8e5bd8', '#e5539b']
BR_CH = 560   # card height on a b-roll stop: compact title + cutaway

# Nunito advance widths at 100px, chars 32..126, weight 800 (lines) and 900 (labels), measured in Chromium
_C = ''.join(chr(i) for i in range(32, 127))
_T8 = ('28 26 48 60 60 95 75 26 38 38 45 60 26 44 26 33 60 60 60 60 60 60 60 60 60 60 26 26 60 60 60 47 95 75 69 68 77 61 57 74 78 30 '
       '37 69 57 88 75 80 66 80 70 64 63 74 73 112 68 63 61 38 33 38 60 50 39 56 61 48 61 55 38 61 60 27 27 56 33 89 60 59 61 61 41 49 '
       '40 59 53 86 56 53 48 41 30 41 60')
_T9 = ('29 27 52 60 60 96 77 27 41 41 46 60 27 45 27 35 60 60 60 60 60 60 60 60 60 60 27 27 60 60 60 48 95 76 70 69 79 61 58 75 79 31 '
       '39 71 58 88 76 81 68 81 71 65 64 75 74 113 70 64 62 40 35 40 60 50 40 57 62 48 62 56 40 63 61 28 29 58 35 90 61 60 62 62 43 50 '
       '43 60 54 87 57 54 49 44 32 44 60')
W8, W9 = dict(zip(_C, map(int, _T8.split()))), dict(zip(_C, map(int, _T9.split())))
THEME = dict(font='"Nunito",sans-serif', ink=INK, accent='#e2553f', accent2='#2b7de9', warm='#f2a516', gold='#ffd84a',
             ok='#2fa36b', card='#ffffff', card_line=INK, line='#e6cf93', muted=INK, paper='#f5ebc8', paper_dot='#e6cf93',
             paper_line=INK, wave='#8fd0df', shadow='0 6px 0 rgba(31,42,68,.25)', drop='drop-shadow(0 6px 0 rgba(31,42,68,.25))',
             radius=.2, stroke=1.2, label_weight=900, year_weight=900, tracking='0', measure=lambda t, px, wt: width(t, px, W9))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, tab=W8):
    return sum(tab.get(c, 62) for c in text) * px / 100 * 1.04


def fit(text, maxw, best, minimum, tab=W8):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, tab), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, tab) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'black'))} or a hex like #e2553f")


def choice(v, where, options, field):
    if v is None: return None
    s = str(v).strip().lower()
    if s not in options: die(f'{where}: "{field}" must be one of {", ".join(options)} (got "{v}")')
    return s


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
    seed = top.get('seed', 7)
    if isinstance(seed, bool) or not isinstance(seed, int): die('"seed" must be a whole number')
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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['yellow']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'broll': broll,
                    'place': short(sc.get('place'), f'{w} "place"', 28) or f'Hentian {i}',
                    'pin': choice(sc.get('pin'), w, PINS, 'pin') or DEFAULT_PINS[(i - 1) % len(DEFAULT_PINS)],
                    'veh': choice(sc.get('vehicle'), w, VEHICLES, 'vehicle') or 'car',
                    'badge': short(sc.get('badge'), f'{w} "badge"', 12)})
    return short(top.get('title'), '"title"', 34), seed, out


class Rng:
    def __init__(self, seed): self.s = (seed * 2654435761 + 1) & 0x7fffffff
    def __call__(self):
        self.s = (self.s * 1103515245 + 12345) & 0x7fffffff
        return self.s / 0x7fffffff
    def rng(self, a, b): return a + (b - a) * self()


# ---------------------------------------------------------------- icons (40x40, drawn in the pin colour)
def icon(name, c):
    S = f'fill="none" stroke="{c}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"'
    F = f'fill="{c}"'
    return {
        'home': f'<path d="M7 19 L20 8 L33 19 M11 16 V32 H29 V16" {S}/><rect x="17" y="23" width="6" height="9" {F}/>',
        'shop': f'<path d="M7 15 L10 8 H30 L33 15 Z" {F}/><path d="M9 15 V32 H31 V15" {S}/><rect x="16" y="22" width="8" height="10" {F}/>',
        'factory': f'<path d="M6 32 V18 L14 23 V18 L22 23 V12 H28 V32 Z" {F}/><rect x="29" y="6" width="5" height="26" {F}/>',
        'oil': f'<path d="M20 6 C20 6 10 18 10 24 C10 30 14.5 34 20 34 C25.5 34 30 30 30 24 C30 18 20 6 20 6 Z" {F}/><path d="M15 25 Q15 29 19 30" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>',
        'ship': f'<path d="M5 24 H35 L30 32 H10 Z" {F}/><path d="M12 24 V16 H26 V24 M17 16 V10 H22 V16" {S}/>',
        'farm': f'<path d="M6 32 Q20 20 34 32" {S}/><path d="M20 30 V12 M20 18 Q13 16 12 10 Q19 11 20 18 M20 15 Q27 13 28 7 Q21 8 20 15" {S}/>',
        'tree': f'<circle cx="20" cy="15" r="10" {F}/><rect x="18" y="22" width="4" height="12" {F}/>',
        'flag': f'<path d="M11 34 V6" {S}/><path d="M12 7 H31 L26 13 L31 19 H12 Z" {F}/>',
        'star': f'<path d="M20 5 L24.4 14.6 L35 15.6 L27 22.6 L29.4 33 L20 27.6 L10.6 33 L13 22.6 L5 15.6 L15.6 14.6 Z" {F}/>',
        'money': f'<rect x="5" y="11" width="30" height="18" rx="3" {S}/><circle cx="20" cy="20" r="4.5" {F}/>',
        'school': f'<path d="M4 15 L20 8 L36 15 L20 22 Z" {F}/><path d="M10 18 V26 Q20 32 30 26 V18 M34 16 V26" {S}/>',
        'food': f'<path d="M6 20 H34 Q33 32 20 32 Q7 32 6 20 Z" {F}/><path d="M14 15 Q12 11 14 7 M20 15 Q18 11 20 7 M26 15 Q24 11 26 7" {S}/>',
        'fuel': f'<rect x="8" y="7" width="16" height="26" rx="2" {F}/><rect x="11" y="10" width="10" height="7" fill="#fff"/><path d="M24 14 H28 L31 18 V28 Q31 31 28 31" {S}/>',
        'question': f'<path d="M13 14 Q13 7 20 7 Q27 7 27 13 Q27 18 20 20 V24" {S}/><circle cx="20" cy="31" r="2.6" {F}/>',
        'heart': f'<path d="M20 33 C9 25 5 19 6 14 C7 9 14 6 20 12 C26 6 33 9 34 14 C35 19 31 25 20 33 Z" {F}/>',
        'mountain': f'<path d="M3 33 L15 12 L22 23 L27 16 L37 33 Z" {F}/><path d="M12 17 L15 12 L18 17 Z" fill="#fff"/>',
    }[name]


# ---------------------------------------------------------------- vehicles (side view facing right, 120x80)
def vehicle(name):
    S = f'stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"'
    wheel = lambda x, y=64, r=10: f'<circle cx="{x}" cy="{y}" r="{r}" fill="#333" {S}/><circle cx="{x}" cy="{y}" r="{r * .38:.1f}" fill="#ddd"/>'
    return {
        'car': f'<path d="M14 60 V46 Q14 40 22 39 L36 38 L48 24 H80 L96 38 L106 41 Q112 43 112 50 V60 Z" fill="#e2553f" {S}/>'
               f'<path d="M50 28 H64 V38 H41 Z M68 28 H78 L90 38 H68 Z" fill="#cfefff" {S}/>' + wheel(36) + wheel(92),
        'truck': f'<rect x="6" y="18" width="70" height="42" rx="4" fill="#f2a516" {S}/><path d="M76 30 H96 L112 44 V60 H76 Z" fill="#2b7de9" {S}/>'
                 f'<path d="M82 35 H94 L104 44 H82 Z" fill="#cfefff" {S}/>' + wheel(26) + wheel(56) + wheel(96),
        'ship': f'<path d="M6 46 H114 L100 66 H18 Z" fill="#e2553f" {S}/><rect x="30" y="28" width="52" height="18" fill="#fff" {S}/>'
                f'<rect x="58" y="12" width="12" height="16" fill="#1f2a44"/><path d="M0 72 Q15 66 30 72 T60 72 T90 72 T120 72" fill="none" stroke="#fff" stroke-width="4"/>',
        'plane': f'<path d="M8 40 Q8 32 24 32 H96 Q114 34 116 40 Q114 46 96 48 H24 Q8 48 8 40 Z" fill="#f4f6fb" {S}/>'
                 f'<path d="M52 36 L36 8 H48 L74 36 Z M52 44 L36 72 H48 L74 44 Z M14 34 L6 18 H16 L28 32 Z" fill="#2b7de9" {S}/>'
                 f'<path d="M96 36 H106 L110 40 H96 Z" fill="#cfefff"/>',
        'bike': f'<circle cx="28" cy="58" r="16" fill="none" {S}/><circle cx="92" cy="58" r="16" fill="none" {S}/>'
                f'<path d="M28 58 L48 34 H80 L92 58 M48 34 L60 58 H28 M80 34 L76 24 H86 M48 34 L44 26 H36" fill="none" stroke="#2fa36b" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
                f'<circle cx="60" cy="58" r="4" fill="{INK}"/>',
        'walk': f'<circle cx="60" cy="14" r="10" fill="#f2c19a" {S}/><path d="M60 26 V50" stroke="#8e5bd8" stroke-width="14" stroke-linecap="round"/>'
                f'<path d="M58 50 L46 74 M62 50 L74 74" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
                f'<path d="M58 32 L44 46 M62 32 L76 44" stroke="#8e5bd8" stroke-width="7" stroke-linecap="round"/><rect x="66" y="30" width="18" height="22" rx="4" fill="#f2a516" {S}/>',
        'train': f'<rect x="6" y="20" width="84" height="40" rx="10" fill="#2fa36b" {S}/><path d="M90 26 H104 Q114 30 114 46 V60 H90 Z" fill="#2fa36b" {S}/>'
                 f'<rect x="16" y="28" width="16" height="14" rx="3" fill="#cfefff" {S}/><rect x="40" y="28" width="16" height="14" rx="3" fill="#cfefff" {S}/>'
                 f'<rect x="64" y="28" width="16" height="14" rx="3" fill="#cfefff" {S}/>' + wheel(24, 64, 8) + wheel(50, 64, 8) + wheel(76, 64, 8) + wheel(102, 64, 8),
    }[name]


# ---------------------------------------------------------------- map generation
def bez(a, c, b, t):
    return ((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])


def make_map(n, seed):
    r = Rng(seed)
    pins, x, y = [], 0.0, 0.0
    for i in range(n):
        if i:
            ang = r.rng(-0.9, 0.9) if abs(y) < 420 else (-0.8 if y > 0 else 0.8) + r.rng(-0.3, 0.3)
            x += 560 * math.cos(ang); y += 560 * math.sin(ang)
        pins.append((x, y))
    legs = []   # each leg: list of sample points from pin i-1 to pin i
    for i in range(1, n):
        a, b = pins[i - 1], pins[i]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        bend = r.rng(0.18, 0.32) * (1 if i % 2 else -1)
        c = (mx - dy * bend, my + dx * bend)
        m = max(8, int(L * 1.15 / 26))
        legs.append([bez(a, c, b, t / m) for t in range(m + 1)])
    route = [p for leg in legs for p in leg] or pins[:]
    xs, ys = [p[0] for p in pins], [p[1] for p in pins]
    minx, maxx, miny, maxy = min(xs) - 900, max(xs) + 900, min(ys) - 900, max(ys) + 900
    OX, OY = -minx, -miny            # shift so world coords are positive
    WW, WH = maxx - minx, maxy - miny
    sh = lambda p: (p[0] + OX, p[1] + OY)
    pins = [sh(p) for p in pins]; legs = [[sh(p) for p in leg] for leg in legs]; route = [sh(p) for p in route]
    # land = union of circles along the route
    blobs = []
    for k, p in enumerate(route[::5] + pins):
        blobs.append((p[0] + r.rng(-60, 60), p[1] + r.rng(-60, 60), r.rng(300, 400)))
    for _ in range(3):   # small islands
        blobs.append((r.rng(200, WW - 200), r.rng(200, WH - 200), r.rng(90, 150)))
    near = lambda q, d: any(math.hypot(q[0] - p[0], q[1] - p[1]) < d for p in route + pins)
    onland = lambda q, m=40: any(math.hypot(q[0] - b[0], q[1] - b[1]) < b[2] - m for b in blobs)
    svg = [f'<rect width="{WW:.0f}" height="{WH:.0f}" fill="#8fd0df"/>']
    # sea texture: little waves
    for _ in range(int(WW * WH / 90000)):
        q = (r.rng(0, WW), r.rng(0, WH))
        if not onland(q, -80):
            svg.append(f'<path d="M{q[0]:.0f} {q[1]:.0f} q12 -10 24 0 q12 10 24 0" fill="none" stroke="#e8f7fb" stroke-width="5" stroke-linecap="round" opacity=".8"/>')
    for col, add in (('#b6e3ea', 70), ('#e6cf93', 18), ('#f5ebc8', 0)):
        svg.append(f'<g fill="{col}">' + ''.join(f'<circle cx="{b[0]:.0f}" cy="{b[1]:.0f}" r="{b[2] + add:.0f}"/>' for b in blobs) + '</g>')
    # fields
    for _ in range(len(blobs) // 2):
        q = (r.rng(0, WW), r.rng(0, WH))
        if onland(q, 160):
            svg.append(f'<ellipse cx="{q[0]:.0f}" cy="{q[1]:.0f}" rx="{r.rng(90, 170):.0f}" ry="{r.rng(60, 110):.0f}" fill="#cfe3a2" transform="rotate({r.rng(-30, 30):.0f} {q[0]:.0f} {q[1]:.0f})"/>')
    # a lake
    for _ in range(40):
        q = (r.rng(0, WW), r.rng(0, WH))
        if onland(q, 200) and not near(q, 230):
            svg.append(f'<ellipse cx="{q[0]:.0f}" cy="{q[1]:.0f}" rx="110" ry="64" fill="#8fd0df" stroke="#b6e3ea" stroke-width="12"/>')
            break
    # hills and trees, kept off the route and the pins
    deco = []
    for _ in range(int(WW * WH / 14000)):
        q = (r.rng(0, WW), r.rng(0, WH))
        if onland(q, 60) and not near(q, 110): deco.append(q)
    deco.sort(key=lambda q: q[1])
    for k, q in enumerate(deco):
        x0, y0 = q
        if k % 7 == 0:
            s = r.rng(.8, 1.3)
            svg.append(f'<path d="M{x0 - 60 * s:.0f} {y0:.0f} L{x0:.0f} {y0 - 80 * s:.0f} L{x0 + 60 * s:.0f} {y0:.0f} Z" fill="#c9a77c" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
                       f'<path d="M{x0 - 19 * s:.0f} {y0 - 55 * s:.0f} L{x0:.0f} {y0 - 80 * s:.0f} L{x0 + 19 * s:.0f} {y0 - 55 * s:.0f} Q{x0:.0f} {y0 - 48 * s:.0f} {x0 - 19 * s:.0f} {y0 - 55 * s:.0f} Z" fill="#fff" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>')
        elif k % 7 == 3:
            svg.append(f'<path d="M{x0:.0f} {y0 - 44:.0f} L{x0 + 18:.0f} {y0 - 6:.0f} H{x0 - 18:.0f} Z" fill="#3f8f55" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
                       f'<rect x="{x0 - 3:.0f}" y="{y0 - 6:.0f}" width="6" height="10" fill="#8a5a3a"/>')
        else:
            g = '#5fae5c' if k % 2 else '#78bf62'
            svg.append(f'<rect x="{x0 - 3:.0f}" y="{y0 - 12:.0f}" width="6" height="16" fill="#8a5a3a"/>'
                       f'<circle cx="{x0:.0f}" cy="{y0 - 22:.0f}" r="17" fill="{g}" stroke="{INK}" stroke-width="3"/>')
    return pins, legs, WW, WH, '\n'.join(svg)


# ---------------------------------------------------------------- page building
def card_h(n): return {1: 230, 2: 240, 3: 290, 4: 320, 5: 350, 6: 370}[n]
def scene_ch(sc): return BR_CH if sc['broll'] else card_h(len(sc['lines']))


def build(title, seed, scenes):
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + len(sc['place'])
        sc['dur'] = sc['seconds'] or round(round(min(10.0, max(3.5, 2.6 + chars / 15)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    N = len(scenes)
    pins, legs, WW, WH, mapsvg = make_map(N, seed)

    first, js = {}, []

    def ft(sel, frm, to, at):
        if sel not in first: first[sel] = frm
        js.append(f'tl.fromTo("{sel}",{frm},{{{to},immediateRender:false}},{at:.2f});')

    def cam(px, py, ch, k=1.0):
        sy = (1080 - ch - 40) / 2 + 20
        return 540 - px * k, sy - py * k

    world = ''
    # route dots
    for li, leg in enumerate(legs):
        for di, p in enumerate(leg[1:-1]):
            world += f'<i class="dot" id="d{li}_{di}" style="left:{p[0] - 7:.0f}px;top:{p[1] - 7:.0f}px"></i>'
    # pins
    for i, (sc, p) in enumerate(zip(scenes, pins)):
        c = PIN_COLORS[i % len(PIN_COLORS)]
        lt, lpx = fit(sc['place'], 380, 40, 24, W9)
        lw = width(lt, lpx, W9) + 44
        flip = i % 2 == 1 and False
        world += (f'<div class="pin" id="p{i}" style="left:{p[0] - 62:.0f}px;top:{p[1] - 158:.0f}px">'
                  f'<i class="ring" id="p{i}r"></i>'
                  f'<svg viewBox="0 0 100 130" class="drop"><path d="M50 126 C50 126 10 78 10 50 A40 40 0 1 1 90 50 C90 78 50 126 50 126 Z" fill="{c}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
                  f'<circle cx="50" cy="50" r="29" fill="#fff" stroke="{INK}" stroke-width="3"/><g transform="translate(30 30)">{icon(sc["pin"], c)}</g></svg>'
                  f'<div class="tag" id="p{i}t" style="font-size:{lpx}px;width:{lw:.0f}px;border-color:{c}">{html.escape(lt)}</div></div>')
    # vehicles: one element per scene, shown only during its own leg (and the first while waiting)
    for i, sc in enumerate(scenes):
        world += f'<div class="veh" id="v{i}"><div class="vin" id="v{i}i"><svg viewBox="0 0 120 80">{vehicle(sc["veh"])}</svg></div></div>'

    body, start, bcss = '', 0.0, ''
    for i, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        n = len(sc['lines']); ch = scene_ch(sc); br = sc['broll']
        tr = 0.0 if i == 0 else round(min(2.0, max(1.0, d * .38)), 2)
        # ---- travel
        vx, vy = pins[i]
        if i == 0:
            cx, cy = cam(vx, vy, ch)
            ft('#world', f'{{x:{cx:.0f},y:{cy:.0f},scale:1.35,transformOrigin:"{vx:.0f}px {vy:.0f}px"}}', f'x:{cx:.0f},y:{cy:.0f},scale:1,transformOrigin:"{vx:.0f}px {vy:.0f}px",duration:1.4,ease:"power2.out"', s)
            ft('#v0', f'{{x:{vx - 75 - 100:.0f},y:{vy - 92:.0f},opacity:0}}', f'x:{vx - 75 - 100:.0f},y:{vy - 92:.0f},opacity:1,duration:.4,ease:"none"', s + .3)
            ft('#v0', '{opacity:1}', 'opacity:0,duration:.3,ease:"none"', s + d - .3 if N > 1 else s + d)
        else:
            leg = legs[i - 1]
            px0, py0 = pins[i - 1]
            ch0 = scene_ch(scenes[i - 1])
            a, b = cam(px0, py0, ch0), cam(vx, vy, ch)
            ft('#world', f'{{x:{a[0]:.0f},y:{a[1]:.0f},scale:1}}', f'x:{b[0]:.0f},y:{b[1]:.0f},scale:1,duration:{tr},ease:"power1.inOut"', s)
            m = len(leg) - 1
            kf, step = [], max(1, m // 10)
            idxs = list(range(0, m + 1, step))
            if idxs[-1] != m: idxs.append(m)
            for k in range(1, len(idxs)):
                p0, p1 = leg[idxs[k - 1]], leg[idxs[k]]
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                rot = max(-25, min(25, math.degrees(math.atan(dy / dx)))) if abs(dx) > 1e-3 else 0
                kf.append(f'{{x:{p1[0] - 75:.0f},y:{p1[1] - 92:.0f},rotation:{rot:.0f},scaleX:{1 if dx >= 0 else -1},duration:{tr * (idxs[k] - idxs[k - 1]) / m:.3f},ease:"none"}}')
            p0, p1 = leg[0], leg[min(step, m)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            r0 = max(-25, min(25, math.degrees(math.atan(dy / dx)))) if abs(dx) > 1e-3 else 0
            sel = f'#v{i}'
            first[sel] = f'{{x:{p0[0] - 75:.0f},y:{p0[1] - 92:.0f},rotation:{r0:.0f},scaleX:{1 if dx >= 0 else -1},opacity:0}}'
            js.append(f'tl.set("{sel}",{{x:{p0[0] - 75:.0f},y:{p0[1] - 92:.0f},rotation:{r0:.0f},scaleX:{1 if dx >= 0 else -1},opacity:1}},{s:.2f});')
            js.append(f'tl.to("{sel}",{{keyframes:[{",".join(kf)}]}},{s:.2f});')
            # park beside the pin, facing travel direction, then fade before the next leg
            js.append(f'tl.to("{sel}",{{x:{vx - 75 - 100 * (1 if dx >= 0 else -1):.0f},rotation:0,duration:.35,ease:"power2.out"}},{s + tr:.2f});')
            if i < N - 1: ft(sel, '{opacity:1}', 'opacity:0,duration:.3,ease:"none"', s + d - .3)
            ft(f'#v{i}i', '{y:0}', f'y:-5,duration:.12,yoyo:true,repeat:{int(tr / .12) | 1},ease:"sine.inOut"', s)
            for di in range(len(leg) - 2):
                ft(f'#d{i - 1}_{di}', '{scale:0,opacity:0}', 'scale:1,opacity:1,duration:.15,ease:"back.out(3)"', s + tr * (di + 1) / m)
        # ---- arrival: pin drops, ring ripples, tag slides out
        ta = s + tr + (.15 if i else .45)
        ft(f'#p{i}', '{y:-160,opacity:0}', 'y:0,opacity:1,duration:.5,ease:"bounce.out"', ta)
        ft(f'#p{i}r', '{scale:0,opacity:.9}', 'scale:2.6,opacity:0,duration:.9,ease:"power2.out"', ta + .45)
        ft(f'#p{i}t', '{scaleX:0,opacity:0}', 'scaleX:1,opacity:1,duration:.35,ease:"back.out(1.8)"', ta + .5)
        # ---- card
        bt = sc['badge']
        tw = 900 if not bt else 760
        best = {1: 84, 2: 74, 3: 62, 4: 54, 5: 48, 6: 42}[n]
        best = min(best, int(((150 if br else ch) - 90) / (n * 1.18)))
        for l in sc['lines']: l['text'], l['px'] = fit(l['text'], tw, best, 28)
        common = min(l['px'] for l in sc['lines'])
        lh = ''
        for j, l in enumerate(sc['lines']):
            t, hl, lpx = l['text'], l['hl'], min(l['px'], int(common * 1.5))   # near-uniform: max 1.5x the smallest
            k = t.find(hl) if hl else -1
            inner = html.escape(t) if k < 0 else (html.escape(t[:k]) + f'<span class="hl" style="--h:{l["hlc"]}">' + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):]))
            lh += f'<div class="ln" id="c{i}l{j}" style="font-size:{lpx}px;color:{l["color"]}">{inner}</div>'
        c = PIN_COLORS[i % len(PIN_COLORS)]
        badge = ''
        if bt:
            bt2, bpx = fit(bt, 150, 46, 22, W9)
            badge = f'<div class="badge" id="c{i}b" style="top:{1080 - ch - 40 - 64}px"><span style="font-size:{bpx}px">{html.escape(bt2)}</span></div>'
        tc = s + tr + .55
        bh = ''
        if br:   # cutaway follows the card in: its items start after the travel
            t0 = tc - s + .5; t1 = max(t0 + .3 * (len(br['pts']) - 1), .72 * d)
            br['times'] = [t0 + (t1 - t0) * q / (len(br['pts']) - 1) for q in range(len(br['pts']))]
            bh, bc, bjs = render_broll(br, i, s, d, THEME, (40, 130, 920, 400))
            bcss = bcss or bc
            js.append(bjs)
        body += (f'<div class="clip scene" id="sc{i}" data-start="{s}" data-duration="{d}" data-track-index="{i + 1}">'
                 f'<div class="card" id="c{i}" style="top:{1080 - ch - 40}px;height:{ch}px"><div class="num" style="background:{c}">{i + 1}</div>'
                 f'<div class="lines" style="width:{tw}px' + (';position:absolute;top:22px;height:110px;display:flex;flex-direction:column;justify-content:center' if br else '')
                 + f'">{lh}</div>{bh}</div>{badge}</div>\n')
        ft(f'#c{i}', f'{{y:{BR_CH + 60 if br else 420}}}', 'y:0,duration:.45,ease:"power3.out"', tc)
        for j in range(n):
            ft(f'#c{i}l{j}', '{y:26,opacity:0}', 'y:0,opacity:1,duration:.35,ease:"power2.out"', tc + .25 + .12 * j)
        if bt:
            ft(f'#c{i}b', '{scale:0,rotation:-40}', 'scale:1,rotation:-8,duration:.45,ease:"back.out(2.4)"', tc + .5 + .12 * n)
        if i < N - 1:
            ft(f'#c{i}', '{opacity:1}', 'opacity:0,y:30,duration:.25,ease:"power1.in"', s + d - .27)
        # ---- finale: pull back to show the whole journey
        if i == N - 1 and N >= 3 and d >= 4:
            xs, ys = [p[0] for p in pins], [p[1] for p in pins]
            x0, x1, y0, y1 = min(xs) - 120, max(xs) + 420, min(ys) - 200, max(ys) + 60   # pins + their name tags
            avail = 1080 - ch - 40 - 150
            k = min(1.0, 1000 / (x1 - x0), avail / (y1 - y0))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 60
            fx, fy = 540 - mx * k, 150 + avail / 2 - my * k
            b = cam(vx, vy, ch)
            ft('#world', f'{{x:{b[0]:.0f},y:{b[1]:.0f},scale:1,transformOrigin:"0px 0px"}}', f'x:{fx:.0f},y:{fy:.0f},scale:{k:.3f},transformOrigin:"0px 0px",duration:1.6,ease:"power2.inOut"', s + d - 2.0)
        start += d
    # first scene's world tween used a pin-centred origin; later ones use 0 0 (the cam() math assumes it)
    js = [j.replace('scale:1,duration', 'scale:1,transformOrigin:"0px 0px",duration') if j.startswith('tl.fromTo("#world",{x') and 'scale:1.35' not in j else j for j in js]
    sets = ''.join(f'gsap.set("{k}",{v});tl.set("{k}",{v},0);' for k, v in first.items())
    ttl = ''
    if title:
        tt, tpx = fit(title, 560, 40, 24, W9)
        ttl = f'<div class="ttl" style="font-size:{tpx}px">{html.escape(tt)}</div>'
    return total, PAGE.format(total=total, WW=f'{WW:.0f}', WH=f'{WH:.0f}', mapsvg=mapsvg, world=world, body=body, ttl=ttl,
                              js=sets + '\n' + '\n'.join(js), bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#8fd0df;font-family:"Nunito",sans-serif}}
#world{{position:absolute;left:0;top:0;width:{WW}px;height:{WH}px;transform-origin:0 0}}
#world>svg{{position:absolute;left:0;top:0;width:{WW}px;height:{WH}px}}
.dot{{position:absolute;width:14px;height:14px;border-radius:50%;background:#e2553f;border:3px solid #fff;box-shadow:0 2px 0 rgba(31,42,68,.35)}}
.pin{{position:absolute;width:124px;height:161px}}
.drop{{position:absolute;inset:0;width:124px;height:161px;filter:drop-shadow(0 6px 0 rgba(31,42,68,.25))}}
.ring{{position:absolute;left:30px;top:142px;width:64px;height:26px;border-radius:50%;border:5px solid #1f2a44}}
.tag{{position:absolute;left:120px;top:22px;height:1.9em;line-height:1.75em;background:#fff;border:4px solid;border-radius:999px;font-weight:900;
  color:#1f2a44;text-align:center;white-space:nowrap;transform-origin:0 50%;box-shadow:0 5px 0 rgba(31,42,68,.2)}}
.veh{{position:absolute;left:0;top:0;width:150px;height:100px}}
.vin,.vin svg{{width:150px;height:100px;display:block;overflow:visible}}
.vin{{filter:drop-shadow(0 6px 0 rgba(31,42,68,.25))}}
#paper{{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at center,transparent 55%,rgba(120,80,30,.28) 100%)}}
#compass{{position:absolute;right:34px;top:30px;width:130px;height:130px}}
.ttl{{position:absolute;left:34px;top:40px;background:#fffaf0;color:#1f2a44;font-weight:900;padding:.3em .9em .32em;border:4px solid #1f2a44;
  border-radius:14px;box-shadow:6px 6px 0 #1f2a44;white-space:nowrap}}
.scene{{position:absolute;inset:0}}
.card{{position:absolute;left:40px;width:1000px;background:#fffaf0;border:5px solid #1f2a44;border-radius:30px;box-shadow:0 10px 0 #1f2a44;
  display:flex;align-items:center;justify-content:center}}
.num{{position:absolute;left:-14px;top:-30px;width:68px;height:68px;border-radius:50%;border:5px solid #1f2a44;color:#fff;font-weight:900;
  font-size:38px;line-height:58px;text-align:center}}
.lines{{text-align:center}}
.ln{{font-weight:800;line-height:1.18;white-space:nowrap}}
.hl{{background:linear-gradient(transparent 52%,var(--h) 52%,var(--h) 92%,transparent 92%);padding:0 .08em}}
.badge{{position:absolute;right:30px;width:180px;height:128px;background:#ffd84a;border:5px solid #1f2a44;border-radius:50%;
  display:flex;align-items:center;justify-content:center;box-shadow:5px 6px 0 #1f2a44}}
.badge span{{font-weight:900;color:#1f2a44;white-space:nowrap}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="world"><svg viewBox="0 0 {WW} {WH}">{mapsvg}</svg>{world}</div>
<div id="paper"></div>
<svg id="compass" viewBox="0 0 130 130"><circle cx="65" cy="65" r="56" fill="#fffaf0" stroke="#1f2a44" stroke-width="5"/>
<g id="needle"><path d="M65 18 L77 65 L65 112 L53 65 Z" fill="#fffaf0" stroke="#1f2a44" stroke-width="4" stroke-linejoin="round"/>
<path d="M65 18 L77 65 H53 Z" fill="#e2553f" stroke="#1f2a44" stroke-width="4" stroke-linejoin="round"/></g>
<circle cx="65" cy="65" r="6" fill="#1f2a44"/><text x="65" y="14" text-anchor="middle" font-family="Nunito" font-weight="900" font-size="15" fill="#1f2a44">U</text></svg>
{ttl}</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}
tl.fromTo("#needle",{{rotation:-14,svgOrigin:"65 65"}},{{rotation:14,svgOrigin:"65 65",duration:1.3,yoyo:true,repeat:{{reps}},ease:"sine.inOut",immediateRender:false}},0);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 33 travel-map explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    out = out.replace('{reps}', str(int(total / 1.3) | 1))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm33.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
