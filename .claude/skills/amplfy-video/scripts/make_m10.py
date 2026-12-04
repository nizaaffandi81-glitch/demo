#!/usr/bin/env python3
"""Style 10 "Y2K Chrome": footage-free 1:1 (1080x1080) silent motion graphic.
Look: baby-blue/lilac holographic background, liquid-chrome orbs and ring, four-point sparkle stars,
a thin chrome frame with a Y2K "loading" pill. Text: Rubik Mono One (always UPPERCASE) filled with a
mirror-chrome gradient, navy edge and drop shadow. Motion: each line flips in like a chrome sticker,
a white glint sweeps across it and a sparkle bursts at its end; a light glint wipes between scenes;
stars twinkle and orbs float the whole time.

Usage: python3 scripts/make_m10.py --content content.json [--out engine/m10.html]
Then:  python3 scripts/make_offline.py engine/m10.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m10.html --start 0 --end <total> -o ../results/motion/10_x.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (required). Best 1-3 words, max ~20 characters per line: this font is wide.
  seconds  2-15 (optional; default from the amount of text, reading speed)
  badge    short text on a starburst sticker in the top-right corner, e.g. "HOT!" or "2026"
           (optional; max ~12 characters, longer is cut with "…")
  broll    an animated chrome cutaway (silver bubble tiles, pink track/route); lines become a short title on top,
           so keep them to 1-2 short words. First element ~0.35 s in, the rest land by ~72% of the scene. (optional)
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
             labels are UPPERCASE and wide: keep them to one short word.
A line is a string (silver chrome) or an object:
  text             the words (shown UPPERCASE)                                     required
  color            chrome tint: silver | blue | pink | purple | mint | gold | red | white | "#rrggbb"   default silver
  highlight        a word/phrase inside text drawn in another chrome tint            optional
  highlight_color  tint for highlight                                                default pink
Example:
  {"scenes":[
    {"lines":["KENAPA",{"text":"PETROL","color":"blue"},"NAIK?"],"badge":"HOT!"},
    {"lines":[{"text":"HARGA DUNIA NAIK","highlight":"NAIK"}],"seconds":4}]}
Rules: any total length (no limit). Font size shrinks with line length and line count so text always fits
inside the frame; below the minimum size a line is cut with "…".
"""
import sys, json, html, re, argparse, os, random
from broll_lib import validate_broll, render_broll

TINTS = {  # name -> (light, mid, dark) used to build the chrome gradient
    'silver': ('#ffffff', '#c9d3df', '#5d6a7e'), 'blue': ('#f2fbff', '#8fd3ff', '#2f6fb3'),
    'pink': ('#fff4fc', '#ff9be0', '#b0337f'), 'purple': ('#f7f1ff', '#c4a6ff', '#5b3aa8'),
    'mint': ('#f2fff9', '#93f0cf', '#2a8f72'), 'gold': ('#fffbe9', '#ffd76a', '#9a6a12'),
    'red': ('#fff1f1', '#ff8a8a', '#a8262d'), 'white': ('#ffffff', '#f4f7fb', '#b9c4d2'),
}
EM = 0.85 + 0.02          # Rubik Mono One: every glyph is 0.85 em wide, + letter-spacing 0.02 em
AUTO = {1: 170, 2: 140, 3: 118, 4: 100, 5: 86, 6: 76}
MIN_PX, BOX_W = 40, 900
NAVY = '#24375e'
TAUTO = {1: 84, 2: 66, 3: 54, 4: 46, 5: 40, 6: 36}   # compact title above a b-roll
# b-roll look (scripts/broll_lib.py): silver chrome bubbles, navy drop edge, pink/baby-blue, white sparkle glow
THEME = dict(font='"Rubik Mono One",sans-serif', ink=NAVY, accent='#d45aa8', accent2='#8fd3ff', warm='#c4a6ff', gold='#ffd76a',
             ok='#93f0cf', card='#f4f7fb', card_line='#ffffff', line='#c9d3df', muted='#5d6a7e', paper='#eef5ff',
             paper_dot='#ffffff', paper_line='#ffffff', wave='#8fd3ff', shadow=f'0 6px 0 {NAVY},0 18px 22px rgba(36,55,94,.35)',
             drop=f'drop-shadow(0 4px 0 {NAVY})', glow='#ffffff', radius=.3, stroke=1, ease_in='back.out(1.8)',
             label_weight=400, year_weight=400, tracking='.02em', measure=lambda t, px, wt: len(t) * px * EM)


