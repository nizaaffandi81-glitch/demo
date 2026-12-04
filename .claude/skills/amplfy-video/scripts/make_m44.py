#!/usr/bin/env python3
"""Style 44: 3D Teks Tebal (thick 3D headline text). Silent 1:1 (1080x1080) hook/opening video, no footage.
Look: loud poster colours. Each scene is a flat bold background (hot pink, electric blue, sunny yellow, ...) with
slowly turning sunburst rays and a few floating shapes. The words are huge UPPERCASE Archivo Black letters with
real depth: every word is extruded backwards in a darker shade, with a lighter bevel right behind the face, so
when the text turns you see its thick side. Highlighted words get a second face colour.
Motion (real CSS 3D): the words arrive one by one with a different entrance each scene (spin in from the side,
drop and flip from above, hinge up from below, punch in from in front of the camera), land with a bounce, then the
whole headline sways slowly left and right so the thickness catches the eye. Between scenes the headline spins
away into the depth and the next background bursts out from the centre in a circle.
Use for: opening hooks, bold statements, one big claim per scene, short punchy lines.

Usage: python3 scripts/make_m44.py --content content.json [--out engine/m44.html]
Then: python3 scripts/make_offline.py engine/m44.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m44.html --start 0 --end <total> -o ../results/motion/44_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines       1-6 short lines, shown UPPERCASE; 1-4 words per line looks best. Each line gets its own size
              (short lines are bigger). A line is a string, or an object:                            required
                text             the words                                                           required
                color            face colour of the whole line: white | yellow | pink | blue | mint | orange |
                                 lime | purple | red | black | "#rrggbb"                             default: from the background
                highlight        a word/phrase inside text drawn in the highlight colour            optional
                highlight_color  colour for the highlight (same names or hex)                       default: from the background
  background  scene colour: pink | blue | yellow | mint | black | purple | orange | red | "#rrggbb"
                                                                                   default: rotates pink, blue, yellow, ...
  seconds     scene length, 2-15                      optional; default from the amount of text (reading speed)
  broll       an animated cutaway on a dark poster panel with a hard shadow; the 3D words shrink to a compact
              title above it, +2.4 s default length:                                          optional
              {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
              {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
              (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"background":"pink","lines":["Stop", {"text":"scroll dulu","highlight":"dulu"}]},
    {"background":"blue","lines":[{"text":"Ini rahsia dia","color":"yellow"}],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Each line shrinks to fit the width; a long line breaks into 2 rows,
and anything that still cannot fit at the minimum size is cut with "…" (comfortable: about 24 characters a line).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Archivo Black advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
W = dict(zip(_C, map(int, ('33 33 50 66 67 100 89 28 39 39 56 66 33 33 33 28 67 67 67 67 67 67 67 67 67 67 33 33 66 66 66 61 74 78 78 '
                           '78 78 72 67 83 83 39 67 83 67 94 83 83 72 83 78 72 72 83 78 100 78 78 72 39 28 39 66 50 33 67 67 67 67 67 39 '
                           '67 67 33 33 67 33 100 67 67 67 67 44 61 44 67 61 94 67 61 56 39 28 39 66 100').split())))

COLORS = {'white': '#ffffff', 'yellow': '#ffe14d', 'pink': '#ff3d7f', 'blue': '#2c4bff', 'mint': '#14c98e',
          'orange': '#ff8a1c', 'lime': '#c2ff3d', 'purple': '#8a3ffc', 'red': '#ff3b30', 'black': '#16122b',
          'cyan': '#22d3ee', 'grey': '#9a98a8', 'gray': '#9a98a8', 'green': '#14c98e'}
# background -> (face, highlight)
THEMES = {'pink': ('#ffe14d', '#ffffff'), 'blue': ('#ffffff', '#ffe14d'), 'yellow': ('#ff3d7f', '#2c4bff'),
          'mint': ('#ffffff', '#16122b'), 'black': ('#ff8a1c', '#c2ff3d'), 'purple': ('#c2ff3d', '#ffffff'),
          'orange': ('#ffffff', '#16122b'), 'red': ('#ffffff', '#ffe14d')}
ROTATE = ('pink', 'blue', 'yellow', 'purple', 'black', 'mint')
PMAX, PMIN, MAXW, MAXH = 200, 44, 960, 880
ENTRIES = ('spin', 'drop', 'hinge', 'punch')
# b-roll look (scripts/broll_lib.py): chunky poster tiles on a dark panel, Archivo Black
THEME = dict(font='"Archivo Black",sans-serif', ink='#ffffff', accent='#ffe14d', accent2='#ff3d7f', warm='#ff8a1c',
             gold='#ffe14d', ok='#14c98e', card='#2c4bff', card_line='#16122b', radius=.2, label_weight=400, year_weight=400,
             tracking='0', shadow='0 10px 0 #0b0818', drop='drop-shadow(0 6px 0 #0b0818)', line='#3a3366',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W.get(c, 80) for c in text) * px / 100 * 1.02


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "green"))} or a hex like #ff3d7f')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def theme_for(bg):
    for k, v in THEMES.items():
        if COLORS[k] == bg: return v
    return ('#16122b', '#ffffff') if lum(bg) > 0.55 else ('#ffffff', '#ffe14d')


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        bg = color(sc.get('background'), w, 'background') or COLORS[ROTATE[(i - 1) % len(ROTATE)]]
        face, hlc0 = theme_for(bg)
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split()).upper()
            if len(text) > 80: text = text[:79].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None
            if hl and hl not in text: die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'face': color(ln.get('color'), lw, 'color') or face, 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or hlc0})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'bg': bg, 'broll': broll})
    return out


# ---------------------------------------------------------------- fit
def words_of(c):
    t, a, b = c['text'], -1, -1
    if c['hl']:
        a = t.index(c['hl']); b = a + len(c['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def row_w(row, px):
    return sum(width(w_, px) for w_, _ in row) + width(' ', px) * (len(row) - 1)


def cut_word(w_, px):
    while len(w_) > 1 and width(w_ + '…', px) > MAXW: w_ = w_[:-1]
    return w_ + '…'


def fit_line(c, pmax=PMAX):
    """-> (px, rows) ; rows = list of [word, is_highlight]. One row if it stays big, else two balanced rows."""
    words = words_of(c)
    rows = [words]
    px = min(pmax, int(MAXW / row_w(words, 100) * 100))
    if px < 76 and len(words) > 1:
        best = min(range(1, len(words)), key=lambda k: max(row_w(words[:k], 100), row_w(words[k:], 100)))
        rows = [words[:best], words[best:]]
        px = min(pmax, int(MAXW / max(row_w(r, 100) for r in rows) * 100))
    if px < PMIN:
        px = PMIN
        for r in rows:
            for wd in r:
                if width(wd[0], px) > MAXW: wd[0] = cut_word(wd[0], px)
            cutr = False
            while len(r) > 1 and row_w(r, px) > MAXW: r.pop(); cutr = True
            if cutr: r[-1][0] = r[-1][0].rstrip('.,;:!?…') + '…'
    return px, rows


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


SHAPES = ('<circle cx="50" cy="50" r="38" fill="none" stroke="currentColor" stroke-width="14"/>',
          '<path d="M50 10L90 85H10Z" fill="currentColor"/>',
          '<rect x="8" y="34" width="84" height="32" rx="16" fill="currentColor"/>',
          '<path d="M42 8h16v34h34v16H58v34H42V58H8V42h34Z" fill="currentColor"/>')


def word_html(wid, text, px, face, side):
    N = 12
    d = px * 0.3
    layers = ''.join(f'<span class="ly" style="transform:translateZ({-d * k / N:.1f}px);color:'
                     f'{mix(face, side, .55) if k == 1 else mix(side, "#000000", .08 + .42 * k / N)}">{html.escape(text)}</span>'
                     for k in range(N, 0, -1))
    return (f'<div class="wd" id="{wid}" style="width:{width(text, px):.0f}px;height:{px:.0f}px">{layers}'
            f'<span class="ly fc" style="color:{face}">{html.escape(text)}</span></div>')


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        words = sum(len(c['text'].split()) for c in sc['lines'])
        sc['dur'] = sc['seconds'] or round(min(15, max(3, 1.6 + words * 0.42 + (2.4 if sc['broll'] else 0))), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4444)
    js, bgs, groups, bcss = [], [], [], ''
    A = js.append
    start = 0.0
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        end = start + sc['dur']
        last = si == ns - 1
        sd = 1 if si % 2 == 0 else -1
        bg = sc['bg']
        side = mix(bg, '#000000', .5)
        ray = mix(bg, '#ffffff', .14) if lum(bg) < .6 else mix(bg, '#ffffff', .3)
        clip = '' if si == 0 else 'clip-path:circle(0% at 50% 50%);'
        bgs.append(f'<div class="bgw" id="bg{si}" style="background:{bg};{clip}"><div class="rays" id="ry{si}" style="background:repeating-conic-gradient({ray} 0deg 9deg,{bg} 9deg 22.5deg)"></div></div>')
        rper = 30
        A(f'tl.fromTo("#ry{si}",{{rotation:0}},{{rotation:{sd * 360 * (sc["dur"] + 1) / rper:.1f},duration:{sc["dur"] + 1:.2f},ease:"none",immediateRender:false}},{max(0, start - .4):.2f});')
        if si > 0:
            A(f'tl.fromTo("#bg{si}",{{clipPath:"circle(0% at 50% 50%)"}},{{clipPath:"circle(80% at 50% 50%)",duration:.6,ease:"power3.inOut",immediateRender:false}},{start - .25:.2f});')
        # lines -> rows -> positioned words
        br = sc['broll']
        fits = [fit_line(c, 110) if br else fit_line(c) for c in sc['lines']]
        hgt = lambda f: sum(len(r) * px * .98 for px, r in f) + sum(px * .14 for px, _ in f[1:])
        k_ = min(1, (300 if br else MAXH) / hgt(fits))
        if k_ < 1:
            fits = [(max(PMIN, int(px * k_)), rows) for px, rows in fits]
        bh = hgt(fits)
        y = 60 if br else (1080 - bh) / 2 + 10
        by = y + bh + 40
        wds, wjs = [], []
        for li, ((px, rows), c) in enumerate(zip(fits, sc['lines'])):
            if li: y += px * .14
            for row in rows:
                x = 540 - row_w(row, px) / 2
                for w_, h in row:
                    wid = f'w{si}_{len(wds)}'
                    face = c['hlc'] if h else c['face']
                    wds.append(f'<div class="slot" style="left:{x:.0f}px;top:{y:.0f}px;font-size:{px}px;line-height:{px}px">'
                               + word_html(wid, w_, px, face, side) + '</div>')
                    wjs.append((wid, x + width(w_, px) / 2 - 540, y + px / 2 - 540))
                    x += width(w_, px) + width(' ', px)
                y += px * .98
        # floating shapes (few, seeded)
        shp = []
        for k in range(4):
            sz = int(60 + rnd() * 70)
            left = k % 2 == 0
            x = (40 + rnd() * 160) if left else (880 - rnd() * 160)
            yy = 60 + rnd() * 180 if k < 2 else 820 + rnd() * 160
            z = int(-500 + rnd() * 300)
            col = sc['lines'][0]['face'] if k % 2 else sc['lines'][0]['hlc']
            shp.append(f'<div class="shp" id="f{si}_{k}" style="left:{x:.0f}px;top:{yy:.0f}px;width:{sz}px;height:{sz}px;color:{col};transform:translateZ({z}px) scale(0)">'
                       f'<svg viewBox="0 0 100 100" width="100%" height="100%">{SHAPES[(k + si) % 4]}</svg></div>')
            t0 = start + .3 + k * .1
            A(f'tl.fromTo("#f{si}_{k}",{{scale:0,rotation:-90}},{{scale:1,rotation:0,duration:.6,ease:"back.out(2)",immediateRender:false}},{t0:.2f});')
            per = 2 + rnd() * 1.5
            rep = int((end - t0) / per) + 1
            A(f'tl.fromTo("#f{si}_{k} svg",{{y:0,rotation:0}},{{y:{-30 - rnd() * 30:.0f},rotation:{(rnd() - .5) * 80:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{t0 + .6:.2f});')
            if not last:
                A(f'tl.fromTo("#f{si}_{k}",{{scale:1}},{{scale:0,duration:.3,ease:"power2.in",immediateRender:false}},{end - .4:.2f});')
        groups.append(f'<div class="grp" id="g{si}">' + ''.join(shp) + f'<div class="blk" id="k{si}">' + ''.join(wds) + '</div></div>')
        if br:   # flat poster panel under the words; the cutaway itself stays 2D
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 24, 900, 1030 - by - 48))
            groups.append(f'<div class="brc" id="bc{si}" style="top:{by:.0f}px;height:{1030 - by:.0f}px">{bh_}</div>')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:120,rotation:{-3 * sd}}},{{opacity:1,y:0,rotation:{-1 * sd},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{start + .1:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#bc{si}",{{opacity:1,scale:1}},{{opacity:0,scale:.7,duration:.35,ease:"power2.in",immediateRender:false}},{end - .45:.2f});')

        # ---- word entrances
        kind = ENTRIES[si % len(ENTRIES)]
        nw = len(wjs)
        t_in = start + (0.35 if si == 0 else 0.25)
        stg = max(0.05, min(0.14, (sc['dur'] * .35) / max(1, nw)))
        for k, (wid, dx, dy) in enumerate(wjs):
            t0 = t_in + k * stg
            if kind == 'spin':
                frm = f'x:{sd * 420 + dx * .3:.0f},z:-900,rotationY:{-sd * 110},rotationX:0,y:0,scale:1'
                ease = 'back.out(1.3)'
            elif kind == 'drop':
                frm = f'x:0,z:-200,rotationY:0,rotationX:130,y:-760,scale:1'
                ease = 'back.out(1.8)'
            elif kind == 'hinge':
                frm = f'x:0,z:-300,rotationY:{sd * 20},rotationX:-100,y:260,scale:1'
                ease = 'back.out(1.5)'
            else:
                frm = f'x:{dx * .6:.0f},z:650,rotationY:{-sd * 35},rotationX:20,y:{dy * .6:.0f},scale:1'
                ease = 'power3.out'
            A(f'tl.fromTo("#{wid}",{{{frm}}},{{x:0,z:0,rotationY:0,rotationX:0,y:0,scale:1,duration:.8,ease:"{ease}",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#{wid} .ly",{{opacity:0}},{{opacity:1,duration:.18,immediateRender:false}},{t0:.2f});')
        # sway so the thickness shows, plus a slow push in
        t_s = t_in + 0.4
        per = 2.3
        rep = int((end - t_s) / per) + 1
        A(f'tl.fromTo("#k{si}",{{rotationY:{-15 * sd},rotationX:9}},{{rotationY:{15 * sd},rotationX:-3,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{t_s:.2f});')
        A(f'tl.fromTo("#g{si}",{{z:-40}},{{z:60,duration:{end - start:.2f},ease:"none",immediateRender:false}},{start:.2f});')
        if not last:
            A(f'tl.fromTo("#k{si}",{{x:0,z:0,scale:1}},{{x:{-sd * 380},z:-1300,scale:.6,duration:.6,ease:"power3.in",immediateRender:false}},{end - .45:.2f});')
            A(f'tl.fromTo("#k{si} .ly",{{opacity:1}},{{opacity:0,duration:.25,immediateRender:false}},{end - .2:.2f});')
        start = end

    if bcss: bcss += '.brc{position:absolute;left:60px;width:960px;border-radius:36px;background:#16122b;box-shadow:14px 14px 0 rgba(0,0,0,.35)}\n'
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{BGS}', '\n'.join(bgs)).replace('{GROUPS}', '\n'.join(groups))
            .replace('{JS}', '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Black&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#111;font-family:"Archivo Black",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;perspective:1100px;perspective-origin:50% 46%}
.bgw{position:absolute;inset:0;overflow:hidden}
.rays{position:absolute;left:-360px;top:-360px;width:1800px;height:1800px;opacity:.55}
#vig{position:absolute;inset:0;background:radial-gradient(ellipse 75% 75% at 50% 50%,transparent 55%,rgba(0,0,0,.32) 100%)}
.grp,.blk,.slot,.wd{position:absolute;transform-style:preserve-3d}
.grp,.blk{left:0;top:0;width:1080px;height:1080px}
.slot{white-space:nowrap}
.wd{left:0;top:0}
.ly{position:absolute;left:0;top:0;opacity:0;display:block}
.shp{position:absolute}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
{BGS}
<div id="vig"></div>
{GROUPS}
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
    ap = argparse.ArgumentParser(description='Style 44 3D Teks Tebal (thick 3D headline text) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm44.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
