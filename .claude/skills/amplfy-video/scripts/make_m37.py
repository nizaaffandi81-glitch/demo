#!/usr/bin/env python3
"""Style 37: Carta Alir (flowchart). Silent 1:1 (1080x1080) explainer, no footage.
Look: a clean flowchart on blue graph paper. Every line is one box (rounded step, pill for start/end, pointed
hexagon for a question, slanted box for data/input), solid colours with a soft offset shadow, a numbered badge on
each box and an optional line icon. Dark navy arrows connect the boxes. A title bar at the top-left and a small
progress chain (one dot per scene) at the top-right.
Motion: boxes pop in one by one; between them the arrow is DRAWN from tail to head and a small dot runs along it.
Each scene is its own chart; the old chart lifts away and the next one builds. Layouts: a column, a row, a
two-column snake, a yes/no branch and a cycle.
Use for: step-by-step processes, cause and effect, "what happens if" chains, decisions.

Usage: python3 scripts/make_m37.py --content content.json [--out engine/m37.html]
Then: python3 scripts/make_offline.py engine/m37.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m37.html --start 0 --end <total> -o ../results/motion/37_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines; each line is ONE box, connected in order. A line is a string, or an object:   required
             text             the words in the box (wraps and shrinks to fit)               required
             shape            start | step | question | data | end
                              default: first box of the video = start, last box of the video = end, a text
                              ending in "?" = question, otherwise step
             icon             money | fuel | globe | factory | truck | shop | people | up | down | warning |
                              check | cross | clock | idea | leaf | gear | home | phone      optional
             color            box colour: blue | teal | orange | pink | purple | green | red | yellow | navy |
                              grey | "#rrggbb" (text turns white or dark to stay readable)  default: rotates
             highlight        a word/phrase inside text, put on a marker pill               optional
             highlight_color  marker colour                                                 default yellow
  layout   down (column) | across (row, max 3 boxes) | snake (two columns) | branch (box 1 = question,
           box 2 = "yes" side, box 3 = "no" side, optional box 4 = where both meet; needs 3-4 lines) |
           cycle (boxes in a loop, 3-6 lines)
           default: 1-3 lines alternate down / across, 4-6 lines snake; a scene whose first line ends with "?" and
           has 3-4 lines becomes branch
  title    short heading for this scene, top-left (e.g. "Punca kenaikan")     optional
  yes_label / no_label   branch arrow labels                                  optional; default "Ya" / "Tidak"
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway under a compact chart, drawn in the flowchart's own box/arrow look (white boxes with
           navy outlines and offset shadow, navy arrows, blue track, Roboto): the scene's 1-2 lines become a small
           "across" row of boxes at the top and the cutaway fills the chart zone below, so layout must be across
           or left out. It lifts away with the chart. +2.4 s on the default scene length.        optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             (link arrow|plus|none; b-roll icon names are broll_lib's, listed in scripts/broll_lib.py)
  in       (free scenes only) how this scene ARRIVES over the previous one: wipe | iris | slide | zoom | drop | curtain
           or cut = a plain hard cut (default: the old chart lifts away, then this scene appears). Use a different one each time, or all cuts for a story.
  free     INSTEAD of lines/broll: you design the WHOLE scene (1080x1080) yourself: {"free": {"html","css","steps"}, "seconds": 2-15}.
           Same fields/rules as a "custom" cutaway (scripts/broll_lib.py "CUSTOM CUTAWAYS" incl. its newer step keys: blur, skew,
           strokeDashoffset line drawing, colour/size tweens with "to"), full-frame canvas. The scene only inherits this style's
           look: blue graph paper (draw your own #f5f8fd + grid if you cover it), Roboto, navy #1b2440 outlines and offset shadow
           (var(--shadow)), the palette blue #2f5bea / teal #0e9f9e / orange #f08c00 / gold #fcc419 / green #2b9348, and the
           numbered progress chain top-right stays on top. Beyond that you are free: diagrams, a drawn flow, a big number, a
           split, a map, a chart; vary the composition scene to scene, never two alike in a row, keep text >= 28px and inside
           the frame. Free scenes mix with normal chart scenes.
Example:
  {"scenes":[
    {"title":"Dari telaga ke pam","lines":["Minyak mentah dibeli",{"text":"Ditapis jadi petrol","icon":"factory"},
      {"text":"Dihantar ke stesen","icon":"truck"}]},
    {"layout":"branch","lines":["Harga dunia naik?","Harga pam naik","Harga kekal","Kita bayar"]}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (about 90 characters per box is comfortable, less in rows and cycles).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Roboto advance widths at 100px (measured in Chromium): 500 for box text, 700 for highlights/titles
W5 = json.loads(r'''{" ":24.8,"!":26.5,"\"":28.4,"#":60.3,"$":56.8,"%":73.6,"&":64.1,"'":13.2,"(":34.6,")":35.0,"*":44.3,"+":55.5,",":22.4,"-":34.0,".":27.8,"/":28.8,"0":56.8,"1":56.8,"2":56.8,"3":56.8,"4":56.8,"5":56.8,"6":56.8,"7":56.8,"8":56.8,"9":56.8,":":26.4,";":24.0,"<":50.9,"=":56.2,">":51.9,"?":48.6,"@":89.7,"A":66.3,"B":63.1,"C":65.3,"D":65.3,"E":56.5,"F":55.1,"G":68.1,"H":70.9,"I":28.3,"J":55.6,"K":63.2,"L":54.0,"M":87.4,"N":70.9,"O":68.9,"P":63.8,"Q":68.9,"R":63.0,"S":60.6,"T":61.6,"U":65.4,"V":64.6,"W":88.1,"X":63.1,"Y":61.9,"Z":60.3,"[":27.1,"\\":41.7,"]":27.1,"^":42.9,"_":44.8,"`":32.0,"a":53.9,"b":56.2,"c":52.2,"d":56.3,"e":53.6,"f":35.3,"g":56.7,"h":55.6,"i":25.5,"j":25.1,"k":52.2,"l":25.5,"m":87.1,"n":55.7,"o":56.7,"p":56.2,"q":56.6,"r":35.4,"s":51.5,"t":33.3,"u":55.6,"v":49.6,"w":74.2,"x":50.3,"y":49.0,"z":50.3,"{":33.4,"|":24.8,"}":33.4,"~":66.3,"…":70.8,"é":53.6,"è":53.6,"à":53.9,"â":53.9,"ê":53.6,"î":26.1,"ô":56.7,"û":55.6,"ç":52.2,"ñ":55.7,"ü":55.6,"ö":56.7,"ä":53.9,"É":56.5,"È":56.5,"À":66.3,"’":18.0,"‘":18.3,"“":34.5,"”":34.8,"–":64.2,"—":77.0,"•":34.9}''')
W7 = json.loads(r'''{" ":24.9,"!":27.0,"\"":29.2,"#":59.2,"$":57.4,"%":73.9,"&":65.7,"'":13.5,"(":35.0,")":35.1,"*":45.4,"+":54.5,",":24.6,"-":39.4,".":29.0,"/":26.5,"0":57.4,"1":57.4,"2":57.4,"3":57.4,"4":57.4,"5":57.4,"6":57.4,"7":57.4,"8":57.4,"9":57.4,":":28.2,";":26.3,"<":51.0,"=":57.4,">":51.6,"?":49.8,"@":89.6,"A":67.2,"B":63.8,"C":65.5,"D":65.0,"E":56.2,"F":54.9,"G":68.1,"H":70.6,"I":29.2,"J":55.9,"K":63.6,"L":54.1,"M":87.5,"N":70.6,"O":69.0,"P":64.5,"Q":69.0,"R":64.1,"S":61.6,"T":62.7,"U":65.9,"V":65.3,"W":87.5,"X":63.5,"Y":62.7,"Z":60.7,"[":27.7,"\\":42.2,"]":27.7,"^":43.8,"_":44.5,"`":33.0,"a":53.5,"b":56.3,"c":52.1,"d":56.3,"e":54.0,"f":35.8,"g":57.1,"h":56.0,"i":26.5,"j":26.0,"k":53.4,"l":26.5,"m":86.6,"n":56.1,"o":56.5,"p":56.3,"q":56.4,"r":36.6,"s":51.4,"t":33.8,"u":56.0,"v":50.6,"w":73.4,"x":50.9,"y":50.4,"z":50.9,"{":32.9,"|":25.2,"}":32.9,"~":64.8,"…":74.1,"é":54.0,"è":54.0,"à":53.5,"â":53.5,"ê":54.0,"î":27.3,"ô":56.5,"û":56.0,"ç":52.1,"ñ":56.1,"ü":56.0,"ö":56.5,"ä":53.5,"É":56.2,"È":56.2,"À":67.2,"’":20.3,"‘":20.7,"“":37.7,"”":38.1,"–":63.0,"—":76.2,"•":36.0}''')
COLORS = {'blue': '#2f5bea', 'teal': '#0e9f9e', 'orange': '#f08c00', 'pink': '#e64980', 'purple': '#7048e8',
          'violet': '#7048e8', 'green': '#2b9348', 'red': '#e03131', 'yellow': '#fcc419', 'navy': '#1b2440',
          'grey': '#868e96', 'gray': '#868e96', 'white': '#ffffff', 'black': '#1b2440'}
PALETTE = ['#2f5bea', '#0e9f9e', '#f08c00', '#e64980', '#7048e8', '#2b9348']
NAVY, INKD = '#1b2440', '#1a1f36'
SHAPES = ('start', 'step', 'question', 'data', 'end')
TRANS = ('wipe', 'iris', 'slide', 'zoom', 'drop', 'curtain', 'cut')
LAYOUTS = ('down', 'across', 'snake', 'branch', 'cycle')
X0, X1, Y0, Y1 = 60, 1020, 200, 1030     # chart zone (title zone is above it)
BR_ROW_Y, BR_ROW_H, BR_BOX = 300, 170, (60, 430, 960, 590)   # b-roll scene: compact box row, cutaway below
THEME = dict(font='"Roboto",sans-serif', ink=NAVY, accent='#2f5bea', accent2='#0e9f9e', warm='#f08c00', gold='#fcc419',
             ok='#2b9348', card='#ffffff', card_line=NAVY, line='#cdd8ee', muted=NAVY, paper='#f5f8fd', paper_dot='#cdd8ee',
             paper_line=NAVY, wave='#9fb4e8', shadow='6px 7px 0 rgba(27,36,64,.18)', drop='drop-shadow(3px 4px 0 rgba(27,36,64,.18))',
             radius=.18, stroke=1.2, ease_in='back.out(1.8)', label_weight=700, year_weight=900, tracking='-.01em',
             measure=lambda t, px, wt: wd(t, px, wt >= 700) * 1.04)
BR_CSS = '.br-tile{border-width:4px}.br-panel{border:4px solid ' + NAVY + '}\n'
ICONS = {
    'money': '<rect x="4" y="12" width="40" height="24" rx="4"/><circle cx="24" cy="24" r="6"/><path d="M10 18v0M38 30v0"/>',
    'fuel': '<rect x="8" y="8" width="20" height="32" rx="3"/><path d="M8 20h20M28 16l8 6v14a3 3 0 0 0 6 0V18l-6-6"/>',
    'globe': '<circle cx="24" cy="24" r="18"/><path d="M6 24h36"/><ellipse cx="24" cy="24" rx="8" ry="18"/>',
    'factory': '<path d="M6 42V22l10 6v-6l10 6v-6l10 6V8h6v34Z"/>',
    'truck': '<rect x="4" y="14" width="24" height="18"/><path d="M28 20h8l6 7v5H28"/><circle cx="13" cy="36" r="4"/><circle cx="35" cy="36" r="4"/>',
    'shop': '<path d="M8 20h32l-3-10H11Z"/><path d="M10 20v20h28V20"/><rect x="20" y="28" width="8" height="12"/>',
    'people': '<circle cx="17" cy="16" r="6"/><circle cx="33" cy="18" r="5"/><path d="M5 40c0-8 6-12 12-12s12 4 12 12M30 40c0-6 3-10 7-10s7 4 7 10"/>',
    'up': '<path d="M6 38l12-12 8 8 16-16"/><path d="M32 18h10v10"/>',
    'down': '<path d="M6 14l12 12 8-8 16 16"/><path d="M32 34h10V24"/>',
    'warning': '<path d="M24 6l20 36H4Z"/><path d="M24 20v10M24 36v1"/>',
    'check': '<path d="M10 25l9 9 19-20"/>',
    'cross': '<path d="M12 12l24 24M36 12L12 36"/>',
    'clock': '<circle cx="24" cy="24" r="18"/><path d="M24 14v10l7 5"/>',
    'idea': '<path d="M24 6a12 12 0 0 0-7 22v6h14v-6A12 12 0 0 0 24 6Z"/><path d="M18 40h12"/>',
    'leaf': '<path d="M10 38C10 18 22 8 40 8c0 18-10 30-30 30Z"/><path d="M10 38L26 22"/>',
    'gear': '<circle cx="24" cy="24" r="7"/><circle cx="24" cy="24" r="14"/><path d="M24 4v6M24 38v6M4 24h6M38 24h6M10 10l4 4M34 34l4 4M38 10l-4 4M10 38l4-4"/>',
    'home': '<path d="M6 22L24 8l18 14"/><path d="M11 19v21h26V19"/><rect x="20" y="28" width="8" height="12"/>',
    'phone': '<rect x="14" y="4" width="20" height="40" rx="4"/><path d="M21 38h6"/>',
}


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'violet', 'white', 'black'))} or a hex like #2f5bea")


def dark(hexc):
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.62


def wd(text, px, bold=False):
    t = W7 if bold else W5
    return sum(t.get(c, 70) for c in text) * px / 100 * 1.02


def pick(v, allowed, where, name):
    if v is None: return None
    s = str(v).strip().lower()
    if s not in allowed: die(f'{where}: "{name}" must be one of {", ".join(allowed)}')
    return s


def short(v, n, where, name):
    if v is None: return ''
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        if sc.get('free') is not None:
            secs = sc.get('seconds', 5)
            if isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15: die(f'{w}: "seconds" must be a number from 2 to 15')
            tin = sc.get('in')
            if tin is not None and tin not in TRANS: die(f'{w}: "in" must be one of {", ".join(TRANS)}')
            out.append({'free': validate_broll({**sc['free'], 'type': 'custom'}, f'{w} "free"'), 'seconds': secs, 'lines': [], 'title': None, 'broll': None, 'layout': None, 'tin': tin})
            continue
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines (one box each)')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 160: text = text[:159].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'shape': pick(ln.get('shape'), SHAPES, lw, 'shape'),
                          'icon': pick(ln.get('icon'), tuple(ICONS), lw, 'icon'), 'bg': color(ln.get('color'), lw),
                          'hl': hl, 'hlc': color(ln.get('highlight_color'), lw) or '#ffd43b'})
        lay = pick(sc.get('layout'), LAYOUTS, w, 'layout')
        n = len(items)
        if lay == 'branch' and n not in (3, 4): die(f'{w}: layout "branch" needs 3 or 4 lines (question, yes, no, [result])')
        if lay == 'cycle' and n < 3: die(f'{w}: layout "cycle" needs 3-6 lines')
        if lay == 'across' and n > 3: die(f'{w}: layout "across" fits at most 3 lines; use "snake" or "down"')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and n > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact row of boxes)')
        if broll and lay not in (None, 'across'): die(f'{w}: a scene with "broll" uses layout "across" (leave layout out)')
        if broll: lay = 'across'
        out.append({'lines': items, 'seconds': secs, 'layout': lay, 'broll': broll, 'title': short(sc.get('title'), 48, w, 'title'),
                    'yes': short(sc.get('yes_label'), 12, w, 'yes_label') or 'Ya',
                    'no': short(sc.get('no_label'), 12, w, 'no_label') or 'Tidak'})
    # defaults: shapes, layouts
    alt = 0
    for si, sc in enumerate(out):
        for li, m in enumerate(sc['lines']):
            if m['shape']: continue
            if si == 0 and li == 0 and len(out[0]['lines']) > 1: m['shape'] = 'start'
            elif si == len(out) - 1 and li == len(sc['lines']) - 1 and li > 0: m['shape'] = 'end'
            elif m['text'].rstrip('"\'”').endswith('?'): m['shape'] = 'question'
            else: m['shape'] = 'step'
        if not sc['layout']:
            n = len(sc['lines'])
            if n in (3, 4) and sc['lines'][0]['text'].rstrip('"\'”').endswith('?'): sc['layout'] = 'branch'
            elif n <= 3: sc['layout'] = ('down', 'across')[alt % 2]; alt += 1
            else: sc['layout'] = 'snake'
        if sc['layout'] == 'branch':
            sc['lines'][0]['shape'] = 'diamond'
    return out


# ---------------------------------------------------------------- text fit
def words_of(m):
    t, a, b = m['text'], -1, -1
    if m['hl']:
        a = t.lower().index(m['hl'].lower()); b = a + len(m['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px, maxw):
    rows, cur, cw = [], [], 0
    sp = wd(' ', px)
    for wt, hl in words:
        ext = 16 if hl else 0
        ww = wd(wt, px, hl) + ext
        if ww > maxw:
            while len(wt) > 1 and wd(wt + '…', px, hl) + ext > maxw: wt = wt[:-1]
            wt += '…'; ww = wd(wt, px, hl) + ext
        if cur and cw + sp + ww > maxw:
            rows.append((cur, cw)); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append((cur, cw))
    return rows


def fit(m, tw, th):
    words = words_of(m)
    px = 60
    while True:
        rows = wrap(words, px, tw)
        whole = all(wd(wt, px, hl) + (16 if hl else 0) <= tw for wt, hl in words)
        if (len(rows) * px * 1.18 <= th and whole) or px <= 24: break
        px -= 2
    maxrows = max(1, int(th / (px * 1.18)))
    if len(rows) > maxrows:
        rows = rows[:maxrows]
        last, _ = rows[-1]
        while len(last) > 1 and wd(' '.join(x[0] for x in last) + '…', px) > tw: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?') + '…'
    return px, rows


# ---------------------------------------------------------------- geometry
def layout_nodes(sc):
    n, lay = len(sc['lines']), sc['layout']
    W, H = X1 - X0, Y1 - Y0
    nodes, links = [], []          # node: (cx, cy, w, h); link: list of points (polyline), label
    if lay == 'down':
        gap = 70
        h = min(200, (H - (n - 1) * gap) / n)
        top = Y0 + (H - (n * h + (n - 1) * gap)) / 2
        for i in range(n): nodes.append((540, top + h / 2 + i * (h + gap), 780, h))
        for i in range(n - 1):
            a, b = nodes[i], nodes[i + 1]
            links.append(([(540, a[1] + a[3] / 2), (540, b[1] - b[3] / 2)], None))
    elif lay == 'across':
        gap = 80
        w = (W - (n - 1) * gap) / n
        h = min(420, w * 1.05) if n > 1 else 300
        if n == 1: w = 780
        left = X0 + (W - (n * w + (n - 1) * gap)) / 2
        for i in range(n): nodes.append((left + w / 2 + i * (w + gap), Y0 + H / 2, w, h))
        for i in range(n - 1):
            a, b = nodes[i], nodes[i + 1]
            links.append(([(a[0] + a[2] / 2, a[1]), (b[0] - b[2] / 2, b[1])], None))
    elif lay == 'snake':
        rows = (n + 1) // 2
        gx, gy = 110, 80
        w = (W - gx) / 2
        h = min(220, (H - (rows - 1) * gy) / rows)
        top = Y0 + (H - (rows * h + (rows - 1) * gy)) / 2
        cols = [X0 + w / 2, X0 + w + gx + w / 2]
        for i in range(n):
            r, c = divmod(i, 2)
            if r % 2: c = 1 - c
            nodes.append((cols[c], top + h / 2 + r * (h + gy), w, h))
        for i in range(n - 1):
            a, b = nodes[i], nodes[i + 1]
            if abs(a[1] - b[1]) < 1:
                s = 1 if b[0] > a[0] else -1
                links.append(([(a[0] + s * a[2] / 2, a[1]), (b[0] - s * b[2] / 2, b[1])], None))
            else:
                links.append(([(a[0], a[1] + a[3] / 2), (b[0], b[1] - b[3] / 2)], None))
    elif lay == 'branch':
        qw, qh = 460, 300
        q = (540, Y0 + qh / 2, qw, qh)
        bw, bh = 380, 180
        by = Y0 + qh + 130 + bh / 2 if n == 4 else Y0 + qh + 200 + bh / 2
        L, R = (X0 + bw / 2, by, bw, bh), (X1 - bw / 2, by, bw, bh)
        nodes = [q, L, R]
        links.append(([(540 - qw / 2, q[1]), (L[0], q[1]), (L[0], by - bh / 2)], sc['yes']))
        links.append(([(540 + qw / 2, q[1]), (R[0], q[1]), (R[0], by - bh / 2)], sc['no']))
        if n == 4:
            mw, mh = 520, min(170, Y1 - (by + bh / 2) - 50)
            M = (540, Y1 - mh / 2, mw, mh)
            nodes.append(M)
            links.append(([(L[0], by + bh / 2), (L[0], M[1]), (540 - mw / 2, M[1])], None))
            links.append(([(R[0], by + bh / 2), (R[0], M[1]), (540 + mw / 2, M[1])], None))
    else:  # cycle
        cx, cy = 540, Y0 + H / 2
        rx, ry = 330, 300
        w = 330 if n <= 4 else 300
        h = 170 if n <= 4 else 140
        for i in range(n):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            nodes.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang), w, h))
        for i in range(n):
            a, b = nodes[i], nodes[(i + 1) % n]
            p, q = edge(a, b), edge(b, a)
            links.append(([p, q], None))
    return nodes, links


def edge(a, b):
    """Point on the border of box a (plus margin) toward the centre of box b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    hw, hh = a[2] / 2 + 14, a[3] / 2 + 14
    k = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return (a[0] + dx * k, a[1] + dy * k)


