#!/usr/bin/env python3
"""Style 17: festive Hari Raya motion graphic (no footage, silent), 1:1 1080x1080.
Deep green and gold: woven ketupat swaying on strings at the top, a row of bamboo pelita with flickering, glowing
flames along the bottom, gold confetti drifting down all the time and bursting out at every new scene.
Lines in Lobster pop in with a bounce; an optional starburst promo badge spins in.

Usage: python3 scripts/make_m17.py --content content.json [--out engine/m17.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m17.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                        required
  seconds  scene length, 2-15                                                     optional; default from text
  badge    short promo text in a gold starburst badge, 1-3 words,                 optional
           e.g. "Diskaun 30%", "Percuma!", "Raya Sale"
  broll    an animated cutaway in gold-on-green Raya style; the lines become a small title on top:  optional
           a scene has badge OR broll. First element ~0.35 s in, the rest land by ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words                                                      required
  color            cream | gold | white | green | red | orange | pink | "#rrggbb" default cream
  highlight        a word/phrase inside text, drawn in highlight_color            optional
  highlight_color  colour for highlight                                           default gold
Example:
  {"scenes": [
    {"lines": ["Selamat", {"text": "Hari Raya", "color": "gold"}, "Aidilfitri"]},
    {"lines": ["Baju raya", {"text": "semua saiz", "highlight": "semua"}], "badge": "Diskaun 30%"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so it stays in the frame;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'cream': '#fff4d6', 'gold': '#ffcf4a', 'white': '#ffffff', 'green': '#7fe08a', 'red': '#ff5a4e',
          'orange': '#ff9a3c', 'pink': '#ff8fb3', 'yellow': '#ffe066', 'black': '#0a0a0a', 'grey': '#c9d3c9', 'gray': '#c9d3c9'}
CREAM, GOLD = COLORS['cream'], COLORS['gold']

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'lobster': '22 26 35 66 55 80 68 20 44 41 52 44 22 29 26 31 55 32 49 51 48 52 50 46 50 49 27 28 36 52 36 44 69 67 64 50 66 46 46 58 67 38 54 60 38 79 67 67 57 67 60 57 48 72 62 96 62 62 54 40 36 40 42 44 20 47 44 34 48 37 27 48 45 21 21 47 21 70 45 49 47 49 38 32 28 46 41 66 50 46 43 35 53 35 43',
      'poppins': '24 35 36 89 65 83 78 20 49 49 52 67 25 58 26 49 65 36 57 60 66 64 64 55 64 63 26 32 58 74 57 54 105 72 64 77 72 53 53 77 72 28 57 66 46 90 74 79 61 79 64 61 58 70 71 102 69 64 58 50 76 50 68 79 27 68 68 60 68 62 35 68 66 28 28 58 28 105 66 64 68 68 40 55 39 66 60 84 54 61 48 51 31 51 59'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
TEXT_W = 900


# b-roll look (scripts/broll_lib.py): Lobster labels, gold on deep green, glowing like the pelita
THEME = dict(font='"Lobster",cursive', ink=CREAM, accent=GOLD, accent2='#7fe08a', warm='#ff9a3c', gold='#ffe066', ok='#2f9a4a',
             card='#0b5a30', card_line='#ffcf4a', line='#2c7a45', muted='#e8c96a', paper='#0a4f2a', paper_dot='#16703c',
             paper_line='#ffcf4a', wave='#2f9a4a', shadow='0 12px 30px rgba(0,0,0,.45),0 0 26px rgba(255,207,74,.25)',
             drop='drop-shadow(0 6px 8px rgba(0,0,0,.45))', glow='rgba(255,200,80,.55)', radius=.22, stroke=1.1,
             ease_in='back.out(2.4)', label_weight=400, year_weight=400, tracking='0', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, font='lobster'):
    return sum(W[font].get(c, 60) for c in text) * px / 100 * 1.05


def fit(text, maxw, best, minimum, font='lobster'):
    px = min(best, int(maxw / max(width(text, 1, font), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, font) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ffcf4a")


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or CREAM,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or GOLD})
        badge = sc.get('badge')
        if badge is not None and (not isinstance(badge, str) or not badge.strip()): die(f'{w}: "badge" must be a short non-empty string like "Diskaun 30%"')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and badge: die(f'{w}: use only one of "badge" or "broll"')
        out.append({'lines': items, 'seconds': secs, 'badge': ' '.join(badge.split()) if badge else None, 'broll': broll})
    return out


def rng(seed):
    """Deterministic pseudo-random numbers (no Math.random in the page)."""
    x = seed
    while True:
        x = (x * 1103515245 + 12345) & 0x7fffffff
        yield x / 0x7fffffff


def ketupat(i):
    cells = ''
    for r in range(4):
        for c in range(4):
            cells += f'<rect x="{c * 25}" y="{r * 25}" width="25" height="25" fill="{"#f2cf4d" if (r + c) % 2 else "#2f9a4a"}" stroke="#1d5e2c" stroke-width="2.5"/>'
    return (f'<svg width="150" height="320" viewBox="-75 -150 150 320"><line x1="0" y1="-150" x2="0" y2="-62" stroke="#e8c96a" stroke-width="3"/>'
            f'<g transform="rotate(45) translate(-50,-50)">{cells}<rect width="100" height="100" fill="none" stroke="#1d5e2c" stroke-width="4"/></g>'
            f'<path d="M0 70C-6 100 -18 120 -12 160M0 70C8 98 20 118 14 156" stroke="#f2cf4d" stroke-width="6" fill="none" stroke-linecap="round"/></svg>')


def pelita(h):
    nodes = ''.join(f'<rect x="-11" y="{-h + 60 + k * 70}" width="22" height="5" fill="#7a5a22"/>' for k in range(int((h - 60) / 70) + 1))
    return (f'<svg width="120" height="{h + 120}" viewBox="-60 {-h - 110} 120 {h + 120}">'
            f'<rect x="-9" y="{-h + 30}" width="18" height="{h}" rx="5" fill="#c99a45"/>{nodes}'
            f'<path d="M-20 {-h + 34}H20L15 {-h + 6}H-15Z" fill="#3b2a12"/><rect x="-4" y="{-h - 6}" width="8" height="14" fill="#1c140a"/></svg>')


def line_html(l, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0: inner = html.escape(t)
    else: inner = html.escape(t[:k]) + f'<span style="color:{l["hlc"]}">' + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):])
    return f'<div class="ln" id="{lid}" style="font-size:{l["px"]}px;color:{l["color"]}">{inner}</div>'


def starburst(n=18, r0=104, r1=124):
    pts = ' '.join(f'{(r1 if k % 2 == 0 else r0) * math.cos(math.pi * k / n):.1f},{(r1 if k % 2 == 0 else r0) * math.sin(math.pi * k / n):.1f}' for k in range(2 * n))
    return (f'<svg width="260" height="260" viewBox="-130 -130 260 260"><polygon points="{pts}" fill="#ffcf4a"/>'
            f'<circle r="92" fill="none" stroke="#a5281f" stroke-width="3" stroke-dasharray="2 8" stroke-linecap="round"/></svg>')


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (8 if sc['badge'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.4, 1.8 + chars / 13 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    R = rng(17)
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        auto = ({1: 96, 2: 80, 3: 64, 4: 54, 5: 46, 6: 40} if sc['broll'] else {1: 180, 2: 150, 3: 124, 4: 102, 5: 86, 6: 74})[n]
        for l in lines: l['px'] = fit(l['text'], TEXT_W, auto, 30 if sc['broll'] else 44)[1]
        common = min(l['px'] for l in lines)   # one size per block; a line is only cut below the minimum size
        budget = 150 if sc['broll'] else 560 - (230 if sc['badge'] else 0)
        common = int(min(common, budget / (n * 1.12)))
        for l in lines:
            l['text'], l['px'] = fit(l['text'], TEXT_W, common, common)[0], common
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        badge = ''
        if sc['badge']:
            words = sc['badge'].upper().split()
            best = None
            for nr in range(1, min(3, len(words)) + 1):        # split into 1-3 rows, keep the split that allows the biggest text
                cut = [round(len(words) * r / nr) for r in range(nr + 1)]
                rows = [' '.join(words[cut[r]:cut[r + 1]]) for r in range(nr)]
                px = min(min(fit(r, 180, 50, 20, 'poppins')[1] for r in rows), int(150 / (nr * 1.05)))
                if best is None or px > best[0]: best = (px, rows)
            bpx, rows = best
            rows = [fit(r, 180, bpx, bpx, 'poppins')[0] for r in rows]
            badge = (f'<div class="badge" id="{p}g">{starburst()}<div class="bt" style="font-size:{bpx}px">'
                     + '<br>'.join(html.escape(r) for r in rows) + '</div></div>')
        bh = ''
        if sc['broll']:     # small title under the ketupat, cutaway between it and the pelita row
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (90, 450, 900, 360))
            js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="blk" id="{p}b"'
                 + (' style="top:0;height:1080px;justify-content:flex-start;padding-top:280px"' if bh else '') + '>'
                 + ''.join(line_html(l, f'{p}t{j}') for j, l in enumerate(lines)) + badge + bh + '</div></div>\n')
        k = min(1.0, (d - 1.0) / (.5 + .28 * n + 1.0))
        t = s + .2 * k
        for j in range(n):
            js += f'tl.fromTo("#{p}t{j}",{{scale:.3,opacity:0,y:40}},{{scale:1,opacity:1,y:0,duration:.6,ease:"back.out(2.4)",immediateRender:false}},{t:.2f});\n'
            t += .28 * k
        if badge:
            js += f'tl.fromTo("#{p}g",{{scale:0,rotate:-200}},{{scale:1,rotate:-8,duration:.8,ease:"back.out(1.8)",immediateRender:false}},{t + .1:.2f});\n'
            js += f'tl.fromTo("#{p}g svg",{{rotate:0}},{{rotate:40,duration:{d},ease:"none",immediateRender:false}},{s});\n'
        if si < N - 1:
            js += f'tl.to("#{p}b",{{scale:.85,opacity:0,duration:.3,ease:"power2.in"}},{s + d - .32:.2f});\n'
        # confetti burst from the centre at every scene start
        for b in range(22):
            a = 2 * math.pi * (b + next(R) * .6) / 22
            dist = 260 + 260 * next(R)
            js += (f'tl.fromTo("#bu{b}",{{x:0,y:0,opacity:1,rotate:0,scale:1}},{{x:{dist * math.cos(a):.0f},y:{dist * math.sin(a) + 160:.0f},rotate:{int(360 * next(R)) + 180},'
                   f'opacity:0,scale:.6,duration:1.4,ease:"power2.out",immediateRender:false}},{s + .05:.2f});\n')
        start += d

    # falling confetti: each piece loops top to bottom for the whole video
    conf, cjs = '', ''
    cols = ['#ffcf4a', '#ffe9a8', '#ffffff', '#7fe08a', '#ff5a4e', '#ffb13b']
    for c in range(38):
        x = int(1080 * next(R)); w_ = 10 + int(10 * next(R)); h_ = 14 + int(12 * next(R))
        shape = 'border-radius:50%' if c % 4 == 0 else ''
        conf += f'<i class="cf" id="cf{c}" style="left:{x}px;width:{w_}px;height:{h_ if c % 4 else w_}px;background:{cols[c % 6]};{shape}"></i>'
        fall = 5.5 + 4 * next(R)
        t0 = -fall * next(R)
        drift = int(140 * (next(R) - .5))
        while t0 < total:
            st = max(0.0, t0)
            frac0 = (st - t0) / fall
            dur = min(fall - (st - t0), total - st)
            frac1 = (st + dur - t0) / fall
            y0, y1 = -40 + 1160 * frac0, -40 + 1160 * frac1
            cjs += (f'tl.fromTo("#cf{c}",{{y:{y0:.0f},x:{drift * frac0:.0f},rotate:{int(720 * frac0)},rotateX:{int(540 * frac0)}}},'
                    f'{{y:{y1:.0f},x:{drift * frac1:.0f},rotate:{int(720 * frac1)},rotateX:{int(540 * frac1)},duration:{round(st + dur, 2) - round(st, 2):.2f},ease:"none",immediateRender:false}},{round(st, 2):.2f});\n')
            t0 += fall
    burst = ''.join(f'<i class="bu" id="bu{b}" style="background:{cols[b % 6]};{"border-radius:50%;" if b % 3 == 0 else ""}"></i>' for b in range(22))

    # ketupat on strings + pelita row
    kets = ''
    for i, (x, drop) in enumerate(((150, -60), (390, -10), (690, -30), (930, -70))):
        kets += f'<div class="ket" id="k{i}" style="left:{x - 75}px;top:{drop - 30}px">{ketupat(i)}</div>'
        per = 1.6 + .35 * i
        cjs += (f'tl.fromTo("#k{i}",{{rotate:{-7 + i}}},{{rotate:{7 - i},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);\n')
    pels = ''
    for i, (x, h) in enumerate(((70, 120), (210, 170), (350, 110), (540, 150), (730, 110), (870, 170), (1010, 120))):
        pels += (f'<div class="pel" style="left:{x - 60}px;top:{1080 - h - 110}px;height:{h + 120}px">{pelita(h)}'
                 f'<div class="glow" id="pg{i}"></div><div class="flame" id="pf{i}"></div></div>')
        per = .28 + .07 * (i % 3)
        cjs += f'tl.fromTo("#pf{i}",{{scaleY:.86,scaleX:1.06,rotate:-4}},{{scaleY:1.14,scaleX:.94,rotate:4,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);\n'
        cjs += f'tl.fromTo("#pg{i}",{{opacity:.55,scale:.92}},{{opacity:.95,scale:1.08,duration:{per * 2.3:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / (per * 2.3)) + 1},immediateRender:false}},0);\n'
    cjs += 'tl.fromTo(".pel",{y:220},{y:0,duration:.9,stagger:.07,ease:"back.out(1.3)",immediateRender:false},0);\n'
    cjs += 'tl.fromTo(".ket",{y:-420},{y:0,duration:1.1,stagger:.12,ease:"bounce.out",immediateRender:false},0);\n'
    js = 'gsap.set(".pel",{y:220});gsap.set(".ket",{y:-420});tl.set(".pel",{y:220},0);tl.set(".ket",{y:-420},0);' + ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    return total, PAGE.format(total=total, body=body, js=js + cjs, conf=conf, burst=burst, kets=kets, pels=pels, bcss=bcss)


LATTICE = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='80' height='80'>"
           "<path d='M40 0L80 40L40 80L0 40Z' fill='none' stroke='%23ffcf4a' stroke-width='1.5'/><circle cx='40' cy='40' r='3' fill='%23ffcf4a'/></svg>\")")

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#073d22}}
#bg{{position:absolute;inset:0;background:radial-gradient(circle at 50% 42%,#178a4a 0%,#0b5a30 45%,#05301a 100%)}}
#lat{{position:absolute;inset:0;background-image:''' + LATTICE + ''';background-size:80px 80px;opacity:.08}}
#warm{{position:absolute;left:-100px;right:-100px;bottom:-260px;height:620px;background:radial-gradient(ellipse at 50% 100%,rgba(255,170,60,.45),rgba(255,170,60,0) 65%)}}
#topband{{position:absolute;left:0;top:0;width:1080px;height:14px;background:repeating-linear-gradient(90deg,#ffcf4a 0 40px,#0b5a30 40px 52px)}}
.ket{{position:absolute;width:150px;height:320px;transform-origin:75px 0}}
.pel{{position:absolute;width:120px}} .pel svg{{position:absolute;left:0;top:0}}
.flame{{position:absolute;left:47px;top:62px;width:26px;height:46px;border-radius:50% 50% 50% 50%/62% 62% 38% 38%;
  background:radial-gradient(ellipse at 50% 72%,#fffbe0 0%,#ffd84a 38%,#ff8a1f 75%,rgba(255,90,20,0) 100%);transform-origin:50% 90%}}
.glow{{position:absolute;left:-40px;top:-8px;width:200px;height:200px;border-radius:50%;background:radial-gradient(circle,rgba(255,200,80,.55),rgba(255,160,40,0) 65%)}}
.cf{{position:absolute;top:0;border-radius:2px;opacity:.9}}
.bu{{position:absolute;left:534px;top:470px;width:14px;height:20px;border-radius:2px;opacity:0}}
.scene{{position:absolute;inset:0}}
.blk{{position:absolute;left:0;width:1080px;top:250px;height:600px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.ln{{font-family:"Lobster",cursive;line-height:1.1;white-space:nowrap;text-shadow:0 5px 0 #073d22,0 10px 28px rgba(0,0,0,.45)}}
.badge{{position:relative;width:260px;height:260px;margin-top:6px;transform:rotate(-8deg)}} .badge svg{{position:absolute;left:0;top:0}}
.bt{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;font-family:"Poppins",sans-serif;font-weight:600;color:#7d1d16;line-height:1.05;letter-spacing:.02em}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="bg"></div><div id="lat"></div><div id="warm"></div>{kets}<div id="topband"></div>
{body}{pels}{burst}{conf}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 17 festive Raya motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm17.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
