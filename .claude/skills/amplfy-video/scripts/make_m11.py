#!/usr/bin/env python3
"""Style 11 "Paper Cut Craft": footage-free 1:1 (1080x1080) silent motion graphic.
Look: cream kraft paper with fibre texture, layered cut-paper hills along the bottom, a paper cloud drifting,
each scene on a deckle-edged paper sheet; every line is its own cut-paper strip in an earthy colour
(terracotta, sage, mustard, teal, cream, brown) with a stacked-paper shadow. Font: Fredoka.
Motion: hills pop up layer by layer at the start; each scene's sheet pops in, then the strips pop in one by
one with a little tilt and overshoot; an optional cut-paper picture assembles layer by layer above the text;
at the end of a scene the strips peel away upwards.

Usage: python3 scripts/make_m11.py --content content.json [--out engine/m11.html]
Then:  python3 scripts/make_offline.py engine/m11.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m11.html --start 0 --end <total> -o ../results/motion/11_x.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (required); normal sentence case is fine, about 2-5 words / max ~30 characters each
  seconds  2-15 (optional; default from the amount of text, reading speed)
  picture  a cut-paper picture above the text (optional), one of:
           sun, cloud, tree, flower, heart, star, bulb, book, drop, coin
  broll    an animated cut-paper cutaway on the sheet (paper tiles with stacked shadows, earthy colours); the lines
           become compact strips at the top. A scene has picture OR broll. First element ~0.35 s in, the rest by ~72%. (optional)
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
  free     INSTEAD of lines/picture/broll: you design the WHOLE scene yourself (1080x1080 canvas) in this style's look;
           {"free": {"html": "...", "css": "...", "steps": [...]}, "seconds": 2-15}. Same rules/fields as a "custom" cutaway
           (scripts/broll_lib.py "CUSTOM CUTAWAYS": ids, scoped css, steps with x y scale rotation opacity clipPath) but the canvas
           is the full frame and sits above the hills. Vars: var(--ink) var(--accent) terracotta, var(--accent2) mustard,
           var(--ok) sage, var(--warm) orange, var(--gold), var(--card) cream, var(--paper), var(--muted) brown, var(--font),
           var(--shadow) the stacked-paper shadow. The look to inherit: cut-paper shapes with the stacked shadow and slightly
           tilted, earthy palette, Fredoka, pieces pop in with overshoot. Vary composition scene to scene: a giant single
           word, a big paper object, split halves, a diagram, a stat, a scene with no sheet at all; never the same layout
           twice in a row; text >= 28px and short. Free scenes can be mixed with normal scenes.
           FREEDOM: the look is a starting family, not a cage. Use any shapes, svg (paths, gradients, clipPath, line drawing),
           any layout, any camera feel; colours may go beyond the vars as long as they stay earthy/paper-cut; up to 14000
           chars of html, 8000 css, 90 steps. Step keys: x y scale scaleX scaleY rotation rotationX rotationY skewX skewY opacity
           blur clipPath, strokeDashoffset (draw a path: set stroke-dasharray=its length in the markup, from the length to 0),
           and, with an explicit "to": width height borderRadius fontSize letterSpacing backgroundColor color fill stroke.
           Use "&" (the whole scene) for a camera push-in. Tip: build with big shapes first, then fine details.
A line is a string (strip colours cycle automatically) or an object:
  text             the words                                                          required
  color            strip colour: terracotta | sage | mustard | teal | cream | brown | pink | "#rrggbb"
                   (the text colour is chosen automatically for contrast)              default: cycles
  highlight        a word/phrase inside text put on a small paper patch               optional
  highlight_color  patch colour (same names as color)                                default mustard (cream on mustard strips)
Example:
  {"scenes":[
    {"lines":["Kenapa harga",{"text":"petrol naik?","color":"terracotta"}],"picture":"drop"},
    {"lines":[{"text":"Minyak dunia mahal","highlight":"mahal"}],"seconds":4}]}
Rules: any total length (no limit). Font size shrinks with line length and line count so every strip fits the
sheet; below the minimum size a line is cut with "…".
"""
import sys, json, html, re, argparse, os, random, math
from broll_lib import validate_broll, render_broll