# ---------------------------------------------------------------- drawing
def shape_svg(shape, w, h, fill):
    sk = 34
    if shape in ('start', 'end'):
        d = f'<rect x="0" y="0" width="{w:.0f}" height="{h:.0f}" rx="{h / 2:.0f}"/>'
    elif shape == 'question':
        p = min(h * 0.42, 70)
        d = f'<path d="M{p:.0f} 0H{w - p:.0f}L{w:.0f} {h / 2:.0f}L{w - p:.0f} {h:.0f}H{p:.0f}L0 {h / 2:.0f}Z"/>'
    elif shape == 'diamond':
        d = f'<path d="M{w / 2:.0f} 0L{w:.0f} {h / 2:.0f}L{w / 2:.0f} {h:.0f}L0 {h / 2:.0f}Z"/>'
    elif shape == 'data':
        d = f'<path d="M{sk} 0H{w:.0f}L{w - sk:.0f} {h:.0f}H0Z"/>'
    else:
        d = f'<rect x="0" y="0" width="{w:.0f}" height="{h:.0f}" rx="20"/>'
    shadow = d.replace('/>', f' fill="{NAVY}" opacity=".16" transform="translate(9 11)"/>')
    body = d.replace('/>', f' fill="{fill}"/>')
    rim = d.replace('/>', ' fill="none" stroke="#ffffff" stroke-opacity=".28" stroke-width="3" transform="translate(5 5) scale(' + f'{(w - 10) / w:.4f} {(h - 10) / h:.4f})"/>')
    return f'<svg class="shp" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}" style="overflow:visible">{shadow}{body}{rim}</svg>'


