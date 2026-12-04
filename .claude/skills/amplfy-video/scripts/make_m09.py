#!/usr/bin/env python3
"""Style 09: Retro Synthwave 80an. Silent 1:1 (1080x1080) motion graphic, no footage.
Look: purple-to-orange dusk sky with twinkling stars, a striped retro sun sinking behind neon-edged
mountains, a magenta grid floor racing toward you, Monoton lettering filled with 80s chrome.
Motion: grid scrolls forever, lines drop in with a chrome shine sweeping across, the sun rises or sets,
lines fly toward the viewer and fade between scenes. Optional big neon year on the floor.
Use for: nostalgia, throwback, "dulu vs sekarang".

Usage: python3 scripts/make_m09.py --content content.json [--out engine/m09.html]
Then: python3 scripts/make_offline.py engine/m09.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m09.html --start 0 --end <total> -o ../results/motion/09_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (shown UPPERCASE, Monoton). A line is a string, or an object:   required
             text             the words                                             required
             color            chrome | pink | cyan | orange | yellow | purple | red | green | blue | white | "#rrggbb"
                              tints the chrome; default chrome (silver-blue)
             highlight        a word/phrase inside text drawn in another chrome tint     optional
             highlight_color  tint of highlight                                         default pink
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  year     big neon text on the grid floor, up to 6 characters, e.g. 1987 or "90AN"   optional
  sun      rise | set | still : what the sun does during this scene                    optional; default still
  broll    an animated neon cutaway (dark glowing tiles, magenta track/route); lines become a compact title:  optional
           a scene has year OR broll, not both. First element ~0.35 s in, the rest land by ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
Example:
  {"scenes":[
    {"year":1998,"sun":"rise","lines":["Dulu","harga petrol",{"text":"RM1.10","color":"pink"}]},
    {"sun":"set","lines":["Sekarang?",{"text":"Lain cerita","highlight":"Lain","highlight_color":"orange"}]}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (Monoton is wide: about 22 characters per line at most,
keep lines to 1-3 words). Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Monoton advance widths at 100px (measured in Chromium); uppercase only, used to fit text exactly
W = json.loads(r'''{"0":84.3,"1":42.6,"2":58.3,"3":61.2,"4":62.2,"5":69.2,"6":78.2,"7":63.2,"8":80.9,"9":78.2," ":10.8,"!":33.6,"\"":53.9,"#":101.5,"$":68.6,"%":150.5,"&":103,"'":25.8,"(":41.1,")":40.9,"*":66.5,"+":60.1,",":25.3,"-":47.4,".":25.5,"/":44.8,":":26.3,";":26.2,"=":47.4,"?":69.4,"@":107.6,"A":90.2,"B":86.2,"C":85.2,"D":88.6,"E":70.7,"F":68.3,"G":90.8,"H":90.1,"I":33.9,"J":43.5,"K":81.6,"L":60.5,"M":92.1,"N":87.8,"O":93.4,"P":85.1,"Q":93.8,"R":84.4,"S":68.2,"T":59.1,"U":90.5,"V":90.6,"W":112.7,"X":87.6,"Y":78.9,"Z":85.4,"…":67.6,"É":70.7,"È":70.7,"À":93.7,"’":25.1,"‘":25.4,"“":53.6,"”":53.3,"–":47.4,"—":61.5}''')
WS = 0.22          # extra word-spacing in em (Monoton's own space is very narrow)
COLORS = {'chrome': '#9fb4ff', 'silver': '#9fb4ff', 'pink': '#ff4fb0', 'cyan': '#3ee8ff', 'orange': '#ff9a3c',
          'yellow': '#ffd84d', 'purple': '#b26bff', 'red': '#ff4d5e', 'green': '#4dffa6', 'blue': '#5b8cff', 'white': '#ffffff'}
BASE = {1: 150, 2: 118, 3: 94, 4: 78, 5: 66, 6: 58}
MAXW, MINPX = 940, 40
STAGE_TOP, STAGE_H = 40, 380      # text lives in the sky above the sun
TBASE, TITLE_H = {1: 96, 2: 80, 3: 66, 4: 56, 5: 48, 6: 42}, 190   # compact title above a b-roll


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'silver')} or a hex like #ff4fb0")


def width(text, px):
    return sum(W.get(c, 90) for c in text) * px / 100 + WS * px * text.count(' ')


def fit(text, px):
    """Shrink px until text fits MAXW; below MINPX cut the text with an ellipsis."""
    w = width(text, px)
    if w > MAXW: px = px * MAXW / w
    if px >= MINPX: return text, int(px)
    while len(text) > 1 and width(text + '…', MINPX) > MAXW: text = text[:-1]
    return text.rstrip() + '…', MINPX


# b-roll look (scripts/broll_lib.py): neon outline tiles on night purple, magenta glow, Monoton labels
THEME = dict(font='"Monoton",sans-serif', ink='#c9fbff', accent='#ff3fae', accent2='#3ee8ff', warm='#ff9a3c', gold='#ffd84d',
             ok='#b26bff', card='#1c0733', card_line='#ff3fae', line='#4a1a6e', muted='#3ee8ff', paper='#14041f',
             paper_dot='#5a1a6e', paper_line='#ff3fae', wave='#3ee8ff', shadow='0 0 26px rgba(255,63,174,.55)',
             drop='drop-shadow(0 0 8px #ff3fae)', glow='#ff3fae', icon_mode='glow', radius=.08, stroke=1.2,
             label_weight=400, year_weight=400, tracking='0', ease_in='expo.out', measure=lambda t, px, wt: width(t, px))


def shade(hexc, k):
    """k>0 mixes toward white, k<0 toward black."""
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    t = 255 if k > 0 else 0
    k = abs(k)
    return '#%02x%02x%02x' % tuple(int(c + (t - c) * k) for c in (r, g, b))


def chrome(c):
    """80s chrome: bright sky reflection on top, hard dark horizon line, warm ground reflection below."""
    return (f'linear-gradient(180deg,#ffffff 0%,{shade(c, .6)} 22%,{shade(c, .1)} 47%,{shade(c, -.72)} 50%,'
            f'{shade(c, -.35)} 53%,{shade(c, .25)} 72%,#ffffff 100%)')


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
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split()).upper()
            hl = ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None
            if hl and hl not in text: die(f'{lw}: highlight "{ln["highlight"]}" is not part of the text "{ln["text"]}"')
            items.append({'text': text, 'color': color(ln.get('color'), lw) or COLORS['chrome'], 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['pink']})
        year = sc.get('year')
        if year is not None:
            if isinstance(year, bool) or not isinstance(year, (str, int)) or not str(year).strip(): die(f'{w}: "year" must be short text like 1987 or "90AN"')
            year = str(year).strip().upper()
            if len(year) > 6: die(f'{w}: "year" must be at most 6 characters (e.g. 1987, "90AN")')
        sun = str(sc.get('sun', 'still')).strip().lower()
        if sun not in ('rise', 'set', 'still'): die(f'{w}: "sun" must be rise, set or still')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and year is not None: die(f'{w}: use only one of "year" or "broll"')
        for e in (broll or {}).get('pts', []): e['label'], e['year'] = e['label'].upper(), e.get('year', '').upper()
        out.append({'lines': items, 'seconds': secs, 'year': year, 'sun': sun, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    base, stage = (TBASE, TITLE_H) if sc['broll'] else (BASE, STAGE_H)
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], base[n])
        if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
    tot = sum(l['px'] * 1.12 for l in sc['lines'])
    if tot > stage:
        k = stage / tot
        for l in sc['lines']: l['px'] = max(32, int(l['px'] * k))
    t = 0.3
    for l in sc['lines']:
        l['at'] = t
        t += min(0.9, max(0.45, 0.045 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + 0.8 + max(1.6, chars / 12) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(2.8, auto)), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.3:  # explicit seconds too short: squeeze the delays
        k = max(0.1, d - 1.3) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
    sc['dur'] = d


def line_html(l, idx):
    t = l['text']
    base = f'background-image:{chrome(l["color"])}'
    if not l['hl']:
        return f'<div class="ln" id="{idx}" style="font-size:{l["px"]}px"><span class="ch" style="{base}">{html.escape(t)}</span></div>'
    a, b = t.split(l['hl'], 1)
    seg = lambda s, c: f'<span class="ch" style="background-image:{chrome(c)}">{html.escape(s)}</span>' if s.strip() else html.escape(s)
    return (f'<div class="ln" id="{idx}" style="font-size:{l["px"]}px">'
            f'{seg(a, l["color"])}{seg(l["hl"], l["hlc"])}{seg(b, l["color"])}</div>')


def seeded(seed):
    x = seed
    while True:
        x = (x * 1103515245 + 12345) & 0x7fffffff
        yield x / 0x7fffffff


def mountains(seed, base_y, amp, step):
    r = seeded(seed)
    pts = ['0,170']
    x = 0
    while x <= 1080:
        pts.append(f'{x},{base_y - next(r) * amp:.0f}')
        x += step * (0.6 + next(r) * 0.8)
    pts += ['1080,170']
    return ' '.join(pts)


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, N, bcss = '', [], 0.0, len(scenes), ''
    sun_y = 0.0
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        last = si == N - 1
        parts = ''
        for li, l in enumerate(sc['lines']):
            idx = f'l{si}_{li}'
            parts += line_html(l, idx)
            at = round(s + l['at'], 3)
            js.append(f'tl.fromTo("#{idx}",{{opacity:0,y:-60,scaleY:1.6,scaleX:.86}},{{opacity:1,y:0,scaleY:1,scaleX:1,duration:.55,ease:"back.out(1.5)",immediateRender:false}},{at});'
                      f'tl.fromTo("#{idx} .ch",{{backgroundPosition:"0% 100%"}},{{backgroundPosition:"0% 0%",duration:1.1,ease:"power2.out",immediateRender:false}},{at});'
                      f'tl.fromTo("#{idx}",{{filter:"brightness(2.2)"}},{{filter:"brightness(1)",duration:.6,ease:"power2.out",immediateRender:false}},{at + .05:.3f});')
        if sc['year']:
            parts_year = f'<div class="year" id="y{si}">{html.escape(sc["year"])}</div>'
            js.append(f'tl.fromTo("#y{si}",{{opacity:0,scale:.7,y:40}},{{opacity:1,scale:1,y:0,duration:.8,ease:"expo.out",immediateRender:false}},{s + .2:.3f});')
            for k in range(int((d - 1) / 1.6)):  # slow neon pulse
                js.append(f'tl.to("#y{si}",{{opacity:.7,duration:.12}},{s + 1.2 + k * 1.6:.3f});tl.to("#y{si}",{{opacity:1,duration:.2}},{s + 1.34 + k * 1.6:.3f});')
        else:
            parts_year = ''
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (120, 250, 840, 560))
            parts_year += bh; js.append(bjs)
            if not last: js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.4,ease:"power2.in"}},{s + d - .42:.3f});')
        if not last:  # fly toward the viewer and fade
            js.append(f'tl.to("#g{si}",{{scale:1.35,opacity:0,y:60,duration:.45,ease:"power2.in"}},{s + d - .45:.3f});')
            if sc['year']: js.append(f'tl.to("#y{si}",{{opacity:0,y:30,duration:.4,ease:"power2.in"}},{s + d - .42:.3f});')
        js.append(f'tl.fromTo("#g{si}",{{scale:1}},{{scale:1.03,duration:{max(.1, d - .45):.2f},ease:"none",immediateRender:false}},{s});')
        # sun: rise / set across the scene; keeps its place between scenes
        if sc['sun'] != 'still':
            target = max(-40.0, min(100.0, sun_y + (-40 if sc['sun'] == 'rise' else 60)))
            js.append(f'tl.to("#sunw",{{y:{target:.0f},duration:{d:.2f},ease:"sine.inOut"}},{s});')
            sun_y = target
        gst = f' style="top:30px;height:{TITLE_H + 30}px"' if sc['broll'] else ''
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="grp" id="g{si}"{gst}>{parts}</div>{parts_year}</div>\n')
        start += d
    # stars: seeded positions, each twinkles on its own rhythm
    r = seeded(4242)
    stars = ''
    for k in range(46):
        x, y, sz = next(r) * 1080, next(r) * 560, 1.5 + next(r) * 2.5
        stars += f'<i class="st" id="st{k}" style="left:{x:.0f}px;top:{y:.0f}px;width:{sz:.1f}px;height:{sz:.1f}px"></i>'
        per, off = round(1.2 + next(r) * 2.2, 1), round(next(r) * 2, 1)
        reps = int((total - off) / (per / 2)) - 1
        if reps > 0:
            js.append(f'tl.to("#st{k}",{{opacity:.2,duration:{per / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:{reps}}},{off});')
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{STARS}', stars)
            .replace('{FAR}', mountains(7, 120, 75, 70)).replace('{NEAR}', mountains(19, 160, 55, 55))
            .replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss))
    return total, page


SUNMASK = ('linear-gradient(to bottom,#000 0%,#000 30%,transparent 30%,transparent 32%,#000 32%,#000 39%,transparent 39%,transparent 42%,'
           '#000 42%,#000 48%,transparent 48%,transparent 52%,#000 52%,#000 57%,transparent 57%,transparent 62%,#000 62%,#000 66%,transparent 66%,transparent 72%,#000 72%)')

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Monoton&display=block" rel="stylesheet"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#12041f}
#bg{position:absolute;inset:0;overflow:hidden}
#sky{position:absolute;left:0;top:0;width:1080px;height:760px;background:linear-gradient(180deg,#0d0626 0%,#2a0b52 30%,#6a1a78 55%,#c2357c 78%,#ff7a45 100%)}
.st{position:absolute;border-radius:50%;background:#fff;box-shadow:0 0 6px #fff}
#sunw{position:absolute;left:340px;top:455px;width:400px;height:400px}
#glow{position:absolute;inset:-90px;border-radius:50%;background:radial-gradient(circle,rgba(255,90,140,.55) 0%,rgba(255,90,140,.18) 45%,rgba(255,90,140,0) 70%)}
#sun{position:absolute;inset:0;border-radius:50%;background:linear-gradient(180deg,#fff27a 0%,#ffc23d 30%,#ff6a5c 62%,#ff2f8e 100%);-webkit-mask-image:''' + SUNMASK + '''}
#mts{position:absolute;left:0;top:590px;width:1080px;height:170px}
#floor{position:absolute;left:0;top:760px;width:1080px;height:320px;overflow:hidden;background:linear-gradient(180deg,#3a0d4f 0%,#14041f 60%)}
#grid{position:absolute;left:-1460px;top:0;width:4000px;height:1100px;transform-origin:50% 0;transform:perspective(300px) rotateX(70deg);
  background-image:linear-gradient(#ff3fae 3px,transparent 3px),linear-gradient(90deg,#ff3fae 3px,transparent 3px);background-size:110px 110px;
  -webkit-mask-image:linear-gradient(to bottom,transparent 0%,#000 18%);filter:drop-shadow(0 0 6px #ff3fae)}
#hz{position:absolute;left:0;top:756px;width:1080px;height:6px;background:#ffd1f0;box-shadow:0 0 24px 6px #ff3fae,0 0 70px 20px #ff7a45}
.scene{position:absolute;inset:0}
.grp{position:absolute;left:0;top:''' + str(STAGE_TOP) + '''px;width:1080px;height:''' + str(STAGE_H + 30) + '''px;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:0;transform-origin:50% 60%}
.ln{font-family:"Monoton",sans-serif;font-weight:400;line-height:1.12;white-space:nowrap;word-spacing:''' + str(WS) + '''em;text-align:center;opacity:0;
  filter:drop-shadow(0 0 1.5px #1a0533) drop-shadow(0 4px 0 #2a0b52) drop-shadow(0 0 18px rgba(255,63,174,.55))}
.ch{background-size:100% 260%;background-position:0% 0%;-webkit-background-clip:text;background-clip:text;color:transparent}
.year{position:absolute;left:0;top:820px;width:1080px;text-align:center;font-family:"Monoton",sans-serif;font-size:150px;line-height:1;color:#c9fbff;opacity:0;
  text-shadow:0 0 8px #3ee8ff,0 0 24px #3ee8ff,0 0 60px #3ee8ff}
#vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 62%,rgba(10,0,25,.55) 100%)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0"><div id="sky">{STARS}</div>
<div id="sunw"><div id="glow"></div><div id="sun"></div></div>
<svg id="mts" viewBox="0 0 1080 170" preserveAspectRatio="none"><polygon points="{FAR}" fill="#4a1a6e"/>
<polygon points="{NEAR}" fill="#1c0733" stroke="#ff3fae" stroke-width="3" style="filter:drop-shadow(0 0 6px #ff3fae)"/></svg>
<div id="floor"><div id="grid"></div></div><div id="hz"></div><div id="vig"></div></div>
{BODY}</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo("#grid",{backgroundPosition:"0px 0px"},{backgroundPosition:"0px "+Math.round({TOTAL}*220)+"px",duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#glow",{scale:.95},{scale:1.08,duration:2.2,ease:"sine.inOut",yoyo:true,repeat:Math.floor({TOTAL}/2.2),immediateRender:false},0);
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 09 Retro Synthwave motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm09.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
