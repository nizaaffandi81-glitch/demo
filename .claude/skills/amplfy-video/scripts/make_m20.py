#!/usr/bin/env python3
"""Style 20: doodle notebook motion graphic (no footage, silent), 1:1 1080x1080. Made for study notes.
A cream ruled notebook page (blue rules, red margin, punched holes). A pencil writes each line in Patrick Hand
right on the rules, highlighter swipes appear over key words, and little pen doodles draw themselves stroke by
stroke. An optional red heading sits at the top of the page. At the end of a scene the page is turned away.

Usage: python3 scripts/make_m20.py --content content.json [--out engine/m20.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m20.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                        required
  seconds  scene length, 2-15                                                     optional; default from text
  heading  short title written in red pen at the top and underlined twice,        optional
           e.g. "Nota Ekonomi", "Bab 3: Sebab"
  doodle   a pen doodle that draws itself: star | arrow | heart | bulb | check | exclaim
           (top-right corner), or underline | circle (around the last line)      optional
  broll    an animated cutaway sketched in pen on the ruled page; the lines become a short title on the top rules:  optional
           First element ~0.35 s in, the rest land by ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words                                                      required
  color            ink colour: blue | black | red | green | purple | pencil | "#rrggbb"   default blue
  highlight        a word/phrase inside text, swiped with a highlighter pen       optional
  highlight_color  highlighter colour: yellow | pink | green | orange | blue | "#rrggbb"  default yellow
Example:
  {"scenes": [
    {"lines": ["Kenapa petrol", {"text": "naik harga?", "highlight": "naik"}], "heading": "Nota Ekonomi", "doodle": "bulb"},
    {"lines": ["1. Minyak dunia mahal", "2. Ringgit lemah"], "doodle": "underline"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line and snaps to the ruled
lines so it stays on the page; below the minimum size a line is cut with "…". Malay by default; any Latin script.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK = {'blue': '#1f3c94', 'black': '#23232b', 'red': '#d0312d', 'green': '#1d7a46', 'purple': '#6a2ea0', 'pencil': '#5d6068'}
MARK = {'yellow': '#ffe94a', 'pink': '#ff8dc2', 'green': '#8ff07f', 'orange': '#ffb35c', 'blue': '#8fd8ff'}
DOODLES = ('star', 'arrow', 'heart', 'bulb', 'check', 'exclaim', 'underline', 'circle')
RED = INK['red']

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'patrick': '23 25 30 46 51 64 53 16 33 36 40 48 20 40 21 42 45 36 47 45 38 42 40 50 43 37 23 23 40 57 40 37 55 49 51 55 48 44 38 48 47 24 37 52 37 60 53 56 48 66 45 46 47 55 56 62 60 44 51 30 42 30 37 57 22 39 41 39 39 40 36 45 42 22 24 42 27 68 45 40 43 46 39 39 34 40 40 46 45 42 43 34 18 33 53'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
LEFT, TEXT_W = 178, 830           # text starts right of the red margin
RULE, LINE0, SLOTS = 54, 161, 16  # rule spacing, y of the first rule, writing slots below it


# b-roll look (scripts/broll_lib.py): Patrick Hand, blue/red pen outline icons on cream paper, rule-blue track, no bounce
THEME = dict(font='"Patrick Hand",cursive', ink=INK['blue'], accent=RED, accent2='#3f8fd8', warm='#ff9a3c', gold='#f5c400', ok=INK['green'],
             card='#fffdf6', card_line=INK['blue'], line='#a9cbe8', muted=INK['blue'], paper='#fffdf6', paper_dot='#cfe1f2',
             paper_line=INK['blue'], wave='#a9cbe8', shadow='3px 4px 0 rgba(31,60,148,.18)', drop='drop-shadow(2px 3px 0 rgba(31,60,148,.2))',
             icon_mode='outline', radius=.1, stroke=.9, ease_in='power2.out', label_weight=400, year_weight=400, tracking='0',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W['patrick'].get(c, 45) for c in text) * px / 100 * 1.03


def fit(text, maxw, best, minimum):
    px = min(best, int(maxw / max(width(text, 1), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where, table):
    if v is None: return None
    v = str(v).strip().lower()
    if v in table: return table[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: colour '{v}' must be one of {', '.join(table)} or a hex like #1f3c94")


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw, INK) or INK['blue'],
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), f'{lw} highlight_color', MARK) or MARK['yellow']})
        heading = sc.get('heading')
        if heading is not None and (not isinstance(heading, str) or not heading.strip()): die(f'{w}: "heading" must be a short non-empty string like "Nota Ekonomi"')
        doodle = sc.get('doodle')
        if doodle is not None:
            doodle = str(doodle).strip().lower()
            if doodle not in DOODLES: die(f'{w}: "doodle" must be one of {", ".join(DOODLES)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'heading': ' '.join(heading.split()) if heading else None, 'doodle': doodle, 'broll': broll})
    return out


# corner doodles: list of (svg path, reveal direction) strokes in a 170x140 box, drawn one after another
def corner_strokes(kind):
    if kind == 'star':
        return [('M85 12L104 56L150 58L114 86L127 130L85 104L44 130L57 86L20 58L66 56Z', 'down'),
                ('M30 26L40 36M146 22L136 34M150 112L138 104', 'right')]
    if kind == 'arrow':
        return [('M14 36C50 20 96 30 118 88', 'right'), ('M92 82L120 96L132 64', 'down')]
    if kind == 'heart':
        return [('M85 126C40 96 20 72 22 48C24 26 44 16 60 18C74 20 82 30 85 42C88 30 96 20 110 18C128 16 148 28 148 50C148 74 128 98 85 126Z', 'down'),
                ('M38 44C40 34 48 30 56 30', 'right')]
    if kind == 'bulb':
        return [('M66 96C66 82 42 72 42 48C42 26 62 12 85 12C108 12 128 26 128 48C128 72 104 82 104 96Z', 'down'),
                ('M68 106H102M72 118H98M80 130H90', 'down'), ('M22 30L34 38M18 62H32M148 30L136 38M152 62H138', 'right')]
    if kind == 'check':
        return [('M30 74L66 112L144 24', 'right'), ('M20 132C60 126 110 128 150 124', 'right')]
    return [('M85 14C80 44 82 70 85 96', 'down'), ('M85 120C83 122 83 126 85 128C87 126 87 122 85 120Z', 'down'),
            ('M40 30L52 48M130 30L118 48', 'right')]   # exclaim


def stroke_svg(d, ink, sw=6):
    return (f'<svg width="170" height="140" viewBox="0 0 170 140" style="position:absolute;left:0;top:0;overflow:visible">'
            f'<path d="{d}" fill="none" stroke="{ink}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def squiggle(w, y, seed):
    """Hand-drawn wavy underline path of width w."""
    pts, x, k = [f'M0 {y}'], 0, 0
    while x < w:
        x2 = min(w, x + 46)
        pts.append(f'Q{(x + x2) / 2:.0f} {y + (5 if k % 2 else -5) + (seed % 3) - 1} {x2:.0f} {y + (1 if k % 3 else 0)}')
        x, k = x2, k + 1
    return ' '.join(pts)


def line_html(l, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0: inner = html.escape(t)
    else:
        inner = (html.escape(t[:k]) + f'<span class="hl"><i class="mk" id="{lid}m" style="background:{l["hlc"]}"></i>'
                 + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):]))
    return inner


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (len(sc['heading']) if sc['heading'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.6, 1.8 + chars / 11 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        under = sc['doodle'] in ('underline', 'circle')
        # size snaps to the rules: each line takes k ruled slots
        fitpx = min(fit(l['text'], TEXT_W, 210, 40)[1] for l in lines)
        slots = min(SLOTS, max(5, n + 1 + (1 if under else 0))) if sc['broll'] else SLOTS   # b-roll: title on the top rules only
        kmax = max(1, min(2 if sc['broll'] else 4, (slots - 1 - (1 if under else 0)) // n))
        k = min(kmax, max(1, math.ceil(fitpx / (RULE * .95))))
        px = max(40, min(fitpx, int(k * RULE * .95)))
        L0 = (slots - n * k - (1 if under else 0)) // 2
        rows, segs = '', []          # segs: (kind, id, x0, x1, baseline y, write seconds)
        for j, l in enumerate(lines):
            l['text'] = fit(l['text'], TEXT_W, px, px)[0]
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
            base = LINE0 + RULE * (L0 + k * (j + 1))
            tw = min(TEXT_W, width(l['text'], px))
            rows += (f'<div class="row" id="{p}t{j}" style="top:{base - px * 1.25:.0f}px;height:{px * 1.6:.0f}px;font-size:{px}px;color:{l["color"]}">'
                     f'<span style="top:{px * .02:.0f}px">{line_html(l, f"{p}t{j}")}</span></div>')
            segs.append(('line', f'{p}t{j}', LEFT, LEFT + tw, base - px * .25, min(1.6, max(.5, len(l['text']) * .05)), bool(l['hl'])))
        head = ''
        if sc['heading']:
            ht, hpx = fit(sc['heading'], 600, 70, 34)
            hw = width(ht, hpx)
            head = (f'<div class="row head" id="{p}h" style="top:{140 - hpx * 1.25:.0f}px;height:{hpx * 1.6:.0f}px;font-size:{hpx}px"><span>{html.escape(ht)}</span></div>'
                    f'<svg class="hu" id="{p}u" width="{hw + 30:.0f}" height="30" style="left:{LEFT - 10}px;top:136px"><path d="{squiggle(hw + 20, 8, si)}" stroke="{RED}" stroke-width="4" fill="none" stroke-linecap="round"/>'
                    f'<path d="M6 20C{hw * .4:.0f} 16 {hw * .7:.0f} 22 {hw + 14:.0f} 17" stroke="{RED}" stroke-width="3.5" fill="none" stroke-linecap="round"/></svg>')
            segs.insert(0, ('head', f'{p}h', LEFT, LEFT + hw, 140 - hpx * .25, min(1.3, max(.5, len(ht) * .05)), False))
        dood = ''
        if sc['doodle'] in ('underline', 'circle'):
            last = lines[-1]
            base = LINE0 + RULE * (L0 + k * n)
            tw = min(TEXT_W, width(last['text'], px))
            if sc['doodle'] == 'underline':
                dood = (f'<div class="dd" id="{p}d0" style="left:{LEFT - 8}px;top:{base + 4}px;width:{tw + 30:.0f}px;height:40px"><svg width="{tw + 30:.0f}" height="40" style="overflow:visible">'
                        f'<path d="{squiggle(tw + 16, 14, si + 1)}" stroke="{RED}" stroke-width="5" fill="none" stroke-linecap="round"/></svg></div>')
            else:
                cw, ch = tw + 70, px * 1.35
                cx, cy = LEFT + tw / 2, base - px * .38
                dood = (f'<div class="dd" id="{p}d0" style="left:{cx - cw / 2 - 10:.0f}px;top:{cy - ch / 2 - 10:.0f}px;width:{cw + 20:.0f}px;height:{ch + 20:.0f}px">'
                        f'<svg width="{cw + 20:.0f}" height="{ch + 20:.0f}" style="overflow:visible"><path d="M{cw * .55 + 10:.0f} 12C{cw * .95:.0f} 8 {cw + 14:.0f} {ch * .3:.0f} {cw + 8:.0f} {ch * .62:.0f}'
                        f'C{cw:.0f} {ch + 8:.0f} {cw * .3:.0f} {ch + 14:.0f} 14 {ch * .7:.0f}C2 {ch * .3:.0f} {cw * .25:.0f} 6 {cw * .62:.0f} 18" stroke="{RED}" stroke-width="5" fill="none" stroke-linecap="round"/></svg></div>')
            dstrokes = [(f'{p}d0', 'right')]
        elif sc['doodle']:
            dstrokes = []
            for q, (dpath, way) in enumerate(corner_strokes(sc['doodle'])):
                dood += f'<div class="dd corner" id="{p}d{q}">{stroke_svg(dpath, RED)}</div>'
                dstrokes.append((f'{p}d{q}', way))
        else:
            dstrokes = []
        bh = ''
        if sc['broll']:     # cutaway on the rules below the title, right of the margin
            by0 = LINE0 + RULE * slots + 20
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (LEFT, by0, TEXT_W, 1010 - by0))
            js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="sheet" id="{p}sh">'
                 f'<div class="paper">{HOLES}</div>{head}{rows}{dood}{bh}<div class="pen" id="{p}pen">{PENCIL}</div></div></div>\n')

        # timing: write each segment in order, compressed if the scene is short
        need = sum(sg[5] + .25 + (.35 if sg[6] else 0) for sg in segs) + (.6 if sc['heading'] else 0) + .45 * len(dstrokes) + .5
        q = min(1.0, (d - .8) / need)
        t = s + .3 * q
        js += f'tl.fromTo("#{p}pen",{{x:1150,y:900,opacity:1}},{{x:{segs[0][2]:.0f},y:{segs[0][4]:.0f},duration:{.3 * q:.2f},ease:"power2.out",immediateRender:false}},{s:.2f});\n'
        for kind, sid, x0, x1, by, wsec, has_hl in segs:
            ws = wsec * q
            js += f'tl.fromTo("#{sid}",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:{ws:.2f},ease:"none",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}pen",{{x:{x0:.0f},y:{by:.0f}}},{{x:{x1:.0f},y:{by:.0f},duration:{ws:.2f},ease:"none",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}pen svg",{{y:0}},{{y:-8,duration:{max(.06, ws / max(2, int(ws / .12))):.2f},ease:"sine.inOut",yoyo:true,repeat:{max(1, int(ws / .12)) - 1},immediateRender:false}},{t:.2f});\n'
            t += ws
            if kind == 'head':
                js += f'tl.fromTo("#{p}u",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:{.5 * q:.2f},ease:"power1.inOut",immediateRender:false}},{t + .05:.2f});\n'
                t += .6 * q
            if has_hl:
                js += f'tl.fromTo("#{sid}m",{{scaleX:0}},{{scaleX:1,duration:{.35 * q:.2f},ease:"power2.out",immediateRender:false}},{t + .05:.2f});\n'
                t += .35 * q
            t += .25 * q
        for did, way in dstrokes:
            clip0 = 'inset(0% 100% 0% 0%)' if way == 'right' else 'inset(0% 0% 100% 0%)'
            js += f'tl.fromTo("#{did}",{{clipPath:"{clip0}"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:{.42 * q:.2f},ease:"power1.inOut",immediateRender:false}},{t:.2f});\n'
            t += .45 * q
        if dstrokes and sc['doodle'] not in ('underline', 'circle'):
            js += f'tl.to("#{p}pen",{{x:940,y:120,duration:{.3 * q:.2f},ease:"power2.inOut"}},{t - .45 * q * len(dstrokes) - .3 * q:.2f});\n'
        js += f'tl.to("#{p}pen",{{x:1180,y:1100,duration:.5,ease:"power2.in"}},{min(t + .1, s + d - .7):.2f});\n'
        if si < N - 1:   # turn the page away
            js += f'tl.to("#{p}sh",{{x:-1250,y:-60,rotate:-9,duration:.6,ease:"power2.in"}},{s + d - .62:.2f});\n'
        start += d

    sets = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js))
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + js, bcss=bcss)


HOLES = '<div class="hole" style="top:280px"></div><div class="hole" style="top:520px"></div><div class="hole" style="top:760px"></div>'
PENCIL = ('<svg width="70" height="230" viewBox="0 0 70 230" style="position:absolute;left:-6px;top:-226px;transform-origin:6px 226px;transform:rotate(28deg)">'
          '<path d="M6 226L0 196L12 196Z" fill="#33302b"/><path d="M0 196L12 196L20 160L-8 160Z" fill="#f2c99a" transform="translate(6 0)"/>'
          '<rect x="-2" y="20" width="28" height="142" rx="2" fill="#f6b928"/><rect x="-2" y="20" width="9" height="142" fill="#ffd25e"/>'
          '<rect x="17" y="20" width="9" height="142" fill="#d99a12"/><rect x="-2" y="2" width="28" height="22" fill="#b9bcc4"/>'
          '<rect x="-2" y="-18" width="28" height="22" rx="6" fill="#ef8f9a"/></svg>')

PAPER = ('background:'
         'linear-gradient(90deg,rgba(0,0,0,0) 139px,#e67b7b 139px,#e67b7b 141px,rgba(0,0,0,0) 141px,rgba(0,0,0,0) 145px,#f2a3a3 145px,#f2a3a3 146px,rgba(0,0,0,0) 146px),'
         'repeating-linear-gradient(180deg,rgba(0,0,0,0) 0 52px,#a9cbe8 52px 54px) 0 108px/100% 918px no-repeat,'
         'linear-gradient(180deg,#fffdf6,#fbf6e6)')
PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#6b4f3a}}
#desk{{position:absolute;inset:0;background:linear-gradient(135deg,#7a5a40,#5b4130)}}
.paper{{position:absolute;inset:0;PAPERCSS}}
.hole{{position:absolute;left:44px;width:40px;height:40px;border-radius:50%;background:#6b4f3a;box-shadow:inset 0 4px 6px rgba(0,0,0,.45),0 1px 0 rgba(255,255,255,.6)}}
.sheet{{position:absolute;inset:0;transform-origin:0 0;box-shadow:0 0 0 rgba(0,0,0,0),6px 8px 30px rgba(0,0,0,.35)}}
.scene{{position:absolute;inset:0}}
.row{{position:absolute;left:{left}px;width:{tw}px;font-family:"Patrick Hand",cursive;white-space:nowrap;line-height:1}}
.row span{{position:relative;display:inline-block;line-height:1.25}}
.row.head{{color:#d0312d;width:640px}}
.hl{{position:relative;display:inline-block;z-index:0}}
.mk{{position:absolute;left:-.08em;right:-.1em;top:.28em;bottom:.12em;z-index:-1;opacity:.72;border-radius:.12em .3em .14em .28em;transform:rotate(-1.2deg);transform-origin:0 50%}}
.hu{{position:absolute;overflow:visible}}
.dd{{position:absolute}} .dd.corner{{left:872px;top:8px;width:170px;height:140px}}
.pen{{position:absolute;left:0;top:0;width:1px;height:1px;filter:drop-shadow(8px 10px 6px rgba(0,0,0,.25))}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="desk"></div><div class="paper"><div class="hole" style="top:280px"></div><div class="hole" style="top:520px"></div><div class="hole" style="top:760px"></div></div>
{body}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('PAPERCSS', PAPER).replace('{left}', str(LEFT)).replace('{tw}', str(TEXT_W + 40))


def main():
    ap = argparse.ArgumentParser(description='Style 20 doodle notebook motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm20.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
