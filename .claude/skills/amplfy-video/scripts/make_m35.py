#!/usr/bin/env python3
"""Style 35: silhouette story (no footage, silent), 1:1 1080x1080.
Black silhouettes against a sunset sky, for emotional stories. A gradient sky (the palette can change scene by scene
with a slow cross-fade), a low sun or moon with a soft glow, two layers of distant hills drifting in parallax and a
small flock of birds. Each scene places one silhouette set in the foreground (a walker, a parent and child, a boat,
a child on a swing, a kampung house...) that moves slowly: walking, rocking, swinging, swaying. The lines appear in
the sky in Lora italic, one by one. Sky (text) zone is the top; silhouettes stay in the bottom zone.

Usage: python3 scripts/make_m35.py --content content.json [--out engine/m35.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m35.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines       1-6 short lines (a sentence broken into pieces reads best)             required
  seconds     scene length, 2-15                                                    optional; default from text amount (slow)
  silhouette  walker | sitter | parent_child | couple | farmer | cyclist | boat | swing | house | elder | city
                                                                                     optional; default rotates
  sky         dusk | golden | rose | dawn | night                                   optional; default: the previous scene's sky
                                                                                     (first scene: dusk)
  broll       an animated cutaway drawn in the sky at dusk (dark silhouette discs with thin glowing gold/peach line
              icons, a gold track, Lora): the lines (1-2) become a compact title at the top, the cutaway fills the
              sky below it; the silhouette and ground stay as they are (no field shares the sky, so it combines with
              silhouette and sky). Gentle easing, no bounce. +2.4 s on the default scene length.   optional
              {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
              {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
              {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
              (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
A line is a string, or an object:
  text             the words                                                         required
  color            cream | gold | peach | white | rose | sky | "#rrggbb"             default cream
  highlight        a word/phrase inside text, set upright and bold in highlight_color
  highlight_color  colour of that word                                               default gold
Example:
  {"scenes": [
    {"lines": ["Setiap petang,", "ayah ke stesen minyak"], "silhouette": "walker", "sky": "golden"},
    {"lines": ["Harga naik lagi.", {"text": "Dia diam saja.", "highlight": "diam"}], "silhouette": "elder", "sky": "dusk"},
    {"lines": ["Demi kami."], "silhouette": "parent_child", "sky": "night"}]}
A scene with only "lines" still gets a silhouette (rotating) and keeps the sky.
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the sky
zone; below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'cream': '#fff3e0', 'gold': '#ffd27a', 'peach': '#ffb88a', 'white': '#ffffff', 'rose': '#ffb3c4', 'sky': '#cfe3ff'}
SILS = ['walker', 'sitter', 'parent_child', 'couple', 'farmer', 'cyclist', 'boat', 'swing', 'house', 'elder', 'city']
DEFAULT_SILS = ['walker', 'sitter', 'parent_child', 'boat', 'swing', 'house', 'couple', 'cyclist']
SKIES = {   # top, middle, horizon, sun core, glow
    'dusk': ('#25163f', '#b8436a', '#ffae5a', '#fff1c9', 'rgba(255,190,110,.55)'),
    'golden': ('#4a2e6e', '#e07a45', '#ffd17a', '#fff7dc', 'rgba(255,220,140,.6)'),
    'rose': ('#33264f', '#d8678a', '#ffc2a3', '#fff0e6', 'rgba(255,190,190,.55)'),
    'dawn': ('#1c3462', '#8aa3d4', '#ffd7a6', '#fffbe9', 'rgba(255,230,190,.55)'),
    'night': ('#060a1c', '#17244c', '#36467c', '#f4f2e8', 'rgba(200,215,255,.35)'),
}
SIL = '#0c0910'

# Lora advance widths at 100px, chars 32..126: 500 italic (lines) and 600 upright (highlight), measured in Chromium
_C = ''.join(chr(i) for i in range(32, 127))
_TI = ('26 27 35 82 54 88 68 20 30 30 51 53 24 48 23 66 61 37 52 55 53 52 56 45 56 55 25 27 53 53 53 48 78 64 63 69 74 62 55 75 78 35 '
       '39 68 59 93 77 78 61 78 64 58 64 75 68 100 67 65 61 37 79 37 82 75 25 55 51 47 56 47 33 52 57 33 30 52 29 88 61 52 57 52 46 43 '
       '37 59 53 80 54 53 48 34 23 34 53')
_TB = ('26 26 33 86 57 89 68 19 30 30 53 53 25 48 24 70 63 39 53 56 55 54 58 47 57 58 25 27 53 53 53 49 79 65 65 69 75 62 56 76 80 37 '
       '43 70 60 95 77 78 63 78 67 59 65 76 69 101 68 66 61 38 70 38 82 80 43 52 58 52 60 54 36 56 61 31 29 58 30 91 63 57 60 57 46 48 '
       '40 61 53 81 54 54 51 36 25 36 53')
WI, WB = dict(zip(_C, map(int, _TI.split()))), dict(zip(_C, map(int, _TB.split())))
THEME = dict(font='"Lora",serif', ink='#fff3e0', accent='#ffd27a', accent2='#ffb88a', warm='#ffb88a', gold='#ffd27a',
             ok='#ffb3c4', card=SIL, card_line='#3a2140', line='#5a3a5e', muted='#ffb88a', paper='#1d1020', paper_dot='#3a2140',
             paper_line='#3a2140', wave='#b8436a', shadow='0 0 44px rgba(255,190,110,.35)', drop='drop-shadow(0 0 10px rgba(255,190,110,.5))',
             radius=.5, stroke=.8, ease_in='power2.out', label_weight=500, year_weight=600, tracking='.01em', icon_mode='outline',
             measure=lambda t, px, wt: width(t, px) * 1.06)


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, hl=None):
    w = sum(WI.get(c, 60) for c in text)
    if hl and hl in text: w += sum(WB.get(c, 60) - WI.get(c, 60) for c in hl)
    return w * px / 100 * 1.05


def fit(text, maxw, best, minimum, hl=None):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, hl), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(COLORS)} or a hex like #ffd27a")


def choice(v, where, options, field):
    if v is None: return None
    s = str(v).strip().lower()
    if s not in options: die(f'{where}: "{field}" must be one of {", ".join(options)} (got "{v}")')
    return s


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    out, sky = [], 'dusk'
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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or COLORS['cream'],
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['gold']})
        sky = choice(sc.get('sky'), w, list(SKIES), 'sky') or sky
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'sky': sky, 'broll': broll,
                    'sil': choice(sc.get('silhouette'), w, SILS, 'silhouette') or DEFAULT_SILS[(i - 1) % len(DEFAULT_SILS)]})
    return out


# ---------------------------------------------------------------- silhouette drawing
class Anim:
    """Collects GSAP tweens for one scene (times relative to the scene start)."""
    def __init__(self): self.items = []
    def rot(self, sel, ox, oy, a, b, period, start, dur):
        self.items.append((sel, f'{{rotation:{a},svgOrigin:"{ox:.0f} {oy:.0f}"}}',
                           f'rotation:{b},svgOrigin:"{ox:.0f} {oy:.0f}",duration:{period},yoyo:true,repeat:{max(1, int(dur / period)) | 1},ease:"sine.inOut"', start))
    def bob(self, sel, dy, period, start, dur):
        self.items.append((sel, '{y:0}', f'y:{dy},duration:{period},yoyo:true,repeat:{max(1, int(dur / period)) | 1},ease:"sine.inOut"', start))
    def move(self, sel, dx, start, dur):
        self.items.append((sel, '{x:0}', f'x:{dx},duration:{dur:.2f},ease:"none"', start))


def line(x1, y1, x2, y2, w, extra=''):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{SIL}" stroke-width="{w:.1f}" stroke-linecap="round" {extra}/>'


def person(p, A, x, gy, s, kind='man', pose='walk', dur=8.0, speed=.55, face=1):
    """A human silhouette with feet at (x, gy), height ~260*s. Returns svg; pushes tweens into A."""
    hip, sh, hd = gy - 122 * s, gy - 206 * s, gy - 238 * s
    o = f'<g id="{p}">'
    lw, aw = 21 * s, 14 * s
    if pose == 'sit':   # seat at hip height: thighs forward, shins down
        kx = x + 62 * s * face
        o += line(x, hip, kx, hip, lw * 1.05) + line(kx, hip, kx + 6 * s * face, gy, lw)
        o += line(x - 6 * s * face, hip, kx - 4 * s * face, hip + 4 * s, lw) + line(kx - 4 * s * face, hip + 4 * s, kx, gy, lw)
    elif pose == 'pedal':
        pass   # legs drawn by the bicycle
    else:
        o += line(x, hip, x, gy - 4 * s, lw, f'id="{p}l1"') + line(x, hip, x, gy - 4 * s, lw, f'id="{p}l2"')
        if pose == 'walk':
            A.rot(f'#{p}l1', x, hip, -22, 22, speed, .0, dur); A.rot(f'#{p}l2', x, hip, 22, -22, speed, .0, dur)
    # torso
    bend = 14 if kind == 'elder' else 0
    o += f'<g id="{p}up" transform="rotate({bend * face} {x:.0f} {hip:.0f})">'
    o += (f'<path d="M{x - 21 * s:.1f} {sh:.1f} L{x + 21 * s:.1f} {sh:.1f} L{x + 16 * s:.1f} {hip:.1f} L{x - 16 * s:.1f} {hip:.1f} Z" '
          f'fill="{SIL}" stroke="{SIL}" stroke-width="{12 * s:.1f}" stroke-linejoin="round"/>')
    if kind == 'woman':   # long dress and headscarf
        hem = hip + 14 * s if pose == 'sit' else gy - 34 * s
        o += f'<path d="M{x - 18 * s:.1f} {sh + 30 * s:.1f} L{x + 18 * s:.1f} {sh + 30 * s:.1f} L{x + 38 * s:.1f} {hem:.1f} L{x - 38 * s:.1f} {hem:.1f} Z" fill="{SIL}" id="{p}dr"/>'
        o += f'<path d="M{x - 25 * s:.1f} {hd:.1f} Q{x:.1f} {hd - 34 * s:.1f} {x + 25 * s:.1f} {hd:.1f} L{x + 30 * s:.1f} {sh + 14 * s:.1f} L{x - 30 * s:.1f} {sh + 14 * s:.1f} Z" fill="{SIL}"/>'
        if pose == 'walk': A.rot(f'#{p}dr', x, sh + 30 * s, -3, 3, speed, 0, dur)
    o += line(x, sh, x, hd + 10 * s, 13 * s)
    o += f'<circle cx="{x:.1f}" cy="{hd:.1f}" r="{(24 if kind == "child" else 19) * s:.1f}" fill="{SIL}"/>'
    if kind == 'farmer':
        o += f'<path d="M{x - 52 * s:.1f} {hd - 4 * s:.1f} L{x:.1f} {hd - 40 * s:.1f} L{x + 52 * s:.1f} {hd - 4 * s:.1f} Z" fill="{SIL}"/>'
    if kind == 'man' and pose != 'sit':   # hint of a collar/cap brim so the head reads in profile
        o += f'<path d="M{x:.1f} {hd - 14 * s:.1f} L{x + 30 * s * face:.1f} {hd - 10 * s:.1f} L{x:.1f} {hd - 4 * s:.1f} Z" fill="{SIL}"/>'
    # arms
    if pose == 'walk':
        o += line(x, sh, x, sh + 96 * s, aw, f'id="{p}a1"') + line(x, sh, x, sh + 96 * s, aw, f'id="{p}a2"')
        A.rot(f'#{p}a1', x, sh, 18, -18, speed, 0, dur); A.rot(f'#{p}a2', x, sh, -18, 18, speed, 0, dur)
    elif pose == 'wave':
        o += line(x, sh, x, sh + 96 * s, aw)
        o += line(x, sh, x, sh + 96 * s, aw, f'id="{p}a2" transform="rotate({-150 * face} {x:.0f} {sh:.0f})"')
        A.rot(f'#{p}a2', x, sh, -150 * face, -125 * face, .45, .6, dur - 1)
    elif pose in ('sit', 'stand'):
        o += line(x, sh, x + 34 * s * face, sh + 70 * s, aw) + line(x + 34 * s * face, sh + 70 * s, x + 56 * s * face, sh + 82 * s, aw * .9) if pose == 'sit' else line(x, sh, x, sh + 96 * s, aw)
    elif pose == 'cane':
        o += line(x, sh, x + 40 * s * face, sh + 82 * s, aw) + line(x + 46 * s * face, sh + 80 * s, x + 58 * s * face, gy + 0 * s, 7 * s, f'id="{p}cn"')
    elif pose == 'hoe':
        o += (f'<g id="{p}ho">' + line(x, sh, x + 46 * s * face, sh + 60 * s, aw) +
              line(x + 20 * s * face, sh + 10 * s, x + 110 * s * face, sh + 110 * s, 6 * s) +
              line(x + 110 * s * face, sh + 110 * s, x + 96 * s * face, sh + 136 * s, 9 * s) + '</g>')
        A.rot(f'#{p}ho', x, sh, -40 * face, 8 * face, .9, .3, dur)
    o += '</g></g>'
    if pose == 'walk': A.bob(f'#{p}up', -3 * s, speed / 2, 0, dur)
    return o


def tree(p, A, x, gy, s, dur, sway=True):
    rnd = [(0, -250, 92), (-78, -205, 70), (78, -205, 72), (-40, -290, 66), (46, -282, 70), (-112, -160, 46), (112, -165, 50), (0, -190, 80)]
    o = f'<path d="M{x - 18 * s:.0f} {gy:.0f} Q{x - 10 * s:.0f} {gy - 110 * s:.0f} {x - 4 * s:.0f} {gy - 190 * s:.0f} L{x + 10 * s:.0f} {gy - 190 * s:.0f} Q{x + 14 * s:.0f} {gy - 110 * s:.0f} {x + 22 * s:.0f} {gy:.0f} Z" fill="{SIL}"/>'
    o += line(x, gy - 150 * s, x + 70 * s, gy - 200 * s, 12 * s) + line(x, gy - 130 * s, x - 66 * s, gy - 180 * s, 12 * s)
    o += f'<g id="{p}cn">' + ''.join(f'<circle cx="{x + dx * s:.0f}" cy="{gy + dy * s:.0f}" r="{r * s:.0f}" fill="{SIL}"/>' for dx, dy, r in rnd) + '</g>'
    if sway: A.rot(f'#{p}cn', x, gy - 120 * s, -1.2, 1.2, 2.2, 0, dur)
    return o


def palm(p, A, x, gy, s, lean, dur):
    tx, ty = x + lean * s, gy - 330 * s
    o = f'<path d="M{x - 12 * s:.0f} {gy:.0f} Q{x + lean * .2 * s:.0f} {gy - 180 * s:.0f} {tx - 5 * s:.0f} {ty:.0f} L{tx + 5 * s:.0f} {ty:.0f} Q{x + lean * .2 * s + 14 * s:.0f} {gy - 180 * s:.0f} {x + 12 * s:.0f} {gy:.0f} Z" fill="{SIL}"/>'
    fr = ''
    for a in (-160, -120, -75, -30, 15, 60):
        r = math.radians(a)
        ex, ey = tx + 150 * s * math.cos(r), ty + 150 * s * math.sin(r) + 70 * s
        mx, my = tx + 80 * s * math.cos(r), ty + 80 * s * math.sin(r) - 30 * s
        fr += f'<path d="M{tx:.0f} {ty:.0f} Q{mx:.0f} {my:.0f} {ex:.0f} {ey:.0f} Q{mx:.0f} {my + 22 * s:.0f} {tx:.0f} {ty + 8 * s:.0f} Z" fill="{SIL}"/>'
    o += f'<g id="{p}fr">{fr}</g>'
    A.rot(f'#{p}fr', tx, ty, -3, 3, 1.8, 0, dur)
    return o


def ground(gy, seed, water=False):
    if water:
        return f'<rect x="0" y="{gy}" width="1080" height="{1080 - gy}" fill="{SIL}" opacity=".88"/>'
    pts = [(x, gy + 22 * math.sin(x / 170 + seed) + 10 * math.sin(x / 61 + seed * 2)) for x in range(0, 1101, 30)]
    d = f'M0 1080 L' + ' L'.join(f'{x} {y:.0f}' for x, y in pts) + ' L1080 1080 Z'
    grass = ''.join(f'<path d="M{x:.0f} {y + 2:.0f} l4 -{12 + (k * 7) % 14} l3 {12 + (k * 7) % 14} l5 -{8 + (k * 5) % 10} l3 {8 + (k * 5) % 10} Z" fill="{SIL}"/>'
                    for k, (x, y) in enumerate(pts[::2]))
    return f'<path d="{d}" fill="{SIL}"/>{grass}'


def gy_at(x, gy, seed):
    return gy + 22 * math.sin(x / 170 + seed) + 10 * math.sin(x / 61 + seed * 2)


def silhouette(kind, p, dur, si):
    """Returns (static svg, [(moving svg, dx)], Anim)."""
    A, static, movers = Anim(), '', []
    G = 930
    if kind == 'walker':
        static = ground(G, si) + tree(p + 'tr', A, 880, gy_at(880, G, si) + 6, 1.05, dur)
        x0 = 250
        movers.append((person(p + 'w', A, x0, gy_at(x0, G, si) + 4, 1.05, 'man', 'walk', dur), 200))
    elif kind == 'sitter':
        static = ground(G, si) + tree(p + 'tr', A, 600, gy_at(600, G, si) + 6, 1.15, dur)
        rg = gy_at(330, G, si) + 4
        static += f'<path d="M{262} {rg + 6:.0f} Q{266} {rg - 104:.0f} {312} {rg - 112:.0f} Q{356} {rg - 110:.0f} {360} {rg + 6:.0f} Z" fill="{SIL}"/>'
        static += person(p + 's', A, 330, gy_at(330, G, si) + 4, 1.0, 'woman', 'sit', dur)
        A.rot(f'#{p}sup', 330, gy_at(330, G, si) - 118, 0, 3, 2.4, 0, dur)
    elif kind == 'parent_child':
        static = ground(G, si)
        x0 = 280
        g0 = gy_at(x0, G, si) + 4
        both = person(p + 'pa', A, x0, g0, 1.05, 'man', 'walk', dur, .6) + person(p + 'ch', A, x0 + 78, g0, .6, 'child', 'walk', dur, .4)
        both += line(x0 + 30, g0 - 132, x0 + 62, g0 - 98, 10)   # holding hands
        movers.append((both, 190))
    elif kind == 'couple':
        static = ground(G, si)
        bx, by = 540, gy_at(540, G, si)
        static += (f'<rect x="{bx - 150}" y="{by - 112:.0f}" width="300" height="14" fill="{SIL}"/><rect x="{bx - 150}" y="{by - 176:.0f}" width="300" height="10" fill="{SIL}"/>'
                   + line(bx - 130, by - 100, bx - 136, by, 10) + line(bx + 130, by - 100, bx + 136, by, 10) + line(bx - 140, by - 176, bx - 140, by - 110, 8) + line(bx + 140, by - 176, bx + 140, by - 110, 8))
        static += person(p + 'c1', A, bx - 70, by, .9, 'man', 'sit', dur, face=1) + person(p + 'c2', A, bx + 60, by, .86, 'woman', 'sit', dur, face=-1)
        A.rot(f'#{p}c2up', bx + 60, by - 110, 0, -6, 2.6, .5, dur)
        lamp = 880
        static += line(lamp, gy_at(lamp, G, si), lamp, gy_at(lamp, G, si) - 330, 10) + line(lamp, gy_at(lamp, G, si) - 330, lamp - 40, gy_at(lamp, G, si) - 330, 8)
        static += f'<circle cx="{lamp - 44}" cy="{gy_at(lamp, G, si) - 318:.0f}" r="12" fill="#ffd894"/><circle cx="{lamp - 44}" cy="{gy_at(lamp, G, si) - 318:.0f}" r="34" fill="#ffd894" opacity=".25"/>'
    elif kind == 'farmer':
        static = ground(G, si)
        static += ''.join(f'<path d="M{-40 + k * 130} 1080 L{380 + k * 40} {G + 6}" stroke="#2a1a24" stroke-width="5" opacity=".7"/>' for k in range(10))
        static += palm(p + 'pl', A, 900, gy_at(900, G, si) + 6, .95, 60, dur)
        static += person(p + 'f', A, 430, gy_at(430, G, si) + 4, 1.0, 'farmer', 'hoe', dur)
    elif kind == 'cyclist':
        static = ground(G, si) + tree(p + 'tr', A, 140, gy_at(140, G, si) + 6, .85, dur)
        x0, g0 = 360, gy_at(360, G, si)
        r = 54
        w1, w2 = x0 - 70, x0 + 90
        spokes = lambda cx, wid: (f'<g id="{wid}"><circle cx="{cx}" cy="{g0 - r:.0f}" r="{r}" fill="none" stroke="{SIL}" stroke-width="8"/>'
                                  + ''.join(line(cx, g0 - r, cx + r * math.cos(k * math.pi / 4), g0 - r + r * math.sin(k * math.pi / 4), 3) for k in range(8)) + '</g>')
        hipx, hipy = x0 + 4, g0 - 168
        bike = spokes(w1, p + 'k1') + spokes(w2, p + 'k2')
        bike += f'<path d="M{w1} {g0 - r:.0f} L{x0 + 10} {g0 - r:.0f} L{x0 - 14} {g0 - 140:.0f} L{x0 + 70} {g0 - 140:.0f} L{w2} {g0 - r:.0f} M{x0 + 10} {g0 - r:.0f} L{x0 + 70} {g0 - 140:.0f} M{x0 + 66} {g0 - 150:.0f} L{x0 + 76} {g0 - 176:.0f} L{x0 + 96} {g0 - 176:.0f}" fill="none" stroke="{SIL}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/>'
        bike += f'<rect x="{x0 - 32}" y="{g0 - 154:.0f}" width="34" height="9" rx="4" fill="{SIL}"/>'
        bike += line(hipx, hipy + 14, x0 + 22, g0 - 96, 20, f'id="{p}g1"') + line(x0 + 22, g0 - 96, x0 + 10, g0 - r, 18, f'id="{p}g2"')
        rider = person(p + 'r', A, hipx, hipy + 122 * .95, .95, 'man', 'pedal', dur, face=1)
        rider = rider.replace(f'<g id="{p}rup" transform="rotate(0 ', f'<g id="{p}rup" transform="rotate(18 ')
        bike += rider + line(hipx + 20, hipy - 70, x0 + 90, g0 - 172, 13)
        for wid, cx in ((p + 'k1', w1), (p + 'k2', w2)):
            A.items.append((f'#{wid}', f'{{rotation:0,svgOrigin:"{cx} {g0 - r:.0f}"}}', f'rotation:{int(dur * 260)},svgOrigin:"{cx} {g0 - r:.0f}",duration:{dur:.2f},ease:"none"', 0))
        A.rot(f'#{p}g1', hipx, hipy + 14, -14, 14, .45, 0, dur)
        movers.append((bike, 260))
    elif kind == 'boat':
        W = 860
        static = ground(W, si, water=True)
        static += ''.join(f'<rect id="{p}gl{k}" x="{430 + (k * 37) % 220 - 110}" y="{W + 14 + k * 16}" width="{150 - k * 12}" height="4" rx="2" fill="#ffd8a0" opacity="{.55 - k * .06:.2f}"/>' for k in range(7))
        for k in range(7): A.items.append((f'#{p}gl{k}', '{x:-14}', f'x:14,duration:{1.2 + k * .17:.2f},yoyo:true,repeat:{max(1, int(dur / (1.2 + k * .17))) | 1},ease:"sine.inOut"', 0))
        bx, by = 520, W + 6
        boat = (f'<g id="{p}bt"><path d="M{bx - 190} {by - 40} Q{bx} {by + 30} {bx + 200} {by - 46} L{bx + 170} {by - 10} Q{bx} {by + 30} {bx - 160} {by - 6} Z" fill="{SIL}"/>'
                + person(p + 'fm', A, bx - 20, by - 18, .82, 'farmer', 'stand', dur)
                + f'<g id="{p}or">{line(bx - 10, by - 150, bx + 150, by + 30, 7)}</g></g>')
        A.rot(f'#{p}bt', bx, by, -2.5, 2.5, 1.6, 0, dur)
        A.rot(f'#{p}or', bx - 10, by - 150, -10, 10, 1.6, 0, dur)
        movers.append((boat, 70))
        static += f'<path d="M780 {W} L860 {W - 120} L910 {W - 70} L960 {W - 150} L1080 {W - 40} L1080 {W} Z" fill="{SIL}" opacity=".9"/>'
    elif kind == 'swing':
        static = ground(G, si)
        tx, tgy = 640, gy_at(640, G, si) + 6
        static += tree(p + 'tr', A, tx, tgy, 1.2, dur, sway=False)
        ax, ay = tx - 160, tgy - 236 * 1.2 + 40
        static += line(tx - 20, ay, ax - 40, ay - 6, 18)
        L = 230
        sw = (f'<g id="{p}sw">' + line(ax - 30, ay, ax - 30, ay + L, 3) + line(ax + 10, ay, ax + 10, ay + L, 3)
              + f'<rect x="{ax - 42}" y="{ay + L - 4}" width="64" height="9" rx="3" fill="{SIL}"/>'
              + person(p + 'kd', A, ax - 6, ay + L + 70, .55, 'child', 'sit', dur, face=-1) + '</g>')
        static += sw
        A.rot(f'#{p}sw', ax - 10, ay, -24, 24, 1.3, 0, dur)
    elif kind == 'house':
        static = ground(G, si)
        hx, hg = 470, gy_at(470, G, si) + 6
        f_ = SIL
        static += (''.join(line(hx - 150 + k * 75, hg - 120, hx - 150 + k * 75, hg, 9) for k in range(5))
                   + f'<rect x="{hx - 170}" y="{hg - 250:.0f}" width="340" height="135" fill="{f_}"/>'
                   + f'<path d="M{hx - 210} {hg - 240:.0f} L{hx - 60} {hg - 380:.0f} L{hx + 60} {hg - 380:.0f} L{hx + 210} {hg - 240:.0f} Z" fill="{f_}"/>'
                   + f'<path d="M{hx - 60} {hg - 380:.0f} L{hx - 76} {hg - 400:.0f} M{hx + 60} {hg - 380:.0f} L{hx + 76} {hg - 400:.0f}" stroke="{f_}" stroke-width="8" stroke-linecap="round"/>'
                   + f'<rect x="{hx - 120}" y="{hg - 222:.0f}" width="44" height="54" fill="#ffcf86" opacity=".85"/><rect x="{hx + 60}" y="{hg - 222:.0f}" width="44" height="54" fill="#ffcf86" opacity=".85"/>'
                   + f'<rect x="{hx - 100}" y="{hg - 222:.0f}" width="4" height="54" fill="{f_}"/><rect x="{hx + 80}" y="{hg - 222:.0f}" width="4" height="54" fill="{f_}"/>'
                   + ''.join(line(hx + 170 + k * 22, hg - 118 + k * 24, hx + 200 + k * 22, hg - 118 + k * 24, 7) for k in range(5))
                   + line(hx + 170, hg - 118, hx + 268, hg, 8))
        static += palm(p + 'p1', A, 120, gy_at(120, G, si) + 6, 1.0, 40, dur) + palm(p + 'p2', A, 900, gy_at(900, G, si) + 6, 1.08, -70, dur)
        static += person(p + 'wv', A, hx + 300, gy_at(hx + 300, G, si) + 4, .9, 'woman', 'wave', dur, face=-1)
    elif kind == 'elder':
        static = ground(G, si) + tree(p + 'tr', A, 160, gy_at(160, G, si) + 6, .95, dur)
        x0 = 420
        movers.append((person(p + 'el', A, x0, gy_at(x0, G, si) + 4, 1.0, 'elder', 'cane', dur), 110))
        A.bob(f'#{p}elup', -4, .9, 0, dur)
    elif kind == 'city':
        static = ''
        x, k = 0, 0
        while x < 1080:   # skyline with a few lit windows
            w_ = 70 + (k * 37) % 70; h_ = 160 + (k * 53) % 230
            static += f'<rect x="{x}" y="{G - h_ - 40}" width="{w_ - 6}" height="{h_ + 200}" fill="#2a2342"/>'
            for r in range(0, h_ - 40, 34):
                for c in range(10, w_ - 26, 22):
                    if (k * 7 + r // 34 * 3 + c // 22 * 5) % 6 == 0:
                        static += f'<rect x="{x + c}" y="{G - h_ - 20 + r}" width="9" height="13" fill="#ffd894" opacity=".75"/>'
            x += w_; k += 1
        static += f'<rect x="0" y="{G - 50}" width="1080" height="200" fill="{SIL}"/>'
        static += line(860, G - 50, 860, G - 300, 9) + f'<circle cx="840" cy="{G - 296}" r="12" fill="#ffd894"/>' + line(860, G - 300, 840, G - 300, 7)
        movers.append((person(p + 'cw', A, 300, G - 48, 1.0, 'woman', 'walk', dur, .6), 210))
    return static, movers, A


# ---------------------------------------------------------------- page building
def build(scenes):
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(10.0, max(4.0, 2.8 + chars / 12)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    N = len(scenes)
    first, js = {}, []

    def ft(sel, frm, to, at):
        if sel not in first: first[sel] = frm
        js.append(f'tl.fromTo("{sel}",{frm},{{{to},immediateRender:false}},{at:.2f});')

    used = []
    for sc in scenes:
        if sc['sky'] not in used: used.append(sc['sky'])
    skies = ''
    for k in used:
        t, m, h, core, glow = SKIES[k]
        skies += f'<div class="sky" id="sky_{k}" style="background:linear-gradient(180deg,{t} 0%,{m} 52%,{h} 78%,{h} 100%)"></div>'
    stars = ''
    if 'night' in used:
        sd = 11
        for _ in range(70):
            sd = (sd * 1103515245 + 12345) & 0x7fffffff; x = sd % 1080
            sd = (sd * 1103515245 + 12345) & 0x7fffffff; y = sd % 640
            sd = (sd * 1103515245 + 12345) & 0x7fffffff
            stars += f'<i style="left:{x}px;top:{y}px;opacity:{.35 + (sd % 60) / 100:.2f};width:{2 + sd % 3}px;height:{2 + sd % 3}px"></i>'
        stars = f'<div id="stars">{stars}</div>'
    # sky + sun schedule
    start, prev = 0.0, None
    for si, sc in enumerate(scenes):
        k = sc['sky']
        if prev is None:
            for u in used: ft(f'#sky_{u}', '{opacity:0}', f'opacity:{1 if u == k else 0},duration:.01,ease:"none"', 0)
        elif k != prev:
            ft(f'#sky_{k}', '{opacity:0}', 'opacity:1,duration:1.6,ease:"sine.inOut"', start - .8)
            ft(f'#sky_{prev}', '{opacity:1}', 'opacity:0,duration:1.6,ease:"sine.inOut"', start - .8)
        night = k == 'night'
        if prev is None or (prev == 'night') != night:
            at, du = (0, .01) if prev is None else (start - .8, 1.6)
            ft('#sun', '{opacity:1}', f'opacity:{0 if night else 1},duration:{du},ease:"sine.inOut"', at)
            ft('#moon', '{opacity:0}', f'opacity:{1 if night else 0},duration:{du},ease:"sine.inOut"', at)
            if stars: ft('#stars', '{opacity:0}', f'opacity:{1 if night else 0},duration:{du},ease:"sine.inOut"', at)
        if prev is None or SKIES[k][4] != SKIES[prev][4]:
            ft('#glow', f'{{background:"radial-gradient(circle,{SKIES[k][4]} 0%,transparent 62%)"}}' if prev is None else f'{{background:"radial-gradient(circle,{SKIES[prev][4]} 0%,transparent 62%)"}}',
               f'background:"radial-gradient(circle,{SKIES[k][4]} 0%,transparent 62%)",duration:{.01 if prev is None else 1.6},ease:"sine.inOut"', 0 if prev is None else start - .8)
        prev = k
        start += sc['dur']
    ft('#sunw', '{y:0}', f'y:110,duration:{total},ease:"none"', 0)
    ft('#far', '{x:0}', f'x:-60,duration:{total},ease:"none"', 0)
    ft('#mid', '{x:0}', f'x:-130,duration:{total},ease:"none"', 0)
    ft('#birds', '{x:-260,y:20}', f'x:1240,y:-30,duration:{max(total, 18):.2f},ease:"none"', 0)
    for b in range(5): ft(f'#bw{b}', '{scaleY:1,svgOrigin:"0 0"}', f'scaleY:-.5,svgOrigin:"0 0",duration:{.32 + b * .03:.2f},yoyo:true,repeat:{int(total / .32) | 1},ease:"sine.inOut"', b * .07)

    body, start, bcss = '', 0.0, ''
    X = .9    # cross-fade overlap
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        cs, cd = (s, d) if si == 0 else (round(s - X, 2), round(d + X, 2))
        static, movers, A = silhouette(sc['sil'], p, cd, si)
        art = f'<svg class="layer" viewBox="0 0 1080 1080">{static}</svg>'
        for m, (svg, dx) in enumerate(movers):
            art += f'<div class="mv" id="{p}m{m}"><svg class="layer" viewBox="0 0 1080 1080">{svg}</svg></div>'
            ft(f'#{p}m{m}', '{x:0}', f'x:{dx},duration:{cd:.2f},ease:"none"', cs)
        for sel, frm, to, at in A.items:
            ft(sel, frm, f'{to},immediateRender:false'.replace(',immediateRender:false', ''), cs + at)
        # text in the sky zone (y 70..520)
        lines, n = sc['lines'], len(sc['lines'])
        best = {1: 110, 2: 96, 3: 82, 4: 70, 5: 60, 6: 52}[n]
        best = min(best, int(440 / (n * 1.3)))
        br = sc['broll']
        if br: best = min(best, int(130 / (n * 1.3)))   # compact title above the cutaway
        for l in lines: l['text'], l['px'] = fit(l['text'], 900, best, 30, l['hl'])
        common = min(l['px'] for l in lines)
        lh = ''
        for j, l in enumerate(lines):
            px = min(l['px'], int(common * 1.5))
            t, hl = l['text'], l['hl']
            kx = t.find(hl) if hl else -1
            inner = html.escape(t) if kx < 0 else (html.escape(t[:kx]) + f'<b style="color:{l["hlc"]}">' + html.escape(t[kx:kx + len(hl)]) + '</b>' + html.escape(t[kx + len(hl):]))
            lh += f'<div class="ln" id="{p}t{j}" style="font-size:{px}px;color:{l["color"]}">{inner}</div>'
        bh, bc, bjs = render_broll(br, si, s, d, THEME, (90, 180, 900, 440))
        bcss = bcss or bc
        body += (f'<div class="clip scene" id="{p}" data-start="{cs}" data-duration="{cd}" data-track-index="{si + 1}">'
                 f'<div class="art" id="{p}a">{art}</div><div class="txt"' + (' style="top:36px;height:140px"' if br else '') + f'>{lh}</div>{bh}</div>\n')
        js.append(bjs)
        if br and si < N - 1: js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.6,ease:"sine.in"}},{s + d - X - .5:.2f});')
        if si: ft(f'#{p}a', '{opacity:0}', f'opacity:1,duration:{X},ease:"sine.inOut"', cs)
        gap = min(1.1, max(.55, (d - 1.6) / max(n, 1) * .5))
        for j in range(n):
            ft(f'#{p}t{j}', '{opacity:0,y:18,filter:"blur(8px)"}', 'opacity:1,y:0,filter:"blur(0px)",duration:1.1,ease:"power2.out"', s + .35 + gap * j)
        if si < N - 1:
            for j in range(n):
                ft(f'#{p}t{j}', '{opacity:1}', 'opacity:0,duration:.6,ease:"sine.in"', s + d - X - .5)
        start += d
    sets = ''.join(f'gsap.set("{k}",{v});tl.set("{k}",{v},0);' for k, v in first.items())
    _, _, _, core, glow = SKIES[scenes[0]['sky']]
    return total, PAGE.format(total=total, body=body, skies=skies, stars=stars, js=sets + '\n' + '\n'.join(j for j in js if j), core=core, bcss=bcss)


def hills(seed, base, amp, color, opacity):
    pts = [(x, base - amp * (0.6 * math.sin(x / 230 + seed) + 0.4 * math.sin(x / 97 + seed * 1.7))) for x in range(-20, 1260, 20)]
    return f'<path d="M-20 1080 L' + ' L'.join(f'{x} {y:.0f}' for x, y in pts) + f' L1260 1080 Z" fill="{color}" opacity="{opacity}"/>'


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#25163f;font-family:"Lora",serif}}
.sky{{position:absolute;inset:0;opacity:0}}
#stars{{position:absolute;inset:0;opacity:0}}
#stars i{{position:absolute;border-radius:50%;background:#fff}}
#sunw{{position:absolute;left:0;top:0;width:1080px;height:1080px}}
#glow{{position:absolute;left:140px;top:300px;width:800px;height:800px;border-radius:50%}}
#sun{{position:absolute;left:440px;top:600px;width:200px;height:200px;border-radius:50%;background:radial-gradient(circle,{core} 0 60%,rgba(255,240,200,0) 72%)}}
#moon{{position:absolute;left:470px;top:610px;width:140px;height:140px;border-radius:50%;background:#f4f2e8;opacity:0;
  box-shadow:0 0 60px 20px rgba(220,230,255,.25);-webkit-mask:radial-gradient(circle at 70% 35%,transparent 44%,#000 46%);mask:radial-gradient(circle at 70% 35%,transparent 44%,#000 46%)}}
.hills{{position:absolute;left:0;top:0;width:1280px;height:1080px}}
#birds{{position:absolute;left:0;top:560px;width:200px;height:80px}}
.scene{{position:absolute;inset:0}}
.art,.mv,.layer{{position:absolute;left:0;top:0;width:1080px;height:1080px;overflow:visible}}
.txt{{position:absolute;left:90px;top:70px;width:900px;height:450px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}}
.ln{{font-style:italic;font-weight:500;line-height:1.3;white-space:nowrap;text-shadow:0 2px 18px rgba(20,8,30,.55)}}
.ln b{{font-style:normal;font-weight:600}}
{bcss}#grain{{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(10,4,16,.5) 100%);pointer-events:none}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
{skies}{stars}<div id="sunw"><div id="glow"></div><div id="sun"></div><div id="moon"></div></div>
<svg class="hills" id="far" viewBox="0 0 1280 1080">HILLS_FAR</svg>
<svg id="birds" viewBox="0 0 200 80">BIRDS</svg>
<svg class="hills" id="mid" viewBox="0 0 1280 1080">HILLS_MID</svg>
</div>
{body}<div id="grain" class="clip" data-start="0" data-duration="{total}" data-track-index="90"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 35 silhouette story from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    birds = ''.join(f'<g transform="translate({x} {y})"><path id="bw{b}" d="M-14 0 Q-7 -8 0 0 Q7 -8 14 0 Q7 -3 0 3 Q-7 -3 -14 0 Z" fill="{SIL}"/></g>'
                    for b, (x, y) in enumerate([(30, 40), (62, 26), (94, 46), (124, 20), (160, 36)]))
    out = (out.replace('HILLS_FAR', hills(1.3, 790, 70, '#3a2140', .55)).replace('HILLS_MID', hills(4.1, 860, 55, '#1d1020', .85))
           .replace('BIRDS', birds))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm35.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