def text_area(shape, w, h, has_icon):
    padx, pady = 30, 16
    if shape == 'question': padx = min(h * 0.42, 70) * 0.7 + 18
    if shape == 'diamond': padx, pady = w * 0.25 + 6, h * 0.24
    if shape == 'data': padx = 44
    if shape in ('start', 'end'): padx = max(30, h * 0.32)
    tw, th = w - 2 * padx, h - 2 * pady
    isz = 0
    if has_icon and shape != 'diamond':
        isz = int(min(76, th, max(40, h * 0.42)))
        if tw - isz - 16 < 120: isz = 0
        else: tw -= isz + 18
    return padx, pady, tw, th, isz


def node_html(sid, idx, m, box, num, fill):
    cx, cy, w, h = box
    ink = '#ffffff' if dark(fill) else INKD
    padx, pady, tw, th, isz = text_area(m['shape'], w, h, bool(m['icon']))
    px, rows = fit(m, tw, th)
    rows_html = []
    for row, _ in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run: parts.append(f'<b class="mk" style="background:{m["hlc"]};color:{INKD if not dark(m["hlc"]) else "#fff"}">{" ".join(run)}</b>'); run = []
            if wt: parts.append(html.escape(wt))
        rows_html.append('<span class="row">' + ' '.join(parts) + '</span>')
    block_w = tw + (isz + 18 if isz else 0)
    icon = ''
    if isz:
        icon = (f'<div class="ico" style="width:{isz}px;height:{isz}px;color:{fill}"><svg viewBox="0 0 48 48" width="{isz * .62:.0f}" height="{isz * .62:.0f}" '
                f'fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">{ICONS[m["icon"]]}</svg></div>')
    badge = ''
    if m['shape'] != 'diamond':
        bx, by = (-8, -16) if m['shape'] not in ('start', 'end') else (h * 0.18, -16)
        badge = f'<div class="num" style="left:{bx:.0f}px;top:{by}px">{num}</div>'
    return (f'<div class="node" id="n{sid}_{idx}" style="left:{cx - w / 2:.0f}px;top:{cy - h / 2:.0f}px;width:{w:.0f}px;height:{h:.0f}px">'
            f'{shape_svg(m["shape"], w, h, fill)}'
            f'<div class="inner" style="left:{padx:.0f}px;top:{pady:.0f}px;width:{block_w:.0f}px;height:{th:.0f}px;color:{ink}">{icon}'
            f'<div class="txt" style="font-size:{px}px;line-height:{px * 1.18:.0f}px;max-width:{tw:.0f}px">{"".join(rows_html)}</div></div>{badge}</div>')