PAL = {'terracotta': '#c8643c', 'sage': '#7f9a6c', 'mustard': '#e2a93b', 'teal': '#3f7774', 'cream': '#fbf1dc',
       'brown': '#7a4b2e', 'pink': '#e48f86', 'red': '#b8432f', 'green': '#5f7f4a', 'blue': '#4f7c9a',
       'yellow': '#efc04f', 'orange': '#dd8135', 'white': '#fffaf0'}
CYCLE = ['terracotta', 'sage', 'mustard', 'teal', 'brown']
INK, LIGHT = '#3a281b', '#fff6e6'
# Fredoka 600 advance widths, 1/100 em, for ASCII 32..126 then "…" (measured in Chromium)
W = [24,24,38,73,45,79,70,19,36,36,48,51,22,41,22,50,57,38,58,57,55,50,53,53,55,53,23,22,56,45,56,48,84,71,62,64,67,61,62,72,66,23,54,60,57,81,68,72,60,79,61,55,65,69,73,95,69,64,59,33,50,33,50,78,41,56,56,50,56,54,41,55,55,24,24,50,30,80,56,56,55,55,42,46,41,56,56,75,52,56,54,36,21,36,55,74]
AUTO = {1: 124, 2: 108, 3: 92, 4: 78, 5: 68, 6: 60}
MIN_PX, TEXT_W = 36, 760     # strip text area; strip = text + padding (max ~860 wide on a 920 sheet)
TAUTO = {1: 72, 2: 60, 3: 50, 4: 42, 5: 36, 6: 32}   # compact title strips above a b-roll
BROLL_BOX = (110, 290, 860, 520)
PICTURES = ('sun', 'cloud', 'tree', 'flower', 'heart', 'star', 'bulb', 'book', 'drop', 'coin')


def die(msg):
    sys.exit('content error: ' + msg)


def em(text):
    return sum((W[ord(c) - 32] if 32 <= ord(c) <= 126 else 62) for c in text) / 100


def colour(v, where, default=None):
    if v is None: return default
    v = str(v).strip().lower()
    if v in PAL: return PAL[v]
    if re.fullmatch(r'#[0-9a-f]{6}|#[0-9a-f]{3}', v):
        return '#' + ''.join(c * 2 for c in v[1:]) if len(v) == 4 else v
    die(f"{where}: color '{v}' must be one of {', '.join(PAL)} or a hex like #c8643c")


# b-roll look (scripts/broll_lib.py): cream paper tiles with stacked-paper shadows, terracotta/mustard/sage, Fredoka
THEME = dict(font='"Fredoka",sans-serif', ink=INK, accent='#c8643c', accent2='#e2a93b', warm='#dd8135', gold='#efc04f',
             ok='#7f9a6c', card='#fffaf0', card_line='#e8dcc2', line='#e4cfa8', muted='#7a4b2e', paper='#f4ead2',
             paper_dot='#e4cfa8', paper_line='#d9c49c', wave='#4f7c9a', shadow='0 7px 0 #c9b083,0 12px 18px rgba(70,45,20,.28)',
             drop='drop-shadow(0 5px 3px rgba(70,48,26,.33))', radius=.12, stroke=1.1, ease_in='back.out(2.2)',
             label_weight=600, year_weight=700, tracking='.005em', measure=lambda t, px, wt: em(t) * px)


def lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return .299 * r + .587 * g + .114 * b


