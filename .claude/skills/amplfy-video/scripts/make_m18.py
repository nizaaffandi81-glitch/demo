#!/usr/bin/env python3
"""Style 18: luxury black and gold motion graphic (no footage, silent), 1:1 1080x1080. For premium products.
Near-black backdrop with a warm glow, a fine double gold art-deco frame that draws itself open, slow gold dust.
Lines in Cinzel with a metallic gold gradient open slowly from the centre while their letter spacing settles,
then a bright shine sweeps across the gold. Optional small spaced-caps kicker and a gold line emblem per scene.

Usage: python3 scripts/make_m18.py --content content.json [--out engine/m18.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m18.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                        required
  seconds  scene length, 2-15                                                     optional; default from text
  kicker   small spaced-caps label above the lines, 1-4 words                     optional
           e.g. "Edisi Terhad", "Koleksi 2026"
  emblem   gold line icon above the lines: diamond | crown | star | laurel        optional
  broll    an animated cutaway in fine gold line work on black; the lines become a small title on top:  optional
           a scene has emblem OR broll. First element ~0.35 s in, the rest land by ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words (Cinzel shows lowercase as small capitals)           required
  color            gold | champagne | ivory | white | rose | silver | bronze | red | "#rrggbb"
                   default gold (gold = metallic gradient, the rest are solid)
  highlight        a word/phrase inside text, drawn in highlight_color            optional
  highlight_color  colour for highlight                                           default ivory
Example:
  {"scenes": [
    {"lines": ["Keharuman", {"text": "yang abadi", "highlight": "abadi"}], "kicker": "Koleksi Baru", "emblem": "diamond"},
    {"lines": ["Hanya 100 unit", {"text": "di seluruh negara", "color": "champagne"}], "emblem": "crown"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so it stays inside the
frame; below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'gold': 'GOLD', 'champagne': '#f3dfae', 'ivory': '#fbf5e6', 'white': '#ffffff', 'rose': '#e9b29c',
          'silver': '#d6d9de', 'bronze': '#c58a4e', 'red': '#d9443a', 'black': '#0a0a0a'}
EMBLEMS = ('diamond', 'crown', 'star', 'laurel')

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'cinzel': '25 27 36 57 56 74 81 20 42 42 39 48 23 38 22 43 65 39 62 56 62 55 63 54 60 63 22 23 49 48 48 46 99 72 67 78 83 63 60 84 86 39 38 76 62 95 87 88 66 88 75 58 67 82 73 97 73 70 66 42 43 42 55 50 54 64 60 68 75 56 53 73 75 35 34 67 55 86 78 78 59 77 66 51 60 70 64 87 65 64 61 38 26 38 49'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
TEXT_W, LS = 840, .08          # usable width inside the frame; letter spacing in em


# b-roll look (scripts/broll_lib.py): Cinzel, gold line icons on black, sharp deco corners, soft gold glow
THEME = dict(font='"Cinzel",serif', ink='#f3dfae', accent='#d8aa48', accent2='#a5741f', warm='#c58a4e', gold='#f0cd76', ok='#e8c66e',
             card='#0f0c08', card_line='#b98a32', line='#3a2c14', muted='#c99a3c', paper='#0c0a07', paper_dot='#2a2010',
             paper_line='#b98a32', wave='#5a4520', shadow='0 0 0 6px rgba(15,12,8,.9),0 0 0 7px rgba(232,198,110,.4),0 18px 40px rgba(0,0,0,.7)',
             drop='drop-shadow(0 0 10px rgba(232,190,90,.4))', glow='rgba(232,190,90,.4)', icon_mode='outline', radius=.03, stroke=.6,
             ease_in='power3.out', label_weight=700, year_weight=700, tracking=f'{LS}em', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, ls=LS):
    return (sum(W['cinzel'].get(c, 70) for c in text) / 100 + ls * len(text)) * px * 1.03


def fit(text, maxw, best, minimum, ls=LS):
    px = min(best, int(maxw / max(width(text, 1, ls), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, ls) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(COLORS)} or a hex like #d4af37")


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or 'GOLD',
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['ivory']})
        kicker = sc.get('kicker')
        if kicker is not None and (not isinstance(kicker, str) or not kicker.strip()): die(f'{w}: "kicker" must be a short non-empty string like "Edisi Terhad"')
        emblem = sc.get('emblem')
        if emblem is not None:
            emblem = str(emblem).strip().lower()
            if emblem not in EMBLEMS: die(f'{w}: "emblem" must be one of {", ".join(EMBLEMS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and emblem: die(f'{w}: use only one of "emblem" or "broll"')
        out.append({'lines': items, 'seconds': secs, 'kicker': ' '.join(kicker.split()) if kicker else None, 'emblem': emblem, 'broll': broll})
    return out


def rng(seed):
    """Deterministic pseudo-random numbers (no Math.random in the page)."""
    x = seed
    while True:
        x = (x * 1103515245 + 12345) & 0x7fffffff
        yield x / 0x7fffffff


GRAD = ('<defs><linearGradient id="gg{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbeaa8"/>'
        '<stop offset=".45" stop-color="#d8aa48"/><stop offset=".55" stop-color="#a5741f"/><stop offset="1" stop-color="#f0cd76"/></linearGradient></defs>')


def emblem_svg(kind, i):
    s = f'fill="none" stroke="url(#gg{i})" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round"'
    if kind == 'diamond':
        body = (f'<path d="M-46 -14L-26 -38H26L46 -14L0 42Z" {s}/><path d="M-46 -14H46M-26 -38L-12 -14L0 -38L12 -14L26 -38M-12 -14L0 42L12 -14" {s}/>')
    elif kind == 'crown':
        body = (f'<path d="M-46 30L-52 -24L-24 2L0 -38L24 2L52 -24L46 30Z" {s}/><path d="M-44 40H44" {s}/>'
                f'<circle cx="-52" cy="-28" r="4" {s}/><circle cx="0" cy="-43" r="4" {s}/><circle cx="52" cy="-28" r="4" {s}/>')
    elif kind == 'star':
        pts = []
        for k in range(10):
            r = 44 if k % 2 == 0 else 18
            a = -math.pi / 2 + math.pi * k / 5
            pts.append(f'{r * math.cos(a):.1f},{r * math.sin(a) + 4:.1f}')
        body = f'<polygon points="{" ".join(pts)}" {s}/><circle cy="4" r="56" {s} stroke-width="1.4" stroke-dasharray="1 7"/>'
    else:  # laurel
        leaves = ''
        for side in (-1, 1):
            leaves += f'<path d="M{6 * side} 40C{40 * side} 26 {50 * side} -6 {34 * side} -40" {s}/>'
            for k in range(5):
                y = 30 - k * 16
                x = side * (14 + k * 6 + (k > 2) * (k - 2) * 3)
                leaves += (f'<path d="M{x} {y}C{x + 18 * side} {y - 4} {x + 22 * side} {y - 16} {x + 14 * side} {y - 22}'
                           f'C{x + 4 * side} {y - 16} {x} {y - 6} {x} {y}Z" {s} stroke-width="2.4"/>')
        body = leaves
    return f'<svg width="140" height="110" viewBox="-70 -55 140 110">{GRAD.format(i=i)}{body}</svg>'


def line_html(l, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1

    def span(txt, c):
        if c == 'GOLD': return f'<span class="gold">{html.escape(txt)}</span>'
        return f'<span style="-webkit-text-fill-color:{c}">{html.escape(txt)}</span>'
    if k < 0: inner = span(t, l['color'])
    else: inner = span(t[:k], l['color']) + span(t[k:k + len(hl)], l['hlc']) + span(t[k + len(hl):], l['color'])
    return (f'<div class="ln" id="{lid}" style="font-size:{l["px"]}px"><div class="base">{inner}</div>'
            f'<div class="sh" id="{lid}s" aria-hidden="true">{html.escape(t)}</div></div>')


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (6 if sc['kicker'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.8, 2.4 + chars / 12 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        auto = ({1: 76, 2: 64, 3: 54, 4: 46, 5: 40, 6: 36} if sc['broll'] else {1: 150, 2: 124, 3: 104, 4: 88, 5: 76, 6: 66})[n]
        for l in lines: l['px'] = fit(l['text'], TEXT_W, auto, 26 if sc['broll'] else 38)[1]
        common = min(l['px'] for l in lines)          # one size per block, so the block reads as a set
        budget = (190 if sc['broll'] else 640 - (130 if sc['emblem'] else 0)) - (60 if sc['kicker'] else 0)
        common = int(min(common, budget / (n * 1.25)))
        for l in lines:
            l['text'], l['px'] = fit(l['text'], TEXT_W, common, common)[0], common
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        top = ''
        if sc['emblem']:
            top += f'<div class="emb" id="{p}e">{emblem_svg(sc["emblem"], si)}<i class="glint" id="{p}gl"></i></div>'
        if sc['kicker']:
            kt, kpx = fit(sc['kicker'].upper(), 620, 30, 18, .32)
            top += (f'<div class="kick" id="{p}k" style="font-size:{kpx}px"><i class="kl"></i>'
                    f'<span>{html.escape(kt)}</span><i class="kl"></i></div>')
        bh = ''
        if sc['broll']:     # small title at the top of the frame, cutaway below it
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (110, 390, 860, 560))
            js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="blk" id="{p}b"'
                 + (' style="top:0;height:1080px;justify-content:flex-start;padding-top:120px"' if bh else '') + '>'
                 + top + ''.join(line_html(l, f'{p}t{j}') for j, l in enumerate(lines))
                 + f'<div class="rule" id="{p}r"></div>{bh}</div></div>\n')
        # slow, centred reveal; compressed when the scene is short
        k = min(1.0, (d - 1.2) / (0.6 + 0.42 * n + 1.8))
        t = s + .25 * k
        if sc['emblem']:
            js += f'tl.fromTo("#{p}e",{{clipPath:"inset(100% 0% 0% 0%)",opacity:0,y:14}},{{clipPath:"inset(0% 0% 0% 0%)",opacity:1,y:0,duration:{1.4 * k:.2f},ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}gl",{{scale:0,rotate:0}},{{scale:1,rotate:90,duration:.5,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{t + 1.1 * k:.2f});\n'
            t += .45 * k
        if sc['kicker']:
            js += f'tl.fromTo("#{p}k",{{opacity:0,scaleX:1.25}},{{opacity:1,scaleX:1,duration:{1.5 * k:.2f},ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            t += .35 * k
        for j in range(n):
            js += (f'tl.fromTo("#{p}t{j}",{{clipPath:"inset(0% 50% 0% 50%)",opacity:0,scaleX:1.1,y:10}},'
                   f'{{clipPath:"inset(0% 0% 0% 0%)",opacity:1,scaleX:1,y:0,duration:{1.6 * k:.2f},ease:"power3.out",immediateRender:false}},{t:.2f});\n')
            js += (f'tl.fromTo("#{p}t{j}s",{{backgroundPosition:"100% 0%"}},{{backgroundPosition:"0% 0%",duration:{1.3 * max(k, .6):.2f},ease:"power1.inOut",immediateRender:false}},'
                   f'{t + 1.0 * k + .12 * j:.2f});\n')
            t += .42 * k
        js += f'tl.fromTo("#{p}r",{{scaleX:0,opacity:0}},{{scaleX:1,opacity:1,duration:{1.4 * k:.2f},ease:"power2.inOut",immediateRender:false}},{t:.2f});\n'
        # the whole-frame light sweep at each scene start
        js += f'tl.fromTo("#sweep",{{x:-1300}},{{x:1300,duration:2.6,ease:"power1.inOut",immediateRender:false}},{s + .1:.2f});\n'
        if si < N - 1:
            js += f'tl.to("#{p}b",{{opacity:0,scale:1.03,duration:.55,ease:"power1.in"}},{s + d - .58:.2f});\n'
        start += d

    # gold dust: drifts slowly upward and twinkles
    R = rng(18)
    dust, djs = '', ''
    for c in range(34):
        x, y0 = int(80 + 920 * next(R)), int(1080 * next(R))
        sz = 2 + int(4 * next(R))
        dust += f'<i class="du" id="du{c}" style="left:{x}px;top:{y0}px;width:{sz}px;height:{sz}px"></i>'
        rise = 80 + 160 * next(R)
        djs += f'tl.fromTo("#du{c}",{{y:0,x:0}},{{y:{-rise:.0f},x:{int(40 * (next(R) - .5))},duration:{total},ease:"none",immediateRender:false}},0);\n'
        per = 1.4 + 2.2 * next(R)
        djs += (f'tl.fromTo("#du{c}",{{opacity:.08}},{{opacity:{.45 + .5 * next(R):.2f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,'
                f'repeat:{int(total / per) + 1},immediateRender:false}},{per * next(R):.2f});\n')
    djs += 'tl.fromTo("#frame",{clipPath:"inset(50% 50% 50% 50%)"},{clipPath:"inset(0% 0% 0% 0%)",duration:1.8,ease:"power3.inOut",immediateRender:false},0);\n'
    djs += 'tl.fromTo(".corner",{opacity:0,scale:.6},{opacity:1,scale:1,duration:1.2,stagger:.1,ease:"power2.out",immediateRender:false},1.0);\n'
    djs += f'tl.fromTo("#glow",{{scale:.92,opacity:.75}},{{scale:1.08,opacity:1,duration:{total / 2:.2f},ease:"sine.inOut",yoyo:true,repeat:1,immediateRender:false}},0);\n'
    sets = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js))
    corners = ''.join(f'<div class="corner" style="{pos}"><svg width="90" height="90" viewBox="0 0 90 90" style="transform:{tr}">'
                      '<path d="M2 88V2H88M14 88V14H88M2 30H14M30 2V14" fill="none" stroke="#c99a3c" stroke-width="2"/>'
                      '<path d="M14 14L34 34M26 14A12 12 0 0 1 14 26" fill="none" stroke="#e8c66e" stroke-width="1.6"/></svg></div>'
                      for pos, tr in (('left:30px;top:30px', 'none'), ('right:30px;top:30px', 'scaleX(-1)'),
                                      ('left:30px;bottom:30px', 'scaleY(-1)'), ('right:30px;bottom:30px', 'scale(-1,-1)')))
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + js + djs, dust=dust, corners=corners, bcss=bcss)


GOLDGRAD = 'linear-gradient(180deg,#fdf0b8 0%,#e3b956 38%,#a8771f 54%,#d9ab4b 70%,#f6dc8e 100%)'
PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#060504}}
#bg{{position:absolute;inset:0;background:radial-gradient(circle at 50% 46%,#1d160c 0%,#0c0a07 48%,#030302 100%)}}
#glow{{position:absolute;left:140px;top:160px;width:800px;height:760px;border-radius:50%;background:radial-gradient(circle,rgba(201,154,60,.16),rgba(201,154,60,0) 62%)}}
#sweep{{position:absolute;left:0;top:-200px;width:520px;height:1480px;transform:rotate(18deg);background:linear-gradient(90deg,rgba(255,226,150,0),rgba(255,226,150,.07) 50%,rgba(255,226,150,0))}}
#frame{{position:absolute;inset:0}}
#frame .f1{{position:absolute;inset:44px;border:1.5px solid #b98a32}}
#frame .f2{{position:absolute;inset:56px;border:1px solid rgba(232,198,110,.55)}}
.corner{{position:absolute;width:90px;height:90px}}
.du{{position:absolute;border-radius:50%;background:#f1d27e;box-shadow:0 0 6px 1px rgba(232,190,90,.7);opacity:.1}}
.scene{{position:absolute;inset:0}}
.blk{{position:absolute;left:0;width:1080px;top:150px;height:780px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.ln{{position:relative;width:1080px;font-family:"Cinzel",serif;font-weight:700;line-height:1.22;white-space:nowrap;letter-spacing:{ls}em}}
.base{{filter:drop-shadow(0 3px 0 #2a1d08) drop-shadow(0 10px 22px rgba(0,0,0,.6))}}
.gold{{background:{grad};-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}}
.sh{{position:absolute;inset:0;background:linear-gradient(100deg,rgba(255,255,255,0) 44%,rgba(255,250,228,.95) 50%,rgba(255,255,255,0) 56%);
  background-size:300% 100%;background-position:100% 0%;-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}}
.emb{{position:relative;width:140px;height:110px;margin-bottom:22px;filter:drop-shadow(0 0 14px rgba(232,190,90,.35))}}
.glint{{position:absolute;right:22px;top:6px;width:30px;height:30px;transform:scale(0);
  background:radial-gradient(circle,#fff 0 2px,rgba(255,255,255,0) 3px),linear-gradient(90deg,rgba(255,255,255,0),#fff 50%,rgba(255,255,255,0)) center/100% 2px no-repeat,linear-gradient(0deg,rgba(255,255,255,0),#fff 50%,rgba(255,255,255,0)) center/2px 100% no-repeat}}
.kick{{display:flex;align-items:center;gap:22px;font-family:"Cinzel",serif;font-weight:500;color:#e9cf8c;letter-spacing:.32em;margin-bottom:26px;white-space:nowrap}}
.kl{{display:block;width:70px;height:1px;background:linear-gradient(90deg,rgba(201,154,60,0),#c99a3c)}} .kl:last-child{{transform:scaleX(-1)}}
.rule{{width:300px;height:2px;margin-top:30px;background:linear-gradient(90deg,rgba(201,154,60,0),#e8c66e 50%,rgba(201,154,60,0))}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="bg"></div><div id="glow"></div><div id="sweep"></div>{dust}
<div id="frame"><div class="f1"></div><div class="f2"></div></div>{corners}
{body}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{grad}', GOLDGRAD).replace('{ls}', str(LS))


def main():
    ap = argparse.ArgumentParser(description='Style 18 luxury black and gold motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm18.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