def segments(points):
    return [(points[i], points[i + 1]) for i in range(len(points) - 1)]


def seg_html(sid, k, a, b, head):
    (x1, y1), (x2, y2) = a, b
    pad = 22
    L, T = min(x1, x2) - pad, min(y1, y2) - pad
    W, H = abs(x2 - x1) + 2 * pad, abs(y2 - y1) + 2 * pad
    sx, sy, ex, ey = x1 - L, y1 - T, x2 - L, y2 - T
    ang = math.atan2(ey - sy, ex - sx)
    hl = 26
    if head:   # stop the line short so its round cap hides under the head
        ex2, ey2 = ex - math.cos(ang) * hl * .8, ey - math.sin(ang) * hl * .8
    else:
        ex2, ey2 = ex, ey
    path = f'<path d="M{sx:.1f} {sy:.1f}L{ex2:.1f} {ey2:.1f}" stroke="{NAVY}" stroke-width="8" stroke-linecap="round" fill="none"/>'
    if head:
        p1 = (ex - math.cos(ang - .5) * hl, ey - math.sin(ang - .5) * hl)
        p2 = (ex - math.cos(ang + .5) * hl, ey - math.sin(ang + .5) * hl)
        path += f'<path d="M{ex:.1f} {ey:.1f}L{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="4" stroke-linejoin="round"/>'
    dx, dy = x2 - x1, y2 - y1
    if abs(dx) >= abs(dy): clip = 'inset(0 100% 0 0)' if dx > 0 else 'inset(0 0 0 100%)'
    else: clip = 'inset(0 0 100% 0)' if dy > 0 else 'inset(100% 0 0 0)'
    sid_ = f's{sid}_{k}'
    return (f'<div class="seg" id="{sid_}" style="left:{L:.0f}px;top:{T:.0f}px;width:{W:.0f}px;height:{H:.0f}px;clip-path:{clip}">'
            f'<svg width="{W:.0f}" height="{H:.0f}">{path}</svg></div>'), sid_, clip


