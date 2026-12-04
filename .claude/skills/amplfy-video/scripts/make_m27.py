#!/usr/bin/env python3
"""Style 27: isometric 2D explainer (no footage, silent), 1:1 1080x1080. Made for explaining a process or system.
Deep indigo-to-violet background with a faint isometric grid. In each scene an isometric platform rises and 1-4
blue/violet isometric objects BUILD THEMSELVES on it piece by piece (blocks drop in and land, bars and towers
extrude upward), then glowing flow lines with arrows connect them and little data packets travel along. Lines
slide up out of a mask in Manrope at the top. At the end of a scene the whole build sinks away.

Usage: python3 scripts/make_m27.py --content content.json [--out engine/m27.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m27.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                                   required
  seconds  scene length, 2-15                                                                optional; default from text
  objects  1-4 isometric objects built left to right in this order: server | phone | laptop | factory | house |
           store | truck | coins | chart_up | chart_down | database | cloud | oil | pump | tree | durian | person |
           parcel | office                                                                   optional; rotates
  labels   short tags shown above the objects, same order as objects, e.g. ["Kilang", "Lori", "Stesen"]
                                                                                             optional
  flow     true | false: flow lines with moving packets between objects                     optional; default true
  label    a short tag above the text, e.g. "LANGKAH 2"                                     optional
  broll    an animated cutaway in this style's glowing cyan/violet look, built where the isometric scene goes:
           it takes the place of the build, so a scene has objects/labels OR broll, not both ("flow" is ignored).
           Lines become a compact title (1-2 lines). +2.4 s on the default scene length.          optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
           icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                  clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                                 required
  color            white | cyan | violet | pink | gold | green | blue | "#rrggbb"           default white
  highlight        a word/phrase inside text, drawn in the highlight colour with a glow bar  optional
  highlight_color  same colour names or hex                                                  default cyan
Example:
  {"scenes": [
    {"lines": ["Dari telaga", {"text": "ke tangki kereta", "highlight": "tangki"}], "objects": ["oil", "factory", "truck", "pump"],
     "labels": ["Minyak", "Kilang", "Lori", "Stesen"], "label": "RANTAIAN"}]}
Rules: any total length (no limit). Text sits at the top (up to ~40% of the frame), objects fill the rest and are scaled
to fit, so they never touch the text. Size is computed from the measured width of every line; a much longer line
shrinks on its own and below the minimum size is cut with "…". Labels are cut to fit ~150 px. Malay by default.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COL = {'white': '#ffffff', 'cyan': '#5ee7ff', 'violet': '#b99cff', 'pink': '#ff7ac6', 'gold': '#ffd166', 'green': '#5ef0a6', 'blue': '#7fa8ff'}
OBJECTS = ('server', 'phone', 'laptop', 'factory', 'house', 'store', 'truck', 'coins', 'chart_up', 'chart_down', 'database',
           'cloud', 'oil', 'pump', 'tree', 'durian', 'person', 'parcel', 'office')
# palette: (top, left face, right face)
PAL = {'blue': ('#9ab9ff', '#5b7cf0', '#3a4fc4'), 'violet': ('#c9adff', '#8d68f0', '#6343c9'), 'cyan': ('#9ff6ff', '#3fc9e8', '#1f97c2'),
       'white': ('#ffffff', '#dfe4ff', '#b3bcee'), 'pink': ('#ffbde4', '#ff6fb5', '#d94896'), 'gold': ('#ffe39a', '#ffc23d', '#d99a12'),
       'green': ('#a8f5c8', '#4fd38e', '#2aa56a'), 'dark': ('#565b9e', '#373a78', '#25275a'), 'kraft': ('#f0c48a', '#d99a5b', '#b77a40'),
       'red': ('#ff9a9a', '#ff5d6c', '#cf3a4c'), 'trunk': ('#c08a5a', '#9a6a40', '#7a5030')}
_C = ''.join(chr(i) for i in range(32, 127))
_W8 = dict(zip(_C, map(int, ('20 38 49 94 65 90 67 29 46 46 47 57 32 27 32 32 67 45 60 59 60 59 62 54 62 62 36 36 65 75 65 56 92 71 64 75 71 59 53 74 73 30 51 67 54 86 73 76 65 76 67 68 66 73 65 99 67 66 68 43 45 43 68 66 56 58 62 57 63 61 37 62 64 30 30 55 30 92 64 63 62 63 41 55 41 64 57 81 56 57 54 46 32 46 73').split())))
_W7 = dict(zip(_C, map(int, ('20 36 47 93 64 90 67 27 45 45 46 57 30 27 30 31 66 44 60 58 60 59 62 54 61 62 34 34 64 75 64 55 91 70 63 74 70 59 52 73 72 28 50 65 53 86 72 75 64 75 66 67 66 72 64 98 66 64 66 42 43 42 68 66 54 58 62 56 62 60 36 62 63 28 29 54 28 90 63 62 62 62 40 54 40 63 55 80 55 56 53 45 30 45 72').split())))
TX, TW, TOP = 80, 920, 64
C30 = math.cos(math.pi / 6)
THEME = dict(font='"Manrope",sans-serif', ink='#ffffff', accent='#5ee7ff', accent2='#b99cff', warm='#ff7ac6', gold='#ffd166',
             ok='#5ef0a6', card='#232062', card_line='#3fc9e8', shadow='0 14px 30px rgba(10,8,50,.5)', icon_mode='glow',
             radius=.14, ease_in='back.out(1.6)', label_weight=800, year_weight=800, tracking='-.02em',
             measure=lambda t, px, wt: tw(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def tw(text, px, tab=_W8):
    return sum(tab.get(c, 62) for c in text) * px / 100 * 1.01


def cut(text, maxw, px, tab=_W8):
    if tw(text, px, tab) <= maxw: return text
    while len(text) > 1 and tw(text + '…', px, tab) > maxw: text = text[:-1]
    return text.rstrip() + '…'


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COL: return COL[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: colour '{v}' must be one of {', '.join(COL)} or a hex like #5ee7ff")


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
                          'hlc': color(ln.get('highlight_color'), f'{lw} highlight_color') or COL['cyan']})
        objs = sc.get('objects')
        if objs is not None:
            if isinstance(objs, str): objs = [objs]
            if not isinstance(objs, list) or not 1 <= len(objs) <= 4: die(f'{w}: "objects" must be a list of 1-4 object names')
            objs = [str(o).strip().lower() for o in objs]
            for o in objs:
                if o not in OBJECTS: die(f'{w}: object "{o}" must be one of {", ".join(OBJECTS)}')
        labels = sc.get('labels')
        if labels is not None:
            if isinstance(labels, str): labels = [labels]
            if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels) or len(labels) > 4: die(f'{w}: "labels" must be a list of up to 4 short strings')
        flow = sc.get('flow', True)
        if not isinstance(flow, bool): die(f'{w}: "flow" must be true or false')
        label = sc.get('label')
        if label is not None and (not isinstance(label, str) or not label.strip()): die(f'{w}: "label" must be a short non-empty string like "LANGKAH 2"')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and (objs or labels): die(f'{w}: use only one of "objects"/"labels" or "broll" (the b-roll replaces the isometric build)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'objects': objs, 'labels': labels, 'flow': flow,
                    'label': ' '.join(label.split()).upper()[:28] if label else None, 'broll': broll})
    return out


# ---------------------------------------------------------------- isometric geometry (units; root group scales)
PTS = []   # every projected point of the current scene, for fitting


def pr(x, y, z):
    p = ((x - y) * C30, (x + y) * .5 - z)
    PTS.append(p)
    return p


def poly(pts, fill, extra=''):
    return f'<polygon points="{" ".join(f"{a:.3f},{b:.3f}" for a, b in pts)}" fill="{fill}"{extra}/>'


def box(x0, y0, z0, dx, dy, dz, pal, edge=True):
    t, l, r = PAL[pal]
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    e = ' stroke="rgba(255,255,255,.45)" stroke-width=".03" stroke-linejoin="round"' if edge else ''
    return (poly([pr(x1, y0, z0), pr(x1, y1, z0), pr(x1, y1, z1), pr(x1, y0, z1)], r)
            + poly([pr(x0, y1, z0), pr(x1, y1, z0), pr(x1, y1, z1), pr(x0, y1, z1)], l)
            + poly([pr(x0, y0, z1), pr(x1, y0, z1), pr(x1, y1, z1), pr(x0, y1, z1)], t, e))


def face_y(y, xa, xb, za, zb, fill, extra=''):
    """rectangle on a +y facing plane."""
    return poly([pr(xa, y, za), pr(xb, y, za), pr(xb, y, zb), pr(xa, y, zb)], fill, extra)


def face_x(x, ya, yb, za, zb, fill, extra=''):
    return poly([pr(x, ya, za), pr(x, yb, za), pr(x, yb, zb), pr(x, ya, zb)], fill, extra)


def top(z, xa, ya, xb, yb, fill, extra=''):
    return poly([pr(xa, ya, z), pr(xb, ya, z), pr(xb, yb, z), pr(xa, yb, z)], fill, extra)


def cyl(cx, cy, z0, r, h, pal, n=28):
    t, l, rr = PAL[pal]
    z1 = z0 + h
    ring = lambda z, a0, a1: [pr(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in (a0 + (a1 - a0) * k / n for k in range(n + 1))]
    side = ring(z0, -math.pi / 4, 3 * math.pi / 4) + ring(z1, 3 * math.pi / 4, -math.pi / 4)
    topp = ring(z1, 0, 2 * math.pi)
    return poly(side, f'url(#g{pal})') + poly(topp, t, ' stroke="rgba(255,255,255,.45)" stroke-width=".03"')


def disc_y(cx, y, cz, r, fill, n=24):
    return poly([pr(cx + r * math.cos(a), y, cz + r * math.sin(a)) for a in (2 * math.pi * k / n for k in range(n))], fill)


def ball(x, y, z, r, pal):
    cx, cy = pr(x, y, z)
    PTS.extend([(cx - r, cy - r), (cx + r, cy + r)])
    return f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r}" fill="url(#r{pal})"/>'


# each object: list of (svg, mode, tag) ; mode drop | grow | pop ; tag for idle animation (led | smoke | float | None)
def obj(name, ox, oy):
    B = lambda *a, **k: box(ox + a[0], oy + a[1], *a[2:], **k)
    if name == 'server':
        out = []
        for q in range(3):
            z = q * .82
            out.append((B(-.9, -.8, z, 1.8, 1.6, .72, 'dark') + face_y(oy + .8 + .01, ox - .7, ox + .5, z + .3, z + .42, '#5ee7ff')
                        + face_y(oy + .8 + .01, ox + .62, ox + .74, z + .3, z + .42, '#ff7ac6'), 'drop', 'led' if q == 2 else None))
        return out
    if name == 'phone':
        return [(top(0.01, ox - 1, oy - 1, ox + 1, oy + 1, PAL['violet'][2]), 'pop', None),
                (B(-.55, -.12, 0, 1.1, .24, 2.1, 'white'), 'grow', None),
                (face_y(oy + .121, ox - .45, ox + .45, .22, 1.95, '#1b1f4b') + face_y(oy + .122, ox - .38, ox + .38, .32, 1.86, 'url(#gscreen)')
                 + face_y(oy + .123, ox - .28, ox + .1, 1.55, 1.68, '#ffffff') + face_y(oy + .123, ox - .28, ox + .26, 1.3, 1.42, 'rgba(255,255,255,.6)'), 'pop', 'led')]
    if name == 'laptop':
        return [(B(-1, -.7, 0, 2, 1.4, .14, 'white'), 'drop', None),
                (top(.141, ox - .8, oy - .5, ox + .8, oy + .3, '#c7cdf5'), 'pop', None),
                (B(-1, -.82, .14, 2, .12, 1.3, 'white'), 'grow', None),
                (face_y(oy - .699, ox - .88, ox + .88, .26, 1.34, '#1b1f4b') + face_y(oy - .698, ox - .8, ox + .8, .32, 1.28, 'url(#gscreen)'), 'pop', 'led')]
    if name == 'factory':
        return [(B(-1.1, -.8, 0, 2.2, 1.6, .9, 'violet'), 'grow', None),
                (B(-1.1, -.8, .9, 1.1, 1.6, .35, 'blue') + B(0, -.8, .9, 1.1, 1.6, .35, 'blue'), 'drop', None),
                (cyl(ox - .5, oy - .3, 1.25, .22, 1.2, 'white') + cyl(ox + .45, oy - .3, 1.25, .2, .9, 'white'), 'grow', None),
                (face_y(oy + .81, ox - .8, ox - .4, .3, .62, '#5ee7ff') + face_y(oy + .81, ox - .1, ox + .3, .3, .62, '#5ee7ff')
                 + face_y(oy + .81, ox + .6, ox + .95, 0, .55, '#25275a'), 'pop', None),
                (ball(ox - .5, oy - .3, 2.75, .28, 'white') + ball(ox - .3, oy - .4, 3.15, .22, 'white'), 'pop', 'smoke')]
    if name == 'house':
        t, l, r = PAL['pink']
        z0, zr = 1.0, 1.9
        roof = (poly([pr(ox - 1.05, oy + .95, z0), pr(ox + 1.05, oy + .95, z0), pr(ox + 1.05, oy, zr), pr(ox - 1.05, oy, zr)], t, ' stroke="rgba(255,255,255,.45)" stroke-width=".03"')
                + poly([pr(ox + 1.05, oy - .95, z0), pr(ox + 1.05, oy + .95, z0), pr(ox + 1.05, oy, zr)], r))
        return [(B(-.9, -.8, 0, 1.8, 1.6, 1.0, 'white'), 'grow', None), (roof, 'drop', None),
                (face_y(oy + .81, ox - .2, ox + .25, 0, .62, '#6343c9') + face_y(oy + .81, ox - .75, ox - .4, .4, .72, '#5ee7ff')
                 + face_x(ox + .91, oy - .5, oy - .1, .4, .72, '#3fc9e8') + face_x(ox + .91, oy + .2, oy + .55, .4, .72, '#3fc9e8'), 'pop', 'led')]
    if name == 'store':
        aw = ''.join(face_y(oy + .82, ox - 1 + k * .4, ox - .6 + k * .4, .95, 1.25, '#ff6fb5' if k % 2 == 0 else '#ffffff') for k in range(5))
        return [(B(-1, -.8, 0, 2, 1.6, 1.3, 'blue'), 'grow', None), (B(-1.05, -.85, 1.3, 2.1, 1.7, .16, 'violet'), 'drop', None),
                (aw, 'pop', None), (face_y(oy + .81, ox - .8, ox - .1, .1, .8, 'url(#gscreen)') + face_y(oy + .81, ox + .15, ox + .7, 0, .8, '#25275a'), 'pop', 'led')]
    if name == 'truck':
        return [(B(-1.3, -.55, .25, 1.75, 1.1, 1.05, 'white'), 'drop', None), (B(.5, -.55, .25, .8, 1.1, .75, 'violet'), 'drop', None),
                (face_x(ox + 1.31, oy - .45, oy + .45, .62, .92, '#5ee7ff') + face_y(oy + .56, ox + .62, ox + 1.1, .62, .9, '#9ff6ff')
                 + face_y(oy + .56, ox - 1.1, ox + .2, .55, .95, '#5b7cf0'), 'pop', None),
                (disc_y(ox - .8, oy + .57, .25, .26, '#1b1f4b') + disc_y(ox + .85, oy + .57, .25, .26, '#1b1f4b')
                 + disc_y(ox - .8, oy + .58, .25, .11, '#b3bcee') + disc_y(ox + .85, oy + .58, .25, .11, '#b3bcee'), 'pop', None)]
    if name == 'coins':
        out = [(cyl(ox + .45, oy + .2, 0, .55, .2, 'gold'), 'drop', None)]
        for q in range(4):
            out.append((cyl(ox - .35, oy - .2, q * .24, .6, .2, 'gold'), 'drop', 'led' if q == 3 else None))
        return out
    if name in ('chart_up', 'chart_down'):
        hs = (.8, 1.6, 2.5) if name == 'chart_up' else (2.5, 1.6, .8)
        out = [(top(0.01, ox - 1.2, oy - .9, ox + 1.2, oy + .9, '#25275a'), 'pop', None)]
        for q, (h, pal) in enumerate(zip(hs, ('cyan', 'violet', 'pink'))):
            out.append((B(-1.05 + q * .75, -.35, 0, .6, .7, h, pal), 'grow', None))
        return out
    if name == 'database':
        out = []
        for q in range(3):
            out.append((cyl(ox, oy, q * .62, .85, .5, 'violet') + poly([pr(ox + .85 * math.cos(a), oy + .85 * math.sin(a), q * .62 + .25) for a in (-math.pi / 4 + math.pi * k / 20 for k in range(21))], 'none', ' stroke="#5ee7ff" stroke-width=".05" fill="none"'), 'drop', 'led' if q == 2 else None))
        return out
    if name == 'cloud':
        return [(top(0.01, ox - .9, oy - .9, ox + .9, oy + .9, '#4a3fa8'), 'pop', None),
                (ball(ox - .5, oy + .1, 1.7, .55, 'white') + ball(ox + .45, oy - .1, 1.75, .6, 'white') + ball(ox, oy, 2.15, .7, 'white')
                 + ball(ox + .1, oy + .3, 1.55, .5, 'white'), 'pop', 'float')]
    if name == 'oil':
        return [(cyl(ox - .3, oy, 0, .7, 1.7, 'dark'), 'grow', None),
                (poly([pr(ox - .3 + .705 * math.cos(a), oy + .705 * math.sin(a), z) for z, a in [(z, a) for z in (.5,) for a in (-math.pi / 4 + math.pi * k / 20 for k in range(21))]]
                      + [pr(ox - .3 + .705 * math.cos(a), oy + .705 * math.sin(a), .72) for a in (3 * math.pi / 4 - math.pi * k / 20 for k in range(21))], '#ffc23d')
                 + poly([pr(ox - .3 + .705 * math.cos(a), oy + .705 * math.sin(a), z) for z, a in [(z, a) for z in (1.15,) for a in (-math.pi / 4 + math.pi * k / 20 for k in range(21))]]
                        + [pr(ox - .3 + .705 * math.cos(a), oy + .705 * math.sin(a), 1.37) for a in (3 * math.pi / 4 - math.pi * k / 20 for k in range(21))], '#ffc23d'), 'pop', None),
                (cyl(ox + .75, oy + .35, 0, .32, .7, 'gold'), 'drop', 'led')]
    if name == 'pump':
        return [(B(-.6, -.45, 0, 1.2, .9, 2.0, 'pink'), 'grow', None),
                (face_y(oy + .46, ox - .45, ox + .45, 1.3, 1.8, '#1b1f4b') + face_y(oy + .47, ox - .38, ox + .38, 1.37, 1.73, 'url(#gscreen)')
                 + face_y(oy + .46, ox - .3, ox + .3, .5, .9, '#ffffff'), 'pop', 'led'),
                (B(.6, -.15, 1.0, .35, .3, .2, 'dark') + B(.85, -.15, .35, .14, .3, .85, 'dark'), 'drop', None),
                (top(0.01, ox - 1, oy - .9, ox + 1, oy + .9, 'rgba(255,255,255,.08)'), 'pop', None)]
    if name == 'tree':
        return [(B(-.18, -.18, 0, .36, .36, 1.0, 'trunk'), 'grow', None), (B(-.8, -.8, .9, 1.6, 1.6, .8, 'green'), 'drop', None),
                (B(-.55, -.55, 1.7, 1.1, 1.1, .6, 'green'), 'drop', None), (B(-.25, -.25, 2.3, .5, .5, .4, 'green'), 'drop', None)]
    if name == 'durian':
        cx, cy = pr(ox, oy, 1.05)
        spikes = ''.join(poly([(cx + .82 * math.cos(a - .12), cy + .9 * math.sin(a - .12)), (cx + 1.08 * math.cos(a), cy + 1.16 * math.sin(a)), (cx + .82 * math.cos(a + .12), cy + .9 * math.sin(a + .12))], '#4fb874')
                         for a in (2 * math.pi * k / 22 for k in range(22)))
        PTS.extend([(cx - 1.1, cy - 1.2), (cx + 1.1, cy + 1.2)])
        tex = ''.join(f'<path d="M{cx + dx - .1:.2f} {cy + dy + .07:.2f}L{cx + dx:.2f} {cy + dy - .07:.2f}L{cx + dx + .1:.2f} {cy + dy + .07:.2f}" fill="none" stroke="#2aa56a" stroke-width=".05" stroke-linecap="round"/>'
                      for dx, dy in ((-.35, -.3), (.2, -.4), (-.05, 0), (.4, .05), (-.4, .3), (.15, .4)))
        return [(top(0.01, ox - .9, oy - .9, ox + .9, oy + .9, '#4a3fa8'), 'pop', None),
                (spikes + f'<ellipse cx="{cx:.3f}" cy="{cy:.3f}" rx=".9" ry="1" fill="url(#rgreen)"/>' + tex
                 + f'<path d="M{cx:.2f} {cy - .95:.2f}L{cx:.2f} {cy - 1.3:.2f}L{cx + .2:.2f} {cy - 1.42:.2f}" fill="none" stroke="#9a6a40" stroke-width=".1" stroke-linecap="round"/>', 'drop', 'float')]
    if name == 'person':
        return [(cyl(ox, oy, 0, .7, .18, 'violet'), 'pop', None), (cyl(ox, oy, .18, .45, 1.1, 'blue'), 'grow', None),
                (ball(ox, oy, 1.75, .42, 'white'), 'drop', 'float')]
    if name == 'parcel':
        return [(B(-.8, -.8, 0, 1.6, 1.6, 1.3, 'kraft'), 'drop', None),
                (top(1.301, ox - .14, oy - .8, ox + .14, oy + .8, '#f8dcb0') + face_y(oy + .81, ox - .14, ox + .14, .5, 1.3, '#f8dcb0')
                 + face_y(oy + .81, ox - .65, ox - .3, .15, .4, '#ffffff'), 'pop', None),
                (B(.95, .2, 0, .6, .6, .5, 'kraft'), 'drop', None)]
    # office
    win = ''.join(face_y(oy + .71, ox - .6 + c * .45, ox - .3 + c * .45, .4 + rr * .55, .75 + rr * .55, '#5ee7ff' if (c + rr) % 3 else '#9ff6ff') for c in range(3) for rr in range(5))
    win += ''.join(face_x(ox + .76, oy - .55 + c * .45, oy - .25 + c * .45, .4 + rr * .55, .75 + rr * .55, '#3fc9e8') for c in range(3) for rr in range(5))
    return [(B(-.75, -.7, 0, 1.5, 1.4, 3.2, 'blue'), 'grow', None), (win, 'pop', 'led'), (B(-.45, -.4, 3.2, .9, .8, .3, 'violet'), 'drop', None)]


DEFS = ('<svg width="0" height="0" style="position:absolute"><defs>'
        + ''.join(f'<linearGradient id="g{k}" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{v[1]}"/><stop offset="1" stop-color="{v[2]}"/></linearGradient>'
                  f'<radialGradient id="r{k}" cx=".35" cy=".3" r=".75"><stop offset="0" stop-color="{v[0]}"/><stop offset=".6" stop-color="{v[1]}"/><stop offset="1" stop-color="{v[2]}"/></radialGradient>' for k, v in PAL.items())
        + '<linearGradient id="gscreen" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#7cf0ff"/><stop offset="1" stop-color="#6b5cff"/></linearGradient>'
        + '</defs></svg>')


def build(scenes):
    N = len(scenes)
    default_objs = [['phone', 'cloud', 'server'], ['factory', 'truck', 'store'], ['person', 'laptop'], ['coins', 'chart_up'],
                    ['database'], ['house', 'parcel', 'person']]
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(11.0, max(4.5, 2.8 + chars / 13)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        objs = sc['objects'] or default_objs[si % len(default_objs)]
        lines, n = sc['lines'], len(lines := sc['lines'])

        # ---- text block (top, left aligned)
        cap = min(76 if sc['broll'] else 96, int(400 / (1.16 * n + (.5 if sc['label'] else 0))))
        fits = [int(TW / max(tw(l['text'], 1), 1e-6)) for l in lines]
        base = max(34, min([cap] + [f for f in fits if f >= cap * .62]))   # an over-long line shrinks alone
        sizes = [max(34, min(base, f)) for f in fits]
        y = TOP
        txt, tj = '', ''
        if sc['label']:
            txt += (f'<div class="label" id="{p}lab" style="left:{TX}px;top:{y}px"><svg width="26" height="28" viewBox="0 0 26 28"><path d="M13 0L26 7L13 14L0 7Z" fill="#9ff6ff"/><path d="M0 7L13 14V28L0 21Z" fill="#3fc9e8"/><path d="M26 7L13 14V28L26 21Z" fill="#1f97c2"/></svg>'
                    f'<span>{html.escape(cut(sc["label"], 600, 26, _W7))}</span></div>')
            tj += f'tl.fromTo("#{p}lab",{{x:-30,opacity:0}},{{x:0,opacity:1,duration:.4,ease:"power3.out",immediateRender:false}},{s + .1:.2f});\n'
            y += 52
        for j, l in enumerate(lines):
            px = sizes[j]; lh = px * 1.16
            text = cut(l['text'], TW, px)
            hl = l['hl'] if l['hl'] and l['hl'].lower() in text.lower() else None
            if hl:
                k = text.lower().find(hl.lower())
                inner = (html.escape(text[:k]) + f'<span class="hl" style="color:{l["hlc"]}">{html.escape(text[k:k + len(hl)])}'
                         f'<i id="{p}g{j}" style="background:{l["hlc"]}"></i></span>' + html.escape(text[k + len(hl):]))
                tj += f'tl.fromTo("#{p}g{j}",{{scaleX:0}},{{scaleX:1,duration:.5,ease:"power3.inOut",immediateRender:false}},{s + .55 + .12 * j:.2f});\n'
            else:
                inner = html.escape(text)
            txt += (f'<div class="mask" style="left:{TX}px;top:{y:.0f}px;height:{lh + px * .12:.0f}px"><div class="row" id="{p}t{j}" style="height:{lh:.0f}px;line-height:{lh:.0f}px;font-size:{px}px;color:{l["color"]}">{inner}</div></div>')
            tj += f'tl.fromTo("#{p}t{j}",{{yPercent:110}},{{yPercent:0,duration:.55,ease:"power3.out",immediateRender:false}},{s + .2 + .12 * j:.2f});\n'
            if si < N - 1:
                tj += f'tl.to("#{p}t{j}",{{yPercent:-110,duration:.35,ease:"power2.in"}},{s + d - .45 + .04 * j:.2f});\n'
            y += lh
        if sc['label'] and si < N - 1:
            tj += f'tl.to("#{p}lab",{{opacity:0,duration:.3}},{s + d - .45:.2f});\n'
        art_top = y + 40
        if sc['broll']:   # the cutaway takes the art zone instead of the isometric build
            bh, bc, bjs = render_broll(sc['broll'], si, s, d, THEME, (90, art_top, 900, 1030 - art_top))
            bcss = bcss or bc
            body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">{txt}{bh}</div>\n'
            js += tj + bjs
            if si < N - 1:
                js += f'tl.to("#br{si}_",{{y:"+=60",opacity:0,duration:.45,ease:"power2.in"}},{s + d - .5:.2f});\n'
            start += d
            continue

        # ---- isometric build
        PTS.clear()
        no = len(objs)
        gap = 3.5
        slots = [(i * gap, 0.0) for i in range(no)]
        x_max = slots[-1][0]
        plat = box(-1.7, -1.6, -.42, x_max + 3.4, 3.2, .42, 'dark', edge=False)
        plat += top(0.0, -1.7, -1.6, x_max + 1.7, 1.6, 'none', ' stroke="#5ee7ff" stroke-width=".05" stroke-opacity=".8"')
        grid = ''.join(f'<line x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{b[0]:.3f}" y2="{b[1]:.3f}"/>' for a, b in
                       [(pr(gx, -1.6, 0), pr(gx, 1.6, 0)) for gx in [(-1.7 + k * .8) for k in range(1, int((x_max + 3.4) / .8))]]
                       + [(pr(-1.7, gy, 0), pr(x_max + 1.7, gy, 0)) for gy in (-.8, 0, .8)])
        objsvg, prims = [], []
        for i, (name, (ox, oy)) in enumerate(zip(objs, slots)):
            parts = obj(name, ox, oy)
            g = ''
            for q, (svg, mode, tag) in enumerate(parts):
                pid = f'{p}o{i}p{q}'
                g += f'<g id="{pid}">{svg}</g>'
                prims.append((pid, mode, tag, i))
            objsvg.append(g)
        flows = ''
        if sc['flow'] and no > 1:
            for i in range(no - 1):
                a, b = pr(slots[i][0] + 1.3, 0, 0.02), pr(slots[i + 1][0] - 1.35, 0, 0.02)
                c1, c2, c3 = pr(slots[i + 1][0] - 1.75, -.32, .02), pr(slots[i + 1][0] - 1.35, 0, .02), pr(slots[i + 1][0] - 1.75, .32, .02)
                flows += (f'<line id="{p}f{i}" x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{a[0]:.3f}" y2="{a[1]:.3f}" stroke="#5ee7ff" stroke-width=".09" stroke-dasharray=".22 .16" stroke-linecap="round"/>'
                          f'<polyline id="{p}c{i}" points="{c1[0]:.3f},{c1[1]:.3f} {c2[0]:.3f},{c2[1]:.3f} {c3[0]:.3f},{c3[1]:.3f}" fill="none" stroke="#5ee7ff" stroke-width=".11" stroke-linecap="round" stroke-linejoin="round"/>'
                          f'<polygon id="{p}k{i}" points="0,-.13 .22,0 0,.13 -.22,0" fill="#ffffff" transform="translate({a[0]:.3f} {a[1]:.3f})" opacity="0"/>')
                prims.append((f'{p}f{i}', 'flow', (a, b), -1))
        # fit into the art zone
        xs, ys = [q[0] for q in PTS], [q[1] for q in PTS]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        zone_h = 1040 - art_top
        k = min(840 / bw, zone_h / bh, 118)
        tx = 540 - (min(xs) + bw / 2) * k
        ty = art_top + zone_h / 2 - (min(ys) + bh / 2) * k
        tags = ''
        if sc['labels']:
            for i, lab in enumerate(sc['labels'][:no]):
                if not lab.strip(): continue
                ox, oy = slots[i]
                hx, hy = pr(ox + 1.25, oy + 1.25, 0)
                sx, sy = tx + hx * k, ty + hy * k
                t = cut(' '.join(lab.split()), 150, 24, _W7)
                wdt = tw(t, 24, _W7) + 30
                tags += f'<div class="tag" id="{p}l{i}" style="left:{sx - wdt / 2:.0f}px;top:{sy + 6:.0f}px;width:{wdt:.0f}px">{html.escape(t)}</div>'
        svg = (f'<svg class="iso" width="1080" height="1080" viewBox="0 0 1080 1080"><g id="{p}a" transform="translate({tx:.1f} {ty:.1f}) scale({k:.2f})">'
               f'<g id="{p}pl">{plat}<g stroke="rgba(94,231,255,.16)" stroke-width=".025">{grid}</g></g>{flows}{"".join(objsvg)}</g></svg>')
        body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">{txt}{svg}{tags}</div>\n'

        # ---- build timeline
        t = s + .25
        tj += f'tl.fromTo("#{p}pl",{{y:1.2,opacity:0}},{{y:0,opacity:1,duration:.5,ease:"power3.out",immediateRender:false}},{t:.2f});\n'
        t += .4
        nb = sum(1 for pr_ in prims if pr_[1] != 'flow')
        budget = max(1.0, min(2.6, d - 2.2))
        step = budget / max(1, nb)
        idle_from = s + d - .5
        for pid, mode, tag, oi in prims:
            if mode == 'drop':
                tj += f'tl.fromTo("#{pid}",{{y:-2.2,opacity:0}},{{y:0,opacity:1,duration:.45,ease:"bounce.out",immediateRender:false}},{t:.2f});\n'
            elif mode == 'grow':
                tj += f'tl.fromTo("#{pid}",{{scaleY:0,transformOrigin:"50% 100%"}},{{scaleY:1,transformOrigin:"50% 100%",duration:.5,ease:"back.out(1.6)",immediateRender:false}},{t:.2f});\n'
            elif mode == 'pop':
                tj += f'tl.fromTo("#{pid}",{{scale:0,opacity:0,transformOrigin:"50% 50%"}},{{scale:1,opacity:1,transformOrigin:"50% 50%",duration:.35,ease:"back.out(2.5)",immediateRender:false}},{t:.2f});\n'
            elif mode == 'flow':
                a, b = tag
                i = int(pid.split('f')[-1])
                tj += f'tl.fromTo("#{pid}",{{attr:{{x2:{a[0]:.3f},y2:{a[1]:.3f}}}}},{{attr:{{x2:{b[0]:.3f},y2:{b[1]:.3f}}},duration:.4,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
                tj += f'tl.fromTo("#{p}c{i}",{{opacity:0}},{{opacity:1,duration:.2,immediateRender:false}},{t + .35:.2f});\n'
                p0 = t + .5
                reps = int((s + d - .6 - p0) / .9)
                if reps >= 1:
                    tj += f'tl.fromTo("#{p}k{i}",{{x:0,y:0,opacity:1}},{{x:{b[0] - a[0]:.3f},y:{b[1] - a[1]:.3f},duration:.9,ease:"none",repeat:{reps - 1},immediateRender:false}},{p0:.2f});\n'
                    tj += f'tl.set("#{p}k{i}",{{opacity:0}},{p0 + .9 * reps:.2f});\n'
                t += .15
                continue
            if tag == 'led':
                tj += f'tl.fromTo("#{pid}",{{filter:"brightness(1)"}},{{filter:"brightness(1.35)",duration:.5,ease:"sine.inOut",yoyo:true,repeat:{max(1, int((idle_from - t - .6) / .5)) | 1},immediateRender:false}},{t + .6:.2f});\n'
            elif tag == 'float':
                tj += f'tl.to("#{pid}",{{y:-.18,duration:.8,ease:"sine.inOut",yoyo:true,repeat:{max(1, int((idle_from - t - .5) / .8)) | 1}}},{t + .5:.2f});\n'
            elif tag == 'smoke':
                tj += f'tl.to("#{pid}",{{y:-.35,opacity:.4,duration:1.1,ease:"sine.inOut",yoyo:true,repeat:{max(1, int((idle_from - t - .5) / 1.1)) | 1}}},{t + .5:.2f});\n'
            t += step
        for i in range(no):
            if sc['labels'] and i < len(sc['labels']) and sc['labels'][i].strip():
                tj += f'tl.fromTo("#{p}l{i}",{{y:12,opacity:0}},{{y:0,opacity:1,duration:.35,ease:"power2.out",immediateRender:false}},{s + .9 + i * step * 3:.2f});\n'
        if si < N - 1:
            tj += f'tl.to("#{p}a",{{y:"+=60",opacity:0,duration:.45,ease:"power2.in"}},{s + d - .5:.2f});\n'
            tj += f'tl.to("#{p} .tag",{{opacity:0,duration:.3}},{s + d - .5:.2f});\n'
        js += tj
        start += d

    # background drifting wire cubes
    cubes, seed = '', 5
    for q in range(7):
        seed = (seed * 1103515245 + 12345) % 2147483648
        x = 60 + (seed % 960)
        seed = (seed * 1103515245 + 12345) % 2147483648
        y = 80 + (seed % 900)
        sz = 18 + q % 3 * 10
        cubes += (f'<svg class="cube" id="cb{q}" style="left:{x}px;top:{y}px" width="{sz * 2}" height="{sz * 2.2:.0f}" viewBox="0 0 26 28">'
                  f'<path d="M13 1L25 7.5V20.5L13 27L1 20.5V7.5Z M1 7.5L13 14L25 7.5 M13 14V27" fill="none" stroke="rgba(150,200,255,.22)" stroke-width="1.2"/></svg>')
        js += f'tl.fromTo("#cb{q}",{{y:0,rotation:0}},{{y:{-80 - q * 15},rotation:{20 if q % 2 else -20},duration:{total:.2f},ease:"none",immediateRender:false}},0);\n'
    seen, sets = set(), ''
    for sel, frm in re.findall(r'tl\.fromTo\("(#s\d+[^"]*)",(\{(?:[^{}]|\{[^{}]*\})*\})', js):
        if sel not in seen:
            seen.add(sel); sets += f'tl.set("{sel}",{frm},0);'
    return total, PAGE.format(total=total, body=body, cubes=cubes, defs=DEFS, js=sets + '\n' + js, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&display=swap" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#161a46}}
#bg{{position:absolute;inset:0;background:radial-gradient(ellipse 75% 60% at 50% 62%,#3b2f86 0%,#232062 45%,#141842 100%)}}
#grid{{position:absolute;inset:0;background:repeating-linear-gradient(30deg,rgba(140,170,255,.07) 0 1px,transparent 1px 62px),repeating-linear-gradient(150deg,rgba(140,170,255,.07) 0 1px,transparent 1px 62px);
  -webkit-mask-image:radial-gradient(ellipse 70% 60% at 50% 60%,#000 30%,transparent 100%)}}
.cube{{position:absolute}}
.scene{{position:absolute;inset:0}}
.iso{{position:absolute;left:0;top:0;overflow:visible}}
.mask{{position:absolute;width:{tw}px;overflow:hidden}}
.row{{white-space:nowrap;font-family:"Manrope",sans-serif;font-weight:800;letter-spacing:-.02em;text-shadow:0 4px 18px rgba(20,10,80,.5)}}
.hl{{position:relative;display:inline-block}}
.hl i{{position:absolute;left:0;right:0;bottom:.06em;height:.09em;border-radius:.05em;transform-origin:0 50%;box-shadow:0 0 14px currentColor}}
.label{{position:absolute;height:40px;display:flex;align-items:center;gap:12px;font-family:"Manrope",sans-serif;font-weight:700;font-size:26px;letter-spacing:.16em;color:#9ff6ff;white-space:nowrap}}
.tag{{position:absolute;height:38px;line-height:38px;text-align:center;border-radius:19px;background:rgba(20,22,70,.78);border:2px solid rgba(94,231,255,.55);
  font-family:"Manrope",sans-serif;font-weight:700;font-size:24px;color:#fff;white-space:nowrap}}
{bcss}</style></head><body>
{defs}
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div><div id="grid"></div>{cubes}</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{tw}', str(TW + 40))


def main():
    ap = argparse.ArgumentParser(description='Style 27 isometric 2D explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm27.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