def die(msg):
    sys.exit('content error: ' + msg)


def mix(a, b, t):
    a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(a, b))


def tint(v, where, default):
    if v is None: return TINTS[default]
    v = str(v).strip().lower()
    if v in TINTS: return TINTS[v]
    if re.fullmatch(r'#[0-9a-f]{6}|#[0-9a-f]{3}', v):
        if len(v) == 4: v = '#' + ''.join(c * 2 for c in v[1:])
        return (mix(v, '#ffffff', .85), v, mix(v, '#000000', .45))
    die(f"{where}: color '{v}' must be one of {', '.join(TINTS)} or a hex like #8fd3ff")


def chrome(t):
    lt, md, dk = t
    return (f'linear-gradient(180deg,{lt} 0%,{md} 34%,{dk} 49%,{mix(dk, lt, .55)} 53%,{lt} 72%,{md} 100%)')


SHEEN = 'linear-gradient(105deg,rgba(255,255,255,0) 42%,rgba(255,255,255,.95) 50%,rgba(255,255,255,0) 58%)'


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
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        badge = sc.get('badge')
        if badge is not None:
            if not isinstance(badge, (str, int, float)) or not str(badge).strip(): die(f'{w}: "badge" must be a short text like "HOT!"')
            badge = ' '.join(str(badge).split()).upper()
            if len(badge) > 12: badge = badge[:11].rstrip() + '…'
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs "text" (a line is a string or {{"text": ...}})')
            text = ' '.join(str(ln['text']).split()).upper()
            hl = ln.get('highlight')
            if hl is not None:
                hl = ' '.join(str(hl).split()).upper()
                if not hl or hl not in text: die(f'{lw}: highlight "{hl}" must be a word/phrase that appears in the text "{text}"')
            items.append({'text': text, 'tint': tint(ln.get('color'), lw, 'silver'), 'hl': hl,
                          'htint': tint(ln.get('highlight_color'), lw, 'pink')})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        for e in (broll or {}).get('pts', []): e['label'], e['year'] = e['label'].upper(), e.get('year', '').upper()
        out.append({'lines': items, 'seconds': secs, 'badge': badge, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    top = 250 if sc['badge'] else 150
    box_h = 950 - top
    bw, apx, mpx, gap = BOX_W, AUTO, MIN_PX, 18
    if sc['broll']: top, box_h, bw, apx, mpx, gap = 80, 210, (500 if sc['badge'] else BOX_W), TAUTO, 30, 6
    maxlen = int(bw / (mpx * EM))
    for l in sc['lines']:
        if len(l['text']) > maxlen:
            l['text'] = l['text'][:maxlen - 1].rstrip() + '…'
            if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
        l['px'] = max(mpx, min(apx[n], int(bw / (max(len(l['text']), 1) * EM))))
    tot = sum(l['px'] * 1.15 for l in sc['lines']) + gap * (n - 1)
    if tot > box_h:
        k = box_h / tot
        for l in sc['lines']: l['px'] = max(30, int(l['px'] * k))
        tot = sum(l['px'] * 1.15 for l in sc['lines']) + gap * (n - 1)
    y = top + (box_h - tot) / 2
    for l in sc['lines']:
        l['y'] = round(y); l['h'] = round(l['px'] * 1.15); y += l['h'] + gap
        l['w'] = len(l['text']) * l['px'] * EM
    # entries: each line waits a little for the previous one to be read
    t = 0.3
    for l in sc['lines']:
        l['at'] = t; t += min(0.9, max(0.42, 0.04 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(sc['lines'][-1]['at'] + 2.0, 0.6 + chars / 12, 3.0) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.3 and last > 0.3:
        k = max(0.0, d - 1.3 - 0.3) / (last - 0.3)
        for l in sc['lines']: l['at'] = 0.3 + (l['at'] - 0.3) * k
    sc['dur'] = d


STAR = 'M50 0 C53 36 64 47 100 50 C64 53 53 64 50 100 C47 64 36 53 0 50 C36 47 47 36 50 0Z'


def star_svg(sid, size, cls='st'):
    return (f'<svg class="{cls}" id="{sid}" width="{size}" height="{size}" viewBox="0 0 100 100">'
            f'<path d="{STAR}" fill="url(#cg)" stroke="#ffffff" stroke-width="1.5"/></svg>')


def burst_svg():
    pts = []
    import math
    for k in range(32):
        r = 100 if k % 2 == 0 else 80
        a = math.pi * 2 * k / 32
        pts.append(f'{110 + r * math.cos(a):.1f},{110 + r * math.sin(a):.1f}')
    return ('<svg width="220" height="220" viewBox="0 0 220 220"><polygon points="' + ' '.join(pts) +
            f'" fill="url(#pg)" stroke="{NAVY}" stroke-width="5" stroke-linejoin="round"/>'
            '<circle cx="110" cy="110" r="66" fill="none" stroke="#fff" stroke-width="3" stroke-dasharray="4 7" opacity=".8"/></svg>')


def line_html(l, lid):
    style = f'top:{l["y"]}px;font-size:{l["px"]}px;line-height:{l["h"]}px'
    def span(txt, t):
        return (f'<span class="ch" style="background-image:{SHEEN},{chrome(t)}">{html.escape(txt)}</span>')
    if l['hl']:
        a, b = l['text'].split(l['hl'], 1)
        inner = (span(a, l['tint']) if a else '') + span(l['hl'], l['htint']) + (span(b, l['tint']) if b else '')
    else:
        inner = span(l['text'], l['tint'])
    return f'<div class="ln" id="{lid}" style="{style}">{inner}</div>'


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    rnd = random.Random(10)
    body, js, bcss = '', [], ''
    start = 0.0
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        inner = ''
        for li, l in enumerate(sc['lines']):
            lid = f'l{si}_{li}'
            inner += line_html(l, lid)
            at = s + l['at']
            js.append(f'tl.fromTo("#{lid}",{{opacity:0,rotationX:-95,scale:1.25,y:-30}},{{opacity:1,rotationX:0,scale:1,y:0,duration:.6,ease:"back.out(1.8)",immediateRender:false}},{at:.2f});')
            js.append(f'tl.fromTo("#{lid} .ch",{{backgroundPosition:"160% 0%, 0% 0%"}},{{backgroundPosition:"-60% 0%, 0% 0%",duration:1.1,ease:"power2.inOut",immediateRender:false}},{at + .35:.2f});')
            # sparkle burst at the right end of the line
            sx = min(1000, 540 + l['w'] / 2 + 10) - 40
            sy = l['y'] - 30
            inner += star_svg(f'k{si}_{li}', 80, 'st kb').replace('<svg ', f'<svg style="left:{sx:.0f}px;top:{sy}px" ', 1)
            js.append(f'tl.fromTo("#k{si}_{li}",{{scale:0,rotation:-60,opacity:1}},{{scale:1.15,rotation:45,duration:.35,ease:"back.out(3)",immediateRender:false}},{at + .3:.2f});')
            js.append(f'tl.to("#k{si}_{li}",{{scale:0,rotation:120,duration:.35,ease:"power2.in"}},{at + .75:.2f});')
        if sc['badge']:
            bfs = int(min(44, 150 / (len(sc['badge']) * EM)))
            inner += (f'<div class="badge" id="b{si}">{burst_svg()}<div class="bt" style="font-size:{bfs}px">'
                      f'{html.escape(sc["badge"])}</div></div>')
            js.append(f'tl.fromTo("#b{si}",{{scale:0,rotation:-200}},{{scale:1,rotation:12,duration:.7,ease:"back.out(1.6)",immediateRender:false}},{s + .15:.2f});')
            js.append(f'tl.to("#b{si} svg",{{rotation:25,duration:{d:.2f},ease:"none"}},{s:.2f});')
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (90, 300, 900, 600))
            inner += bh; js.append(bjs)
            js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.3,ease:"power2.in"}},{s + d - .38:.2f});')
        js.append(f'tl.to("#s{si} .ln",{{opacity:0,y:-24,scale:.96,duration:.3,ease:"power2.in",stagger:.04}},{s + d - .38:.2f});')
        if sc['badge']: js.append(f'tl.to("#b{si}",{{scale:0,duration:.25,ease:"power2.in"}},{s + d - .3:.2f});')
        if si: js.append(f'tl.fromTo("#glint",{{x:-1500}},{{x:1500,duration:.55,ease:"power2.inOut",immediateRender:false}},{s - .25:.2f});')
        body += f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="2">{inner}</div>\n'
        start += d
    # background stars in the margins (seeded, so every render is identical)
    stars = ''
    spots = []
    while len(spots) < 16:
        x, y = rnd.randint(40, 1000), rnd.randint(40, 1000)
        if 170 < x < 910 and 130 < y < 960: continue
        if any(abs(x - a) < 110 and abs(y - b) < 110 for a, b in spots): continue
        spots.append((x, y))
    for k, (x, y) in enumerate(spots):
        sz = rnd.choice([40, 52, 64, 84])
        stars += star_svg(f'g{k}', sz).replace('<svg ', f'<svg style="left:{x - sz // 2}px;top:{y - sz // 2}px" ', 1)
        per = rnd.uniform(.8, 1.4)
        reps = int(total / per) + 1
        js.append(f'tl.fromTo("#g{k}",{{scale:.45,rotation:0,opacity:.7}},{{scale:1,rotation:45,opacity:1,duration:{per:.2f},repeat:{reps},yoyo:true,ease:"sine.inOut",immediateRender:false}},{rnd.uniform(0, .8):.2f});')
    js.append(f'tl.fromTo("#holo1",{{x:-60,y:-40}},{{x:120,y:90,duration:{total},ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#holo2",{{x:80,y:60}},{{x:-110,y:-80,duration:{total},ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#orb1",{{y:0}},{{y:-38,duration:2.4,repeat:{int(total / 2.4) + 1},yoyo:true,ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#orb2",{{y:0}},{{y:30,duration:3.1,repeat:{int(total / 3.1) + 1},yoyo:true,ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#ring",{{rotation:-20}},{{rotation:340,duration:{total},ease:"none",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#load i",{{scaleX:0}},{{scaleX:1,duration:{total},ease:"none",immediateRender:false}},0);')
    js.append('tl.fromTo("#frame",{opacity:0,scale:1.04},{opacity:1,scale:1,duration:.6,ease:"power2.out",immediateRender:false},0);')
    defs = ('<svg width="0" height="0" style="position:absolute"><defs>'
            '<linearGradient id="cg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".42" stop-color="#cfd9e6"/>'
            '<stop offset=".52" stop-color="#6c7a90"/><stop offset=".6" stop-color="#e6edf5"/><stop offset="1" stop-color="#ffffff"/></linearGradient>'
            '<linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff0fb"/><stop offset=".45" stop-color="#ff9be0"/>'
            '<stop offset=".55" stop-color="#d45aa8"/><stop offset="1" stop-color="#ffe3f6"/></linearGradient>'
            '<linearGradient id="rg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".35" stop-color="#9fb0c6"/>'
            '<stop offset=".5" stop-color="#3f4d63"/><stop offset=".65" stop-color="#dfe8f2"/><stop offset="1" stop-color="#8e9db2"/></linearGradient>'
            '</defs></svg>')
    deco = ('<div id="holo1" class="holo" style="left:-200px;top:-180px;background:radial-gradient(circle,rgba(255,170,230,.75),rgba(255,170,230,0) 65%)"></div>'
            '<div id="holo2" class="holo" style="left:420px;top:460px;background:radial-gradient(circle,rgba(140,235,255,.8),rgba(140,235,255,0) 65%)"></div>'
            '<div class="grid"></div>'
            '<div id="orb1" class="orb" style="left:-70px;top:690px;width:300px;height:300px"></div>'
            '<div id="orb2" class="orb" style="left:880px;top:90px;width:170px;height:170px"></div>'
            '<svg id="ring" width="260" height="260" viewBox="0 0 260 260" style="position:absolute;left:860px;top:800px">'
            '<ellipse cx="130" cy="130" rx="110" ry="62" fill="none" stroke="url(#rg)" stroke-width="22"/></svg>'
            f'{stars}'
            '<svg id="frame" width="1080" height="1080" viewBox="0 0 1080 1080" style="position:absolute;left:0;top:0">'
            '<rect x="26" y="26" width="1028" height="1028" rx="46" fill="none" stroke="url(#rg)" stroke-width="7"/>'
            '<rect x="38" y="38" width="1004" height="1004" rx="36" fill="none" stroke="#ffffff" stroke-width="2" opacity=".7"/></svg>'
            '<div id="load"><i></i></div>')
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Rubik+Mono+One&display=block" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#cfe7ff}}
#bg{{position:absolute;inset:0;overflow:hidden;background:linear-gradient(160deg,#e6f5ff 0%,#b7dcff 46%,#d9cdff 78%,#f4e6ff 100%)}}
.holo{{position:absolute;width:820px;height:820px;border-radius:50%}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.35) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.35) 2px,transparent 2px);background-size:90px 90px;opacity:.55}}
.orb{{position:absolute;border-radius:50%;background:radial-gradient(circle at 32% 28%,#ffffff 0,#ffffff 7%,#e2e9f2 16%,#9aa8bb 42%,#3f4c61 66%,#8a99ae 82%,#eef3f9 100%);box-shadow:0 30px 60px rgba(50,70,130,.28)}}
.st{{position:absolute;filter:drop-shadow(0 0 10px rgba(255,255,255,.95)) drop-shadow(0 0 22px rgba(120,190,255,.7))}}
.kb{{transform:scale(0)}}
.scene{{position:absolute;inset:0;perspective:900px}}
.ln{{position:absolute;left:0;width:1080px;text-align:center;white-space:nowrap;font-family:"Rubik Mono One",sans-serif;letter-spacing:.02em;opacity:0;
  filter:drop-shadow(0 4px 0 {NAVY}) drop-shadow(0 14px 16px rgba(36,55,94,.35))}}
.ch{{color:transparent;-webkit-background-clip:text;background-clip:text;background-size:260% 100%,100% 100%;background-repeat:no-repeat;background-position:160% 0%,0% 0%;-webkit-text-stroke:2px {NAVY}}}
.badge{{position:absolute;left:800px;top:52px;width:220px;height:220px;transform:scale(0)}}
.badge svg{{position:absolute;left:0;top:0;filter:drop-shadow(0 8px 10px rgba(36,55,94,.35))}}
.bt{{position:absolute;left:0;top:0;width:220px;height:220px;display:flex;align-items:center;justify-content:center;font-family:"Rubik Mono One",sans-serif;color:{NAVY};letter-spacing:.02em;white-space:nowrap}}
#glint{{position:absolute;top:-200px;left:0;width:520px;height:1480px;transform:rotate(18deg);background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.85) 50%,rgba(255,255,255,0))}}
#load{{position:absolute;left:390px;top:996px;width:300px;height:24px;border-radius:12px;border:3px solid #fff;background:rgba(36,55,94,.18);overflow:hidden;box-shadow:0 0 0 2px rgba(36,55,94,.35)}}
#load i{{position:absolute;inset:3px;border-radius:8px;transform-origin:left;background:repeating-linear-gradient(90deg,#8fd3ff 0 18px,#ffffff 18px 22px)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
{defs}
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{deco}</div>
{body}<div id="fx" class="clip" data-start="0" data-duration="{total}" data-track-index="5" style="position:absolute;inset:0;overflow:hidden"><div id="glint" style="transform:translateX(-1500px) rotate(18deg)"></div></div>
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 10 Y2K Chrome motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm10.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