def darker(h, k=.72):
    return '#' + ''.join(f'{int(int(h[i:i + 2], 16) * k):02x}' for i in (1, 3, 5))


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    out, k = [], 0
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        if sc.get('free') is not None:
            secs = sc.get('seconds', 5)
            if isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15: die(f'{w}: "seconds" must be a number from 2 to 15')
            out.append({'free': validate_broll({**sc['free'], 'type': 'custom'}, f'{w} "free"'), 'dur': secs, 'lines': []})
            continue
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        pic = sc.get('picture')
        if pic is not None:
            pic = str(pic).strip().lower()
            if pic not in PICTURES: die(f'{w}: "picture" must be one of {", ".join(PICTURES)}')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs "text" (a line is a string or {{"text": ...}})')
            text = ' '.join(str(ln['text']).split())
            hl = ln.get('highlight')
            if hl is not None:
                hl = ' '.join(str(hl).split())
                if not hl or hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" must be a word/phrase that appears in the text "{text}"')
            bg = colour(ln.get('color'), lw) or PAL[CYCLE[k % len(CYCLE)]]
            k += 1
            hc = colour(ln.get('highlight_color'), lw) or (PAL['cream'] if bg == PAL['mustard'] else PAL['mustard'])
            items.append({'text': text, 'bg': bg, 'hl': hl, 'hc': hc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and pic: die(f'{w}: use only one of "picture" or "broll"')
        out.append({'lines': items, 'seconds': secs, 'pic': pic, 'broll': broll})
    return out


def plan(sc, rnd):
    n = len(sc['lines'])
    top, bot = (300 if sc['pic'] else 140), 805
    apx, gap = AUTO, 16
    if sc['broll']: top, bot, apx, gap = 80, 280, TAUTO, 10
    box_h = bot - top
    for l in sc['lines']:
        while em(l['text']) * MIN_PX > TEXT_W and len(l['text']) > 2:
            l['text'] = l['text'][:-2].rstrip() + '…'
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        l['px'] = max(MIN_PX, min(apx[n], int(TEXT_W / max(em(l['text']), .5))))
    hof = lambda px: px * 1.2 + px * .44           # strip height: line + vertical padding
    tot = sum(hof(l['px']) for l in sc['lines']) + gap * (n - 1)
    if tot > box_h:
        k = (box_h - gap * (n - 1)) / sum(hof(l['px']) for l in sc['lines'])
        for l in sc['lines']: l['px'] = int(l['px'] * k)
        tot = sum(hof(l['px']) for l in sc['lines']) + gap * (n - 1)
    y = top + (box_h - tot) / 2
    for li, l in enumerate(sc['lines']):
        l['y'] = round(y); l['h'] = round(hof(l['px']))
        l['w'] = round(em(l['text']) * l['px'] + l['px'] * .9)
        l['rot'] = round((-1.8 if li % 2 == 0 else 1.6) * rnd.uniform(.5, 1.0), 2)
        y += l['h'] + gap
    t = 0.45 if not sc['pic'] else 0.65
    for l in sc['lines']:
        l['at'] = t; t += min(1.1, max(0.4, 0.035 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(sc['lines'][-1]['at'] + 1.8, 0.8 + chars / 14, 3.2) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    first, last = sc['lines'][0]['at'], sc['lines'][-1]['at']
    if last > d - 1.2:
        first = min(first, max(.3, d - 1.6))
        k = max(0.0, d - 1.2 - first) / max(last - sc['lines'][0]['at'], .01)
        base = sc['lines'][0]['at']
        for l in sc['lines']: l['at'] = first + (l['at'] - base) * k
    sc['dur'] = d


SH = 'filter="url(#ps)"'


def picture(name):
    """Cut-paper picture, 220x200, built from layers (class pl) that pop in one by one."""
    L = lambda inner: f'<g class="pl" {SH}>{inner}</g>'
    if name == 'sun':
        rays = ''.join(f'<path d="M110 100 L{110 + 100 * math.cos(a / 6 * 3.1416):.0f} {100 + 100 * math.sin(a / 6 * 3.1416):.0f} L{110 + 100 * math.cos((a + .5) / 6 * 3.1416):.0f} {100 + 100 * math.sin((a + .5) / 6 * 3.1416):.0f}Z" fill="#e2a93b"/>' for a in range(12))
        return L(rays) + L('<circle cx="110" cy="100" r="62" fill="#dd8135"/>') + L('<circle cx="110" cy="100" r="44" fill="#efc04f"/>')
    if name == 'cloud':
        return (L('<path d="M30 150 Q20 100 70 100 Q80 50 130 64 Q170 40 190 92 Q215 110 196 150Z" fill="#fbf1dc"/>') +
                L('<path d="M60 150 Q55 120 90 118 Q104 90 136 102 Q170 96 172 150Z" fill="#e8dcc2"/>') +
                L('<path d="M70 170 l-8 18 M110 170 l-8 18 M150 170 l-8 18" stroke="#4f7c9a" stroke-width="9" stroke-linecap="round"/>'))
    if name == 'tree':
        return (L('<rect x="96" y="120" width="28" height="78" rx="8" fill="#7a4b2e"/>') +
                L('<circle cx="110" cy="84" r="72" fill="#5f7f4a"/>') +
                L('<circle cx="80" cy="70" r="36" fill="#7f9a6c"/><circle cx="140" cy="96" r="30" fill="#7f9a6c"/>') +
                L('<circle cx="92" cy="104" r="9" fill="#c8643c"/><circle cx="134" cy="58" r="9" fill="#c8643c"/>'))
    if name == 'flower':
        pet = ''.join(f'<ellipse cx="110" cy="52" rx="24" ry="40" fill="#e48f86" transform="rotate({a} 110 92)"/>' for a in range(0, 360, 60))
        return (L('<path d="M110 120 Q104 160 112 198" stroke="#5f7f4a" stroke-width="12" fill="none" stroke-linecap="round"/><ellipse cx="140" cy="160" rx="26" ry="12" fill="#7f9a6c" transform="rotate(-30 140 160)"/>') +
                L(pet) + L('<circle cx="110" cy="92" r="26" fill="#e2a93b"/>'))
    if name == 'heart':
        hp = 'M110 186 C40 136 14 98 30 62 C46 26 92 28 110 64 C128 28 174 26 190 62 C206 98 180 136 110 186Z'
        return (L(f'<path d="{hp}" fill="#b8432f"/>') + L(f'<path d="{hp}" fill="#e48f86" transform="translate(22 20) scale(.8)"/>') +
                L('<ellipse cx="70" cy="74" rx="12" ry="18" fill="#fbf1dc" transform="rotate(-30 70 74)"/>'))
    if name == 'star':
        sp = 'M110 10 L136 72 L204 76 L152 120 L170 188 L110 150 L50 188 L68 120 L16 76 L84 72Z'
        return L(f'<path d="{sp}" fill="#dd8135"/>') + L(f'<path d="{sp}" fill="#efc04f" transform="translate(28 26) scale(.75)"/>') + L('<circle cx="96" cy="88" r="8" fill="#fbf1dc"/>')
    if name == 'bulb':
        return (L('<path d="M110 14 C60 14 40 56 50 92 C58 118 82 128 84 150 L136 150 C138 128 162 118 170 92 C180 56 160 14 110 14Z" fill="#efc04f"/>') +
                L('<rect x="82" y="150" width="56" height="36" rx="8" fill="#7a4b2e"/><rect x="82" y="162" width="56" height="8" fill="#5a3520"/>') +
                L('<path d="M92 120 L102 82 L118 104 L130 70" stroke="#dd8135" stroke-width="8" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'))
    if name == 'book':
        return (L('<path d="M20 40 Q65 22 110 46 Q155 22 200 40 L200 176 Q155 158 110 182 Q65 158 20 176Z" fill="#3f7774"/>') +
                L('<path d="M32 44 Q70 32 106 52 L106 168 Q70 150 32 162Z" fill="#fbf1dc"/><path d="M114 52 Q150 32 188 44 L188 162 Q150 150 114 168Z" fill="#fbf1dc"/>') +
                L('<path d="M46 74 H92 M46 96 H92 M46 118 H84 M128 74 H174 M128 96 H174 M128 118 H166" stroke="#c8643c" stroke-width="7" stroke-linecap="round"/>'))
    if name == 'drop':
        dp = 'M110 10 C80 64 46 98 46 132 C46 170 76 196 110 196 C144 196 174 170 174 132 C174 98 140 64 110 10Z'
        return (L(f'<path d="{dp}" fill="#3a281b"/>') + L(f'<path d="{dp}" fill="#7a4b2e" transform="translate(24 34) scale(.78)"/>') +
                L('<ellipse cx="88" cy="140" rx="10" ry="20" fill="#e2a93b" transform="rotate(20 88 140)"/>'))
    # coin
    return (L('<ellipse cx="110" cy="112" rx="88" ry="86" fill="#b07a1c"/>') + L('<circle cx="110" cy="100" r="84" fill="#e2a93b"/>') +
            L('<circle cx="110" cy="100" r="62" fill="#efc04f"/><text x="110" y="124" text-anchor="middle" font-family="Fredoka" font-weight="700" font-size="64" fill="#b07a1c">RM</text>'))


def strip_html(l, lid):
    fg = INK if lum(l['bg']) > .62 else LIGHT
    t = html.escape(l['text'])
    if l['hl']:
        i = l['text'].lower().index(l['hl'].lower())
        a, h, b = l['text'][:i], l['text'][i:i + len(l['hl'])], l['text'][i + len(l['hl']):]
        hf = INK if lum(l['hc']) > .62 else LIGHT
        t = (f'{html.escape(a)}<span class="patch" style="background:{l["hc"]};color:{hf};box-shadow:0 3px 0 {darker(l["hc"])}">'
             f'{html.escape(h)}</span>{html.escape(b)}')
    return (f'<div class="sw" id="{lid}" style="top:{l["y"]}px;height:{l["h"]}px">'
            f'<div class="strip" style="width:{l["w"]}px;height:{l["h"]}px;font-size:{l["px"]}px;line-height:{l["h"]}px;'
            f'background:{l["bg"]};color:{fg};box-shadow:0 7px 0 {darker(l["bg"])},0 12px 18px rgba(70,45,20,.28);transform:rotate({l["rot"]}deg)">'
            f'<span class="tx">{t}</span></div></div>')


def hills():
    cols = ['#e2a93b', '#c8643c', '#7f9a6c', '#5f7f4a']
    paths = ['M0 70 Q140 10 300 52 T620 40 T900 30 T1080 50 V200 H0Z',
             'M0 96 Q180 40 360 84 T720 70 T1080 80 V200 H0Z',
             'M0 120 Q200 70 420 112 T820 100 T1080 104 V200 H0Z',
             'M0 150 Q240 110 520 146 T1080 136 V200 H0Z']
    return ''.join(f'<svg class="hill" id="h{i}" width="1180" height="220" viewBox="0 0 1080 200" preserveAspectRatio="none">'
                   f'<path d="{p}" fill="{c}" filter="url(#ps)"/></svg>' for i, (p, c) in enumerate(zip(paths, cols)))


def build(scenes):
    rnd = random.Random(11)
    for s in scenes:
        if not s.get('free'): plan(s, rnd)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, bcss = '', [], ''
    start = 0.0
    sheets = ['#fbf3e2', '#f4ead2', '#f7efe0']
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        if sc.get('free'):
            fh, bcss, fjs = render_broll(sc['free'], si, s, d, THEME, (0, 0, 1080, 1080), (1080, 1080))
            js.append(fjs)
            js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.3,ease:"power2.in"}},{s + d - .32:.2f});')
            body += f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="2">{fh}</div>\n'
            start += d
            continue
        top = min(l['y'] for l in sc['lines']) - 50
        bot = max(l['y'] + l['h'] for l in sc['lines']) + 50
        if sc['pic']: top = min(top, 70)
        if sc['broll']: bot = BROLL_BOX[1] + BROLL_BOX[3] + 20
        rot = (-1.2 if si % 2 == 0 else 1.0)
        inner = (f'<div class="sheet" id="p{si}" style="top:{top}px;height:{bot - top}px;background:{sheets[si % 3]};transform:rotate({rot}deg)"></div>')
        js.append(f'tl.fromTo("#p{si}",{{scale:.6,rotation:{rot * 6},opacity:0}},{{scale:1,rotation:{rot},opacity:1,duration:.5,ease:"back.out(1.7)",immediateRender:false}},{s + .05:.2f});')
        if sc['pic']:
            inner += f'<svg class="pic" id="q{si}" width="220" height="200" viewBox="0 0 220 200">{picture(sc["pic"])}</svg>'
            js.append(f'tl.fromTo("#q{si} .pl",{{scale:0,opacity:1,transformOrigin:"50% 60%"}},{{scale:1,opacity:1,duration:.4,ease:"back.out(2.4)",stagger:.14,immediateRender:false}},{s + .3:.2f});')
            js.append(f'tl.fromTo("#q{si}",{{rotation:-4}},{{rotation:4,duration:1.2,repeat:{int(d / 1.2)},yoyo:true,ease:"sine.inOut",immediateRender:false}},{s + .3:.2f});')
        for li, l in enumerate(sc['lines']):
            lid = f'l{si}_{li}'
            inner += strip_html(l, lid)
            r0 = -14 if li % 2 == 0 else 14
            js.append(f'tl.fromTo("#{lid}",{{opacity:0,scale:.3,rotation:{r0},y:50}},{{opacity:1,scale:1,rotation:0,y:0,duration:.5,ease:"back.out(2.2)",immediateRender:false}},{s + l["at"]:.2f});')
            if l['hl']:
                js.append(f'tl.fromTo("#{lid} .patch",{{scale:0,rotation:-20}},{{scale:1,rotation:-3,duration:.55,ease:"back.out(3)",immediateRender:false}},{s + l["at"]:.2f});')
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, BROLL_BOX)
            inner += bh; js.append(bjs)
            js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.25,ease:"power2.in"}},{s + d - .28:.2f});')
        js.append(f'tl.to("#s{si} .sw",{{y:-60,rotation:(i)=>i%2?10:-10,opacity:0,duration:.32,ease:"power2.in",stagger:.05}},{s + d - .45:.2f});')
        qs = f',"#q{si}"' if sc['pic'] else ''
        js.append(f'tl.to(["#p{si}"{qs}],{{scale:.85,opacity:0,duration:.25,ease:"power2.in"}},{s + d - .28:.2f});')
        body += f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="2">{inner}</div>\n'
        start += d
    for i in range(4):
        js.append(f'tl.fromTo("#h{i}",{{y:240}},{{y:0,duration:.6,ease:"back.out(1.6)",immediateRender:false}},{.1 + i * .12:.2f});')
        js.append(f'tl.fromTo("#h{i} path",{{x:0}},{{x:{-30 if i % 2 else 30},duration:{2.6 + i * .5:.1f},repeat:{int(total / (2.6 + i * .5))},yoyo:true,ease:"sine.inOut",immediateRender:false}},.8);')
    js.append(f'tl.fromTo("#cl1",{{x:-260}},{{x:1120,duration:{total},ease:"none",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#cl2",{{x:900}},{{x:-260,duration:{total * 1.3:.2f},ease:"none",immediateRender:false}},0);')
    cloud = ('<path d="M10 70 Q4 40 40 40 Q48 10 86 18 Q116 4 132 36 Q160 40 154 70Z" fill="#fffaf0" filter="url(#ps)"/>')
    deco = (f'<div class="fib"></div>'
            f'<svg id="cl1" class="cl" width="170" height="90" viewBox="0 0 170 90" style="top:40px">{cloud}</svg>'
            f'<svg id="cl2" class="cl" width="120" height="64" viewBox="0 0 170 90" style="top:150px;opacity:.85">{cloud}</svg>'
            f'<div id="hills">{hills()}</div>')
    defs = ('<svg width="0" height="0" style="position:absolute"><defs><filter id="ps" x="-20%" y="-20%" width="140%" height="150%">'
            '<feDropShadow dx="0" dy="5" stdDeviation="4" flood-color="#46301a" flood-opacity=".33"/></filter></defs></svg>')
    FIB = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'>"
           "<feTurbulence type='fractalNoise' baseFrequency='.75' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .35 0 0 0 0 .25 0 0 0 0 .12 0 0 0 .55 0'/></filter>"
           "<rect width='300' height='300' filter='url(%23n)'/></svg>\")")
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&display=block" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#ead9b8}}
#bg{{position:absolute;inset:0;overflow:hidden;background:radial-gradient(circle at 50% 40%,#f1e3c6 0%,#e4cfa8 100%)}}
.fib{{position:absolute;inset:0;background-image:{FIB};opacity:.35}}
.cl{{position:absolute;left:0}}
.hill{{position:absolute;left:-50px;bottom:-12px}}
#h0{{bottom:110px}} #h1{{bottom:70px}} #h2{{bottom:30px}} #h3{{bottom:-12px}}
.scene{{position:absolute;inset:0}}
.sheet{{opacity:0;position:absolute;left:70px;width:940px;border-radius:14px;box-shadow:0 2px 0 #d9c49c,0 10px 0 #c9b083,0 22px 30px rgba(70,45,20,.25);
  background-image:radial-gradient(circle at 20% 10%,rgba(255,255,255,.6),rgba(255,255,255,0) 60%)}}
.pic{{position:absolute;left:430px;top:72px;overflow:visible}}
.pl{{transform-box:fill-box;opacity:0}}
.sw{{position:absolute;left:0;width:1080px;display:flex;justify-content:center;opacity:0}}
.strip{{flex:none;border-radius:16px;text-align:center;white-space:nowrap;font-family:"Fredoka",sans-serif;font-weight:600;letter-spacing:.005em}}
.patch{{display:inline-block;padding:0 .14em;margin:0 .02em;border-radius:.18em;line-height:1.18;transform:rotate(-3deg)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
{defs}
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{deco}</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 11 Paper Cut Craft motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm11.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