def transition(kind, si, t, charts, ov):
    """JS for the incoming chart #c{si} arriving over #c{si-1} at time t (about 0.7-1.1 s). Overlay markup (curtain) goes to ov."""
    c, p = f'#c{si}', f'#c{si - 1}'
    hide = lambda at: f'tl.fromTo("{p}",{{opacity:1}},{{opacity:0,duration:.01,immediateRender:false}},{at:.2f});'
    F = lambda sel, a, b, at: f'tl.fromTo("{sel}",{{{a}}},{{{b},immediateRender:false}},{at:.2f});'
    if kind == 'cut':   # hard cut: the new scene is simply there, the old one is gone (no animation)
        return F(c, 'opacity:0', 'opacity:1,duration:.01', t) + hide(t)
    if kind == 'wipe':
        return F(c, 'opacity:1,clipPath:"inset(0% 100% 0% 0%)"', 'opacity:1,clipPath:"inset(0% 0% 0% 0%)",duration:.7,ease:"power3.inOut"', t) + hide(t + .75)
    if kind == 'iris':
        return F(c, 'opacity:1,clipPath:"circle(0% at 50% 50%)"', 'opacity:1,clipPath:"circle(75% at 50% 50%)",duration:.9,ease:"power2.inOut"', t) + hide(t + .95)
    if kind == 'slide':
        return (F(c, 'opacity:1,x:1080', 'opacity:1,x:0,duration:.75,ease:"power3.inOut"', t) + F(p, 'x:0', 'x:-380,duration:.75,ease:"power3.inOut"', t) + hide(t + .8))
    if kind == 'zoom':
        return (F(c, 'opacity:0,scale:1.6', 'opacity:1,scale:1,duration:.65,ease:"power3.out"', t) + F(p, 'scale:1,opacity:1', 'scale:.75,opacity:0,duration:.65,ease:"power2.in"', t))
    if kind == 'drop':
        return (F(c, 'opacity:1,y:-1100', 'opacity:1,y:0,duration:.95,ease:"bounce.out"', t) + F(p, 'y:0', 'y:30,duration:.95,ease:"power2.out"', t) + hide(t + 1.0))
    # curtain: six bars sweep across, the scene swaps behind them, the bars leave
    js = ''
    cols = ['#1b2440', '#2f5bea'] * 3
    for k in range(6):
        ov.append(f'<div class="cv" id="cv{si}_{k}" style="top:{k * 180}px;background:{cols[k]}"></div>')
        js += F(f'#cv{si}_{k}', 'scaleX:0,transformOrigin:"0% 50%"', 'scaleX:1,duration:.34,ease:"power3.in"', t + k * .06)
        js += F(f'#cv{si}_{k}', 'scaleX:1,transformOrigin:"100% 50%"', 'scaleX:0,duration:.34,ease:"power3.out"', t + .8 + k * .06)
    return js + F(c, 'opacity:0', 'opacity:1,duration:.01', t + .72) + hide(t + .72)


