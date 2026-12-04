#!/usr/bin/env python3
"""Motion-graphic video (no footage, no speaker, silent), 1:1 1080x1080, styles 08 and 23 mixed scene by scene.
  08 = loud kinetic typography: black + yellow bars, Anton, each line slams in with a flash and a shake.
  23 = calm cinematic quote: dark, film grain, letterbox, Cormorant Garamond italic, lines fade in slowly.

Usage: python3 scripts/make_motion.py --content content.json [--out engine/m<NN>.html]
Default --out is engine/m<styles>.html (e.g. engine/m08.html, engine/m08-23.html). Render from engine/ with
  npx --yes hyperframes@0.9.56 render -c <file>.html --start 0 --end <total> -o <out>.mp4   (total is printed).

content.json (written by an AI from a TOPIC). Either a list of scenes, or {"scenes": [...]}. Each scene:
  style    "08" or "23"                                      required
  lines    list of lines, 1-6 for "08", 1-5 for "23"          required
  seconds  scene length (2-15)                                optional; default from the amount of text (reading speed)
A "08" line is a string (white) or an object:
  text             the words (shown UPPERCASE); short is best, 1-3 words per line       required
  color            white | yellow | red | green | orange | blue | pink | grey | "#rrggbb"  default white
  size             small | medium | big | huge (or pixels 60-400)                        default from line count
  highlight        one word/phrase inside text drawn in another colour (e.g. "TIADA")    optional
  highlight_color  colour for highlight                                                  default red
A "23" line is a plain string (a sentence piece, normal case), e.g. "Ada rasa".
Any scene (either style) may also carry
  broll    an animated cutaway in that style's look (08: hard black/yellow blocks that slam in; 23: thin gold
           hairlines that fade in slowly). The lines become a compact title above it and the scene gets +2.4 s.
             {"type":"icons",    "items":[{"icon":"ship","label":"Kapal"}, ...], "link":"arrow"|"plus"|"none"}   2-4 items
             {"type":"timeline", "points":[{"year":"1602","label":"VOC"}, ...]}                                 2-5 points
             {"type":"route",    "points":[{"label":"Belanda"},{"label":"Melaka","year":"1641"}, ...], "ship":true}  2-5
           label required, year optional; icon names and limits as in scripts/broll_lib.py.
Example:
  [{"style":"08","lines":[{"text":"KALAU","color":"white"},{"text":"DURIAN","color":"yellow","size":"huge"}]},
   {"style":"23","lines":["Ada rasa","yang tak perlu diterjemah."]}]
Rules: total length (sum of scenes) has no limit. Sizes shrink with text length so nothing leaves the 1080 frame;
below the minimum size the text is cut with "…" (08: about 30 characters per line, 23: about 50).
All-08 videos get a yellow progress bar along the bottom; mixed videos keep static yellow bars on 08 scenes.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#fff', 'yellow': '#ffd400', 'red': '#ff3b30', 'green': '#35e08a', 'orange': '#ff8a00',
          'blue': '#3aa0ff', 'pink': '#ff4fa3', 'grey': '#9a9a9a', 'gray': '#9a9a9a', 'black': '#0a0a0a'}
SIZES = {'small': 130, 'medium': 170, 'big': 230, 'huge': 290}
AUTO_08 = {1: 300, 2: 240, 3: 200, 4: 150, 5: 130, 6: 110}   # default size by number of lines
MIN_08, MIN_23, MAX_23 = 70, 40, 70
STAGE_08 = 960   # usable height between the yellow bars (with margin)
TITLE_08, TITLE_23, MAXB_08, MAXB_23 = 250, 260, 120, 44   # compact title height / max line size when a scene has broll
THEMES = {
    '08': dict(font='"Anton",sans-serif', ink='#ffffff', accent='#ffd400', accent2='#fff1a6', warm='#ff8a00', gold='#ffd400',
               ok='#ffd400', card='#0a0a0a', card_line='#ffd400', line='#3a3a3a', muted='#ffd400', paper='#141414',
               paper_dot='#2a2a2a', paper_line='#ffd400', wave='#ffd400', shadow='10px 10px 0 #ffd400', drop='none',
               radius=0, stroke=1.8, ease_in='power4.out', label_weight=400, year_weight=400, tracking='.03em'),
    '23': dict(font='"Cormorant Garamond",serif', ink='#efe6d2', accent='#c9a45c', accent2='#e8d3a0', warm='#a8875a',
               gold='#c9a45c', ok='#d8c49a', card='#14100b', card_line='#7a6338', line='#3a3022', muted='#8a7650',
               paper='#0f0c08', paper_dot='#1f1a12', paper_line='#5a4a2c', wave='#6e5a36', shadow='none', drop='none',
               radius=.06, stroke=.45, ease_in='power1.out', label_weight=500, year_weight=700, tracking='.04em',
               icon_mode='outline'),
}


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ffd400")


def fit(text, factor, minimum):
    """Largest size that keeps text inside 1080 (size*len <= factor); cut with … if it would go below minimum."""
    maxlen = factor // minimum
    if len(text) > maxlen: text = text[:maxlen - 1].rstrip() + '…'
    return text, int(factor / max(len(text), 1))


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die("content must be a list of scenes (or {\"scenes\": [...]}) with at least one scene")
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "style" and "lines"')
        st = str(sc.get('style', '')).strip()
        if st in ('8', '08.0'): st = '08'
        if st not in ('08', '23'): die(f'{w}: "style" must be "08" or "23"')
        lines = sc.get('lines')
        cap = 6 if st == '08' else 5
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not lines or len(lines) > cap: die(f'{w}: "lines" must be a list of 1-{cap} lines for style {st}')
        secs = sc.get('seconds')
        if secs is not None and (not isinstance(secs, (int, float)) or not 2 <= secs <= 15): die(f'{w}: "seconds" must be a number from 2 to 15')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if st == '23':
                if not isinstance(ln, str) or not ln.strip(): die(f'{lw}: style 23 lines are plain non-empty strings')
                items.append({'text': ln.strip()})
                continue
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs "text"')
            sz = ln.get('size')
            if sz is not None:
                if isinstance(sz, str) and sz.lower() in SIZES: sz = SIZES[sz.lower()]
                elif not (isinstance(sz, (int, float)) and 60 <= sz <= 400): die(f'{lw}: "size" must be small/medium/big/huge or 60-400')
            items.append({'text': ' '.join(str(ln['text']).split()).upper(), 'color': color(ln.get('color'), lw) or '#fff', 'size': sz,
                          'hl': str(ln['highlight']).upper().strip() if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or '#ff3b30'})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'style': st, 'lines': items, 'seconds': secs, 'broll': broll})
    return out


def plan_08(sc):
    n = len(sc['lines'])
    for ln in sc['lines']:
        ln['text'], wmax = fit(ln['text'], 2150, MIN_08)
        ln['px'] = max(MIN_08, min(int(ln['size'] or AUTO_08[n]), wmax))
        if sc['broll']: ln['px'] = min(ln['px'], MAXB_08)
    stage = TITLE_08 if sc['broll'] else STAGE_08
    tot = sum(l['px'] * 1.02 for l in sc['lines']) + 10 * (n - 1)
    if tot > stage:  # too tall: shrink every line together
        k = stage / tot
        for l in sc['lines']: l['px'] = int(l['px'] * k)
    # line i slams in after the previous one is read: 0.5 s + a little per character
    steps = [min(1.0, max(0.5, 0.06 * len(l['text']))) for l in sc['lines']]
    t = 0.0
    for l, s in zip(sc['lines'], steps):
        l['at'] = t; t += s
    auto = sc['lines'][-1]['at'] + max(1.6, 0.08 * len(sc['lines'][-1]['text']))
    if sc['broll']: auto += 2.4
    d = sc['seconds'] or round(max(2.2, auto), 1)
    if sc['lines'][-1]['at'] > d - 1.0:  # explicit seconds too short: squeeze the delays
        k = (d - 1.0) / sc['lines'][-1]['at']
        for l in sc['lines']: l['at'] *= k
    sc['dur'] = d


def plan_23(sc):
    n = len(sc['lines'])
    for ln in sc['lines']:
        ln['text'], wmax = fit(ln['text'], 2000, MIN_23)
        ln['px'] = min(MAXB_23 if sc['broll'] else MAX_23, wmax)
    if sc['broll']:
        tot = sum(l['px'] * 1.25 for l in sc['lines']) + 12 * (n - 1)
        if tot > TITLE_23:
            for l in sc['lines']: l['px'] = int(l['px'] * TITLE_23 / tot)
    # each next line waits for the previous one to be read (~15 chars/s), at least 1.4 s
    steps = [min(2.6, max(1.4, len(l['text']) / 15)) for l in sc['lines'][:-1]]
    hold = max(1.8, len(sc['lines'][-1]['text']) / 15)
    auto = 0.2 + sum(steps) + 1.0 + hold + 0.4
    if sc['broll']: auto += 2.4
    d = sc['seconds'] or round(max(4.0, auto), 1)
    room = d - 0.2 - 1.0 - 1.2 - 0.4   # last line needs its fade (1.0) + 1.2 s on screen + fade-out (0.4)
    if steps and sum(steps) > room:
        k = max(room, 0.6 * len(steps)) / sum(steps)
        steps = [s * k for s in steps]
    t = 0.2
    for l, s in zip(sc['lines'], steps + [0]):
        l['at'] = t; t += s
    sc['dur'] = d


GRAIN = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='200' height='200'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='200' height='200' filter='url(%23n)' opacity='.9'/></svg>\")"


def build(scenes):
    pure = all(s['style'] == '08' for s in scenes)
    for s in scenes: (plan_08 if s['style'] == '08' else plan_23)(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body = js = ''; start = 0.0; bcss = {}
    gap08 = 6 if pure else 10
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        lh = bh = sty = ''
        if sc['broll']:  # compact title at the top, cutaway in the box below it (clear of bars/letterbox)
            if sc['style'] == '08':
                y0, bot, th = 50, 1030, sum(l['px'] * 1.02 for l in sc['lines']) + gap08 * (len(sc['lines']) - 1)
                sty = f' style="justify-content:flex-start;padding-top:{y0}px"'
            else:
                y0, bot, th = 185, 915, sum(l['px'] * 1.25 for l in sc['lines']) + 12 * (len(sc['lines']) - 1)
                sty = f' style="justify-content:flex-start;padding-top:{y0}px;gap:12px"'
            by = round(y0 + th + 30)
            bh, bcss[sc['style']], bj = render_broll(sc['broll'], si, s, d, THEMES[sc['style']], (90, by, 900, bot - by))
            js += bj
        if sc['style'] == '08':
            for li, l in enumerate(sc['lines']):
                t = html.escape(l['text'])
                if l['hl'] and l['hl'] in l['text']:
                    a, b = l['text'].split(l['hl'], 1)
                    inner = (f'<span style="color:{l["color"]}">{html.escape(a)}</span>' if a else '') + \
                            f'<span style="color:{l["hlc"]}">{html.escape(l["hl"])}</span>' + \
                            (f'<span style="color:{l["color"]}">{html.escape(b)}</span>' if b else '')
                    lh += f'<div class="a ln" id="l{si}_{li}" style="font-size:{l["px"]}px">{inner}</div>'
                else:
                    lh += f'<div class="a ln" id="l{si}_{li}" style="font-size:{l["px"]}px;color:{l["color"]}">{t}</div>'
                at = s + l['at']
                js += f'tl.fromTo("#l{si}_{li}",{{scale:2.8,opacity:0}},{{scale:1,opacity:1,duration:.16,ease:"power4.out"}},{at:.2f});'
                js += f'tl.fromTo("#flash",{{opacity:.3}},{{opacity:0,duration:.14}},{at:.2f});tl.fromTo("#stage",{{x:-9}},{{x:0,duration:.18,ease:"elastic.out(1,.3)"}},{at+.04:.2f});\n'
            bars = '' if pure else '<i class="yb t"></i><i class="yb b"></i>'
            body += f'<div class="clip scene s08" id="s{si}"{sty} data-start="{s}" data-duration="{d}" data-track-index="1">{bars}{lh}{bh}</div>\n'
        else:
            for li, l in enumerate(sc['lines']):
                lh += f'<div class="b ln" id="l{si}_{li}" style="font-size:{l["px"]}px">{html.escape(l["text"])}</div>'
                js += f'tl.fromTo("#l{si}_{li}",{{opacity:0,y:14}},{{opacity:1,y:0,duration:1.0,ease:"power1.out"}},{s + l["at"]:.2f});\n'
            fo = f',#s{si} .br' if bh else ''
            js += f'tl.fromTo("#s{si} .bar",{{height:0}},{{height:150,duration:.7,ease:"power2.out"}},{s:.2f});tl.to("#s{si} .ln{fo}",{{opacity:0,duration:.35}},{s + d - .4:.2f});\n'
            body += f'<div class="clip scene s23" id="s{si}"{sty} data-start="{s}" data-duration="{d}" data-track-index="1"><div class="vig"></div>{lh}{bh}<i class="bar t"></i><i class="bar b"></i><div class="grain"></div></div>\n'
        start += d
    top = '<div id="top"></div>' if pure else ''
    prog = '<div id="pbar"></div>' if pure else ''
    pjs = f'tl.fromTo("#pbar",{{scaleX:0}},{{scaleX:1,duration:{total},ease:"none"}},0);\n' if pure else ''
    # each style's b-roll css is scoped to its own scenes (both use the same .br-* class names)
    bcss = ''.join(re.sub(r'([^{}]+)\{', lambda m, st=st: ','.join(f'.s{st} {x.strip()}' for x in m[1].split(',')) + '{', c)
                   for st, c in sorted(bcss.items()))
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#0a0a0a}}
#stage{{position:absolute;inset:0}}
.scene{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:{gap08}px}}
.s08{{background:#0a0a0a}} .s23{{background:#0b0907;gap:26px}}
.a.ln{{font-family:"Anton",sans-serif;line-height:1.02;white-space:nowrap;text-transform:uppercase;letter-spacing:2px}}
.b.ln{{font-family:"Cormorant Garamond",serif;font-style:italic;font-weight:500;color:#efe6d2;white-space:nowrap;letter-spacing:1px;text-shadow:0 2px 18px rgba(0,0,0,.8)}}
.yb{{position:absolute;left:0;width:1080px;height:16px;background:#ffd400}} .yb.t{{top:0}} .yb.b{{bottom:0}}
.bar{{position:absolute;left:0;width:1080px;background:#000;height:0}} .bar.t{{top:0}} .bar.b{{bottom:0}}
.vig{{position:absolute;inset:0;background:radial-gradient(circle at 50% 50%,rgba(120,80,30,.22),rgba(0,0,0,.75) 75%)}}
.grain{{position:absolute;inset:-20px;background-image:{GRAIN};opacity:.1;mix-blend-mode:screen}}
#top{{position:absolute;left:0;top:0;height:16px;width:1080px;background:#ffd400}}
#pbar{{position:absolute;left:0;bottom:0;height:16px;width:1080px;background:#ffd400;transform-origin:left}}
#flash{{position:absolute;inset:0;background:#fff;opacity:0}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{top}{body}{prog}</div>
<div id="flash" class="clip" data-start="0" data-duration="{total}" data-track-index="5"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{pjs}{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Styles 08/23 motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    scenes = parse(data)
    total, out = build(scenes)
    styles = []
    for s in scenes:
        if s['style'] not in styles: styles.append(s['style'])
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', f'm{"-".join(sorted(styles))}.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  scenes={len(scenes)}  total={total}')


if __name__ == '__main__':
    main()
