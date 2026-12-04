#!/usr/bin/env python3
"""Style 108: Vox Explainer (newsroom / editorial explainer). Silent 1:1 (1080x1080), no footage.
Look: every scene is a solid bold colour (cream, Vox yellow, black, red) with a faint halftone grain, a thin
newsroom ticker on top (label block + scene counter 01/05), an optional paper-cut kicker label with a hard drop
shadow, and a huge heavy Archivo Black headline, left aligned. Highlights are drawn on by hand with a marker
(underline, circle, box or arrow). An optional supporting graphic sits under the headline: paper-cut blocks that
stack up as steps, a bar chart that grows with a number counting up, or one big counter.
Motion: each scene wipes in over the last; the kicker pops, the headline slams in word by word, the marker draws
itself on, then the graphic builds. Fully seeked (paused GSAP timeline, seeded random, no CSS keyframes).
Use for: hooks, problem/solution explainers, a number that matters, "how it works" in 3 steps.

Usage: python3 scripts/make_m108.py --content content.json [--out engine/m108.html]
Then: python3 scripts/make_offline.py engine/m108.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m108.html --start 0 --end <total> -o ../results/motion/108_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"label": "...", "scenes": [ scene, ... ]} or a bare list of scenes.
  label    text in the ticker block, e.g. "VISKA EXPLAINER"                          default "EXPLAINER"
Each scene:
  lines    1-4 headline lines. A line is a string, or an object:                           required
             text             the line (wraps and shrinks to fit)                  required
             color            text colour: ink | cream | yellow | black | red | white | blue | "#rrggbb"
                                                                                   default: readable on the bg
             highlight        a word/phrase inside text that gets the marker        optional
             highlight_color  marker colour (same names or hex)                      default: scene accent
  kicker   small paper-cut label above the headline, e.g. "Setiap hari"          optional
  mark     how highlights are drawn: underline | circle | arrow | box | none        default underline
           (none = the phrase is just coloured)
  visual   supporting graphic under the headline: none | chart | counter | stack   default none
  items    short labels for the visual: stack = one block each (2-4, default 3 blank), chart = bar labels (3-6)
  value    number the chart/counter counts up to                                    default 100
  prefix   text before the number, e.g. "RM"; suffix  text after it, e.g. "%"      optional
  accent   colour for kicker, markers, bars (names or hex)                           default: picked from bg
  bg       cream | yellow | black | red                                              default: rotates in that order
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a cream paper-cut block with a hard shadow, in place of "visual" (a scene has
           visual OR broll; items/value/prefix/suffix belong to visual); the headline shrinks to fit above it,
           +2.4 s default length:                                                      optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"label":"BISNES EXPLAINER","scenes":[
    {"kicker":"Fakta","lines":[{"text":"80% kedai online gagal","highlight":"gagal"}],"mark":"circle"},
    {"bg":"black","lines":["Sebab?","Tiada content"],"visual":"counter","value":80,"suffix":"%"}]}
Rules: total length (sum of scenes) has no limit. Headlines shrink with length (max ~150 px, min 44 px); anything that
cannot fit at the minimum is cut with "…" (comfortable: about 60 characters with a visual, 110 without).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

BGS = {'cream': '#f4efe4', 'yellow': '#ffd400', 'black': '#121212', 'red': '#ee2d2d'}
INKS = {'cream': '#121212', 'yellow': '#121212', 'black': '#f4efe4', 'red': '#ffffff'}
ACC = {'cream': '#ee2d2d', 'yellow': '#121212', 'black': '#ffd400', 'red': '#ffd400'}
SHADOW = {'cream': '#121212', 'yellow': '#121212', 'black': '#ee2d2d', 'red': '#121212'}
COLORS = {'ink': '#121212', 'black': '#121212', 'cream': '#f4efe4', 'yellow': '#ffd400', 'red': '#ee2d2d',
          'white': '#ffffff', 'blue': '#2f6bff'}
ROTATE = ('cream', 'yellow', 'black', 'red')
MARKS = ('underline', 'circle', 'arrow', 'box', 'none')
VISUALS = ('none', 'chart', 'counter', 'stack')
LH = 1.04
# b-roll look (scripts/broll_lib.py): bold solid blocks, hard black shadows, Archivo Black
THEME = dict(font='"Archivo Black",sans-serif', ink='#121212', accent='#ee2d2d', accent2='#2f6bff', warm='#ee2d2d',
             gold='#ffd400', ok='#2f6bff', card='#ffffff', card_line='#121212', line='#d9d2c2', muted='#121212',
             paper='#ffd400', paper_dot='#e8c000', paper_line='#121212', wave='#121212', radius=.04,
             shadow='8px 8px 0 #121212', drop='drop-shadow(4px 4px 0 #121212)', label_weight=400, year_weight=400,
             tracking='-.01em', measure=lambda t, px, wt: width(t, px))
# marker paths in a 0-100 box drawn over the highlighted phrase (non-scaling stroke, so any phrase size works)
MARK_SVG = {
    'underline': ('-4 0 108 100', 'M0 104 C 25 98, 60 110, 102 100'),
    'circle': ('-4 -4 108 108', 'M54 -6 C 10 -8, -10 30, -6 60 C 0 104, 70 112, 100 84 C 116 56, 104 -2, 44 -2'),
    'box': ('-4 -4 108 108', 'M-6 -4 L 104 -8 L 106 106 L -4 104 Z'),
    'arrow': ('-4 -4 108 108', 'M-40 190 C -30 150, -10 130, 20 112 M4 106 L 22 111 L 14 128'),
}


def die(msg):
    sys.exit('content error: ' + msg)


def cw(c):      # rough Archivo Black advance width in em (wide face; estimates lean generous)
    if c == ' ': return .27
    if c in 'iljI.,:;!\'|': return .34
    if c in 'mwMW': return .98
    if c in '→&%@': return .9
    if c.isupper(): return .78
    if c.isdigit(): return .7
    return .64


def width(t, px): return sum(cw(c) for c in t) * px * 1.03


def iwidth(t, px): return len(t) * px * .62     # Inter 800, uppercase-ish labels


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(COLORS)} or a hex like #ee2d2d')


def lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return .2126 * r + .7152 * g + .0722 * b


def short(v, where, name, n):
    if v is None: return ''
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


def choice(v, where, name, opts, default):
    if v is None: return default
    s = str(v).strip().lower()
    if s not in opts: die(f'{where}: "{name}" must be one of {" | ".join(opts)}')
    return s


def parse(data):
    label = 'EXPLAINER'
    if isinstance(data, dict):
        label = short(data.get('label'), 'content', 'label', 28) or label
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 4: die(f'{w}: "lines" must be a list of 1-4 headline lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        bg = choice(sc.get('bg'), w, 'bg', tuple(BGS), ROTATE[(i - 1) % 4])
        acc = color(sc.get('accent'), w, 'accent') or ACC[bg]
        if abs(lum(acc) - lum(BGS[bg])) < .2: acc = INKS[bg]       # accent must show on the bg
        vis = choice(sc.get('visual'), w, 'visual', VISUALS, 'none')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and vis != 'none': die(f'{w}: use only one of "visual" or "broll"')
        items = sc.get('items') or []
        if not isinstance(items, list): die(f'{w}: "items" must be a list of short labels')
        items = [short(x, w, 'items', 18) for x in items]
        if vis == 'stack' and items and not 2 <= len(items) <= 4: die(f'{w}: "items" for a stack must have 2-4 labels')
        if vis == 'chart' and items and not 3 <= len(items) <= 6: die(f'{w}: "items" for a chart must have 3-6 labels')
        val = sc.get('value', 100)
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not 0 <= val <= 1e12: die(f'{w}: "value" must be a number from 0 to 1000000000000')
        ls = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 140: text = text[:139].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or INKS[bg]
            if abs(lum(ink) - lum(BGS[bg])) < .25: ink = INKS[bg]
            ls.append({'text': text, 'hl': hl, 'ink': ink, 'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        out.append({'lines': ls, 'seconds': secs, 'bg': bg, 'acc': acc, 'kicker': short(sc.get('kicker'), w, 'kicker', 30),
                    'mark': choice(sc.get('mark'), w, 'mark', MARKS, 'underline'), 'visual': vis, 'items': items, 'broll': broll,
                    'value': val, 'prefix': short(sc.get('prefix'), w, 'prefix', 6), 'suffix': short(sc.get('suffix'), w, 'suffix', 6)})
    return label, out


# ---------------------------------------------------------------- headline fit
def words_of(ln):
    t, a, b = ln['text'], -1, -1
    if ln['hl']:
        a = t.lower().index(ln['hl'].lower()); b = a + len(ln['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px, maxw):
    rows, cur, cwid = [], [], 0
    sp = width(' ', px)
    for wt, hl in words:
        ww = width(wt, px)
        if ww > maxw:
            while len(wt) > 1 and width(wt + '…', px) > maxw: wt = wt[:-1]
            wt += '…'; ww = width(wt, px)
        if cur and cwid + sp + ww > maxw:
            rows.append(cur); cur, cwid = [], 0
        cwid += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def fit(lines, maxw, maxh, pmax=150, pmin=44):
    ws = [words_of(l) for l in lines]
    gap = .22      # extra space between separate lines, in em
    px = pmax
    while True:
        rows = [wrap(w, px, maxw) for w in ws]
        h = sum(len(r) for r in rows) * px * LH + (len(rows) - 1) * px * gap
        whole = all(width(wt, px) <= maxw for w in ws for wt, _ in w)
        if (h <= maxh and whole) or px <= pmin: break
        px -= 2
    budget = max(1, int((maxh + px * gap) / (px * LH)))   # cut rows that still do not fit at the minimum size
    out, used = [], 0
    for r in rows:
        keep = r[:max(0, budget - used)]
        if len(keep) < len(r) and keep:
            keep[-1][-1][0] = keep[-1][-1][0].rstrip('.,;:!?…') + '…'
        if keep: out.append(keep)
        used += len(keep)
    return px, out, gap


def mark_svg(kind, colr):
    vb, d = MARK_SVG[kind]
    return (f'<svg class="mk" viewBox="{vb}" preserveAspectRatio="none"><path d="{d}" pathLength="1" fill="none" stroke="{colr}" '
            f'stroke-width="9" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>')


def head_html(sc, rows, px, gap):
    out, wid = [], 0
    for li, (ln, lrows) in enumerate(zip(sc['lines'], rows)):
        rh = []
        for row in lrows:
            parts, run = [], []
            for wt, hl in row + [['', False]]:
                if hl and wt: run.append(f'<span class="w">{html.escape(wt)}</span>'); wid += 1; continue
                if run:
                    mk = mark_svg(sc['mark'], ln['hlc']) if sc['mark'] != 'none' else ''
                    tc = ln['hlc'] if sc['mark'] == 'none' else ln['ink']
                    parts.append(f'<span class="hl" style="color:{tc}">{" ".join(run)}{mk}</span>'); run = []
                if wt: parts.append(f'<span class="w">{html.escape(wt)}</span>'); wid += 1
            rh.append('<span class="row">' + ' '.join(parts) + '</span>')
        mt = f'margin-top:{px * gap:.0f}px;' if li else ''
        out.append(f'<div class="ln" style="{mt}color:{ln["ink"]}">{"".join(rh)}</div>')
    return ''.join(out), wid


def fmt(v):
    return f'{v:,.0f}' if v >= 100 or v == int(v) else f'{v:,.1f}'


def visual_html(si, sc, top, ink, shadow):
    v, acc = sc['visual'], sc['acc']
    H = 1010 - top
    if v == 'stack':
        items = sc['items'] or ['', '', '']
        n = len(items)
        aw = 64
        bw = (920 - (n - 1) * aw) / n
        bh = min(150, H - 40 - (n - 1) * 34)
        out = []
        for k, t in enumerate(items):
            x = 80 + k * (bw + aw)
            y = top + (H - bh) / 2 + (n - 1) * 17 - k * 34
            fill = acc if k == n - 1 else ('#ffffff' if lum(BGS[sc['bg']]) > .4 else '#f4efe4')
            tc = '#121212' if lum(fill) > .45 else '#ffffff'
            fp = 54
            while fp > 22 and width(t, fp) > bw - 36: fp -= 2
            out.append(f'<div class="blk" id="b{si}_{k}" style="left:{x:.0f}px;top:{y:.0f}px;width:{bw:.0f}px;height:{bh:.0f}px;'
                       f'background:{fill};color:{tc};font-size:{fp}px;box-shadow:12px 12px 0 {shadow}">{html.escape(t)}</div>')
            if k < n - 1:
                ax, ay = x + bw + 8, y + bh / 2 - 17
                out.append(f'<svg class="arw" id="a{si}_{k}" style="left:{ax:.0f}px;top:{ay - 22:.0f}px" width="{aw - 16}" height="44" viewBox="0 0 48 44">'
                           f'<path d="M4 22 H40 M28 8 L42 22 L28 36" pathLength="1" fill="none" stroke="{ink}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        return ''.join(out)
    if v == 'chart':
        n = len(sc['items']) or 5
        hs = [.14, .24, .38, .6, 1.0] if n == 5 else [.12 + .88 * (k / (n - 1)) ** 1.7 for k in range(n)]
        lab = 46 if sc['items'] else 0
        maxh = H - 110 - lab
        gapw = 28
        bw = (760 - (n - 1) * gapw) / n
        base = 1010 - lab
        out = [f'<div class="axis" id="ax{si}" style="left:70px;top:{base:.0f}px;width:940px;background:{ink}"></div>']
        pts = []
        for k in range(n):
            x, h = 120 + k * (bw + gapw), hs[k] * maxh
            fill = acc if k == n - 1 else ink
            out.append(f'<div class="bar" id="r{si}_{k}" style="left:{x:.0f}px;top:{base - h:.0f}px;width:{bw:.0f}px;height:{h:.0f}px;'
                       f'background:{fill};box-shadow:10px 0 0 {shadow}55"></div>')
            if sc['items']:
                t = sc['items'][k]; fp = 26
                while fp > 14 and iwidth(t, fp) > bw + gapw - 6: fp -= 1
                out.append(f'<div class="blab" style="left:{x - gapw / 2:.0f}px;top:{base + 10:.0f}px;width:{bw + gapw:.0f}px;font-size:{fp}px;color:{ink}">{html.escape(t)}</div>')
            pts.append((x + bw / 2, base - h - 26))
        d = 'M' + ' L'.join(f'{x:.0f} {y:.0f}' for x, y in pts)
        lx, ly = pts[-1]
        out.append(f'<svg class="cl" style="left:0;top:0" width="1080" height="1080"><path id="ln{si}" d="{d} M{lx - 26:.0f} {ly + 4:.0f} L{lx:.0f} {ly:.0f} L{lx - 4:.0f} {ly + 28:.0f}" pathLength="1" '
                   f'fill="none" stroke="{acc}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        num = f'{sc["prefix"]}{fmt(sc["value"])}{sc["suffix"]}'
        fp = 72
        while fp > 34 and width(num, fp) > 600: fp -= 2
        nx = min(1010 - width(num, fp) - 30, lx - width(num, fp) / 2)
        out.append(f'<div class="num" id="nb{si}" style="left:{max(70, nx):.0f}px;top:{max(top, ly - fp * 1.6 - 30):.0f}px;font-size:{fp}px;'
                   f'background:{acc};color:{"#121212" if lum(acc) > .45 else "#ffffff"};box-shadow:10px 10px 0 {shadow}"><span id="n{si}">{html.escape(sc["prefix"])}0{html.escape(sc["suffix"])}</span></div>')
        return ''.join(out)
    if v == 'counter':
        num = f'{sc["prefix"]}{fmt(sc["value"])}{sc["suffix"]}'
        fp = 200
        while fp > 50 and (width(num, fp) > 860 or fp * 1.3 > H - 40): fp -= 4
        y = top + (H - fp * 1.3) / 2
        return (f'<div class="num big" id="nb{si}" style="left:80px;top:{y:.0f}px;font-size:{fp}px;background:{acc};'
                f'color:{"#121212" if lum(acc) > .45 else "#ffffff"};box-shadow:14px 14px 0 {shadow}"><span id="n{si}">{html.escape(sc["prefix"])}0{html.escape(sc["suffix"])}</span></div>')
    return ''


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
def build(label, scenes):
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + len(sc['kicker'])
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, 1.6 + chars / 13 + (1.2 if sc['visual'] != 'none' else 0) + (2.4 if sc['broll'] else 0))), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(5353)
    js, divs, bcss = [], [], ''
    A = js.append
    ns, start = len(scenes), 0.0
    lpx = 26
    while lpx > 16 and iwidth(label, lpx) > 600: lpx -= 1
    wipes = ['inset(0 0 0 100%)', 'inset(0 100% 0 0)', 'inset(100% 0 0 0)']
    for si, sc in enumerate(scenes):
        bg, ink, acc, shadow = BGS[sc['bg']], INKS[sc['bg']], sc['acc'], SHADOW[sc['bg']]
        end = start + sc['dur']
        # ---- layout
        y = 130
        kick = ''
        if sc['kicker']:
            kp = 40
            while kp > 22 and width(sc['kicker'], kp) > 700: kp -= 2
            ktc = '#121212' if lum(acc) > .45 else '#ffffff'
            kick = (f'<div class="kick" id="k{si}" style="top:{y}px;font-size:{kp}px;background:{acc};color:{ktc};'
                    f'box-shadow:8px 8px 0 {shadow}">{html.escape(sc["kicker"])}</div>')
            y += int(kp * 1.5) + 34
        br = sc['broll']
        vis_h = 560 if br else {'none': 0, 'stack': 300, 'chart': 420, 'counter': 330}[sc['visual']]
        maxh = 1010 - y - vis_h - (30 if vis_h else 0)
        px, rows, gap = fit(sc['lines'], 920, maxh)
        hh = sum(len(r) for r in rows) * px * LH + (len(rows) - 1) * px * gap
        hy = y if vis_h else y + max(0, (maxh - hh) / 2 - 40)
        heads, nw = head_html(sc, rows, px, gap)
        vis = visual_html(si, sc, int(hy + hh + 40), ink, shadow) if vis_h else ''
        if br:   # cream paper-cut block under the headline
            by = int(hy + hh + 40)
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (24, 20, 900, 1010 - by - 40))
            vis = f'<div class="brc" id="bc{si}" style="top:{by}px;height:{1010 - by}px;box-shadow:14px 14px 0 {shadow}">{bh_}</div>'
        clip = '' if si == 0 else f'clip-path:{wipes[si % 3]};'
        divs.append(
            f'<div class="sc" id="sc{si}" style="z-index:{si + 1};background-color:{bg};{clip}">'
            f'<div class="grain" style="background-image:radial-gradient({ink}14 1.4px,transparent 1.6px)"></div>'
            f'<div class="tick" style="border-color:{ink}"><span class="tl" id="tl{si}" style="background:{ink};color:{bg};font-size:{lpx}px">{html.escape(label)}</span>'
            f'<span class="tc" style="color:{ink}"><b id="tc{si}">{si + 1:02d}</b>/{ns:02d}</span></div>'
            f'<div class="cnt" id="ct{si}">{kick}'
            f'<div class="head" id="h{si}" style="top:{hy:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px">{heads}</div>{vis}</div></div>')
        # ---- timing
        if si > 0:
            A(f'tl.fromTo("#sc{si}",{{clipPath:"{wipes[si % 3]}"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.3,ease:"power3.inOut",immediateRender:false}},{start - .12:.2f});')
        A(f'tl.fromTo("#tl{si}",{{xPercent:-110}},{{xPercent:0,duration:.35,ease:"power3.out",immediateRender:false}},{start + .05:.2f});')
        A(f'tl.fromTo("#tc{si}",{{yPercent:100,opacity:0}},{{yPercent:0,opacity:1,duration:.3,ease:"back.out(2)",immediateRender:false}},{start + .12:.2f});')
        A(f'tl.fromTo("#ct{si}",{{scale:1}},{{scale:1.035,duration:{sc["dur"] + (.3 if si < ns - 1 else 0):.2f},ease:"none",immediateRender:false}},{start:.2f});')
        t = start + .12
        if sc['kicker']:
            A(f'tl.fromTo("#k{si}",{{scale:0,rotation:-14}},{{scale:1,rotation:-2,duration:.35,ease:"back.out(2.6)",immediateRender:false}},{t - .07:.2f});')
            t += .1
        stg = max(.05, min(.13, min(1.5, sc['dur'] * .32) / max(1, nw)))
        A(f'tl.fromTo("#h{si} .w",{{opacity:0,scale:1.9,y:-24,rotation:(i)=>[{",".join(f"{(rnd() - .5) * 12:.1f}" for _ in range(nw))}][i]}},'
          f'{{opacity:1,scale:1,y:0,rotation:0,duration:.22,ease:"power4.out",stagger:{stg:.3f},immediateRender:false}},{t:.2f});')
        hend = t + (nw - 1) * stg + .22
        A(f'tl.fromTo("#h{si}",{{x:0}},{{x:6,duration:.05,ease:"none",yoyo:true,repeat:3,immediateRender:false}},{hend:.2f});')
        if sc['mark'] != 'none' and any(l['hl'] for l in sc['lines']):
            A(f'tl.fromTo("#h{si} .mk path",{{strokeDasharray:1,strokeDashoffset:1}},{{strokeDasharray:1,strokeDashoffset:0,duration:.5,ease:"power2.inOut",stagger:.15,immediateRender:false}},{hend + .1:.2f});')
        v0 = hend + .35
        if br:
            A(f'tl.fromTo("#bc{si}",{{y:-60,opacity:0,rotation:-3}},{{y:0,opacity:1,rotation:-.6,duration:.35,ease:"back.out(1.8)",immediateRender:false}},{start + .1:.2f});')
            A(bj.rstrip('\n'))
        v = sc['visual']
        if v == 'stack':
            n = len(sc['items']) or 3
            for k in range(n):
                A(f'tl.fromTo("#b{si}_{k}",{{y:-260,opacity:0,rotation:{(rnd() - .5) * 24:.1f}}},{{y:0,opacity:1,rotation:{(rnd() - .5) * 4:.1f},duration:.45,ease:"back.out(1.8)",immediateRender:false}},{v0 + k * .3:.2f});')
                if k < n - 1:
                    A(f'tl.fromTo("#a{si}_{k} path",{{strokeDasharray:1,strokeDashoffset:1}},{{strokeDasharray:1,strokeDashoffset:0,duration:.25,ease:"power2.out",immediateRender:false}},{v0 + k * .3 + .3:.2f});')
        elif v in ('chart', 'counter'):
            cnt = 1.4
            if v == 'chart':
                n = len(sc['items']) or 5
                A(f'tl.fromTo("#ax{si}",{{scaleX:0}},{{scaleX:1,duration:.3,ease:"power2.out",immediateRender:false}},{v0 - .15:.2f});')
                A(f'tl.fromTo("#sc{si} .bar",{{scaleY:0}},{{scaleY:1,duration:.45,ease:"back.out(1.6)",stagger:.16,immediateRender:false}},{v0:.2f});')
                A(f'tl.fromTo("#ln{si}",{{strokeDasharray:1,strokeDashoffset:1}},{{strokeDasharray:1,strokeDashoffset:0,duration:{.16 * n + .3:.2f},ease:"power1.inOut",immediateRender:false}},{v0 + .2:.2f});')
                v0 += .16 * (n - 1)
                cnt = .9
            A(f'tl.fromTo("#nb{si}",{{scale:0,rotation:8}},{{scale:1,rotation:-2,duration:.4,ease:"back.out(2.4)",immediateRender:false}},{v0:.2f});')
            dec = 0 if sc['value'] >= 100 or sc['value'] == int(sc['value']) else 1
            A(f'(function(){{const o={{v:0}},e=document.getElementById("n{si}");tl.fromTo(o,{{v:0}},{{v:{sc["value"]},duration:{cnt},ease:"power2.out",immediateRender:false,'
              f'onUpdate:()=>{{e.textContent={json.dumps(sc["prefix"])}+o.v.toLocaleString("en-US",{{minimumFractionDigits:{dec},maximumFractionDigits:{dec}}})+{json.dumps(sc["suffix"])}}}}},{v0 + .1:.2f});}})();')
        start = end

    if bcss: bcss += '.brc{position:absolute;left:66px;width:948px;background:#f4efe4;border:4px solid #121212}\n'
    page = PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{SCENES}', '\n'.join(divs)).replace('{JS}', '\n'.join(js))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Inter:wght@800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#121212;font-family:"Archivo Black",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden}
.sc{position:absolute;inset:0;overflow:hidden}
.grain{position:absolute;inset:0;background-size:12px 12px}
.tick{position:absolute;left:40px;right:40px;top:34px;height:52px;border-bottom:3px solid;display:flex;align-items:center;justify-content:space-between;overflow:hidden}
.tl{font-family:"Inter",sans-serif;font-weight:800;letter-spacing:.12em;padding:6px 14px;line-height:1.2}
.tc{font-family:"Inter",sans-serif;font-weight:800;font-size:28px;letter-spacing:.06em;display:flex;overflow:hidden}
.tc b{display:inline-block}
.cnt{position:absolute;inset:0;transform-origin:50% 45%}
.kick{position:absolute;left:80px;padding:8px 22px;line-height:1.25;transform:rotate(-2deg) scale(0);transform-origin:0 50%;white-space:nowrap}
.head{position:absolute;left:80px;width:920px;letter-spacing:-.01em}
.row{display:block;white-space:nowrap}
.w{display:inline-block;opacity:0}
.hl{position:relative;display:inline-block}
.mk{position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible;pointer-events:none}
.mk path{stroke-dasharray:1;stroke-dashoffset:1}
.blk{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;opacity:0;white-space:nowrap}
.arw{position:absolute;overflow:visible}
.arw path{stroke-dasharray:1;stroke-dashoffset:1}
.axis{position:absolute;height:5px;transform-origin:0 50%;transform:scaleX(0)}
.bar{position:absolute;transform-origin:50% 100%;transform:scaleY(0)}
.blab{position:absolute;text-align:center;font-family:"Inter",sans-serif;font-weight:800;white-space:nowrap}
.cl{position:absolute;overflow:visible}
.cl path{stroke-dasharray:1;stroke-dashoffset:1}
.num{position:absolute;padding:4px 22px;line-height:1.3;white-space:nowrap;transform:scale(0)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
{SCENES}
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
    ap = argparse.ArgumentParser(description='Style 108 Vox Explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm108.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
