#!/usr/bin/env python3
"""Style 29: blackboard teacher explainer (no footage, silent), 1:1 1080x1080. For school-style lessons.
A green chalkboard in a wooden frame with a chalk tray. A friendly teacher in a tudung (original character) stands at
the right in front of the board for the whole video: she blinks, talks while the chalk writes, and moves her arms
into a new pose each scene (points with a rotan stick, presents, thinks, cheers, shrugs, waves, raises a hand).
Each line is written left to right in chalk (Gochi Hand) by a moving chalk stick; key words are in yellow chalk with
a chalk underline. An optional chalk doodle draws itself in the lower left and the teacher points at it. Between
scenes a felt duster wipes the board.

Usage: python3 scripts/make_m29.py --content content.json [--out engine/m29.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m29.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below); long lines wrap          required
  seconds  scene length, 2-15                                                        optional; default from text amount
  heading  lesson title written at the top and underlined, e.g. "Bab 1: Punca"       optional
  pose     what the teacher does: point | present | think | cheer | shrug | wave | idea | rest
                                                                                     optional; default rotates
  mood     her face: happy | surprised | serious | wink                              optional; default happy
  doodle   a chalk drawing in the lower left (the text then sits above it):
           arrow_up | arrow_down | drop | globe | coin | fruit | tree | house | bulb | check | cross |
           star | question | clock | scale | heart | none                           optional; default none
  broll    an animated cutaway in chalk (white/yellow chalk outlines on the green board, Gochi Hand labels): it
           takes the place of the doodle (a scene has doodle OR broll, not both) and fills the board left of the
           teacher, who shrinks to the bottom-right corner (still posing and talking). Lines become a compact
           title (1-2 lines) at the top. +2.4 s on the default scene length.               optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
           icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                  clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                         required
  color            chalk colour: white | yellow | pink | blue | green | orange | "#rrggbb"   default white
  highlight        a word/phrase inside text, written in coloured chalk and underlined
  highlight_color  chalk colour of that phrase                                       default yellow
Example:
  {"scenes": [
    {"heading": "Bab 1: Kenapa?", "lines": ["Harga petrol", {"text": "naik lagi", "highlight": "naik"}], "pose": "point", "doodle": "arrow_up"},
    {"lines": ["Subsidi kini disasarkan"], "pose": "think", "mood": "serious"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every word, lines wrap to fit the
board area; below the minimum size the text is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

CHALK = {'white': '#f3f1ea', 'yellow': '#f7dc6f', 'pink': '#f5a3c0', 'blue': '#9fd3f5', 'green': '#a8e6a1',
         'orange': '#f7b267', 'red': '#f08a7e'}
WHITE, YEL = CHALK['white'], CHALK['yellow']

# Gochi Hand advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = '24 25 42 45 45 64 46 25 28 28 35 49 31 31 31 24 57 40 49 52 47 53 51 52 55 50 31 31 33 45 33 50 99 59 51 54 65 62 51 63 57 24 53 55 37 69 65 60 55 67 52 46 38 58 56 85 53 46 65 34 29 34 45 51 42 56 53 34 59 52 31 57 54 22 29 45 22 71 48 52 49 60 35 37 41 47 44 77 53 49 44 36 25 36 47 71'
W = dict(zip(_C, map(int, _T.split())))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W.get(c, 52) for c in text) * px / 100 * 1.04


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in CHALK: return CHALK[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(CHALK)} or a hex like #f7dc6f")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


def choice(sc, key, vocab, where):
    v = sc.get(key)
    if v is None: return None
    v = str(v).strip().lower()
    if v not in vocab: die(f'{where}: "{key}" must be one of {" | ".join(vocab)}')
    return v


# ---------- text: wrap every line into rows at the largest size that fits the box ----------
def words_of(line):
    t, hl = line['text'], line['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    out, pos = [], 0
    for w in t.split(' '):
        out.append((w, k >= 0 and pos < k + len(hl) and pos + len(w) > k))
        pos += len(w) + 1
    return out


def wrap(words, px, maxw):
    rows, cur = [], []
    for w in words:
        if cur and width(' '.join(x[0] for x in cur + [w]), px) > maxw: rows.append(cur); cur = [w]
        else: cur.append(w)
    return rows + [cur] if cur else rows


def balance(words, px, maxw):
    rows = wrap(words, px, maxw)
    lo, hi = maxw * .4, maxw
    for _ in range(14):
        mid = (lo + hi) / 2
        if len(wrap(words, px, mid)) <= len(rows): hi = mid
        else: lo = mid
    return wrap(words, px, hi)


def cut(word, px, maxw):
    while len(word) > 1 and width(word + '…', px) > maxw: word = word[:-1]
    return word + '…'


def fit_block(lines, maxw, maxh, best, minimum, lh, gap):
    ws = [words_of(l) for l in lines]
    tall = lambda rows, px: sum(len(r) for r in rows) * px * lh + gap * px * (len(rows) - 1)
    for px in range(best, max(minimum, int(best * .85)) - 1, -2):
        if all(width(l['text'], px) <= maxw for l in lines) and tall([[0]] * len(lines), px) <= maxh:
            return px, [[w] for w in ws]
    for px in range(best, minimum - 1, -2):
        rows = [balance(w, px, maxw) for w in ws]
        if any(width(' '.join(x[0] for x in r), px) > maxw for rr in rows for r in rr): continue
        if tall(rows, px) <= maxh: return px, rows
    px = minimum
    rows = [[[(cut(w, px, maxw) if width(w, px) > maxw else w, h) for w, h in r] for r in wrap(w, px, maxw)] for w in ws]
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
                while len(last) > 1 and width(' '.join(x[0] for x in last) + '…', px) > maxw: last.pop()
                last[-1] = (last[-1][0].rstrip('.,;:') + '…', last[-1][1])
            break
    return px, out


def row_html(row, hlc, uid):
    parts, i, n = [], 0, 0
    while i < len(row):
        j = i
        while j < len(row) and row[j][1] == row[i][1]: j += 1
        txt = html.escape(' '.join(x[0] for x in row[i:j]))
        if row[i][1]:
            parts.append(f'<span class="hl" style="color:{hlc}">{txt}<i class="ul" id="{uid}u{n}" style="background:{hlc}"></i></span>'); n += 1
        else: parts.append(txt)
        i = j
    return ' '.join(parts), n


# ---------- chalk doodles (300x300 box, chalk strokes) ----------
def _ray(cx, cy, r1, r2, angles):
    return ' '.join(f'M{cx + r1 * math.cos(math.radians(a)):.0f} {cy + r1 * math.sin(math.radians(a)):.0f} L{cx + r2 * math.cos(math.radians(a)):.0f} {cy + r2 * math.sin(math.radians(a)):.0f}' for a in angles)


def _star(cx, cy, r1, r2, n=5, rot=-90):
    pts = [(cx + (r1 if k % 2 == 0 else r2) * math.cos(math.radians(rot + k * 180 / n)), cy + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(rot + k * 180 / n))) for k in range(2 * n)]
    return 'M' + ' L'.join(f'{x:.0f} {y:.0f}' for x, y in pts) + ' Z'


def _spiky():
    d = 'M60 160 A90 100 0 0 1 240 160 A90 100 0 0 1 60 160 Z '
    for k in range(18):
        a = math.radians(k * 20)
        x, y = 150 + 90 * math.cos(a), 160 + 100 * math.sin(a)
        d += f'M{x:.0f} {y:.0f} L{150 + 112 * math.cos(a + .09):.0f} {160 + 122 * math.sin(a + .09):.0f} L{150 + 90 * math.cos(a + .2):.0f} {160 + 100 * math.sin(a + .2):.0f} '
    return d + 'M150 60 C146 42 152 30 162 22'


DOODLE = {
    'arrow_up': 'M30 260 H280 M30 260 V30 M50 220 L110 170 L150 195 L220 110 L262 70 M230 66 L264 66 L264 100',
    'arrow_down': 'M30 260 H280 M30 260 V30 M50 70 L110 120 L150 100 L220 190 L262 228 M230 232 L264 232 L264 198',
    'drop': 'M150 30 C150 30 70 140 70 190 C70 240 106 270 150 270 C194 270 230 240 230 190 C230 140 150 30 150 30 Z M110 196 C110 222 122 238 140 244',
    'globe': 'M150 40 A110 110 0 1 1 149 40 Z M150 40 C95 90 95 210 150 260 C205 210 205 90 150 40 M40 150 H260 M60 95 H240 M60 205 H240',
    'coin': 'M150 40 A110 110 0 1 1 149 40 Z M150 62 A88 88 0 1 1 149 62 Z ' + _star(150, 150, 46, 20),
    'fruit': _spiky(),
    'tree': 'M138 280 L142 180 M162 280 L158 180 M150 210 L122 182 M150 200 L180 172 M70 170 C40 160 45 110 80 105 C80 60 130 45 150 70 C170 40 230 55 225 100 C262 105 262 160 230 170 C230 200 180 205 165 190 C150 210 100 210 95 190 C80 195 70 185 70 170 Z M60 282 H240',
    'house': 'M40 150 L150 50 L260 150 M65 132 V270 H235 V132 M128 270 V205 H172 V270 M190 165 H222 V197 H190 Z M206 165 V197 M190 181 H222 M30 272 H270',
    'bulb': 'M150 40 C100 40 72 78 72 118 C72 152 94 170 108 190 C116 202 118 214 118 228 L182 228 L182 228 C182 214 184 202 192 190 C206 170 228 152 228 118 C228 78 200 40 150 40 Z M122 248 H178 M128 266 H172 M134 228 V188 L150 168 L166 188 V228 ' + _ray(150, 118, 125, 150, (-150, -120, -90, -60, -30)),
    'check': 'M40 160 L115 235 L265 60',
    'cross': 'M60 60 L240 240 M240 60 L60 240',
    'star': _star(150, 155, 125, 52),
    'question': 'M88 100 C88 50 125 30 152 30 C195 30 220 60 220 92 C220 140 160 145 160 195 V215 M160 255 L160 262',
    'clock': 'M150 40 A110 110 0 1 1 149 40 Z M150 150 V82 M150 150 L205 168 ' + _ray(150, 150, 92, 104, range(0, 360, 30)),
    'scale': 'M150 40 V262 M95 268 H205 M40 80 H260 M40 80 L15 170 M40 80 L65 170 M5 170 Q40 205 75 170 Z M260 80 L235 170 M260 80 L285 170 M225 170 Q260 205 295 170 Z',
    'heart': 'M150 262 C80 210 40 170 40 118 C40 78 70 52 104 52 C128 52 142 66 150 84 C158 66 172 52 196 52 C230 52 260 78 260 118 C260 170 220 210 150 262 Z',
}
DOODLES = tuple(DOODLE) + ('none',)

# ---------- the teacher (viewBox 340x700). Arms hang straight down; poses rotate shoulder + elbow ----------
SH = {'L': (92, 296), 'R': (248, 296)}
UP, FORE = 106, 98
# pose -> (left shoulder, left elbow, right shoulder, right elbow) in degrees; + is clockwise on screen.
POSES = {'rest': (8, 0, -8, 0), 'point': (96, 2, 10, 4), 'point_up': (138, 14, 10, 4), 'present': (55, 75, -12, -6),
         'think': (10, 4, 34, 146), 'cheer': (156, -18, -156, 18), 'shrug': (26, 88, -22, -84),
         'wave': (8, 2, -150, -28), 'idea': (8, 2, -24, -150)}
POSE_NAMES = ('point', 'present', 'think', 'cheer', 'shrug', 'wave', 'idea', 'rest')
DEF_POSES = ('point', 'present', 'idea', 'shrug', 'think', 'cheer')
MOODS = ('happy', 'surprised', 'serious', 'wink')
SKIN, SCARF, SCARF2, BAJU, BAJU2 = '#f0c39b', '#8f76c9', '#7a62b4', '#2a8f88', '#22766f'


def arm(side):
    x, y = SH[side]
    ey = y + UP
    stick = (f'<g id="stk" opacity="0"><line x1="{x}" y1="{ey + FORE}" x2="{x}" y2="{ey + FORE + 112}" stroke="#8a5a2b" stroke-width="7" stroke-linecap="round"/>'
             f'<circle cx="{x}" cy="{ey + FORE + 112}" r="5" fill="#f3f1ea"/></g>') if side == 'L' else ''
    wav = ' id="wv"' if side == 'R' else ''
    return (f'<g id="u{side}"><rect x="{x - 19}" y="{y - 14}" width="38" height="{UP + 28}" rx="19" fill="{BAJU}"/>'
            f'<g id="f{side}"{wav}><rect x="{x - 17}" y="{ey - 12}" width="34" height="{FORE + 10}" rx="17" fill="{BAJU}"/>'
            f'<rect x="{x - 17}" y="{ey + FORE - 18}" width="34" height="10" rx="4" fill="{BAJU2}"/>'
            f'{stick}<circle cx="{x}" cy="{ey + FORE + 8}" r="17" fill="{SKIN}"/></g></g>')


TEACHER = f'''<svg viewBox="0 0 340 700" width="340" height="700" overflow="visible">
<ellipse cx="170" cy="690" rx="150" ry="16" fill="rgba(0,0,0,.25)"/>
<g id="tb">
<path d="M78 290 C70 400 52 560 34 720 L306 720 C288 560 270 400 262 290 Z" fill="{BAJU}"/>
<path d="M170 320 V720" stroke="{BAJU2}" stroke-width="4"/>
<circle cx="170" cy="420" r="5" fill="#f3e9c9"/><circle cx="170" cy="470" r="5" fill="#f3e9c9"/>
<path d="M170 52 C112 52 92 100 94 150 C96 196 84 230 62 268 C98 306 140 326 170 338 C200 326 242 306 278 268 C256 230 244 196 246 150 C248 100 228 52 170 52 Z" fill="{SCARF}"/>
<path d="M120 300 C140 318 160 328 170 338 C180 328 200 318 220 300" fill="none" stroke="{SCARF2}" stroke-width="4" stroke-linecap="round"/>
{arm('L')}{arm('R')}
<g id="hd">
<ellipse cx="170" cy="146" rx="52" ry="58" fill="{SKIN}"/>
<path d="M112 128 C114 82 140 66 170 66 C200 66 226 82 228 128 C210 104 192 96 170 96 C148 96 130 104 112 128 Z" fill="{SCARF2}"/>
<circle cx="138" cy="170" r="10" fill="#f19a8f" opacity=".55"/><circle cx="202" cy="170" r="10" fill="#f19a8f" opacity=".55"/>
<g id="eyes"><ellipse id="eL" cx="150" cy="146" rx="6" ry="8" fill="#2b211c"/><ellipse id="eR" cx="190" cy="146" rx="6" ry="8" fill="#2b211c"/></g>
<path id="eW" d="M182 147 Q190 140 198 147" fill="none" stroke="#2b211c" stroke-width="3.5" stroke-linecap="round" opacity="0"/>
<g fill="none" stroke="#3b2a22" stroke-width="3"><circle cx="150" cy="146" r="17"/><circle cx="190" cy="146" r="17"/><path d="M167 144 Q170 140 173 144 M133 142 L120 138 M207 142 L220 138"/></g>
<g id="brows" fill="none" stroke="#3b2a22" stroke-width="4" stroke-linecap="round"><path id="bL" d="M138 118 Q150 112 162 118"/><path id="bR" d="M178 118 Q190 112 202 118"/></g>
<g fill="#2b211c" stroke="#2b211c" stroke-width="3.5" stroke-linecap="round">
<path id="m_happy" d="M156 176 Q170 190 184 176" fill="none"/>
<path id="m_talk" d="M156 175 Q170 174 184 175 Q182 194 170 194 Q158 194 156 175 Z" fill="#7a2d2a" opacity="0"/>
<ellipse id="m_surprised" cx="170" cy="183" rx="8" ry="10" fill="#7a2d2a" opacity="0"/>
<path id="m_serious" d="M158 182 H182" fill="none" opacity="0"/>
</g></g></g></svg>'''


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or WHITE,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or YEL})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and sc.get('doodle') not in (None, 'none'): die(f'{w}: use only one of "doodle" or "broll" (the b-roll replaces the doodle)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'heading': short(sc.get('heading'), f'{w} "heading"', 40),
                    'pose': choice(sc, 'pose', POSE_NAMES, w), 'mood': choice(sc, 'mood', MOODS, w),
                    'doodle': choice(sc, 'doodle', DOODLES, w), 'broll': broll})
    return out


TX = 84                    # text left edge on the board
SMALL = .62                # teacher scale (about her bottom-right) in b-roll scenes
THEME = dict(font='"Gochi Hand",cursive', ink=WHITE, accent=YEL, accent2=CHALK['blue'], warm=CHALK['pink'], gold=YEL,
             ok=CHALK['green'], card='#2a4a3d', card_line=WHITE, line='#5f7d72', shadow='none', drop='none', radius=.1,
             stroke=1.2, icon_mode='outline', ease_in='power1.out', label_weight=400, year_weight=400, tracking='0',
             paper='#2f5145', paper_dot='#3d6155', paper_line=WHITE, wave=CHALK['blue'], measure=lambda t, px, wt: width(t, px))


def build(scenes):
    N = len(scenes)
    for k, sc in enumerate(scenes):
        chars = sum(len(l['text']) for l in sc['lines']) + len(sc['heading'] or '')
        sc['dur'] = sc['seconds'] or round(round(min(12.0, max(4.0, 2.6 + chars / 13)), 1) + (2.4 if sc['broll'] else 0), 1)
        sc['pose'] = sc['pose'] or DEF_POSES[k % len(DEF_POSES)]
        sc['mood'] = sc['mood'] or 'happy'
        sc['doodle'] = None if sc['doodle'] in (None, 'none') else sc['doodle']
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss, was_small = '', '', 0.0, '', False
    talk = []                          # (start, end) windows where the teacher talks
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        T = lambda x: round(s + x, 2)
        top = 74
        head = ''
        if sc['heading']:
            ht, hpx = sc['heading'], 62
            while hpx > 34 and width(ht, hpx) > 900: hpx -= 2
            if width(ht, hpx) > 900: ht = cut(ht, hpx, 900)
            hw = min(900, width(ht, hpx))
            head = (f'<div class="hd" id="{p}h" style="font-size:{hpx}px">{html.escape(ht)}</div>'
                    f'<div class="hdu" id="{p}hu" style="top:{top + int(hpx * 1.08)}px;width:{hw:.0f}px"></div>')
            top += int(hpx * 1.08) + 26
        bro = sc['broll']
        if bro:
            tw, h = 920, 300 - top        # compact title on top; the b-roll fills the board left of the small teacher
        elif sc['doodle']:
            tw, h = 920, 432 - top        # full width above the teacher's head; doodle below at the left
        else:
            tw, h = 540, 980 - top        # left column beside the teacher
        px, rows = fit_block(sc["lines"], tw, h, 72 if bro else 92 if not sc["doodle"] else 84, 30, 1.12, .22)
        inner, flat, uls = '', [], []
        for li, rr in enumerate(rows):
            l = sc['lines'][li]
            inner += f'<div class="ln" style="color:{l["color"]};margin-top:{0 if li == 0 else round(px * .22)}px">'
            for r in rr:
                rid = f'{p}r{len(flat)}'
                h_, n = row_html(r, l['hlc'], rid)
                inner += f'<div class="row" id="{rid}">{h_}</div>'
                uls += [(len(flat), k) for k in range(n)]
                flat.append(width(' '.join(x[0] for x in r), px))
            inner += '</div>'
        valign = 'flex-start' if sc['doodle'] or bro else 'center'
        txt = f'<div class="txt" id="{p}t" style="top:{top}px;height:{h}px;width:{tw}px;font-size:{px}px;justify-content:{valign}">{inner}</div>'
        dood = ''
        if sc['doodle']:
            dsz = min(300, 1000 - 470)
            dood = (f'<div class="dd" id="{p}d" style="width:{dsz}px;height:{dsz}px"><svg viewBox="-12 -12 324 324" width="{dsz}" height="{dsz}">'
                    f'<path d="{DOODLE[sc["doodle"]]}" class="c1"/><path d="{DOODLE[sc["doodle"]]}" class="c2" transform="translate(2.5 1.5)"/></svg></div>')
        bh, bc, bjs = render_broll(bro, si, s, d, THEME, (60, 310, 740, 640))
        bcss = bcss or bc; js += bjs
        if bool(bro) != was_small:   # teacher shrinks to the bottom-right corner while a b-roll owns the board
            a, b = (1, SMALL) if bro else (SMALL, 1)
            js += f'tl.fromTo("#tch",{{scale:{a},transformOrigin:"100% 100%"}},{{scale:{b},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{(s + .05 if si else 0):.2f});\n'
            was_small = bool(bro)
        body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">{head}{txt}{dood}{bh}</div>\n'

        # --- writing: heading, then each row left to right with the chalk following ---
        t = .45
        if sc['heading']:
            hd = round(min(1.4, .3 + len(sc['heading']) * .035), 2)
            js += f'tl.fromTo("#{p}h",{{clipPath:"inset(-10% 100% -20% 0%)"}},{{clipPath:"inset(-10% 0% -20% 0%)",duration:{hd},ease:"none",immediateRender:false}},{T(t)});\n'
            js += f'tl.fromTo("#{p}hu",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power1.out",immediateRender:false}},{T(t + hd)});\n'
            t += hd + .35
        # keep writing inside the scene: compress if the text is long
        rd = [max(.35, .1 + w / 520) for w in flat]
        budget = max(1.0, d - t - 1.4 - (1.2 if sc['doodle'] else 0))
        k = min(1.0, budget / (sum(rd) + .08 * len(rd)))
        w0 = t
        nrows = len(flat)
        H = nrows * px * 1.12 + px * .22 * (len(rows) - 1)
        y = top + (0 if sc['doodle'] or bro else (h - H) / 2)
        ry, li_of = [], [li for li, rr in enumerate(rows) for _ in rr]
        for ri in range(nrows):
            if ri and li_of[ri] != li_of[ri - 1]: y += px * .22
            ry.append(y + px * .82); y += px * 1.12
        for ri, w in enumerate(flat):
            dur = round(rd[ri] * k, 2)
            js += f'tl.fromTo("#{p}r{ri}",{{clipPath:"inset(-15% 100% -25% 0%)"}},{{clipPath:"inset(-15% 0% -25% 0%)",duration:{dur},ease:"none",immediateRender:false}},{T(t)});\n'
            # chalk stick rides along the row being written (it is outside the start-state preset below)
            js += f'tl.fromTo("#chk",{{x:{TX:.0f},y:{ry[ri]:.0f},opacity:1}},{{x:{TX + w:.0f},y:{ry[ri]:.0f},opacity:1,duration:{dur},ease:"none",immediateRender:false}},{T(t)});\n'
            t += dur + round(.08 * k, 2)
        js += f'tl.set("#chk",{{opacity:0}},{T(t)});\n'
        talk.append((T(w0), T(t)))
        for ri, kk in uls:
            js += f'tl.fromTo("#{p}r{ri}u{kk}",{{scaleX:0}},{{scaleX:1,duration:.3,ease:"power1.out",immediateRender:false}},{T(t + .1)});\n'
        if sc['doodle']:
            js += f'tl.fromTo("#{p}d",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:1.0,ease:"power1.inOut",immediateRender:false}},{T(min(t + .2, d - 1.6))});\n'
        # --- teacher pose + face for this scene ---
        pose = sc['pose']
        if pose == 'point' and not (sc['doodle'] or bro): pose = 'point_up'
        a = POSES[pose]
        js += (f'tl.to("#uL",{{rotation:{a[0]},svgOrigin:"{SH["L"][0]} {SH["L"][1]}",duration:.6,ease:"back.out(1.6)"}},{T(.05)});'
               f'tl.to("#fL",{{rotation:{a[1]},svgOrigin:"{SH["L"][0]} {SH["L"][1] + UP}",duration:.6,ease:"back.out(1.6)"}},{T(.1)});'
               f'tl.to("#uR",{{rotation:{a[2]},svgOrigin:"{SH["R"][0]} {SH["R"][1]}",duration:.6,ease:"back.out(1.6)"}},{T(.05)});'
               f'tl.to("#fR",{{rotation:{a[3]},svgOrigin:"{SH["R"][0]} {SH["R"][1] + UP}",duration:.6,ease:"back.out(1.6)"}},{T(.1)});\n')
        js += f'tl.set("#stk",{{opacity:{1 if pose.startswith("point") else 0}}},{T(.1)});\n'
        if pose == 'wave':
            n = max(1, int((d - 1.2) / .7) // 2 * 2 - 1)
            js += f'tl.to("#fR",{{rotation:{a[3] - 26},svgOrigin:"{SH["R"][0]} {SH["R"][1] + UP}",duration:.35,yoyo:true,repeat:{n},ease:"sine.inOut"}},{T(.75)});\n'
        mood = sc['mood']
        js += f'tl.set("#m_happy",{{opacity:{1 if mood in ("happy", "wink") else 0}}},{s});tl.set("#m_surprised",{{opacity:{1 if mood == "surprised" else 0}}},{s});tl.set("#m_serious",{{opacity:{1 if mood == "serious" else 0}}},{s});\n'
        js += f'tl.set("#eR",{{opacity:{0 if mood == "wink" else 1}}},{s});tl.set("#eW",{{opacity:{1 if mood == "wink" else 0}}},{s});\n'
        by = {'surprised': -7, 'serious': 3}.get(mood, 0)
        br = {'serious': 8}.get(mood, 0)
        js += f'tl.to("#bL",{{y:{by},rotation:{br},svgOrigin:"150 116",duration:.3}},{T(.1)});tl.to("#bR",{{y:{by},rotation:{-br},svgOrigin:"190 116",duration:.3}},{T(.1)});\n'
        if si < N - 1:   # felt duster wipes the board, the writing fades under it
            e0 = round(s + d - .75, 2)
            js += f'tl.set("#dus",{{x:-260,y:120,opacity:1}},{e0});tl.to("#dus",{{keyframes:[{{x:260,y:300,duration:.18}},{{x:60,y:470,duration:.18}},{{x:560,y:640,duration:.2}},{{x:1100,y:760,duration:.16}}]}},{e0});\n'
            js += f'tl.to("#{p}",{{opacity:0,duration:.55,ease:"power1.in"}},{round(e0 + .08, 2)});\n'
        start += d
    # talking mouth + head bob while writing; blinking all video long (all plain sets: seek-safe)
    for a, b in talk:
        x, open_ = a, True
        while x < b - .05:
            js += f'tl.set("#m_talk",{{opacity:{1 if open_ else 0}}},{x:.2f});'
            x += .16 if open_ else .12; open_ = not open_
        js += f'tl.set("#m_talk",{{opacity:0}},{b:.2f});\n'
    bt = 1.3
    while bt < total - .3:
        js += f'tl.set("#eyes",{{scaleY:.1,svgOrigin:"170 146"}},{bt:.2f});tl.set("#eyes",{{scaleY:1,svgOrigin:"170 146"}},{bt + .12:.2f});'
        bt += 2.9 if int(bt * 10) % 2 else 3.6
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js) if m[0] != '"#chk"') + '\n' + js
    return total, PAGE.format(total=total, body=body, js=js, teacher=TEACHER, breaths=max(1, int(total / 1.8)), bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#5b3a22;font-family:"Gochi Hand",cursive}}
#wood{{position:absolute;inset:0;background:linear-gradient(90deg,#6b4428,#83552f 20%,#6a4327 45%,#8a5a33 70%,#6b4428);}}
#board{{position:absolute;left:30px;top:30px;width:1020px;height:960px;border-radius:6px;
  background:radial-gradient(ellipse at 30% 25%,#35574a 0%,#2a4a3d 45%,#203b31 100%);
  box-shadow:inset 0 0 0 3px #3e2817,inset 0 6px 18px rgba(0,0,0,.55),inset 0 0 120px rgba(0,0,0,.35)}}
#smudge{{position:absolute;left:30px;top:30px;width:1020px;height:960px;
  background:radial-gradient(ellipse 300px 90px at 260px 300px,rgba(255,255,255,.05),transparent 70%),
  radial-gradient(ellipse 380px 110px at 640px 720px,rgba(255,255,255,.045),transparent 70%),
  radial-gradient(ellipse 260px 70px at 760px 180px,rgba(255,255,255,.035),transparent 70%)}}
#tray{{position:absolute;left:20px;top:988px;width:1040px;height:26px;background:linear-gradient(#9a6a3e,#6e4526);border-radius:3px;box-shadow:0 6px 10px rgba(0,0,0,.4)}}
.pc{{position:absolute;top:978px;height:12px;border-radius:3px}}
#er{{position:absolute;left:470px;top:962px;width:120px;height:30px;border-radius:5px;background:linear-gradient(#c9b48a 0 40%,#3a3a44 40%)}}
.scene{{position:absolute;inset:0}}
.hd{{position:absolute;left:84px;top:74px;color:#f3f1ea;line-height:1.08;white-space:nowrap;text-shadow:0 0 3px rgba(255,255,255,.35)}}
.hdu{{position:absolute;left:84px;height:5px;border-radius:3px;background:#f3f1ea;opacity:.85;transform-origin:left}}
.txt{{position:absolute;left:84px;display:flex;flex-direction:column;line-height:1.12;color:#f3f1ea;
  text-shadow:0 0 3px rgba(255,255,255,.35),1px 1px 0 rgba(255,255,255,.08)}}
.row{{white-space:nowrap;opacity:.94}}
.hl{{position:relative;display:inline-block}}
.ul{{position:absolute;left:0;right:0;bottom:.02em;height:.07em;border-radius:.05em;opacity:.85;transform-origin:left center}}
.dd{{position:absolute;left:120px;top:480px}}
.dd svg{{overflow:visible;fill:none;stroke-linecap:round;stroke-linejoin:round}}
.c1{{stroke:#f3f1ea;stroke-width:7;opacity:.9}}
.c2{{stroke:#ffffff;stroke-width:3;opacity:.35}}
#tch{{position:absolute;left:690px;top:392px;width:340px;height:700px}}
#chk{{position:absolute;left:-8px;top:-34px;width:46px;height:14px;border-radius:4px;background:linear-gradient(#ffffff,#d9d6cc);box-shadow:2px 3px 4px rgba(0,0,0,.4);transform-origin:0 50%;rotate:-55deg;opacity:0}}
#dus{{position:absolute;left:0;top:0;width:190px;height:70px;border-radius:10px;background:linear-gradient(#c9a26a 0 55%,#3c3c46 55%);
  box-shadow:0 10px 18px rgba(0,0,0,.45);transform-origin:50% 50%;rotate:-8deg}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="wood"></div><div id="board"></div><div id="smudge"></div>
<div id="tray"></div><div class="pc" style="left:120px;width:70px;background:#f3f1ea"></div><div class="pc" style="left:214px;width:52px;background:#f7dc6f"></div>
<div class="pc" style="left:290px;width:44px;background:#f5a3c0"></div><div id="er"></div></div>
{body}
<div id="tlay" class="clip" data-start="0" data-duration="{total}" data-track-index="80"><div id="chk"></div><div id="tch">{teacher}</div><div id="dus"></div></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
gsap.set("#dus",{{x:-400,opacity:0}});gsap.set("#chk",{{opacity:0}});tl.set("#chk",{{opacity:0}},0);
// the teacher breathes gently all video long
tl.fromTo("#tb",{{y:0}},{{y:-5,duration:.9,yoyo:true,repeat:{breaths},ease:"sine.inOut",immediateRender:false}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 29 blackboard teacher explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm29.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
