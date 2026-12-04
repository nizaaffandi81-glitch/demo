#!/usr/bin/env python3
"""Style 28: line-art mono explainer (no footage, silent), 1:1 1080x1080. For calm, elegant concepts.
Fine black ink lines on warm cream paper inside a hairline frame, DM Sans. Each scene draws one single-weight
line illustration piece by piece (each stroke group is revealed like a pen pass), then one detail keeps living
(a clock hand turns, leaves sway, an eye blinks). The words rise in quietly underneath; a key phrase gets a
terracotta underline drawn under it. A thin horizon rule with a travelling dot marks progress through the video.

Usage: python3 scripts/make_m28.py --content content.json [--out engine/m28.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m28.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below); long lines wrap          required
  seconds  scene length, 2-15                                                        optional; default from text amount
  drawing  the line illustration for this scene, one of:                            optional; default rotates
           bulb (idea) | plant (growth) | clock (time) | scale (balance, cost) | globe (world) |
           drop (oil, water, fuel) | chart (economy, rise) | coins (money) | tree (nature) | eye (insight) |
           fruit (spiky tropical fruit) | house (home, family) | heart (care) | mountain (goal) |
           question (mystery) | cycle (process, loop) | none (text only, larger)
  label    a short overline at the top right, e.g. "Punca 1", "Bayangkan"            optional
  broll    an animated cutaway in this style's fine mono ink lines on cream (terracotta accent): it takes the
           place of the drawing (a scene has drawing OR broll, not both); lines become a compact title (1-2 lines)
           under it. +2.4 s on the default scene length.                                    optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
           icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                  clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                         required
  color            ink | grey | terracotta | red | blue | green | orange | "#rrggbb"   default ink
  highlight        a word/phrase inside text, underlined with a drawn stroke
  highlight_color  colour of that underline                                          default terracotta
Example:
  {"scenes": [
    {"lines": ["Harga petrol", {"text": "ikut harga dunia", "highlight": "harga dunia"}], "drawing": "globe", "label": "Punca 1"},
    {"lines": ["Ringgit lemah, import jadi mahal"], "drawing": "coins"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every word, lines wrap to fit the
text box; below the minimum size the text is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK, CREAM, ACC = '#1d1c1a', '#f2ece0', '#c4553b'
COLORS = {'ink': INK, 'black': INK, 'grey': '#77726a', 'gray': '#77726a', 'terracotta': ACC, 'red': '#b8322a',
          'blue': '#2d4f7c', 'green': '#3f6b4a', 'orange': '#d07a2a', 'white': '#ffffff'}

# DM Sans advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = {400: '27 25 29 80 58 79 73 16 37 37 48 55 18 54 20 39 68 31 58 59 61 61 63 53 61 63 20 23 55 55 55 52 101 66 60 72 69 57 54 76 68 23 50 58 53 84 69 77 58 77 59 58 56 66 67 97 60 58 54 31 39 31 62 66 21 54 63 57 63 57 34 56 58 24 24 50 22 89 57 59 63 63 37 50 39 57 53 76 50 56 46 43 23 43 55 57',
      500: '26 27 31 82 59 82 75 17 38 38 49 56 20 55 21 40 69 33 58 59 62 61 63 53 62 63 22 24 56 56 56 53 102 68 61 72 69 57 54 76 69 25 51 61 54 85 70 78 59 78 61 59 57 66 68 98 62 60 55 33 40 33 64 68 22 56 63 58 64 58 35 57 59 25 25 53 24 91 59 60 63 64 38 51 40 59 54 78 52 57 47 44 25 44 56 60'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=400):
    return sum(W[wt].get(c, 62) for c in text) * px / 100 * 1.03


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #c4553b")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


# ---------- text: wrap every line into rows at the largest size that fits the box ----------
def words_of(line):
    """[(word, highlighted)] for one line; highlighted words overlap the highlight phrase."""
    t, hl = line['text'], line['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    out, pos = [], 0
    for w in t.split(' '):
        out.append((w, k >= 0 and pos < k + len(hl) and pos + len(w) > k))
        pos += len(w) + 1
    return out


def wrap(words, px, maxw, wt):
    rows, cur = [], []
    for w in words:
        if cur and width(' '.join(x[0] for x in cur + [w]), px, wt) > maxw: rows.append(cur); cur = [w]
        else: cur.append(w)
    return rows + [cur] if cur else rows


def balance(words, px, maxw, wt):
    """Same row count as a greedy wrap, but rows as even as possible (no lonely last word)."""
    rows = wrap(words, px, maxw, wt)
    lo, hi = maxw * .4, maxw
    for _ in range(14):
        mid = (lo + hi) / 2
        if len(wrap(words, px, mid, wt)) <= len(rows): hi = mid
        else: lo = mid
    return wrap(words, px, hi, wt)


def cut(word, px, maxw, wt):
    while len(word) > 1 and width(word + '…', px, wt) > maxw: word = word[:-1]
    return word + '…'


def fit_block(lines, maxw, maxh, best, minimum, lh, gap, wt=400):
    """-> (px, [[row of (word, hl)] per line]). Rows never exceed maxw; total height <= maxh."""
    ws = [words_of(l) for l in lines]
    tall = lambda rows, px: sum(len(r) for r in rows) * px * lh + gap * px * (len(rows) - 1)
    for px in range(best, max(minimum, int(best * .7)) - 1, -2):     # first try: every line on one row
        if all(width(l['text'], px, wt) <= maxw for l in lines) and tall([[0]] * len(lines), px) <= maxh:
            return px, [[w] for w in ws]
    for px in range(best, minimum - 1, -2):
        rows = [balance(w, px, maxw, wt) for w in ws]
        if any(width(' '.join(x[0] for x in r), px, wt) > maxw for rr in rows for r in rr): continue
        if tall(rows, px) <= maxh: return px, rows
    px = minimum
    rows = [[[(cut(w, px, maxw, wt) if width(w, px, wt) > maxw else w, h) for w, h in r] for r in wrap(w, px, maxw, wt)] for w in ws]
    out, used = [], 0.0
    for rr in rows:
        keep = []
        for r in rr:
            need = px * lh + (gap * px if out and not keep else 0)
            if used + need > maxh: break
            keep.append(r); used += need
        if keep: out.append(keep)
        if len(keep) < len(rr):
            last = out[-1][-1] if out else None
            if last:
                while len(last) > 1 and width(' '.join(x[0] for x in last) + '…', px, wt) > maxw: last.pop()
                last[-1] = (last[-1][0].rstrip('.,;:') + '…', last[-1][1])
            break
    return px, out


def row_html(row, hlc, uid):
    """One row; consecutive highlighted words share one underline element."""
    parts, i, n = [], 0, 0
    while i < len(row):
        j = i
        while j < len(row) and row[j][1] == row[i][1]: j += 1
        txt = html.escape(' '.join(x[0] for x in row[i:j]))
        if row[i][1]:
            parts.append(f'<span class="hl">{txt}<i class="ul" id="{uid}u{n}" style="background:{hlc}"></i></span>'); n += 1
        else: parts.append(txt)
        i = j
    return ' '.join(parts), n


# ---------- drawings: each is a list of stroke groups (400x400 box); one group may carry a living motion ----------
def P(d, extra=''): return f'<path d="{d}"{extra}/>'
def C(x, y, r, extra=''): return f'<circle cx="{x}" cy="{y}" r="{r}"{extra}/>'
FILL = ' fill="#1d1c1a" stroke="none"'
DOT = ' fill="#c4553b" stroke="none"'


def _rays(cx, cy, r1, r2, angles):
    return ' '.join(f'M{cx + r1 * math.cos(math.radians(a)):.1f} {cy + r1 * math.sin(math.radians(a)):.1f} L{cx + r2 * math.cos(math.radians(a)):.1f} {cy + r2 * math.sin(math.radians(a)):.1f}' for a in angles)


def _spikes():
    d = ''
    for k in range(22):
        a = math.radians(k * 360 / 22 + 4)
        x, y = 200 + 115 * math.cos(a), 228 + 128 * math.sin(a)
        nx, ny = math.cos(a) / 115, math.sin(a) / 128
        L = math.hypot(nx, ny); nx, ny = nx / L, ny / L
        tx, ty = -ny, nx
        d += f'M{x - 9 * tx:.1f} {y - 9 * ty:.1f} L{x + 17 * nx:.1f} {y + 17 * ny:.1f} L{x + 9 * tx:.1f} {y + 9 * ty:.1f} '
    return d


def _arc(cx, cy, r, a0, a1):
    p = lambda a: (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
    (x0, y0), (x1, y1) = p(a0), p(a1)
    return f'M{x0:.1f} {y0:.1f} A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}'


def _head(cx, cy, r, a):
    """Arrow head at angle a on a circle, pointing clockwise."""
    x, y = cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
    tx, ty = -math.sin(math.radians(a)), math.cos(math.radians(a))
    nx, ny = math.cos(math.radians(a)), math.sin(math.radians(a))
    return f'M{x - 22 * tx + 13 * nx:.1f} {y - 22 * ty + 13 * ny:.1f} L{x:.1f} {y:.1f} L{x - 22 * tx - 13 * nx:.1f} {y - 22 * ty - 13 * ny:.1f}'


TICKS = ' '.join(f'M{200 + 118 * math.cos(math.radians(a)):.1f} {200 + 118 * math.sin(math.radians(a)):.1f} L{200 + (100 if a % 90 == 0 else 108) * math.cos(math.radians(a)):.1f} {200 + (100 if a % 90 == 0 else 108) * math.sin(math.radians(a)):.1f}' for a in range(0, 360, 30))

# group = (svg inner, reveal direction l|r|t|b, motion or None); motion = (kind, origin "x y")
DRAW = {
    'bulb': [(P('M200 70 C140 70 105 115 105 165 C105 205 130 228 148 252 C160 268 162 282 162 300 L238 300 C238 282 240 268 252 252 C270 228 295 205 295 165 C295 115 260 70 200 70 Z'), 'b', None),
             (P('M165 320 H235 M170 340 H230 M184 360 H216'), 'l', None),
             (P('M182 298 V242 L192 222 L200 242 L208 222 L218 242 V298'), 'b', None),
             (P(_rays(200, 165, 145, 178, (-160, -125, -90, -55, -20, 200, 340))) + C(200, 22, 5, DOT), 'b', ('pulse', '200 165'))],
    'plant': [(P('M140 300 L260 300 L246 370 L154 370 Z M128 300 H272'), 'l', None),
              (P('M200 300 C200 250 194 210 205 150'), 'b', None),
              (P('M200 245 C160 240 140 210 134 182 C170 184 195 207 200 245 Z M202 205 C240 200 262 170 268 144 C232 146 207 168 202 205 Z M205 150 C190 125 195 100 210 80 C225 100 222 128 205 150 Z') + C(210, 112, 4, DOT), 'b', ('sway', '200 300'))],
    'clock': [(C(200, 200, 140) + P('M110 318 L92 346 M290 318 L308 346'), 'l', None),
              (P(TICKS), 'r', None),
              (P('M200 200 L200 132') + C(200, 200, 7, FILL), 't', None),
              (P('M200 200 L268 200') + C(268, 200, 4, DOT), 'l', ('spin', '200 200'))],
    'scale': [(P('M200 84 V330 M140 342 H260 M170 330 H230') + C(200, 74, 9), 'b', None),
              (P('M80 112 H320 M80 112 L50 222 M80 112 L110 222 M38 222 Q80 262 122 222 Z M320 112 L290 222 M320 112 L350 222 M278 222 Q320 262 362 222 Z') + C(80, 205, 5, DOT), 'l', ('sway', '200 112'))],
    'globe': [(C(200, 200, 130), 'l', None),
              (P('M200 70 V330 M70 200 H330 M88 135 H312 M88 265 H312') + '<ellipse cx="200" cy="200" rx="62" ry="130"/>', 't', None),
              ('<ellipse cx="200" cy="200" rx="178" ry="52" transform="rotate(-18 200 200)"/>' + C(369, 145, 7, DOT), 'r', ('sway', '200 200'))],
    'drop': [(P('M200 62 C200 62 112 180 112 245 C112 300 152 340 200 340 C248 340 288 300 288 245 C288 180 200 62 200 62 Z M152 252 C152 282 166 300 186 308'), 'b', ('bob', '200 200')),
             (P('M90 374 Q200 356 310 374 M140 390 Q200 382 260 390') + C(250, 230, 5, DOT), 'l', None)],
    'chart': [(P('M80 70 V322 H340 M80 130 H90 M80 200 H90 M80 270 H90 M150 322 V312 M220 322 V312 M290 322 V312'), 'b', None),
              (P('M96 292 L150 250 L196 266 L252 190 L300 136'), 'l', None),
              (P('M276 130 L306 128 L304 158') + C(306, 128, 5, DOT), 'b', ('pulse', '300 140'))],
    'coins': [(P('M100 232 V312 M240 232 V312 M100 312 A70 20 0 0 0 240 312 M100 258 A70 20 0 0 0 240 258 M100 285 A70 20 0 0 0 240 285') + '<ellipse cx="170" cy="232" rx="70" ry="20"/>', 'b', None),
              (C(290, 128, 56) + C(290, 128, 42) + P('M290 104 L297 121 L314 128 L297 135 L290 152 L283 135 L266 128 L283 121 Z', ' fill="#c4553b" stroke="none"'), 'l', ('bob', '290 128'))],
    'tree': [(P('M190 360 L195 252 M210 360 L205 252 M200 282 L172 246 M200 272 L232 240 M108 362 H292'), 'b', None),
             (P('M120 230 C90 225 85 175 120 165 C115 120 165 100 190 120 C205 85 265 90 270 130 C310 130 320 185 290 205 C300 240 250 255 230 240 C210 262 160 262 150 240 C140 245 125 240 120 230 Z') + C(240, 170, 5, DOT) + C(160, 200, 5, DOT), 'b', ('sway', '200 300'))],
    'eye': [(P('M200 104 V80 M140 116 L125 93 M260 116 L275 93 M96 144 L76 127 M304 144 L324 127'), 'b', None),
            (P('M60 200 C120 110 280 110 340 200 C280 290 120 290 60 200 Z') + C(200, 200, 56) + C(200, 200, 22, FILL) + C(214, 186, 6, DOT), 'l', ('blink', '200 200'))],
    'fruit': [(P('M85 228 A115 128 0 0 1 315 228 A115 128 0 0 1 85 228 Z'), 'l', None),
              (P(_spikes()) + P('M200 102 C176 170 176 290 200 354'), 'b', None),
              (P('M200 100 C198 80 204 64 216 54 M208 70 C224 60 240 64 248 74 C232 82 216 80 208 70 Z') + C(232, 300, 5, DOT), 't', ('sway', '200 100'))],
    'house': [(P('M96 204 L200 110 L304 204 M120 186 V332 H280 V186 M66 334 H334'), 'l', None),
              (P('M180 332 V266 H220 V332 M236 214 H268 V246 H236 Z M252 214 V246 M236 230 H268 M250 160 V116 H272 V180') + C(212, 300, 3.5, DOT), 'b', None),
              (P('M262 100 C250 85 275 75 262 58 C250 45 272 35 265 20'), 'b', ('bob', '262 60'))],
    'heart': [(P('M200 322 C120 262 80 222 80 168 C80 124 115 96 152 96 C178 96 192 110 200 128 C208 110 222 96 248 96 C285 96 320 124 320 168 C320 222 280 262 200 322 Z') + C(150, 150, 5, DOT), 'b', ('pulse', '200 210')),
              (P('M50 368 H150 L168 342 L188 390 L206 352 L220 368 H350'), 'l', None)],
    'mountain': [(P('M36 334 L150 168 L212 252 L262 190 L364 334 Z M129 200 L140 210 L151 199 L162 210 L173 200'), 'l', None),
                 (C(104, 104, 30), 'b', None),
                 (P('M262 190 V116') + P('M262 116 L304 130 L262 144 Z', ' fill="#c4553b" stroke="#c4553b"'), 'b', ('sway', '262 190'))],
    'question': [('<circle cx="200" cy="200" r="168" stroke-dasharray="4 14"/>', 'r', None),
                 (P('M148 150 C148 102 188 82 210 82 C250 82 276 110 276 142 C276 188 214 192 214 242 V266') + C(214, 306, 11, DOT), 'b', ('bob', '210 200'))],
    'cycle': [(P(_arc(200, 200, 120, 200, 330) + ' ' + _head(200, 200, 120, 330)), 'l', ('spin', '200 200')),
              (P(_arc(200, 200, 120, 20, 150) + ' ' + _head(200, 200, 120, 150)), 'r', ('spin', '200 200')),
              (C(200, 200, 34) + C(200, 200, 7, DOT), 'b', None)],
}
DRAWINGS = tuple(DRAW) + ('none',)
DEFAULTS = ('bulb', 'globe', 'chart', 'plant', 'clock', 'scale')
CLIP0 = {'l': 'inset(0% 100% 0% 0%)', 'r': 'inset(0% 0% 0% 100%)', 't': 'inset(0% 0% 100% 0%)', 'b': 'inset(100% 0% 0% 0%)'}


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
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs non-empty "text"')
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or ACC})
        dr = sc.get('drawing')
        if dr is not None:
            dr = str(dr).strip().lower()
            if dr not in DRAWINGS: die(f'{w}: "drawing" must be one of {" | ".join(DRAWINGS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and dr not in (None, 'none'): die(f'{w}: use only one of "drawing" or "broll" (the b-roll replaces the drawing)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'drawing': 'none' if broll else dr, 'label': short(sc.get('label'), f'{w} "label"', 30), 'broll': broll})
    return out


TX, TW = 130, 820          # text box x and width
BR_BOX = (130, 120, 820, 440)   # b-roll where the drawing goes; compact title under it
THEME = dict(font='"DM Sans",sans-serif', ink=INK, accent=ACC, accent2='#2d4f7c', warm='#d07a2a', gold='#d07a2a', ok='#3f6b4a',
             card=CREAM, card_line=INK, line='#cfc6b6', shadow='none', drop='none', radius=.06, stroke=.5, icon_mode='outline',
             ease_in='power2.out', label_weight=500, year_weight=500, paper='#f7f2e8', paper_dot='#e2d9c8', paper_line=INK,
             wave='#77726a', measure=lambda t, px, wt: width(t, px, 500 if wt >= 500 else 400))


def build(scenes):
    N, auto = len(scenes), 0
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(12.0, max(3.5, 2.2 + chars / 15)), 1) + (2.4 if sc['broll'] else 0), 1)
        if sc['drawing'] is None: sc['drawing'] = DEFAULTS[auto % len(DEFAULTS)]; auto += 1
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        T = lambda x: round(s + x, 2)
        art = sc['drawing'] != 'none'
        br = sc['broll']
        top, h = (566, 404) if art else (590, 380) if br else (150, 810)
        px, rows = fit_block(sc['lines'], TW, h, 76 if art else 64 if br else 104, 30, 1.2, .38)
        inner, ri, uls = '', 0, []
        for li, rr in enumerate(rows):
            l = sc['lines'][li]
            inner += f'<div class="ln" style="color:{l["color"]};margin-top:{0 if li == 0 else round(px * .38)}px">'
            for r in rr:
                h_, n = row_html(r, l['hlc'], f'{p}r{ri}')
                inner += f'<div class="row" id="{p}r{ri}">{h_}</div>'
                uls += [(ri, k) for k in range(n)]; ri += 1
            inner += '</div>'
        txt = f'<div class="txt" style="top:{top}px;height:{h}px;font-size:{px}px">{inner}</div>'
        meta = f'<div class="idx" id="{p}i">{si + 1:02d}<b></b>{N:02d}</div>'
        if sc['label']: meta += f'<div class="lab" id="{p}l">{html.escape(sc["label"].upper())}</div>'
        groups = ''
        t0 = .25
        if art:
            for gi, (svg, dirn, mot) in enumerate(DRAW[sc['drawing']]):
                gid = f'{p}g{gi}'
                groups += f'<div class="g" id="{gid}"><div class="gm" id="{gid}m"><svg viewBox="0 0 400 400">{svg}</svg></div></div>'
                dur = 1.0 if gi == 0 else .75
                js += f'tl.fromTo("#{gid}",{{clipPath:"{CLIP0[dirn]}"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:{dur},ease:"power1.inOut",immediateRender:false}},{T(t0)});\n'
                if mot:
                    kind, org = mot
                    m0, live = T(t0 + dur), round(d - t0 - dur - .2, 2)
                    sel = f'"#{gid}m"'
                    js += f'gsap.set({sel},{{transformOrigin:"{org.split()[0]}px {org.split()[1]}px"}});\n'
                    if live > .5:
                        if kind == 'spin': js += f'tl.fromTo({sel},{{rotation:0}},{{rotation:{int(live * 40)},duration:{live},ease:"none",immediateRender:false}},{m0});\n'
                        elif kind == 'blink':
                            for bt in [x for x in (.5, 2.3, 4.6, 6.4, 8.8) if x + .3 < live]:
                                js += f'tl.fromTo({sel},{{scaleY:1}},{{scaleY:.08,duration:.09,yoyo:true,repeat:1,ease:"power1.in",immediateRender:false}},{round(m0 + bt, 2)});\n'
                        else:
                            cyc = {'pulse': 1.1, 'sway': 1.6, 'bob': 1.3}[kind]
                            rep = max(1, int(live / cyc) // 2 * 2 - 1)
                            to = {'pulse': 'scale:1.07', 'sway': 'rotation:4', 'bob': 'y:-12'}[kind]
                            frm = {'pulse': 'scale:1', 'sway': 'rotation:-2', 'bob': 'y:0'}[kind]
                            js += f'tl.fromTo({sel},{{{frm}}},{{{to},duration:{cyc / 2:.2f},yoyo:true,repeat:{rep},ease:"sine.inOut",immediateRender:false}},{m0});\n'
                t0 += dur * .72
            body_art = f'<div class="art" id="{p}a">{groups}</div>'
        else: body_art = ''
        bh, bc, bjs = render_broll(br, si, s, d, THEME, BR_BOX)
        body_art += bh; js += bjs; bcss = bcss or bc
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">'
                 f'{meta}{body_art}{txt}</div>\n')
        js += f'tl.fromTo("#{p}i",{{opacity:0,y:-10}},{{opacity:1,y:0,duration:.5,ease:"power2.out",immediateRender:false}},{T(.1)});\n'
        if sc['label']: js += f'tl.fromTo("#{p}l",{{opacity:0,x:16}},{{opacity:1,x:0,duration:.5,ease:"power2.out",immediateRender:false}},{T(.2)});\n'
        tt = (.75 if art else .3)
        for r in range(ri):
            js += f'tl.fromTo("#{p}r{r}",{{opacity:0,y:26}},{{opacity:1,y:0,duration:.6,ease:"power3.out",immediateRender:false}},{T(tt + .14 * r)});\n'
        for r, k in uls:
            js += f'tl.fromTo("#{p}r{r}u{k}",{{scaleX:0}},{{scaleX:1,duration:.55,ease:"power2.inOut",immediateRender:false}},{T(tt + .14 * ri + .25)});\n'
        if si < N - 1:   # quiet exit: everything lifts and fades
            js += f'tl.to("#{p}",{{opacity:0,y:-18,duration:.35,ease:"power1.in"}},{round(s + d - .38, 2)});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    return total, PAGE.format(total=total, body=body, js=js, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#f2ece0;font-family:"DM Sans",sans-serif;color:#1d1c1a}}
#bg{{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 38%,#f7f2e8 0%,#f2ece0 55%,#e8e0d0 100%)}}
.frame{{position:absolute;left:40px;top:40px;width:1000px;height:1000px;border:1.5px solid #1d1c1a}}
.frame:before{{content:"";position:absolute;left:8px;top:8px;right:8px;bottom:8px;border:.75px solid rgba(29,28,26,.35)}}
.hz{{position:absolute;left:130px;top:1003px;width:820px;height:1.5px;background:#1d1c1a;transform-origin:left}}
.hzd{{position:absolute;left:124px;top:997px;width:13px;height:13px;border-radius:50%;background:#c4553b}}
.scene{{position:absolute;inset:0}}
.idx{{position:absolute;left:84px;top:76px;font-size:24px;font-weight:500;letter-spacing:.18em;line-height:1}}
.idx b{{display:inline-block;width:38px;height:1.5px;background:#1d1c1a;margin:0 12px 0 10px;vertical-align:.32em}}
.lab{{position:absolute;right:84px;top:76px;font-size:24px;font-weight:500;letter-spacing:.2em;line-height:1;color:#c4553b;white-space:nowrap}}
.art{{position:absolute;left:340px;top:132px;width:400px;height:400px}}
.g,.gm{{position:absolute;inset:0}}
.g svg{{width:400px;height:400px;overflow:visible;fill:none;stroke:#1d1c1a;stroke-width:3.5;stroke-linecap:round;stroke-linejoin:round}}
.txt{{position:absolute;left:130px;width:820px;display:flex;flex-direction:column;justify-content:center;text-align:center;line-height:1.2;font-weight:400;letter-spacing:-.01em}}
.row{{white-space:nowrap}}
.hl{{position:relative;display:inline-block;font-weight:500}}
.ul{{position:absolute;left:0;right:0;bottom:-.02em;height:.09em;border-radius:.05em;transform-origin:left center}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div><div class="frame"></div>
<div class="hz" id="hz"></div><div class="hzd" id="hzd"></div></div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
// the horizon rule draws in once, then its dot travels left to right across the whole video (progress)
gsap.set("#hz",{{scaleX:0}});tl.set("#hz",{{scaleX:0}},0);
tl.fromTo("#hz",{{scaleX:0}},{{scaleX:1,duration:1.2,ease:"power2.inOut",immediateRender:false}},0);
tl.fromTo("#hzd",{{x:0}},{{x:813,duration:{total},ease:"none",immediateRender:false}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 28 line-art mono explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm28.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