def build(scenes):
    for sc in scenes:
        nat = sum(0.8 + len(m['text']) / 20 for m in sc['lines']) + 0.5
        sc['dur'] = sc['seconds'] or round(min(15, max(3, nat)) + (2.4 if sc['broll'] else 0), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    js, charts, ov = [], [], []
    A = js.append
    A('tl.fromTo("#paper",{opacity:0,scale:1.05},{opacity:1,scale:1,duration:.6,ease:"power2.out",immediateRender:false},0);')
    A('tl.fromTo("#crumbs",{opacity:0,x:40},{opacity:1,x:0,duration:.5,ease:"power3.out",immediateRender:false},0.1);')
    start, num, col, bcss = 0.0, 0, 0, ''
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        if sc.get('free'):   # whole scene designed by the video's Opus on a 1080x1080 canvas, inheriting only this style's look
            fh, fc, fjs = render_broll(sc['free'], si, start, sc['dur'], THEME, (0, 0, 1080, 1080), (1080, 1080))
            bcss = bcss or fc + BR_CSS
            A(fjs)
            charts.append(f'<div class="chart{" opq" if sc.get("tin") and si > 0 and sc["tin"] not in ("curtain", "cut") else ""}" id="c{si}">{fh}</div>')
            tin = sc.get('tin') if si > 0 else None
            if tin:   # transition: the new scene arrives OVER the old one, which is hidden once it is covered
                A(transition(tin, si, start, charts, ov))
            else:
                if si > 0: A(f'tl.fromTo("#c{si - 1}",{{y:0,opacity:1}},{{y:-160,opacity:0,duration:.4,ease:"power2.in",immediateRender:false}},{start:.2f});')
                A(f'tl.fromTo("#c{si}",{{opacity:0}},{{opacity:1,duration:.01,immediateRender:false}},{start + (0.3 if si else 0):.2f});')
            A(f'tl.fromTo("#cr{si}",{{scale:1,backgroundColor:"#ffffff"}},{{scale:1.25,backgroundColor:"#2f5bea",duration:.3,ease:"back.out(3)",immediateRender:false}},{start + 0.1:.2f});')
            if si > 0:
                A(f'tl.fromTo("#cr{si - 1}",{{scale:1.25}},{{scale:1,duration:.25,immediateRender:false}},{start + 0.1:.2f});')
                A(f'tl.fromTo("#cl{si - 1}",{{scaleX:0}},{{scaleX:1,duration:.3,ease:"power2.out",immediateRender:false}},{start:.2f});')
            start += sc['dur']
            continue
        nodes, links = layout_nodes(sc)
        parts = []
        if sc['broll']:   # squeeze the row into a band at the top; the cutaway takes the rest of the chart zone
            nodes = [(x, BR_ROW_Y, w, min(h, BR_ROW_H)) for x, y, w, h in nodes]
            links = [([(x, BR_ROW_Y) for x, y in pts], lab) for pts, lab in links]
            bh, bc, bjs = render_broll(sc['broll'], si, start, sc['dur'], THEME, BR_BOX)
            parts.append(bh); bcss = bcss or bc + BR_CSS
            A(bjs)
        # title
        if sc['title']:
            tmax = 960 - (ns * 44 + (ns - 1) * 30) - 80
            px = 52
            while px > 30 and wd(sc['title'], px, True) * 1.04 > tmax: px -= 2
            t = sc['title']
            while wd(t, px, True) * 1.04 > tmax and len(t) > 2: t = t[:-2].rstrip() + '…'
            parts.append(f'<div class="ttl" id="t{si}"><i></i><span style="font-size:{px}px">{html.escape(t)}</span></div>')
        # links first (under the nodes)
        seg_items = []
        for li, (pts, label) in enumerate(links):
            segs = segments(pts)
            for k, (a, b) in enumerate(segs):
                h, sid_, clip = seg_html(si, f'{li}_{k}', a, b, k == len(segs) - 1)
                parts.append(h)
                seg_items.append((li, sid_, clip, a, b))
            if label:   # beside the vertical drop of the branch arrow
                (x1, y1), (x2, y2) = pts[1], pts[2]
                ym = (y1 + y2) / 2 - 20
                pos = f'left:{x1 + 22:.0f}px;text-align:left' if li == 0 else f'left:{x1 - 202:.0f}px;text-align:right'
                parts.append(f'<div class="lbl" id="lb{si}_{li}" style="{pos};top:{ym:.0f}px">{html.escape(label)}</div>')
        for li, m in enumerate(sc['lines']):
            num += 1
            fill = m['bg'] or ('#f59f00' if m['shape'] in ('question', 'diamond') else NAVY if m['shape'] in ('start', 'end') else PALETTE[col % len(PALETTE)])
            if not m['bg'] and m['shape'] not in ('question', 'diamond', 'start', 'end'): col += 1
            bx = nodes[li]
            if m['shape'] in ('start', 'end') and bx[3] > bx[2] * 0.62: bx = (bx[0], bx[1], bx[2], bx[2] * 0.62)   # keep pills pill-shaped
            parts.append(node_html(si, li, m, bx, li + 1, fill))
        charts.append(f'<div class="chart" id="c{si}">{"".join(parts)}</div>')
        dots = []

        # ---- timing
        lead = 0.35 if si == 0 else 0.45
        if si > 0:
            A(f'tl.fromTo("#c{si - 1}",{{y:0,opacity:1}},{{y:-160,opacity:0,duration:.4,ease:"power2.in",immediateRender:false}},{start:.2f});')
        A(f'tl.fromTo("#c{si}",{{opacity:0}},{{opacity:1,duration:.01,immediateRender:false}},{start + (0.3 if si else 0):.2f});')
        A(f'tl.fromTo("#cr{si}",{{scale:1,backgroundColor:"#ffffff"}},{{scale:1.25,backgroundColor:"#2f5bea",duration:.3,ease:"back.out(3)",immediateRender:false}},{start + 0.1:.2f});')
        if si > 0:
            A(f'tl.fromTo("#cr{si - 1}",{{scale:1.25}},{{scale:1,duration:.25,immediateRender:false}},{start + 0.1:.2f});')
            A(f'tl.fromTo("#cl{si - 1}",{{scaleX:0}},{{scaleX:1,duration:.3,ease:"power2.out",immediateRender:false}},{start:.2f});')
        if sc['title']:
            A(f'tl.fromTo("#t{si} i",{{scaleY:0}},{{scaleY:1,duration:.3,ease:"power3.out",immediateRender:false}},{start + lead - 0.2:.2f});')
            A(f'tl.fromTo("#t{si} span",{{clipPath:"inset(0 100% 0 0)",x:-20}},{{clipPath:"inset(0 0% 0 0)",x:0,duration:.5,ease:"power3.out",immediateRender:false}},{start + lead - 0.1:.2f});')
            lead += 0.3
        n = len(sc['lines'])
        weights = [0.8 + len(m['text']) / 20 for m in sc['lines']]
        build_time = min(sc['dur'] - lead - 0.6, sum(weights) * 0.55)
        k = build_time / sum(weights)
        t = start + lead
        appear = []
        for li in range(n):
            appear.append(t)
            t += weights[li] * k
        # branch: both branch boxes come after their arrows; links from node i draw right after node i appears
        link_src = []
        if sc['layout'] == 'branch':
            link_src = [0, 0, 1, 2]
        elif sc['layout'] == 'cycle':
            link_src = list(range(n))
        else:
            link_src = list(range(n - 1))
        for li in range(n):
            nid = f'#n{si}_{li}'
            A(f'tl.fromTo("{nid}",{{opacity:0,scale:.6,y:24}},{{opacity:1,scale:1,y:0,duration:.42,ease:"back.out(1.8)",immediateRender:false}},{appear[li]:.2f});')
            A(f'tl.fromTo("{nid} .txt",{{opacity:0,y:12}},{{opacity:1,y:0,duration:.35,ease:"power2.out",immediateRender:false}},{appear[li] + 0.18:.2f});')
            A(f'tl.fromTo("{nid} .num",{{scale:0}},{{scale:1,duration:.3,ease:"back.out(3)",immediateRender:false}},{appear[li] + 0.25:.2f});')
            A(f'tl.fromTo("{nid} .ico",{{scale:0,rotation:-30}},{{scale:1,rotation:0,duration:.4,ease:"back.out(2.5)",immediateRender:false}},{appear[li] + 0.22:.2f});')
        for li, src in enumerate(link_src):
            if li >= len(links): break
            # draw after its source box appears, finishing before the target appears
            if sc['layout'] == 'cycle':
                t0 = appear[(li + 1) % n] - 0.42 if li < n - 1 else appear[-1] + 0.5
            elif sc['layout'] == 'branch':
                tgt = [1, 2, 3, 3][li]
                t0 = appear[tgt] - 0.45
            else:
                t0 = appear[li + 1] - 0.45
            t0 = max(t0, appear[src] + 0.3)
            segs = [s for s in seg_items if s[0] == li]
            dseg = 0.38 / len(segs)
            for k2, (_, sid_, clip, a, b) in enumerate(segs):
                ts = t0 + k2 * dseg
                A(f'tl.fromTo("#{sid_}",{{clipPath:"{clip}"}},{{clipPath:"inset(0 0% 0 0%)",duration:{dseg:.3f},ease:"none",immediateRender:false}},{ts:.2f});')
                A(f'tl.fromTo("#d{si}_{li}",{{x:{a[0] - 11:.0f},y:{a[1] - 11:.0f}}},{{x:{b[0] - 11:.0f},y:{b[1] - 11:.0f},duration:{dseg:.3f},ease:"none",immediateRender:false}},{ts:.2f});')
            A(f'tl.fromTo("#d{si}_{li}",{{opacity:0}},{{opacity:1,duration:.04,immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#d{si}_{li}",{{opacity:1}},{{opacity:0,duration:.1,immediateRender:false}},{t0 + 0.4:.2f});')
            dots.append(f'<div class="dot" id="d{si}_{li}"></div>')
            if sc['layout'] == 'branch' and li < 2:
                A(f'tl.fromTo("#lb{si}_{li}",{{opacity:0,scale:.5}},{{opacity:1,scale:1,duration:.3,ease:"back.out(2.5)",immediateRender:false}},{t0 + 0.15:.2f});')
        charts[-1] = charts[-1][:-6] + ''.join(dots) + '</div>'
        # gentle "alive" pulse of the last box until the scene ends
        rest = start + sc['dur'] - (appear[-1] + 0.6)
        if rest > 1.2:
            A(f'tl.fromTo("#n{si}_{n - 1}",{{scale:1}},{{scale:1.03,duration:.6,yoyo:true,repeat:{max(1, int(rest / .6) - 1) | 1},ease:"sine.inOut",immediateRender:false}},{appear[-1] + 0.6:.2f});')
        start += sc['dur']

    crumbs = ''
    for si in range(ns):
        crumbs += f'<div class="cr" id="cr{si}">{si + 1}</div>'
        if si < ns - 1: crumbs += f'<div class="clw"><div class="cl" id="cl{si}"></div></div>'
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{CHARTS}', '\n'.join(charts)).replace('{OVERLAYS}', ''.join(ov)).replace('{CRUMBS}', crumbs)
            .replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss + ('.cr{width:26px;height:26px;border-width:3px;font-size:12px;line-height:18px}.clw{width:12px;height:4px}.cl{width:12px;height:4px}#crumbs{top:88px;height:26px}\n' if ns > 6 else '') + '.cv{position:absolute;left:0;width:1080px;height:180px;transform:scaleX(0)}\n.opq{background-color:#f5f8fd;background-image:linear-gradient(#cdd8ee 2px,transparent 2px),linear-gradient(90deg,#cdd8ee 2px,transparent 2px),linear-gradient(#e4eaf6 1px,transparent 1px),linear-gradient(90deg,#e4eaf6 1px,transparent 1px);background-size:135px 135px,135px 135px,27px 27px,27px 27px;background-position:-1px -1px,-1px -1px,-1px -1px,-1px -1px}\n'))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Roboto:wght@500;700;900&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#f5f8fd;font-family:"Roboto",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:#f5f8fd}
