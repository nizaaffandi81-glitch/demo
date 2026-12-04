#!/usr/bin/env python3
"""Style 26: whiteboard hand-drawn explainer (no footage, silent), 1:1 1080x1080. Made for step-by-step tutorials.
A white whiteboard in an aluminium frame. A cartoon hand holding a marker draws each scene: first an optional
circled step number, then a marker illustration stroke by stroke (bulb, gear, phone, chart, house, durian...),
then it writes the lines in Caveat handwriting and swooshes a marker underline under the key phrase. At the end
of a scene a felt eraser wipes the board clean (faint ghost smudges stay for a moment, like a real board).

Usage: python3 scripts/make_m26.py --content content.json [--out engine/m26.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m26.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                                    required
  seconds  scene length, 2-15                                                                 optional; default from text
  drawing  marker illustration drawn above the text: idea | gear | phone | laptop | money | up | down | clock |
           checklist | target | fuel | durian | tree | house | person | car | warning | question | heart | none
           (none = text uses the whole board)                                                 optional; rotates
  step     step number written in a circle at the top-left, 1-99                              optional
  broll    an animated cutaway in marker style (black outlines on white, Caveat labels): it takes the place of
           the drawing (a scene has drawing OR broll, not both); lines become a compact title (1-2 lines) under
           it, still written by the hand. +2.4 s on the default scene length.                  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
           icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                  clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                                  required
  color            black | blue | red | green | orange | purple | "#rrggbb"   (marker colour)  default black
  highlight        a word/phrase inside text, underlined with a marker swoosh                 optional
  highlight_color  same colour names or hex                                                   default red
Example:
  {"scenes": [
    {"lines": ["Kenapa harga", {"text": "petrol naik?", "highlight": "naik"}], "drawing": "fuel"},
    {"lines": ["Minyak dunia mahal"], "drawing": "up", "step": 1}]}
Rules: any total length (no limit). One row per line in a fixed text zone under the drawing; one common size from the
measured widths and line count, a much longer line shrinks on its own; below the minimum size a line is cut with "…". If a scene is
short, the drawing and writing simply go faster. Malay by default; any Latin script.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK = {'black': '#1f1f24', 'blue': '#1e5bd8', 'red': '#e0332f', 'green': '#1f9d55', 'orange': '#ee8300', 'purple': '#7b3fc4'}
K, BL, RD, GR, OR, YE = INK['black'], INK['blue'], INK['red'], INK['green'], INK['orange'], '#f2c200'
DRAWINGS = ('idea', 'gear', 'phone', 'laptop', 'money', 'up', 'down', 'clock', 'checklist', 'target', 'fuel', 'durian',
            'tree', 'house', 'person', 'car', 'warning', 'question', 'heart', 'none')
_C = ''.join(chr(i) for i in range(32, 127))
_W = dict(zip(_C, map(int, ('24 21 24 56 45 60 56 12 33 33 36 45 20 33 20 33 45 45 45 45 45 43 47 45 45 44 20 20 45 45 45 37 64 51 52 49 58 53 47 50 57 42 32 51 40 73 59 51 47 51 51 48 44 49 49 71 52 49 52 33 33 33 45 45 35 43 44 37 40 33 25 36 47 20 21 37 18 58 46 36 38 38 36 35 33 37 33 52 34 34 32 33 33 33 45').split())))
ART_X, ART_Y, ART_W, ART_H = 330, 64, 420, 380
TEXT_W = 920
BR_BOX = (200, 60, 680, 500)   # b-roll where the drawing goes (clear of the step circle), title under it
THEME = dict(font='"Caveat",cursive', ink=K, accent=BL, accent2='#7aa7f0', warm=RD, gold=YE, ok=GR, card='#ffffff',
             card_line=K, shadow='none', drop='none', radius=.12, stroke=1.3, icon_mode='outline', ease_in='power2.out',
             label_weight=700, year_weight=700, tracking='0', paper='#fbfbfc', paper_dot='#e4e6ea', paper_line=K, wave=BL,
             measure=lambda t, px, wt: tw(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def tw(text, px):
    return sum(_W.get(c, 45) for c in text) * px / 100 * 1.03


def cut(text, maxw, px):
    if tw(text, px) <= maxw: return text
    while len(text) > 1 and tw(text + '…', px) > maxw: text = text[:-1]
    return text.rstrip() + '…'


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in INK: return INK[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: colour '{v}' must be one of {', '.join(INK)} or a hex like #1e5bd8")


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or K,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), f'{lw} highlight_color') or RD})
        dr = sc.get('drawing')
        if dr is not None:
            dr = str(dr).strip().lower()
            if dr not in DRAWINGS: die(f'{w}: "drawing" must be one of {", ".join(DRAWINGS)}')
        step = sc.get('step')
        if step is not None and (isinstance(step, bool) or not isinstance(step, int) or not 1 <= step <= 99): die(f'{w}: "step" must be a whole number from 1 to 99')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and dr not in (None, 'none'): die(f'{w}: use only one of "drawing" or "broll" (the b-roll replaces the drawing)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'drawing': dr, 'step': step, 'broll': broll})
    return out


# ---------------------------------------------------------------- marker strokes: (svg, bbox, start, end)
def nums(d):
    return [float(x) for x in re.findall(r'-?\d+\.?\d*', d)]


def P(d, col=K, w=9, fill='none', op=1):
    n = nums(d)
    xs, ys = n[0::2], n[1::2]
    svg = f'<path d="{d}" fill="{fill}" fill-opacity="{op}" stroke="{col if fill == "none" else "none"}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    return (svg, (min(xs), min(ys), max(xs), max(ys)), (n[0], n[1]), (n[-2], n[-1]))


def O(cx, cy, r, col=K, w=9, fill='none', op=1):
    svg = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" fill-opacity="{op}" stroke="{col if fill == "none" else "none"}" stroke-width="{w}"/>'
    return (svg, (cx - r, cy - r, cx + r, cy + r), (cx - r, cy), (cx + r, cy))


def T(x, y, text, size, col=K):
    wd = tw(text, size)
    return (f'<text x="{x}" y="{y}" text-anchor="middle" font-family="Caveat" font-weight="700" font-size="{size}" fill="{col}">{html.escape(text)}</text>',
            (x - wd / 2, y - size * .8, x + wd / 2, y + size * .15), (x - wd / 2, y - size * .3), (x + wd / 2, y - size * .3))


def ring(cx, cy, r1, r2, n):
    pts = []
    for k in range(n * 4):
        a = 2 * math.pi * k / (n * 4)
        r = r2 if (k % 4) in (1, 2) else r1
        pts.append(f'{cx + r * math.cos(a):.0f} {cy + r * math.sin(a):.0f}')
    return 'M' + ' L'.join(pts) + ' Z'


def drawing(name):
    if name == 'idea':
        bulb = 'M178 292 C178 252 128 232 128 160 C128 100 168 60 210 60 C252 60 292 100 292 160 C292 232 242 252 242 292 Z'
        return [P(bulb, fill=YE, op=.45), P(bulb), P('M182 314 L238 314 M188 336 L232 336 M198 358 L222 358'),
                P('M188 238 L198 180 L210 212 L222 180 L232 238', OR, 7), P('M84 118 L54 98 M74 182 L38 182 M336 118 L366 98 M346 182 L382 182', OR, 8)]
    if name == 'gear':
        return [P(ring(200, 190, 112, 142, 9), fill=BL, op=.18), P(ring(200, 190, 112, 142, 9)), O(200, 190, 46),
                P(ring(350, 318, 34, 48, 6), GR, 7), P('M40 60 C60 30 100 20 130 30 M118 18 L132 32 L116 44', RD, 7)]
    if name == 'phone':
        return [P('M150 30 L270 30 C284 30 292 38 292 52 L292 334 C292 348 284 356 270 356 L150 356 C136 356 128 348 128 334 L128 52 C128 38 136 30 150 30 Z'),
                P('M146 68 L274 68 L274 300 L146 300 Z', BL, 6), P('M166 90 L196 90 L196 120 L166 120 Z M224 90 L254 90 L254 120 L224 120 Z M166 146 L196 146 L196 176 L166 176 Z M224 146 L254 146 L254 176 L224 176 Z', BL, 0, fill=BL, op=.5),
                O(210, 328, 12, K, 6), P('M172 220 L248 220 M172 250 L230 250', K, 7), P('M320 80 C340 100 340 130 320 150 M346 60 C376 96 376 134 346 170', RD, 7)]
    if name == 'laptop':
        return [P('M106 70 L314 70 L314 230 L106 230 Z'), P('M124 88 L296 88 L296 212 L124 212 Z', BL, 6, fill=BL, op=.15),
                P('M144 190 L184 150 L214 172 L270 112', GR, 8), P('M244 110 L272 110 L272 136', GR, 8),
                P('M60 252 L360 252 L392 296 L28 296 Z'), P('M180 276 L240 276', K, 7)]
    if name == 'money':
        return [P('M40 90 L320 70 L334 240 L54 262 Z', GR, 9), P('M40 90 L320 70 L334 240 L54 262 Z', GR, 0, fill=GR, op=.15), O(187, 166, 54, GR, 7),
                T(187, 186, 'RM', 52, GR), P('M268 300 C268 286 388 286 388 300 C388 314 268 314 268 300 M268 300 L268 330 C268 344 388 344 388 330 L388 300', OR, 8),
                P('M280 268 C280 254 392 254 392 268 C392 282 280 282 280 268', OR, 8)]
    if name in ('up', 'down'):
        c = GR if name == 'up' else RD
        line = 'M96 292 L160 226 L218 254 L330 112' if name == 'up' else 'M96 112 L160 178 L218 150 L330 292'
        head = 'M288 106 L334 108 L334 154' if name == 'up' else 'M288 298 L334 296 L334 250'
        return [P('M70 40 L70 330 L380 330'), P('M110 330 L110 300 M170 330 L170 280 M230 330 L230 290 M290 330 L290 260', K, 7), P(line, c, 11), P(head, c, 11)]
    if name == 'clock':
        ticks = ' '.join(f'M{200 + 112 * math.sin(k * math.pi / 6):.0f} {200 - 112 * math.cos(k * math.pi / 6):.0f} L{200 + 128 * math.sin(k * math.pi / 6):.0f} {200 - 128 * math.cos(k * math.pi / 6):.0f}' for k in range(12))
        return [O(200, 200, 150), P(ticks, K, 7), P('M200 200 L200 104', BL, 10), P('M200 200 L268 236', RD, 9), O(200, 200, 10, K, 0, fill=K),
                P('M340 50 L372 30 M350 86 L388 80', OR, 7)]
    if name == 'checklist':
        return [P('M104 40 L316 40 L316 356 L104 356 Z'), P('M170 26 L250 26 L250 58 L170 58 Z', K, 7),
                P('M130 100 L160 100 L160 130 L130 130 Z M130 180 L160 180 L160 210 L130 210 Z M130 260 L160 260 L160 290 L130 290 Z', K, 6),
                P('M184 116 L290 116 M184 196 L280 196 M184 276 L270 276', K, 7), P('M128 112 L144 128 L172 88 M128 192 L144 208 L172 168', GR, 9), P('M130 262 L162 292 M162 262 L130 292', RD, 8)]
    if name == 'target':
        return [O(190, 200, 150), O(190, 200, 100, RD), O(190, 200, 50), O(190, 200, 22, RD, 0, fill=RD),
                P('M392 10 L200 192', K, 9), P('M392 10 L372 8 M392 10 L394 30 M378 0 L364 14 M406 24 L392 38', K, 7)]
    if name == 'fuel':
        return [P('M120 60 L250 60 L250 340 L120 340 Z', RD), P('M140 84 L230 84 L230 150 L140 150 Z', K, 7), P('M96 344 L276 344', K, 11),
                P('M250 120 L290 120 C306 120 312 132 312 146 L312 250 C312 276 348 276 348 250 L348 130 L320 98', K, 8),
                P('M185 190 C168 216 162 228 162 240 C162 256 174 266 185 266 C196 266 208 256 208 240 C208 228 202 216 185 190 Z', OR, 7, fill=OR, op=.35)]
    if name == 'durian':
        pts = []
        for k in range(36):
            a = 2 * math.pi * k / 36
            r = 1.0 if k % 2 else 1.14
            pts.append(f'{205 + 128 * r * math.cos(a):.0f} {210 + 140 * r * math.sin(a):.0f}')
        spiky = 'M' + ' L'.join(pts) + ' Z'
        tex = ' '.join(f'M{x - 12} {y + 8} L{x} {y - 8} L{x + 12} {y + 8}' for x, y in ((160, 160), (220, 150), (190, 210), (250, 210), (150, 260), (215, 270), (270, 140)))
        return [P(spiky, fill=GR, op=.25), P(spiky, GR, 8), P(tex, GR, 6), P('M205 70 L205 30 L232 14', '#7a4a1e', 10)]
    if name == 'tree':
        crown = 'M120 220 C70 220 60 150 110 136 C100 80 170 50 200 84 C230 40 310 60 300 120 C360 130 360 214 300 220 Z'
        return [P(crown, fill=GR, op=.25), P(crown, GR, 9), P('M186 220 L180 350 M234 220 L240 350 M180 350 L240 350 M210 260 L248 236', '#7a4a1e', 9),
                O(160, 160, 12, RD, 0, fill=RD), O(250, 120, 12, RD, 0, fill=RD), O(270, 186, 12, RD, 0, fill=RD), P('M40 350 L380 350', K, 7)]
    if name == 'house':
        return [P('M110 180 L110 340 L310 340 L310 180'), P('M80 196 L210 70 L340 196', RD, 11), P('M184 340 L184 260 L236 260 L236 340', K, 8),
                P('M130 210 L170 210 L170 244 L130 244 Z M250 210 L290 210 L290 244 L250 244 Z', BL, 7), P('M270 110 L270 70 L296 70 L296 136', K, 8),
                P('M300 60 C310 40 296 30 306 12', '#8a8f99', 6)]
    if name == 'person':
        return [O(200, 90, 44), P('M184 92 C192 104 208 104 216 92', K, 6), P('M200 134 L200 252'), P('M200 252 L160 350 M200 252 L240 350'),
                P('M200 160 L150 230 M200 160 L270 100', K, 9), P('M282 70 L320 40 M294 96 L340 92', OR, 7)]
    if name == 'car':
        return [P('M50 260 L50 214 C50 200 60 192 74 190 L110 184 L150 132 C158 122 168 118 182 118 L252 118 C266 118 276 124 284 134 L318 184 L344 190 C360 194 370 204 370 220 L370 260 Z', BL),
                P('M166 180 L184 148 L218 148 L218 180 Z M240 148 L262 148 L284 180 L240 180 Z', BL, 6), O(120, 264, 34), O(300, 264, 34), P('M20 304 L400 304', K, 6),
                P('M10 230 L36 230 M4 256 L30 256', '#8a8f99', 6)]
    if name == 'warning':
        return [P('M210 40 L370 320 L50 320 Z', RD, 11), P('M210 40 L370 320 L50 320 Z', RD, 0, fill=YE, op=.4), P('M210 130 L210 230', K, 16), O(210, 276, 11, K, 0, fill=K)]
    if name == 'question':
        return [P('M140 130 C140 70 190 46 220 46 C268 46 296 80 296 120 C296 170 230 180 220 230 L220 262', BL, 16), O(220, 314, 13, BL, 0, fill=BL),
                P('M64 90 C64 68 100 64 100 88 C100 104 82 108 82 124', K, 7), O(82, 146, 5, K, 0, fill=K), P('M344 200 C344 178 380 174 380 198 C380 214 362 218 362 234', K, 7), O(362, 256, 5, K, 0, fill=K)]
    # heart
    hp = 'M210 330 C130 270 70 220 70 150 C70 100 108 70 148 70 C178 70 200 90 210 116 C220 90 242 70 272 70 C312 70 350 100 350 150 C350 220 290 270 210 330 Z'
    return [P(hp, fill=RD, op=.3), P(hp, RD, 10), P('M120 140 C124 116 140 104 158 104', K, 6), P('M40 70 L60 90 M380 70 L360 90 M30 200 L56 200', OR, 7)]


def hand_svg():
    """cartoon hand holding a marker; marker tip at (0,0), arm off to the bottom-right."""
    return ('<svg width="10" height="10" style="position:absolute;left:0;top:0;overflow:visible"><g transform="rotate(-35)">'
            '<path d="M-6 26 L0 0 L6 26 Z" fill="#222"/><path d="M-14 26 L14 26 L16 60 L-16 60 Z" fill="#9aa0a8" stroke="#222" stroke-width="4" stroke-linejoin="round"/>'
            '<rect x="-17" y="58" width="34" height="170" rx="8" fill="#e8e9ec" stroke="#222" stroke-width="4"/><rect x="-17" y="190" width="34" height="38" rx="6" fill="#d23" stroke="#222" stroke-width="4"/>'
            '<path d="M-30 152 C-62 152 -70 112 -46 100 C-34 94 -20 98 -14 104 L-14 92 C-14 76 18 74 22 92 L24 104 C40 96 60 104 60 126 L58 218 C58 252 36 270 8 270 L-26 270 C-50 270 -60 252 -60 228 L-58 168 C-58 158 -44 152 -30 152 Z" fill="#ffd4b0" stroke="#222" stroke-width="5" stroke-linejoin="round"/>'
            '<path d="M-14 104 C-14 120 -12 128 -6 134 M24 104 C22 120 26 130 32 136 M-58 184 C-40 186 -24 182 -12 172" fill="none" stroke="#222" stroke-width="4" stroke-linecap="round"/>'
            '<path d="M-46 100 C-54 116 -46 132 -30 136 C-18 140 -6 132 -6 120" fill="#ffd4b0" stroke="#222" stroke-width="5" stroke-linejoin="round"/>'
            '<path d="M-60 262 L-58 440 L74 440 L60 256 C40 272 -30 278 -60 262 Z" fill="#3d6fd8" stroke="#222" stroke-width="5" stroke-linejoin="round"/>'
            '<path d="M-62 262 C-30 280 40 276 62 256 L64 284 C40 304 -30 306 -62 290 Z" fill="#fff" stroke="#222" stroke-width="5" stroke-linejoin="round"/>'
            '</g></svg>')


def build(scenes):
    N = len(scenes)
    default_dr = ['idea', 'checklist', 'gear', 'phone', 'target', 'house', 'clock', 'heart']
    for si, sc in enumerate(scenes):
        sc['dr'] = 'none' if sc['broll'] else sc['drawing'] or default_dr[si % len(default_dr)]
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(12.0, max(4.5, 2.8 + chars / 12 + (1.4 if sc['dr'] != 'none' else 0))), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        segs = []   # (element id, clip from, clip to, tip from (x,y), tip to (x,y), weight)
        parts = ''
        # ---- step number in a circle
        if sc['step']:
            cx, cy = 118, 118
            parts += (f'<svg class="art" id="{p}n0" width="240" height="240" style="left:0;top:0"><path d="M{cx + 6} {cy - 62} C{cx + 70} {cy - 60} {cx + 72} {cy + 58} {cx} {cy + 62} C{cx - 70} {cy + 60} {cx - 68} {cy - 56} {cx - 10} {cy - 66}" fill="none" stroke="{RD}" stroke-width="8" stroke-linecap="round"/></svg>'
                      f'<div class="art num" id="{p}n1" style="left:{cx - 60}px;top:{cy - 58}px;color:{RD};font-size:{100 if sc["step"] < 10 else 74}px">{sc["step"]}</div>')
            segs.append((f'{p}n0', 'inset(0px 0px 100% 0px)', 'inset(0px 0px 0% 0px)', (cx + 6, cy - 62), (cx - 10, cy + 40), 1.0))
            segs.append((f'{p}n1', 'inset(0px 100% 0px 0px)', 'inset(0px 0% 0px 0px)', (cx - 30, cy - 10), (cx + 30, cy + 10), .7))
        # ---- illustration strokes
        if sc['dr'] != 'none':
            for q, (svg, (x0, y0, x1, y1), a, b) in enumerate(drawing(sc['dr'])):
                pad = 10
                x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(ART_W, x1 + pad), min(ART_H, y1 + pad)
                sid = f'{p}d{q}'
                parts += f'<svg class="art" id="{sid}" width="{ART_W}" height="{ART_H}" viewBox="0 0 {ART_W} {ART_H}" style="left:{ART_X}px;top:{ART_Y}px">{svg}</svg>'
                R, B = ART_W - x1, ART_H - y1
                if x1 - x0 >= y1 - y0:
                    c0, c1 = f'inset({y0:.0f}px {ART_W - x0:.0f}px {B:.0f}px {x0:.0f}px)', f'inset({y0:.0f}px {R:.0f}px {B:.0f}px {x0:.0f}px)'
                    ta, tb = (x0, a[1]), (x1, b[1])
                else:
                    c0, c1 = f'inset({y0:.0f}px {R:.0f}px {ART_H - y0:.0f}px {x0:.0f}px)', f'inset({y0:.0f}px {R:.0f}px {B:.0f}px {x0:.0f}px)'
                    ta, tb = (a[0], y0), (b[0], y1)
                wgt = min(1.0, max(.35, ((x1 - x0) + (y1 - y0)) / 420))
                segs.append((sid, c0, c1, (ART_X + ta[0], ART_Y + ta[1]), (ART_X + tb[0], ART_Y + tb[1]), wgt))
        # ---- text rows
        lines, n = sc['lines'], len(sc['lines'])
        zt, zh = (470, 560) if sc['dr'] != 'none' else (560, 470) if sc['broll'] else ((230 if sc['step'] else 90), (790 if sc['step'] else 920))
        cap = min(132 if sc['dr'] != 'none' or sc['broll'] else 180, int(zh / (1.12 * n)))
        fits = [int(TEXT_W / max(tw(l['text'], 1), 1e-6)) for l in lines]
        base = max(min(cap, *fits), int(cap * .62), 46)   # common size; a much longer line shrinks on its own
        sizes = [max(46, min(base, f)) for f in fits]
        y = zt + (zh - sum(z * 1.12 for z in sizes)) / 2
        for j, l in enumerate(lines):
            px = sizes[j]; lh = px * 1.12
            text = cut(l['text'], TEXT_W, px)
            w = tw(text, px)
            x0 = 540 - w / 2
            rid = f'{p}t{j}'
            parts += (f'<div class="row" id="{rid}" style="left:{x0 - 20:.0f}px;top:{y:.0f}px;width:{w + 40:.0f}px;height:{lh:.0f}px;line-height:{lh:.0f}px;'
                      f'font-size:{px}px;color:{l["color"]}">{html.escape(text)}</div>')
            base = y + lh * .72
            segs.append((rid, 'inset(0% 100% 0% 0%)', 'inset(0% 0% 0% 0%)', (x0, base), (x0 + w, base), min(2.2, max(.6, len(text) / 13))))
            hl = l['hl'] if l['hl'] and l['hl'].lower() in text.lower() else None
            if hl:
                k = text.lower().find(hl.lower())
                hx0 = x0 + tw(text[:k], px)
                hw = tw(text[k:k + len(hl)], px)
                uy = base + px * .16
                uid = f'{p}u{j}'
                parts += (f'<svg class="art" id="{uid}" width="{hw + 40:.0f}" height="40" style="left:{hx0 - 20:.0f}px;top:{uy - 14:.0f}px">'
                          f'<path d="M14 {22} C{hw * .3:.0f} 12 {hw * .7:.0f} 26 {hw + 26:.0f} 14" fill="none" stroke="{l["hlc"]}" stroke-width="{max(6, px * .09):.0f}" stroke-linecap="round"/></svg>')
                segs.append((uid, 'inset(0% 100% 0% 0%)', 'inset(0% 0% 0% 0%)', (hx0, uy + 8), (hx0 + hw, uy), .45))
            y += lh

        bh, bc, bjs = render_broll(sc['broll'], si, s, d, THEME, BR_BOX)
        parts += bh; bcss = bcss or bc
        # ---- eraser + residue
        if si < N - 1:
            parts += (f'<div class="wipe" id="{p}w"></div><div class="eraser" id="{p}e"><i></i></div>')
        body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">{parts}<div class="hand" id="{p}h">{hand_svg()}</div></div>\n'

        js += bjs
        # ---- timing: draw segments in order, compressed to fit
        gap = .12
        avail = d - (1.15 if si < N - 1 else .5) - .3 - min(1.5, .22 * d)   # keep a reading hold before the eraser
        need = sum(sg[5] * .45 + gap for sg in segs)
        q = min(1.0, avail / need)
        t = s + .3
        first = segs[0][3]
        js += f'tl.fromTo("#{p}h",{{x:1240,y:1200}},{{x:{first[0]:.0f},y:{first[1]:.0f},duration:.3,ease:"power2.out",immediateRender:false}},{s:.2f});\n'
        prev = first
        for sid, c0, c1, a, b, wgt in segs:
            dur = wgt * .45 * q
            if (abs(prev[0] - a[0]) + abs(prev[1] - a[1])) > 4:
                js += f'tl.fromTo("#{p}h",{{x:{prev[0]:.0f},y:{prev[1]:.0f}}},{{x:{a[0]:.0f},y:{a[1]:.0f},duration:{gap * q:.2f},ease:"power1.inOut",immediateRender:false}},{t - gap * q:.2f});\n'
            js += f'tl.fromTo("#{sid}",{{clipPath:"{c0}"}},{{clipPath:"{c1}",duration:{dur:.2f},ease:"none",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}h",{{x:{a[0]:.0f},y:{a[1]:.0f}}},{{x:{b[0]:.0f},y:{b[1]:.0f},duration:{dur:.2f},ease:"none",immediateRender:false}},{t:.2f});\n'
            reps = max(1, int(dur / .09))
            js += f'tl.fromTo("#{p}h svg",{{y:0}},{{y:-7,duration:{dur / (reps + 1):.3f},ease:"sine.inOut",yoyo:true,repeat:{reps if reps % 2 else reps + 1},immediateRender:false}},{t:.2f});\n'
            prev = b
            t += dur + gap * q
        js += f'tl.fromTo("#{p}h",{{x:{prev[0]:.0f},y:{prev[1]:.0f}}},{{x:1260,y:1240,duration:.45,ease:"power2.in",immediateRender:false}},{t:.2f});\n'
        if si < N - 1:
            e0 = s + d - .8
            js += f'tl.fromTo("#{p}e",{{x:-300,y:300,rotation:-8}},{{x:1180,y:420,rotation:6,duration:.7,ease:"power1.inOut",immediateRender:false}},{e0:.2f});\n'
            js += f'tl.fromTo("#{p}e i",{{y:-220}},{{y:220,duration:.12,ease:"sine.inOut",yoyo:true,repeat:5,immediateRender:false}},{e0:.2f});\n'
            js += f'tl.fromTo("#{p}w",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.7,ease:"power1.inOut",immediateRender:false}},{e0 + .05:.2f});\n'
            js += f'tl.fromTo("#ghost",{{opacity:0}},{{opacity:.55,duration:.2,immediateRender:false}},{e0 + .3:.2f});\n'
            js += f'tl.to("#ghost",{{opacity:0,duration:.9,ease:"power1.out"}},{s + d + .1:.2f});\n'
        start += d

    seen, sets = set(), ''   # scene elements start in their "from" state
    for sel, frm in re.findall(r'tl\.fromTo\("(#s\d+[^"]*)",(\{[^{}]*\})', js):
        if sel not in seen:
            seen.add(sel); sets += f'tl.set("{sel}",{frm},0);'
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + js, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Caveat:wght@700&display=swap" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#b9bdc4}}
#board{{position:absolute;inset:0;background:radial-gradient(ellipse 80% 70% at 45% 40%,#ffffff 0%,#fbfbfc 60%,#f0f1f3 100%)}}
#frame{{position:absolute;inset:0;border:16px solid #c7cbd1;box-shadow:inset 0 0 0 3px #9aa0a8,inset 6px 8px 18px rgba(0,0,0,.10)}}
#glare{{position:absolute;left:-200px;top:-300px;width:700px;height:1600px;transform:rotate(28deg);background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.55),rgba(255,255,255,0))}}
#ghost{{position:absolute;inset:0;opacity:0;background:
 linear-gradient(176deg,transparent 30%,rgba(120,124,135,.10) 31%,rgba(120,124,135,.06) 38%,transparent 39%),
 linear-gradient(183deg,transparent 55%,rgba(120,124,135,.09) 56%,rgba(120,124,135,.05) 63%,transparent 64%),
 linear-gradient(178deg,transparent 74%,rgba(120,124,135,.07) 75%,transparent 80%)}}
.scene{{position:absolute;inset:0}}
.art{{position:absolute;overflow:visible}}
.num{{width:120px;height:120px;line-height:120px;text-align:center;font-family:"Caveat",cursive;font-weight:700;font-size:100px}}
.row{{position:absolute;text-align:center;white-space:nowrap;font-family:"Caveat",cursive;font-weight:700}}
.hand{{position:absolute;left:0;top:0;width:1px;height:1px;z-index:5;filter:drop-shadow(10px 14px 8px rgba(0,0,0,.18))}}
.wipe{{position:absolute;left:16px;top:16px;right:16px;bottom:16px;background:radial-gradient(ellipse 80% 70% at 45% 40%,#ffffff 0%,#fbfbfc 60%,#f0f1f3 100%);z-index:4}}
.eraser{{position:absolute;left:0;top:0;width:1px;height:1px;z-index:6}}
.eraser i{{position:absolute;left:-90px;top:-50px;width:180px;height:100px;border-radius:14px;background:linear-gradient(180deg,#3a3f4a 0 58%,#c9b28a 58% 100%);box-shadow:8px 12px 14px rgba(0,0,0,.25)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="board"></div><div id="glare"></div><div id="ghost"></div></div>
{body}<div id="top" class="clip" data-start="0" data-duration="{total}" data-track-index="2"><div id="frame"></div></div>
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 26 whiteboard hand-drawn explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm26.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
