#!/usr/bin/env python3
"""Style 30: horizontal timeline infographic (no footage, silent), 1:1 1080x1080. For history, journeys, step-by-step.
One long horizontal timeline on a cool light grid, Inter. Every scene is a stop on the line: a big date or step label
above the line, an icon in a coloured node on the line, and a white card with the text below it. Between scenes the
camera glides along the line to the next stop (with a slight pull-back), the filled part of the line grows, and a
year label rolls from the previous year to the new one when both are plain numbers. A mini-map at the top shows
where we are in the whole journey.

Usage: python3 scripts/make_m30.py --content content.json [--out engine/m30.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m30.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"title": ..., "scenes": [...]} or a bare list of scenes.
Top level (optional, only with the {"scenes": ...} form):
  title    small heading at the top left, e.g. "Sejarah Harga Petrol"            default none
Each scene (one stop on the timeline):
  lines    1-6 short lines (strings or objects, see below); long lines wrap      required
  seconds  scene length, 2-15                                                    optional; default from text amount
  date     the label above the line: a year "1973", a date "Mac 2024", a step "Langkah 2"   optional; default "01", "02"...
  icon     the icon in the node: flag | oil | factory | ship | chart_up | chart_down | coin | globe | leaf |
           fruit | people | car | house | bolt | star | clock | question | check | bulb   optional; default rotates
  accent   colour of this stop: teal | amber | coral | violet | blue | green | "#rrggbb"      optional; default rotates
  broll    an animated cutaway drawn inside this stop's white card (Inter, timeline blue); the lines become a compact
           title (1-2 lines) at the top of the card. It only uses the card, so it combines with date/icon/accent.
           Only "icons" and "route": the video is already a timeline, so give each date its own scene instead
           of a "timeline" b-roll. Starts once the card is in. +2.4 s on the default scene length.  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
           icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                  clock globe cart phone idea   (icons 2-4 items, route 2-5; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                     required
  color            ink | grey | teal | amber | coral | violet | blue | green | red | "#rrggbb"   default ink
  highlight        a word/phrase inside text, shown white on a marker of highlight_color
  highlight_color  colour of that marker                                         default: the stop's accent
Example:
  {"title": "Sejarah Harga Petrol",
   "scenes": [
    {"date": "1973", "icon": "oil", "lines": ["Krisis minyak dunia", {"text": "harga naik 4 kali ganda", "highlight": "4 kali"}]},
    {"date": "2024", "icon": "chart_up", "accent": "coral", "lines": ["Subsidi disasarkan"]}]}
Rules: any total length (no limit). Text size is computed from the measured width of every word, lines wrap inside the card;
below the minimum size the text is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK, GREY = '#14213d', '#6b7280'
ACCENTS = {'teal': '#0e9f8e', 'amber': '#e89b0c', 'coral': '#ec5b4f', 'violet': '#7c5cdb', 'blue': '#2f6fe4', 'green': '#3a9d4a'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#d92d2d', white='#ffffff')
ROTATE = ('teal', 'amber', 'coral', 'violet', 'blue', 'green')

# Inter advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = {600: '27 30 49 64 65 99 65 31 37 37 52 67 30 46 30 37 65 41 62 63 66 60 63 57 63 63 30 32 67 67 67 53 98 71 66 73 72 60 59 75 74 27 58 69 57 91 76 77 64 77 65 65 65 74 71 100 70 70 64 37 37 37 48 46 34 57 62 58 62 59 38 62 60 25 25 56 25 89 60 60 62 62 39 54 34 60 57 83 56 58 56 44 35 44 67 91',
      800: '22 36 59 66 66 103 68 35 38 38 58 69 35 47 35 40 69 44 64 66 69 63 66 59 66 66 35 36 69 69 69 58 104 77 66 74 72 61 59 75 75 29 59 74 57 94 77 77 65 78 66 66 68 73 77 106 76 75 68 38 40 38 49 48 38 59 64 60 64 60 41 64 64 28 28 59 28 93 64 62 64 64 42 57 38 64 62 86 59 62 58 49 39 49 69 106'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=600):
    return sum(W[wt].get(c, 66) for c in text) * px / 100 * 1.05


def color(v, where, table=COLORS):
    if v is None: return None
    v = str(v).strip().lower()
    if v in table: return table[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in table if k != 'gray')} or a hex like #0e9f8e")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


# ---------- text: wrap every line into rows at the largest size that fits the box ----------
def words_of(line):
    t, hl = line['text'], line['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    out, pos = [], 0
    for w in t.split(' '):
        out.append((w, k >= 0 and pos < k + len(hl) and pos + len(w) > k))
        pos += len(w) + 1
    return out


def rw(row, px):        # row width incl. marker padding
    return width(' '.join(x[0] for x in row), px) + (.3 * px if any(x[1] for x in row) else 0)


def wrap(words, px, maxw):
    rows, cur = [], []
    for w in words:
        if cur and rw(cur + [w], px) > maxw: rows.append(cur); cur = [w]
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
    for px in range(best, max(minimum, int(best * .9)) - 1, -2):
        if all(rw(w, px) <= maxw for w in ws) and tall([[0]] * len(lines), px) <= maxh:
            return px, [[w] for w in ws]
    for px in range(best, minimum - 1, -2):
        rows = [balance(w, px, maxw) for w in ws]
        if any(rw(r, px) > maxw for rr in rows for r in rr): continue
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
                while len(last) > 1 and rw(last, px) + width('…', px) > maxw: last.pop()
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
            parts.append(f'<span class="hl"><i class="mk" id="{uid}m{n}" style="background:{hlc}"></i><b id="{uid}b{n}">{txt}</b></span>'); n += 1
        else: parts.append(txt)
        i = j
    return ' '.join(parts), n


# ---------- icons (48x48, white on the node colour) ----------
S_ = ' fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"'
F_ = ' fill="#fff"'


def _star(cx, cy, r1, r2):
    return 'M' + ' L'.join(f'{cx + (r1 if k % 2 == 0 else r2) * math.cos(math.radians(-90 + k * 36)):.1f} {cy + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(-90 + k * 36)):.1f}' for k in range(10)) + ' Z'


ICONS = {
    'flag': f'<path d="M14 43 V6"{S_}/><path d="M15 8 H37 L31 15.5 L37 23 H15 Z"{F_}/>',
    'oil': f'<path d="M24 5 C24 5 11 21 11 30 A13 13 0 0 0 37 30 C37 21 24 5 24 5 Z"{F_}/><path d="M18 30 A6 6 0 0 0 23 36" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>',
    'factory': f'<path d="M5 42 V22 L15 28 V22 L25 28 V22 L33 27 V8 H41 V42 Z"{F_}/><rect x="10" y="33" width="5" height="5" fill="currentColor"/><rect x="20" y="33" width="5" height="5" fill="currentColor"/>',
    'ship': f'<path d="M5 29 H43 L36 40 H12 Z"{F_}/><path d="M15 18 H31 V29 H15 Z"{F_}/><path d="M23 6 V18 M23 7 L32 12 L23 15"{S_}/>',
    'chart_up': f'<path d="M6 41 H42 M6 41 V7"{S_}/><path d="M11 34 L20 24 L27 30 L39 15 M31 15 H39 V23"{S_}/>',
    'chart_down': f'<path d="M6 41 H42 M6 41 V7"{S_}/><path d="M11 13 L20 23 L27 18 L39 32 M31 32 H39 V24"{S_}/>',
    'coin': f'<circle cx="24" cy="24" r="17"{S_}/><text x="24" y="29.5" text-anchor="middle" font-family="Inter" font-weight="800" font-size="14" fill="#fff">RM</text>',
    'globe': f'<circle cx="24" cy="24" r="17"{S_}/><ellipse cx="24" cy="24" rx="7.5" ry="17"{S_}/><path d="M7 24 H41 M10 15 H38 M10 33 H38"{S_}/>',
    'leaf': f'<path d="M9 39 C9 19 21 8 40 8 C40 27 29 39 9 39 Z"{F_}/><path d="M11 37 L29 19" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>',
    'fruit': f'<path d="{" ".join(f"M{24 + 12 * math.cos(math.radians(a - 12)):.1f} {26 + 13 * math.sin(math.radians(a - 12)):.1f} L{24 + 19 * math.cos(math.radians(a)):.1f} {26 + 20 * math.sin(math.radians(a)):.1f} L{24 + 12 * math.cos(math.radians(a + 12)):.1f} {26 + 13 * math.sin(math.radians(a + 12)):.1f} Z" for a in range(0, 360, 30))}"{F_}/><ellipse cx="24" cy="26" rx="13" ry="14"{F_}/><path d="M24 12 C23 8 25 5 28 3"{S_}/>',
    'people': f'<circle cx="17" cy="16" r="6.5"{F_}/><circle cx="32" cy="18" r="5.5"{F_}/><path d="M5 40 C5 30 10 26 17 26 C24 26 29 30 29 40 Z"{F_}/><path d="M28 40 C28 33 30 28 34 28 C40 28 43 32 43 40 Z"{F_}/>',
    'car': f'<path d="M5 32 V26 L10 24 L15 15 H33 L38 24 L43 26 V32 Z"{F_}/><circle cx="14" cy="33" r="5" fill="currentColor" stroke="#fff" stroke-width="3"/><circle cx="34" cy="33" r="5" fill="currentColor" stroke="#fff" stroke-width="3"/>',
    'house': f'<path d="M6 24 L24 8 L42 24"{S_}/><path d="M11 22 V41 H37 V22 L24 11 Z"{F_}/><rect x="20" y="29" width="8" height="12" fill="currentColor"/>',
    'bolt': f'<path d="M27 4 L10 27 H22 L18 44 L38 18 H26 Z"{F_}/>',
    'star': f'<path d="{_star(24, 25, 19, 8)}"{F_}/>',
    'clock': f'<circle cx="24" cy="24" r="17"{S_}/><path d="M24 14 V24 L31 29"{S_}/>',
    'question': f'<path d="M15 16 C15 9 20 6 24.5 6 C30 6 34 10 34 15 C34 22 25 23 25 30 V32"{S_}/><circle cx="25" cy="40" r="2.8"{F_}/>',
    'check': f'<path d="M9 25 L19 35 L39 13"{S_} stroke-width="5"/>',
    'bulb': f'<path d="M24 5 C16 5 11 11 11 18 C11 24 15 27 17 30 V35 H31 V30 C33 27 37 24 37 18 C37 11 32 5 24 5 Z"{F_}/><path d="M18 40 H30 M20 44 H28"{S_}/>',
}
DEF_ICONS = ('flag', 'chart_up', 'globe', 'coin', 'clock', 'star')


def parse(data):
    top = data if isinstance(data, dict) else {}
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    title = short(top.get('title'), '"title"', 40)
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15): die(f'{w}: "seconds" must be a number from 2 to 15')
        acc = color(sc.get('accent'), f'{w} "accent"', ACCENTS) or ACCENTS[ROTATE[(i - 1) % len(ROTATE)]]
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs non-empty "text"')
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or acc})
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w}: "icon" must be one of {" | ".join(ICONS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and broll['type'] == 'timeline': die(f'{w} "broll": "type" must be "icons" or "route" here (this style is already a timeline: give each date its own scene)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'date': short(sc.get('date'), f'{w} "date"', 24) or f'{i:02d}',
                    'icon': icon or DEF_ICONS[(i - 1) % len(DEF_ICONS)], 'acc': acc, 'broll': broll})
    return title, out


SP = 820                    # distance between stops on the line
TRACK_Y = 452
PAN = 1.1                   # camera move at the start of every scene after the first
BR_BOX = (24, 134, 752, 294)   # b-roll inside the card (card padding box), under a compact title
THEME = dict(font='"Inter",sans-serif', ink=INK, accent='#2f6fe4', accent2='#7fa8ff', warm=ACCENTS['coral'], gold=ACCENTS['amber'],
             ok=ACCENTS['teal'], card='#ffffff', card_line='#e3e9f1', shadow='0 8px 20px rgba(20,33,61,.12)', radius=.22,
             ease_in='back.out(1.8)', label_weight=600, year_weight=800, tracking='-.015em',
             measure=lambda t, px, wt: width(t, px, 800 if wt >= 700 else 600))


def build(title, scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(12.0, max(3.5, 2.6 + chars / 15)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    world, js, start, bcss = '', '', 0.0, ''
    wl = 540 + (N - 1) * SP + 1200
    mm = ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        cx = 540 + si * SP
        acc = sc['acc']
        dt, dpx = sc['date'], 150
        while dpx > 48 and width(dt, dpx, 800) > 780: dpx -= 2
        if width(dt, dpx, 800) > 780:
            while len(dt) > 1 and width(dt + '…', 48, 800) > 780: dt = dt[:-1]
            dt += '…'
        br = sc['broll']
        px, rows = fit_block(sc['lines'], 712, 100 if br else 392, 40 if br else 58, 26, 1.22, .3)
        inner, ri, mks = '', 0, []
        for li, rr in enumerate(rows):
            l = sc['lines'][li]
            inner += f'<div class="ln" style="color:{l["color"]};margin-top:{0 if li == 0 else round(px * .3)}px">'
            for r in rr:
                h_, n = row_html(r, l['hlc'], f'{p}r{ri}')
                inner += f'<div class="row" id="{p}r{ri}">{h_}</div>'
                mks += [(ri, k, l['color']) for k in range(n)]; ri += 1
            inner += '</div>'
        a = PAN if si else .5                       # when the stop is reached
        if br:   # items start once the card is in (the camera is still moving before that)
            n_, t1 = len(br['pts']), max(a + 1.0, .72 * d)
            br['times'] = [round(a + .5 + (t1 - a - .5) * i / (n_ - 1), 2) for i in range(n_)]
        bh, bc, bjs = render_broll(br, si, s, d, THEME, BR_BOX)
        bcss = bcss or bc
        world += (f'<div class="date" id="{p}d" style="left:{cx - 400}px;font-size:{dpx}px;color:{acc}">{html.escape(dt)}</div>'
                  f'<div class="stem" id="{p}s" style="left:{cx - 2}px;background:{acc}"></div>'
                  f'<div class="ring" id="{p}g" style="left:{cx - 46}px;border-color:{acc}"></div>'
                  f'<div class="node" id="{p}n" style="left:{cx - 46}px;background:{acc};color:{acc}"><svg viewBox="0 0 48 48" width="52" height="52">{ICONS[sc["icon"]]}</svg></div>'
                  f'<div class="card" id="{p}c" style="left:{cx - 400}px;border-top-color:{acc}"><div class="txt" style="font-size:{px}px' + (';height:100px;justify-content:flex-start' if br else '') + f'">{inner}</div>{bh}</div>')
        mm += f'<div class="mmd" id="m{si}" style="left:{90 + (900 * si / max(N - 1, 1) if N > 1 else 450) - 9:.0f}px"></div>'
        T = lambda x: round(s + x, 2)
        if si:
            # camera glides to this stop with a slight pull-back; the filled line grows behind it
            js += f'tl.fromTo("#world",{{x:{-(si - 1) * SP}}},{{x:{-si * SP},duration:{PAN},ease:"power3.inOut",immediateRender:false}},{s});\n'
            js += f'tl.to("#cam",{{keyframes:[{{scale:.9,duration:{PAN / 2:.2f},ease:"power2.out"}},{{scale:1,duration:{PAN / 2:.2f},ease:"power2.in"}}]}},{s});\n'
            js += f'tl.fromTo("#fill",{{scaleX:{(si - 1) / (N - 1):.4f}}},{{scaleX:{si / (N - 1):.4f},duration:{PAN},ease:"power3.inOut",immediateRender:false}},{s});\n'
            js += f'tl.to("#s{si - 1}c",{{opacity:0,y:30,duration:.4,ease:"power1.in"}},{s});tl.to(["#s{si - 1}d","#s{si - 1}n","#s{si - 1}s"],{{opacity:.35,duration:.4}},{s});\n'
            js += f'tl.to("#m{si - 1}",{{scale:1,duration:.3}},{s});'
            # year roll: both labels are plain numbers -> count from the old one to the new one while the camera moves
            pv = scenes[si - 1]['date']
            if re.fullmatch(r'\d{1,6}', pv) and re.fullmatch(r'\d{1,6}', sc['date']) and pv != sc['date']:
                a0, a1, steps = int(pv), int(sc['date']), 14
                js += f'tl.set("#{p}d",{{textContent:"{a0}"}},0);'
                for k in range(1, steps + 1):
                    v = round(a0 + (a1 - a0) * (1 - (1 - k / steps) ** 2))
                    js += f'tl.set("#{p}d",{{textContent:"{v}"}},{round(s + PAN * k / steps, 2)});'
                js += '\n'
        else:
            js += f'tl.fromTo("#trk",{{scaleX:0}},{{scaleX:1,duration:1.0,ease:"power2.out",immediateRender:false}},0);\n'
        js += f'tl.fromTo("#m{si}",{{scale:1}},{{scale:1.7,backgroundColor:"{acc}",borderColor:"{acc}",duration:.4,ease:"back.out(2)",immediateRender:false}},{T(a - .3)});\n'
        js += f'tl.fromTo("#{p}n",{{scale:0,rotation:-90}},{{scale:1,rotation:0,duration:.55,ease:"back.out(1.8)",immediateRender:false}},{T(.2 if si else a - .35)});\n'
        js += f'tl.fromTo("#{p}d",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.55,ease:"power3.out",immediateRender:false}},{T(.1 if si else .2)});\n'
        js += f'tl.fromTo("#{p}s",{{scaleY:0}},{{scaleY:1,duration:.3,ease:"power2.out",immediateRender:false}},{T(a)});\n'
        js += f'tl.fromTo("#{p}c",{{opacity:0,y:50}},{{opacity:1,y:0,duration:.55,ease:"power3.out",immediateRender:false}},{T(a + .15)});\n'
        for r in range(ri):
            js += f'tl.fromTo("#{p}r{r}",{{opacity:0,x:-24}},{{opacity:1,x:0,duration:.45,ease:"power2.out",immediateRender:false}},{T(a + .35 + .12 * r)});\n'
        tm = T(a + .45 + .12 * ri)
        for r, k, col in mks:
            js += f'tl.fromTo("#{p}r{r}m{k}",{{scaleX:0}},{{scaleX:1,duration:.4,ease:"power2.inOut",immediateRender:false}},{tm});'
            js += f'tl.fromTo("#{p}r{r}b{k}",{{color:"{col}"}},{{color:"#ffffff",duration:.2,immediateRender:false}},{round(tm + .15, 2)});\n'
        js += bjs
        # the node keeps sending out a soft ring while we stay here
        live = d - a - .4
        if live > 1.2:
            n = max(0, int(live / 1.4) - 1)
            js += f'tl.fromTo("#{p}g",{{scale:1,opacity:.55}},{{scale:1.9,opacity:0,duration:1.4,repeat:{n},ease:"power1.out",immediateRender:false}},{T(a + .2)});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js) if m[0] not in ('"#world"', '"#fill"') and not m[0].endswith('g"')) + '\n' + js
    head = ''
    if title:
        tt, tpx = title.upper(), 26
        while tpx > 16 and width(tt, tpx, 800) + .14 * tpx * len(tt) > 700: tpx -= 1
        head = f'<div class="ttl" style="font-size:{tpx}px">{html.escape(tt)}</div>'
    fill_w = (N - 1) * SP
    return total, PAGE.format(total=total, world=world, js=js, wl=wl, head=head, mm=mm, fillw=max(fill_w, 1),
                              acc0=scenes[0]['acc'], N=N, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#eef2f7;font-family:"Inter",sans-serif;color:#14213d}}
#bg{{position:absolute;inset:0;background:radial-gradient(circle,rgba(20,33,61,.13) 1.6px,transparent 2px) 0 0/36px 36px,
  radial-gradient(ellipse at 50% 40%,#f7f9fc 0%,#eef2f7 60%,#e3e9f1 100%)}}
.ttl{{position:absolute;left:90px;top:54px;font-weight:800;letter-spacing:.14em;color:#14213d;white-space:nowrap;line-height:1}}
.mm{{position:absolute;left:90px;top:108px;width:900px;height:3px;background:rgba(20,33,61,.18);border-radius:2px}}
.mmd{{position:absolute;top:100px;width:18px;height:18px;border-radius:50%;background:#eef2f7;border:3px solid rgba(20,33,61,.35)}}
#cam{{position:absolute;inset:0;transform-origin:540px {ty}px}}
#world{{position:absolute;left:0;top:0;width:{wl}px;height:1080px}}
#trk{{position:absolute;left:-300px;top:{ty0}px;width:{wl}px;height:8px;border-radius:4px;background:#c9d3e1;transform-origin:840px 50%}}
#tick{{position:absolute;left:-300px;top:{tyt}px;width:{wl}px;height:14px;
  background:repeating-linear-gradient(90deg,rgba(20,33,61,.28) 0 2px,transparent 2px 41px);-webkit-mask:linear-gradient(#000,#000)}}
#fill{{position:absolute;left:540px;top:{ty0}px;width:{fillw}px;height:8px;border-radius:4px;transform-origin:left center;
  background:linear-gradient(90deg,{acc0},#14213d)}}
.date{{position:absolute;top:196px;width:800px;height:200px;display:flex;align-items:flex-end;justify-content:center;font-weight:800;letter-spacing:-.03em;line-height:1;white-space:nowrap}}
.node{{position:absolute;top:{tyn}px;width:92px;height:92px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  box-shadow:0 0 0 8px #eef2f7,0 10px 24px rgba(20,33,61,.25)}}
.ring{{position:absolute;top:{tyn}px;width:92px;height:92px;border-radius:50%;border:4px solid;opacity:0}}
.stem{{position:absolute;top:{tys}px;width:4px;height:44px;border-radius:2px;transform-origin:top}}
.card{{position:absolute;top:546px;width:800px;height:448px;background:#fff;border-radius:22px;border-top:10px solid;
  box-shadow:0 24px 60px rgba(20,33,61,.14),0 2px 6px rgba(20,33,61,.06);padding:26px 44px}}
.txt{{width:712px;height:392px;display:flex;flex-direction:column;justify-content:center;line-height:1.22;font-weight:600;letter-spacing:-.015em}}
.row{{white-space:nowrap}}
.hl{{position:relative;display:inline-block;padding:0 .15em}}
.hl b{{position:relative;font-weight:700}}
.mk{{position:absolute;left:0;right:0;top:.08em;bottom:.02em;border-radius:.18em;transform-origin:left center}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div>
<div id="cam"><div id="world"><div id="tick"></div><div id="trk"></div><div id="fill"></div>{world}</div></div>
{head}<div class="mm"></div>{mm}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
gsap.set("#world",{{x:0}});gsap.set("#fill",{{scaleX:0}});tl.set("#fill",{{scaleX:0}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''
PAGE = PAGE.replace('{ty}', str(TRACK_Y)).replace('{ty0}', str(TRACK_Y - 4)).replace('{tyt}', str(TRACK_Y + 12)) \
           .replace('{tyn}', str(TRACK_Y - 46)).replace('{tys}', str(TRACK_Y + 50))


def main():
    ap = argparse.ArgumentParser(description='Style 30 timeline infographic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm30.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