#paper{position:absolute;inset:0;
 background-image:linear-gradient(#cdd8ee 2px,transparent 2px),linear-gradient(90deg,#cdd8ee 2px,transparent 2px),
 linear-gradient(#e4eaf6 1px,transparent 1px),linear-gradient(90deg,#e4eaf6 1px,transparent 1px);
 background-size:135px 135px,135px 135px,27px 27px,27px 27px;background-position:-1px -1px,-1px -1px,-1px -1px,-1px -1px}
.chart{position:absolute;inset:0;opacity:0}
.ttl{position:absolute;left:60px;top:60px;height:80px;display:flex;align-items:center}
.ttl i{display:block;width:12px;height:64px;border-radius:6px;background:#2f5bea;margin-right:22px;transform-origin:50% 100%}
.ttl span{font-weight:900;color:''' + NAVY + ''';white-space:nowrap;letter-spacing:-.01em}
.node{position:absolute;opacity:0}
.shp{position:absolute;left:0;top:0}
.inner{position:absolute;display:flex;align-items:center;justify-content:center;gap:18px}
.txt{font-weight:500;text-align:center;white-space:nowrap}
.row{display:block}
.mk{font-weight:700;border-radius:10px;padding:0 8px;margin:0 -1px}
.ico{flex:none;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 3px 0 rgba(27,36,64,.18)}
.num{position:absolute;width:46px;height:46px;border-radius:50%;background:#fff;border:4px solid ''' + NAVY + ''';color:''' + NAVY + ''';
 font-weight:900;font-size:24px;line-height:38px;text-align:center}
.seg{position:absolute}
.lbl{position:absolute;width:180px;text-align:center;font-weight:900;font-size:30px;color:''' + NAVY + ''';opacity:0}
.lbl{text-shadow:0 0 8px #f5f8fd,0 0 8px #f5f8fd}
.dot{position:absolute;left:0;top:0;width:22px;height:22px;border-radius:50%;background:#ffd43b;border:4px solid ''' + NAVY + ''';opacity:0}
#crumbs{position:absolute;right:60px;top:78px;height:44px;display:flex;align-items:center}
.cr{width:44px;height:44px;border-radius:50%;border:4px solid ''' + NAVY + ''';background:#fff;color:''' + NAVY + ''';font-weight:900;font-size:20px;
 line-height:36px;text-align:center}
.clw{width:30px;height:5px;background:#cdd8ee}
.cl{width:30px;height:5px;background:''' + NAVY + ''';transform-origin:0 50%;transform:scaleX(0)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="paper"></div>
{CHARTS}
{OVERLAYS}
<div id="crumbs">{CRUMBS}</div>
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
    ap = argparse.ArgumentParser(description='Style 37 Carta Alir flowchart explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm37.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
