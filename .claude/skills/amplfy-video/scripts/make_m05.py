#!/usr/bin/env python3
"""Style 05: Neon Cyberpunk. Silent 1:1 (1080x1080) motion graphic, no footage.
Look: near-black neon tunnel (magenta floor grid + cyan ceiling grid racing toward you), CRT scanlines,
HUD corner brackets, Orbitron uppercase text glowing in neon. Motion: each line glitches in (RGB split
that snaps together, then a neon flicker), a scan band sweeps every scene, scenes switch like a CRT
turning off and on. Use for: AI, tools, tech topics.

Usage: python3 scripts/make_m05.py --content content.json [--out engine/m05.html]
Then: python3 scripts/make_offline.py engine/m05.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m05.html --start 0 --end <total> -o ../results/motion/05_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (shown UPPERCASE). A line is a string, or an object:     required
             text             the words                                             required
             color            cyan | magenta | pink | purple | blue | green | yellow | orange | red | white | grey | "#rrggbb"
                              default: cyan and magenta take turns
             highlight        a word/phrase inside text drawn in another neon colour   optional
             highlight_color  colour of highlight                                       default yellow
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  tag      small HUD label above the lines, e.g. "AMARAN" or "FAKTA 01"     optional; default none
  meter    a neon level bar under the lines that fills up while its number counts up    optional
             {"value": 78, "label": "HARGA MINYAK", "unit": "%"}
             value 0-100 (required inside meter), label optional, unit optional (default "%", use "" for none)
  broll    an animated neon cutaway (dark HUD tiles, cyan edge, magenta glow); lines become a compact title  optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
             (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required; not with "meter")
Example:
  {"scenes":[
    {"tag":"AMARAN","lines":["AI","tak akan","ganti kau"]},
    {"lines":[{"text":"Yang guna AI","color":"white"},{"text":"akan ganti kau","highlight":"ganti","highlight_color":"yellow"}],
     "meter":{"value":67,"label":"KERJA BERUBAH"}}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (about 24 characters per line at most). Few words per line works best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Orbitron 900 advance widths at 100px (measured in Chromium), used to fit text exactly
W = json.loads('{"0":83.4,"1":39.1,"2":83,"3":82.6,"4":73,"5":83,"6":82,"7":66,"8":83.4,"9":82.8," ":32.2,"!":22,"\\"":39.6,"#":79.7,"$":78.8,"%":96.6,"&":93.8,"\'":25.1,"(":29.4,")":29.7,"*":51.6,"+":45.5,",":24.3,"-":51.7,".":23.3,"/":52.1,":":24.7,";":26.6,"<":47.3,"=":63.8,">":47.5,"?":67.8,"@":81.5,"A":83.6,"B":83.2,"C":82.2,"D":83.4,"E":76.6,"F":72.3,"G":83,"H":85.1,"I":21.4,"J":78,"K":79.7,"L":77.9,"M":92.8,"N":83.2,"O":82.8,"P":79.1,"Q":88.4,"R":82.5,"S":82.8,"T":75.9,"U":82.8,"V":100.3,"W":117.9,"X":81.2,"Y":80.6,"Z":82.1,"[":27.5,"\\\\":52,"]":27.6,"_":82.8,"…":57.4,"É":76.6,"È":76.6,"À":83.6,"’":23.8,"‘":24,"“":46.6,"”":46.6,"–":70.8,"—":82.2}')
LS = 0.04          # letter-spacing in em
COLORS = {'cyan': '#19f6ff', 'magenta': '#ff2bd6', 'pink': '#ff5fb7', 'purple': '#a24bff', 'blue': '#3d7bff',
          'green': '#39ff88', 'yellow': '#ffe94a', 'orange': '#ff9a2b', 'red': '#ff3355', 'white': '#ffffff',
          'grey': '#9aa3b5', 'gray': '#9aa3b5'}
BASE = {1: 170, 2: 132, 3: 110, 4: 92, 5: 78, 6: 68}
MAXW, MINPX, STAGE_H = 900, 38, 740
BR_H = 440         # b-roll box height under the lines
# b-roll look: near-black HUD tiles with a cyan tube edge, glowing magenta icons, Orbitron, measured with the W table
THEME = dict(font='"Orbitron",sans-serif', ink='#bff9ff', accent='#ff2bd6', accent2='#19f6ff', warm='#ff9a2b', gold='#ffe94a',
             ok='#39ff88', card='#0a0414', card_line='#19f6ff', line='#2a1640', muted='#19f6ff', paper='#07020e',
             paper_dot='#3a1060', paper_line='#19f6ff', shadow='0 0 18px #19f6ff88,inset 0 0 14px #19f6ff55', icon_mode='glow',
             glow='#ff2bd6', radius=.06, label_weight=700, year_weight=900, tracking='.04em', ease_in='power3.out',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #19f6ff")


def width(text, px):
    return sum(W.get(c, 90) for c in text) * px / 100 + LS * px * len(text)


def fit(text, px):
    """Shrink px until text fits MAXW; below MINPX cut the text with an ellipsis."""
    w = width(text, px)
    if w > MAXW: px = px * MAXW / w
    if px >= MINPX: return text, int(px)
    while len(text) > 1 and width(text + '…', MINPX) > MAXW: text = text[:-1]
    return text.rstrip() + '…', MINPX


def mix(hexc, k):
    """Mix a hex colour toward white by k (0-1): the hot core of a neon tube."""
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(int(c + (255 - c) * k) for c in (r, g, b))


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
            items.append({'text': text, 'color': color(ln.get('color'), lw) or (COLORS['cyan'] if j % 2 else COLORS['magenta']),
                          'hl': hl, 'hlc': color(ln.get('highlight_color'), lw) or COLORS['yellow']})
        tag = sc.get('tag')
        if tag is not None and (not isinstance(tag, str) or not tag.strip()): die(f'{w}: "tag" must be a short text like "AMARAN"')
        tag = ' '.join(tag.split()).upper() if tag else None
        if tag and len(tag) > 24: tag = tag[:23].rstrip() + '…'
        meter = sc.get('meter')
        if meter is not None:
            if not isinstance(meter, dict): die(f'{w}: "meter" must be an object like {{"value": 78, "label": "HARGA"}}')
            v = meter.get('value')
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100: die(f'{w}: meter "value" must be a number from 0 to 100')
            lab = meter.get('label', '')
            unit = meter.get('unit', '%')
            if not isinstance(lab, str) or not isinstance(unit, str): die(f'{w}: meter "label" and "unit" must be text')
            lab = ' '.join(lab.split()).upper()
            if len(lab) > 22: lab = lab[:21].rstrip() + '…'
            meter = {'value': v, 'label': lab, 'unit': unit.strip()[:4]}
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and meter: die(f'{w}: use only one of "broll" or "meter"')
        out.append({'lines': items, 'seconds': secs, 'tag': tag, 'meter': meter, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], min(BASE[n], 84) if sc['broll'] else BASE[n])
        if l['hl'] and l['hl'] not in l['text']: l['hl'] = None  # cut away by the ellipsis
    extra = (80 if sc['tag'] else 0) + (170 if sc['meter'] else 0) + (BR_H + 20 if sc['broll'] else 0)
    tot = sum(l['px'] * 1.18 for l in sc['lines']) + extra
    if tot > STAGE_H:
        k = (STAGE_H - extra) / (tot - extra)
        for l in sc['lines']: l['px'] = max(30, int(l['px'] * k))
    # lines glitch in one after another; each waits a little for the previous to be read
    steps = [min(0.9, max(0.45, 0.045 * len(l['text']))) for l in sc['lines']]
    t = 0.25
    for l, s in zip(sc['lines'], steps):
        l['at'] = t; t += s
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + 0.6 + max(1.4, chars / 14) + (1.0 if sc['meter'] else 0) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(2.6, auto)), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.2:  # explicit seconds too short: squeeze the delays
        k = max(0.0, d - 1.2) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
    sc['dur'] = d


def line_html(l, idx):
    def inner(c_main, c_hl):
        t = l['text']
        if not l['hl']: return html.escape(t)
        a, b = t.split(l['hl'], 1)
        return f'{html.escape(a)}<span style="{c_hl}">{html.escape(l["hl"])}</span>{html.escape(b)}'
    c = l['color']
    glow = f'color:{mix(c, .55)};text-shadow:0 0 4px {c},0 0 14px {c},0 0 34px {c},0 0 70px {c}aa'
    hc = l['hlc']
    hglow = f'color:{mix(hc, .45)};text-shadow:0 0 4px {hc},0 0 14px {hc},0 0 34px {hc},0 0 70px {hc}'
    core = inner(glow, hglow)
    plain = html.escape(l['text'])
    return (f'<div class="ln" id="{idx}" style="font-size:{l["px"]}px"><span class="gh m">{plain}</span><span class="gh c">{plain}</span>'
            f'<span class="core" style="{glow}">{core}</span></div>')


def seeded(n):
    """Tiny deterministic pseudo-random sequence (no Math.random in the page)."""
    x = 1234567 + n * 7919
    while True:
        x = (x * 1103515245 + 12345) & 0x7fffffff
        yield x / 0x7fffffff


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, N, bcss = '', [], 0.0, len(scenes), ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        rnd = seeded(si)
        parts = ''
        if sc['tag']: parts += f'<div class="tag" id="t{si}"><i></i>{html.escape(sc["tag"])}</div>'
        for li, l in enumerate(sc['lines']):
            idx = f'l{si}_{li}'
            parts += line_html(l, idx)
            at = round(s + l['at'], 3)
            js.append(f'tl.fromTo("#{idx}",{{opacity:0,x:-46,skewX:-28}},{{opacity:1,x:0,skewX:0,duration:.2,ease:"power3.out",immediateRender:false}},{at});'
                      f'tl.fromTo("#{idx} .m",{{x:-22,opacity:.95}},{{x:0,opacity:0,duration:.34,ease:"power2.out",immediateRender:false}},{at});'
                      f'tl.fromTo("#{idx} .c",{{x:22,opacity:.95}},{{x:0,opacity:0,duration:.34,ease:"power2.out",immediateRender:false}},{at});'
                      f'tl.to("#{idx} .core",{{opacity:.25,duration:.03}},{at + .22:.3f});tl.to("#{idx} .core",{{opacity:1,duration:.03}},{at + .27:.3f});'
                      f'tl.to("#{idx} .core",{{opacity:.55,duration:.03}},{at + .36:.3f});tl.to("#{idx} .core",{{opacity:1,duration:.04}},{at + .41:.3f});')
        if sc['tag']:
            js.append(f'tl.fromTo("#t{si}",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.3,ease:"power2.out",immediateRender:false}},{s + .1:.3f});')
        if sc['meter']:
            m = sc['meter']
            dec = 0 if float(m['value']).is_integer() else 1
            unit = html.escape(m['unit'])
            parts += (f'<div class="meter" id="m{si}"><div class="mh"><span class="ml">{html.escape(m["label"])}</span>'
                      f'<span class="mv"><b id="m{si}n">0</b>{unit}</span></div><div class="mb"><div class="mf" id="m{si}f"></div></div></div>')
            mt = round(s + sc['lines'][-1]['at'] + .35, 3)
            fill = 100 - m['value']
            js.append(f'tl.fromTo("#m{si}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.25,immediateRender:false}},{mt});'
                      f'tl.fromTo("#m{si}f",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% {fill}% 0% 0%)",duration:1.1,ease:"power2.out",immediateRender:false}},{mt + .15:.3f});'
                      f'const mv{si}={{v:0}};tl.fromTo(mv{si},{{v:0}},{{v:{m["value"]},duration:1.1,ease:"power2.out",immediateRender:false,'
                      f'onUpdate:()=>{{document.getElementById("m{si}n").textContent=mv{si}.v.toFixed({dec})}}}},{mt + .15:.3f});')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, MAXW, BR_H))
            parts += f'<div style="position:relative;width:{MAXW}px;height:{BR_H}px;margin-top:20px;flex:none">{bh}</div>'
            js.append(bj)
        # idle: a slow push-in, one seeded line flickers mid-scene
        js.append(f'tl.fromTo("#g{si}",{{scale:1}},{{scale:1.04,duration:{d},ease:"none",immediateRender:false}},{s});')
        fl = int(next(rnd) * len(sc['lines']))
        ft = s + sc['lines'][-1]['at'] + .5 + next(rnd) * max(0, d - sc['lines'][-1]['at'] - 1.4)
        if ft < s + d - .6:
            js.append(f'tl.to("#l{si}_{fl} .core",{{opacity:.3,duration:.03}},{ft:.3f});tl.to("#l{si}_{fl} .core",{{opacity:1,duration:.03}},{ft + .06:.3f});'
                      f'tl.to("#l{si}_{fl} .core",{{opacity:.6,duration:.03}},{ft + .14:.3f});tl.to("#l{si}_{fl} .core",{{opacity:1,duration:.03}},{ft + .18:.3f});')
        # CRT on at the start, CRT off at the end; scan band sweeps once
        js.append(f'tl.fromTo("#w{si}",{{scaleY:.01,scaleX:1.15,filter:"brightness(3)"}},{{scaleY:1,scaleX:1,filter:"brightness(1)",duration:.2,ease:"power3.out",immediateRender:false}},{s});'
                  f'tl.to("#w{si}",{{scaleY:.012,scaleX:1.1,filter:"brightness(3)",duration:.16,ease:"power3.in"}},{s + d - .2:.3f});'
                  f'tl.to("#w{si}",{{opacity:0,duration:.04}},{s + d - .045:.3f});'
                  f'tl.fromTo("#band",{{y:-260}},{{y:1180,duration:{min(2.4, d):.2f},ease:"none",immediateRender:false}},{s});'
                  )
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="cnt">{si + 1:02d}/{N:02d}</div><div class="wrap" id="w{si}"><div class="grp" id="g{si}">{parts}</div></div></div>\n')
        start += d
    return total, PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#05010b}
#bg{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse at 50% 50%,#1a0630 0%,#08020f 55%,#030007 100%)}
.grid{position:absolute;left:-1460px;width:4000px;height:1300px;background-size:90px 90px}
#floor{top:540px;transform-origin:50% 0;transform:perspective(420px) rotateX(74deg);
  background-image:linear-gradient(#ff2bd6 4px,transparent 4px),linear-gradient(90deg,#ff2bd6 4px,transparent 4px);
  -webkit-mask-image:linear-gradient(to bottom,transparent 0%,#000 30%);opacity:.85}
#ceil{bottom:540px;transform-origin:50% 100%;transform:perspective(420px) rotateX(-74deg);
  background-image:linear-gradient(#19f6ff 3px,transparent 3px),linear-gradient(90deg,#19f6ff 3px,transparent 3px);
  -webkit-mask-image:linear-gradient(to top,transparent 0%,#000 35%);opacity:.45}
#horizon{position:absolute;left:0;top:536px;width:1080px;height:8px;background:#ff8af0;box-shadow:0 0 30px 10px #ff2bd6,0 0 120px 40px #8a1fff}
#core{position:absolute;inset:0;background:radial-gradient(ellipse 62% 46% at 50% 50%,rgba(3,0,8,.86) 0%,rgba(3,0,8,.62) 55%,rgba(3,0,8,0) 100%)}
.scene{position:absolute;inset:0}
.wrap{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}
.grp{display:flex;flex-direction:column;align-items:center;gap:6px}
.ln{position:relative;font-family:"Orbitron",sans-serif;font-weight:900;line-height:1.18;white-space:nowrap;letter-spacing:.04em;opacity:0}
.ln .core{position:relative;display:block}
.ln .gh{position:absolute;left:0;top:0;width:100%;opacity:0;mix-blend-mode:screen}
.ln .gh.m{color:#ff2bd6} .ln .gh.c{color:#19f6ff}
.tag{font-family:"Orbitron",sans-serif;font-weight:700;font-size:26px;letter-spacing:.3em;color:#05010b;background:#19f6ff;
  padding:10px 22px 10px 18px;margin-bottom:28px;display:flex;align-items:center;gap:14px;box-shadow:0 0 24px #19f6ff99}
.tag i{width:12px;height:12px;background:#ff2bd6;display:block}
.meter{width:760px;margin-top:40px;opacity:0}
.mh{display:flex;justify-content:space-between;align-items:baseline;font-family:"Orbitron",sans-serif;font-weight:700;color:#bff9ff;margin-bottom:14px}
.ml{white-space:nowrap;font-size:26px;letter-spacing:.22em;text-shadow:0 0 12px #19f6ff}
.mv{font-size:54px;font-weight:900;color:#fff1fc;text-shadow:0 0 10px #ff2bd6,0 0 30px #ff2bd6}
.mb{height:44px;border:3px solid #19f6ff;box-shadow:0 0 18px #19f6ff88,inset 0 0 14px #19f6ff55;padding:5px}
.mf{height:100%;background:repeating-linear-gradient(90deg,#ff2bd6 0 26px,transparent 26px 34px);filter:drop-shadow(0 0 8px #ff2bd6)}
#fx{position:absolute;inset:0;pointer-events:none}
#scan{position:absolute;inset:0;background:repeating-linear-gradient(to bottom,rgba(0,0,0,.34) 0 2px,transparent 2px 5px)}
#band{position:absolute;left:0;top:0;width:1080px;height:220px;background:linear-gradient(to bottom,transparent,rgba(25,246,255,.10) 45%,rgba(255,255,255,.16) 50%,rgba(25,246,255,.10) 55%,transparent)}
.cn{position:absolute;width:70px;height:70px;border-color:#19f6ff;border-style:solid;filter:drop-shadow(0 0 8px #19f6ff)}
.cn.a{left:40px;top:40px;border-width:5px 0 0 5px} .cn.b{right:40px;top:40px;border-width:5px 5px 0 0}
.cn.c{left:40px;bottom:40px;border-width:0 0 5px 5px} .cn.d{right:40px;bottom:40px;border-width:0 5px 5px 0}
.cnt{position:absolute;right:130px;top:52px;font-family:"Orbitron",sans-serif;font-weight:700;font-size:24px;letter-spacing:.2em;color:#ff8af0;text-shadow:0 0 10px #ff2bd6}
#dot{position:absolute;left:130px;top:56px;width:16px;height:16px;border-radius:50%;background:#ff2bd6;box-shadow:0 0 12px #ff2bd6}
#prog{position:absolute;left:130px;bottom:58px;width:820px;height:14px;border:2px solid #19f6ff66;padding:2px}
#pf{height:100%;background:repeating-linear-gradient(90deg,#19f6ff 0 14px,transparent 14px 20px);filter:drop-shadow(0 0 6px #19f6ff)}
#vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 50%,transparent 60%,rgba(0,0,0,.65) 100%)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0"><div id="ceil" class="grid"></div><div id="floor" class="grid"></div><div id="horizon"></div><div id="core"></div></div>
{BODY}<div id="fx" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="2"><div id="band"></div><div id="scan"></div><div id="vig"></div>
<i class="cn a"></i><i class="cn b"></i><i class="cn c"></i><i class="cn d"></i><div id="dot"></div><div id="prog"><div id="pf"></div></div></div>
</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo("#floor",{backgroundPosition:"0px 0px"},{backgroundPosition:"0px "+Math.round({TOTAL}*180)+"px",duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#ceil",{backgroundPosition:"0px 0px"},{backgroundPosition:"0px -"+Math.round({TOTAL}*180)+"px",duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#pf",{clipPath:"inset(0% 100% 0% 0%)"},{clipPath:"inset(0% 0% 0% 0%)",duration:{TOTAL},ease:"none",immediateRender:false},0);
for(let i=0;i<{TOTAL}/1.2;i++){tl.to("#dot",{opacity:.15,duration:.05},i*1.2+.6);tl.to("#dot",{opacity:1,duration:.05},i*1.2+1.1);}
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 05 Neon Cyberpunk motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm05.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
