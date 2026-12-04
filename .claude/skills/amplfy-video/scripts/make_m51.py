#!/usr/bin/env python3
"""Style 51: 3D Chrome Cair (liquid chrome). Silent 1:1 (1080x1080) explainer, no footage. Premium-brand feel.
Look: a dark graphite studio. Two blobs of liquid chrome float in opposite corners, constantly morphing (their
outline ripples like mercury) with sliding mirror reflections, a specular hot spot and a bright rim; small chrome
droplets hang at different depths. The text (Syne ExtraBold) is extruded polished chrome: a mirror face with a
dark steel body you see when it tilts. A highlight fills with coloured anodised chrome, like liquid poured in.
Motion (real CSS 3D): lines rise out of the liquid one by one with an elastic stretch-and-settle, then the text
block sways in 3D so the extrusion shows, reflections slide across the letters and the droplets parallax.
Between scenes a chrome blob swells from a corner and floods the whole frame, then drains away into the
opposite corner revealing the next scene.

Usage: python3 scripts/make_m51.py --content content.json [--out engine/m51.html]
Then: python3 scripts/make_offline.py engine/m51.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m51.html --start 0 --end <total> -o ../results/motion/51_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines of chrome text, stacked and centred. A string, or an object:                       required
             text             the words (wraps and shrinks to fit)                                 required
             color            tint of the chrome: silver | cyan | magenta | gold | lime | violet | red |
                              blue | "#rrggbb"                                                     default silver
             highlight        a word/phrase inside text, filled with coloured chrome                optional
             highlight_color  same names or hex                                         default: rotates per scene
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat dark-glass card; the lines are joined into one compact chrome title
           above it, +2.4 s default length:                                                    optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Harga"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Mula"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"lines":[{"text":"Kualiti yang terasa","highlight":"terasa","highlight_color":"gold"},"Bukan sekadar dilihat"]},
    {"lines":["Dari idea ke produk"],"broll":{"type":"timeline","points":[
      {"year":"2019","label":"Idea"},{"year":"2022","label":"Prototaip"},{"year":"2025","label":"Lancar"}]}},
    {"lines":["Rasa sendiri"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 120 characters in one line, 40 per line with 6 lines).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

INK = '#eef1f6'
TINTS = {'silver': '#c9ced8', 'cyan': '#36d6ff', 'magenta': '#ff4fd8', 'gold': '#ffc14d', 'lime': '#9dff5a',
         'violet': '#9b7bff', 'red': '#ff5a5f', 'blue': '#4f8bff'}
COLORS = dict(TINTS, white='#ffffff', grey='#c9ced8', gray='#c9ced8', pink='#ff4fd8', yellow='#ffc14d', green='#9dff5a', purple='#9b7bff')
ROTATE = ('cyan', 'magenta', 'gold', 'lime', 'violet')
LH = 1.1


def width(text, px, wt=800):     # Syne ExtraBold, conservative em estimate
    return sum(.3 if c == ' ' else .34 if c in ".,:;!'|`iIl1" else 1.0 if c in 'MWmw' else .8 if c.isupper() or c.isdigit() else .66
               for c in text) * px * 1.04


# b-roll look (scripts/broll_lib.py): graphite tiles with a polished top edge on dark glass
THEME = dict(font='"Syne",sans-serif', ink=INK, accent=TINTS['cyan'], accent2='#c3cad6', warm=TINTS['magenta'], gold=TINTS['gold'],
             ok='#5cf2b5', card='#1d2027', card_line='#3d424d', radius=.22, label_weight=700, year_weight=800,
             shadow='0 14px 30px rgba(0,0,0,.45),inset 0 2px 0 rgba(255,255,255,.22)', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(TINTS)} or a hex like #36d6ff')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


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
        acc = TINTS[ROTATE[(i - 1) % len(ROTATE)]]
        cards = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 200: text = text[:199].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            cards.append({'text': text, 'tint': color(ln.get('color'), lw, 'color'), 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'cards': cards, 'seconds': secs, 'broll': broll})
    return out


# ---------------------------------------------------------------- text fit (from make_m45)
def words_of(c):
    t, a, b = c['text'], -1, -1
    if c['hl']:
        a = t.lower().index(c['hl'].lower()); b = a + len(c['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wlen(wt, hl, px):
    return width(wt, px)


def wrap(words, px, maxw):
    rows, cur, cw = [], [], 0
    sp = width(' ', px)
    for wt, hl in words:
        ww = wlen(wt, hl, px)
        if ww > maxw:
            while len(wt) > 1 and wlen(wt + '…', hl, px) > maxw: wt = wt[:-1]
            wt += '…'; ww = wlen(wt, hl, px)
        if cur and cw + sp + ww > maxw:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def fit_body(c, tw, th, pmax, pmin=24):
    words = words_of(c)
    px = pmax
    while True:
        rows = wrap(words, px, tw)
        whole = all(wlen(wt, hl, px) <= tw for wt, hl in words)
        if (len(rows) * px * LH <= th and whole) or px <= pmin: break
        px -= 2
    maxrows = max(1, int(th / (px * LH)))
    if len(rows) > maxrows:
        rows = rows[:maxrows]
        last = rows[-1]
        sp = width(' ', px)
        while len(last) > 1 and sum(wlen(w_, h_, px) for w_, h_ in last) + sp * (len(last) - 1) + width('…', px) > tw: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?…') + '…'
    return px, rows


def chrome(tint):
    a = [mix(c, tint, .38) for c in ('#ffffff', '#dfe4ec', '#6f7787', '#f4f7fb', '#aeb5c1')] if tint else ['#ffffff', '#dfe4ec', '#6f7787', '#f4f7fb', '#aeb5c1']
    return f'linear-gradient(180deg,{a[0]} 0%,{a[1]} 22%,{a[2]} 30%,{a[3]} 42%,{a[4]} 50%,{a[0]} 62%,{a[1]} 72%,{a[2]} 80%,{a[3]} 92%,{a[4]} 100%)'


def rows_html(rows, c, face):
    hlbg = (f'background-image:linear-gradient(180deg,#ffffff 0%,#8c94a3 22%,#f3f6fa 32%,#c2c8d2 50%,{mix(c["hlc"], "#ffffff", .6)} 50%,'
            f'{c["hlc"]} 68%,{mix(c["hlc"], "#000000", .45)} 80%,{mix(c["hlc"], "#ffffff", .5)} 90%,{c["hlc"]} 100%)') if face else ''
    rs = f' style="background-image:{chrome(c["tint"])}"' if face else ''
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run: parts.append(f'<b class="hl" style="{hlbg}">{" ".join(run)}</b>'); run = []
            if wt: parts.append(html.escape(wt))
        out.append(f'<span class="row"{rs}>' + ' '.join(parts) + '</span>')
    return ''.join(out)


def line_html(lid, c, px, rows, top):
    lh = px * LH
    body = f'font-size:{px}px;line-height:{lh:.0f}px'
    ex = ''.join(f'<div class="lf ex" style="{body};transform:translateZ({-k * 3}px);color:{mix("#3d434f", "#07080b", k / 7)}">{rows_html(rows, c, False)}</div>'
                 for k in range(7, 0, -1))
    return (f'<div class="ln" id="l{lid}" style="top:{top:.0f}px;height:{len(rows) * lh:.0f}px">{ex}'
            f'<div class="lf fc" style="{body}">{rows_html(rows, c, True)}</div></div>')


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
CORNERS = (((930, 160), (150, 930)), ((150, 150), (930, 930)))


def build(scenes):
    for sc in scenes:
        br = sc['broll']
        chars = sum(len(c['text']) for c in sc['cards'])
        nat = 1.8 + chars / 14 + 0.35 * len(sc['cards']) + (2.4 if br else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(5151)
    js, pre, scs, bcss = [], [], [], ''
    A = js.append
    hide = lambda sel, props: pre.append(f'gsap.set("{sel}",{props});tl.set("{sel}",{props},0);')
    K = [[], []]     # blob keyframes [t, x, y, r]
    WP = []          # wipes [t0, t1, t2, x0, y0, x1, y1]

    # droplets: small chrome spheres at different depths (parallax with the camera sway)
    drops = []
    for k in range(9):
        z = int(-700 + rnd() * 900); s = int(16 + rnd() * 38)
        x, y = int(60 + rnd() * 960), int(60 + rnd() * 960)
        drops.append(f'<div class="dr" id="dr{k}" style="left:{x}px;top:{y}px;width:{s}px;height:{s}px;transform:translateZ({z}px)"></div>')
        per = 2.5 + rnd() * 2.5
        A(f'tl.fromTo("#dr{k}",{{y:0}},{{y:{(rnd() - .5) * 90:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);')
    A(f'tl.fromTo("#cam",{{rotationY:-6,rotationX:3}},{{rotationY:6,rotationX:-3,duration:4.2,ease:"sine.inOut",yoyo:true,repeat:{int(total / 4.2) + 1},immediateRender:false}},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.7,ease:"power1.out",immediateRender:false},0);')

    start, ns = 0.0, len(scenes)
    for si, sc in enumerate(scenes):
        d, br, last = sc['dur'], sc['broll'], si == ns - 1
        end = start + d
        n = len(sc['cards'])
        cs = CORNERS[si % 2]
        R = 200 if br else 240 if n <= 3 else 175
        for b in (0, 1):
            (x, y), dx = cs[b], (1 if b == 0 else -1) * 26
            K[b] += [[round(start, 3), x, y, R], [round(end - .001, 3), x - dx, y + dx, R * 1.06]]
        if not last:
            o, t = cs[0], CORNERS[(si + 1) % 2][1]
            WP.append([round(end - .45, 3), round(end, 3), round(end + .45, 3), o[0], o[1], t[0], t[1]])
        if si:
            hide(f'#sc{si}', '{opacity:0}')
            A(f'tl.set("#sc{si}",{{opacity:1}},{start:.2f});')
        if not last:
            A(f'tl.set("#sc{si}",{{opacity:0}},{end:.2f});')
        lines, inner = [], ''
        if br:
            c = {'text': ' '.join(x['text'] for x in sc['cards']), 'hl': None, 'tint': sc['cards'][0]['tint'], 'hlc': '#ffffff'}
            px, rows = fit_body(c, 920, 150, 64)
            lines.append(line_html(f'{si}_0', c, px, rows, 120 - len(rows) * px * LH / 2))
            bh_, bcss, bj = render_broll(br, si, start, d, THEME, (30, 30, 900, 800 - 60))
            inner = f'<div class="brc" id="bc{si}">{bh_}</div>'
            hide(f'#bc{si}', '{opacity:0}')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:80,scaleX:.9,scaleY:.7}},{{opacity:1,y:0,scaleX:1,scaleY:1,duration:.8,ease:"elastic.out(1,.75)",immediateRender:false}},{start + .05:.2f});')
            A(bj.rstrip('\n'))
            starts = [start + .2]
        else:
            h = min(300, (900 - 24 * (n - 1)) / n)
            fits = [fit_body(c, 900, h, min(124, int(h * .78))) for c in sc['cards']]
            hs = [len(r) * p * LH for p, r in fits]
            y = 540 - (sum(hs) + 24 * (n - 1)) / 2
            for j, (c, (px, rows)) in enumerate(zip(sc['cards'], fits)):
                lines.append(line_html(f'{si}_{j}', c, px, rows, y)); y += hs[j] + 24
            stg = min(.4, max(.08, (.6 * d - .25) / max(1, n - 1)))
            starts = [start + .25 + j * stg for j in range(n)]
        for j, t0 in enumerate(starts):
            lid = f'#l{si}_{j}'
            hide(f'{lid} .lf', '{opacity:0}')
            A(f'tl.fromTo("{lid}",{{y:90,scaleY:1.6,scaleX:.82}},{{y:0,scaleY:1,scaleX:1,duration:1.0,ease:"elastic.out(1,.55)",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("{lid} .lf",{{opacity:0}},{{opacity:1,duration:.25,ease:"power1.out",immediateRender:false}},{t0:.2f});')
            if not br and sc['cards'][j]['hl']:
                A(f'tl.fromTo("{lid} .hl",{{backgroundPosition:"0% 0%"}},{{backgroundPosition:"0% 100%",duration:.7,ease:"power2.inOut",immediateRender:false}},{t0 + .6:.2f});')
        A(f'tl.fromTo("#sc{si} .fc .row",{{backgroundPosition:"0% 0%"}},{{backgroundPosition:"0% 100%",duration:{d:.2f},ease:"none",immediateRender:false}},{start:.2f});')
        per = 2.4
        A(f'tl.fromTo("#tx{si}",{{rotationY:-12,rotationX:7}},{{rotationY:12,rotationX:-5,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{int(d / per) + 1},immediateRender:false}},{start:.2f});')
        scs.append(f'<div class="sc" id="sc{si}"><div class="tx" id="tx{si}">{"".join(lines)}</div>{inner}</div>')
        start = end

    draw = ('const K=' + json.dumps(K, separators=(',', ':')) + ',WP=' + json.dumps(WP, separators=(',', ':')) + ';' + DRAW)
    if bcss: bcss += ('.brc{position:absolute;left:60px;top:240px;width:960px;height:800px;border-radius:40px;transform-origin:50% 0;'
                      'background:linear-gradient(160deg,#2a2e37 0%,#15171d 55%,#1d2028 100%);border:2px solid rgba(255,255,255,.16);'
                      'box-shadow:0 30px 60px rgba(0,0,0,.55),inset 0 2px 0 rgba(255,255,255,.25)}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{DROPS}', '\n'.join(drops))
            .replace('{SCENES}', '\n'.join(scs)).replace('{JS}', ''.join(pre) + '\n' + '\n'.join(js) + '\n' + draw))
    return total, page


# blob outline: radius rippled by 3 travelling harmonics, closed Catmull-Rom curve; all from the timeline time
DRAW = r'''
const $=i=>document.getElementById(i);
function shape(cx,cy,R,t,ph){const N=28,P=[];for(let i=0;i<N;i++){const a=i/N*6.2832,
r=R*(1+.085*Math.sin(2*a+1.3*t+ph)+.06*Math.sin(3*a-.9*t+2*ph)+.035*Math.sin(5*a+2.1*t+3*ph));P.push([cx+r*Math.cos(a),cy+r*Math.sin(a)]);}
let d="M"+P[0][0].toFixed(1)+" "+P[0][1].toFixed(1);for(let i=0;i<N;i++){const p0=P[(i+N-1)%N],p1=P[i],p2=P[(i+1)%N],p3=P[(i+2)%N];
d+="C"+(p1[0]+(p2[0]-p0[0])/6).toFixed(1)+" "+(p1[1]+(p2[1]-p0[1])/6).toFixed(1)+" "+(p2[0]-(p3[0]-p1[0])/6).toFixed(1)+" "+(p2[1]-(p3[1]-p1[1])/6).toFixed(1)+" "+p2[0].toFixed(1)+" "+p2[1].toFixed(1);}
return d+"Z";}
const sm=u=>u<=0?0:u>=1?1:u*u*(3-2*u);
function at(k,t){let i=0;while(i<k.length-2&&k[i+1][0]<=t)i++;const a=k[i],b=k[i+1]||a,u=sm((t-a[0])/Math.max(b[0]-a[0],1e-6));
return [a[1]+(b[1]-a[1])*u,a[2]+(b[2]-a[2])*u,a[3]+(b[3]-a[3])*u];}
const M={t:0};
function draw(){const t=M.t;$("chr").setAttribute("gradientTransform","rotate("+(t*16).toFixed(2)+" 540 540)");
for(let b=0;b<2;b++){const p=at(K[b],t),ph=b*2.1;$("bl"+b).setAttribute("d",shape(p[0],p[1],p[2],t,ph));
$("bs"+b).setAttribute("d",shape(p[0]-p[2]*.24,p[1]-p[2]*.28,p[2]*.34,t*1.4,ph+1));$("bb"+b).setAttribute("d",shape(p[0],p[1],p[2]*.97,t,ph));}
let w="M0 0";for(const q of WP){if(t>=q[0]&&t<=q[2]){const g=t<=q[1]?sm((t-q[0])/(q[1]-q[0])):1-sm((t-q[1])/(q[2]-q[1])),
f=t<=q[1]?0:sm((t-q[1])/(q[2]-q[1]));w=shape(q[3]+(q[5]-q[3])*f,q[4]+(q[6]-q[4])*f,40+2000*g,t,.7);}}$("wp").setAttribute("d",w);}
draw();tl.to(M,{t:TOTAL,duration:TOTAL,ease:"none",onUpdate:draw},0);
'''

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Syne:wght@700;800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#0b0c10;font-family:"Syne",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse 75% 65% at 50% 42%,#30343e 0%,#1a1c22 55%,#08090c 100%);
 perspective:1400px;perspective-origin:50% 48%}
#floor{position:absolute;left:0;top:700px;width:1080px;height:380px;background:linear-gradient(180deg,transparent,rgba(160,175,200,.07) 40%,transparent)}
#liq,#wipe{position:absolute;left:0;top:0}
#cam,.tx,.ln{transform-style:preserve-3d}
#cam{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-origin:540px 540px}
.dr{position:absolute;border-radius:50%;background:radial-gradient(circle at 34% 30%,#ffffff 0 12%,#9aa2b0 30%,#1b1e25 62%,#e6eaf1 88%,#5b6270 100%);
 box-shadow:0 10px 18px rgba(0,0,0,.45)}
.sc{position:absolute;left:0;top:0;width:1080px;height:1080px}
.tx{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-origin:540px 540px}
.ln{position:absolute;left:0;width:1080px;transform-origin:50% 100%}
.lf{position:absolute;left:0;top:0;width:1080px;text-align:center;white-space:nowrap;font-weight:800;letter-spacing:-.01em}
.row{display:block}
.fc .row,.fc .hl{-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent;background-size:100% 220%}
.fc .hl{background-size:100% 200%;background-position:0% 0%}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="floor"></div>
<svg id="liq" width="1080" height="1080" viewBox="0 0 1080 1080"><defs>
<linearGradient id="chr" gradientUnits="userSpaceOnUse" x1="0" y1="140" x2="0" y2="940">
<stop offset="0" stop-color="#0d0f14"/><stop offset=".16" stop-color="#f5f7fb"/><stop offset=".27" stop-color="#7b8392"/><stop offset=".4" stop-color="#16181e"/>
<stop offset=".52" stop-color="#dfe4ec"/><stop offset=".62" stop-color="#ffffff"/><stop offset=".76" stop-color="#555c69"/><stop offset=".88" stop-color="#e9edf3"/><stop offset="1" stop-color="#14161b"/></linearGradient>
<radialGradient id="spec"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".55" stop-color="#fff" stop-opacity=".25"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
</defs>
<path id="bl0" fill="url(#chr)"/><path id="bb0" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="3"/><path id="bs0" fill="url(#spec)"/>
<path id="bl1" fill="url(#chr)"/><path id="bb1" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="3"/><path id="bs1" fill="url(#spec)"/>
</svg>
<div id="cam">
{DROPS}
</div>
{SCENES}
<svg id="wipe" width="1080" height="1080" viewBox="0 0 1080 1080"><path id="wp" fill="url(#chr)" stroke="rgba(255,255,255,.6)" stroke-width="4"/></svg>
<div id="fade" style="position:absolute;inset:0;background:#08090c"></div>
</div>
</div>
<script>
window.__timelines=window.__timelines||{};
const tl=gsap.timeline({paused:true});
const TOTAL={TOTAL};
{JS}
tl.to({},{duration:.01},{TOTAL}-.01);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 51 3D Chrome Cair (liquid chrome) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm51.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
