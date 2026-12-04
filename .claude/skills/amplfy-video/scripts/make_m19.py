#!/usr/bin/env python3
"""Style 19: sticker pop motion graphic (no footage, silent), 1:1 1080x1080. Made for lists of tips.
Bright candy-coloured backdrop (a new colour bursts open from the centre at every scene) with slow-spinning doodle
confetti. Every line is a die-cut sticker (bright fill, thick white border, folded corner, hard drop shadow) that
gets slapped on one by one with an overshoot and little impact lines. Optional round TIP badge and icon sticker.
At the end of a scene the stickers are peeled off.

Usage: python3 scripts/make_m19.py --content content.json [--out engine/m19.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m19.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines; each line becomes one sticker (strings or objects)    required
  seconds  scene length, 2-15                                                     optional; default from text
  tip      tip number (1-99) or a short label up to 6 letters, shown in a         optional
           round badge sticker, e.g. 3 or "BONUS"
  icon     icon sticker in the corner: star | heart | bolt | check | fire | bulb | smile   optional
  broll    an animated cutaway of white die-cut sticker tiles; the lines become a small sticker title on top:  optional
           a scene has icon OR broll. First element ~0.35 s in, the rest land by ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words (Bungee is shown in capitals)                        required
  color            sticker colour: yellow | pink | blue | green | orange | purple | red | white | black | "#rrggbb"
                   default: a cheerful colour picked automatically (text colour follows for contrast)
  highlight        a word/phrase inside text, shown as a small tag inside the sticker   optional
  highlight_color  colour of that tag                                             default black
Example:
  {"scenes": [
    {"lines": ["3 tips", {"text": "jimat petrol", "highlight": "jimat"}], "icon": "bolt"},
    {"lines": ["Tekanan tayar", "cukup angin"], "tip": 1, "icon": "check"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so each sticker stays in
the frame; below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'yellow': '#ffd23f', 'pink': '#ff5fa2', 'blue': '#3fa7ff', 'green': '#2fd67b', 'orange': '#ff8a3d',
          'purple': '#9b6bff', 'red': '#ff4b4b', 'white': '#ffffff', 'black': '#1d1b26', 'teal': '#22d3c5'}
BGS = ['#ffe066', '#7ee8c1', '#8fd3ff', '#ffa3cf', '#c7b2ff', '#ffb27a']          # scene backdrops (pastel-bright)
FILLS = ['#ff5fa2', '#3fa7ff', '#ffd23f', '#9b6bff', '#2fd67b', '#ff8a3d', '#ff4b4b', '#22d3c5']
ICONS = ('star', 'heart', 'bolt', 'check', 'fire', 'bulb', 'smile')

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'bungee': '23 42 65 75 65 103 77 36 43 43 72 73 38 42 38 35 73 60 64 64 71 65 69 63 71 69 38 38 71 73 71 66 87 73 73 63 75 65 62 71 76 61 69 75 70 85 75 74 68 74 74 65 66 75 73 83 74 71 66 43 35 43 71 73 50 73 73 63 75 65 62 71 76 61 69 75 70 85 75 74 68 74 74 65 66 75 73 83 74 71 66 46 35 46 73'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
TEXT_W = 800


# b-roll look (scripts/broll_lib.py): Bungee, white sticker tiles with a hard drop shadow, white die-cut halo on icons
THEME = dict(font='"Bungee",sans-serif', ink='#1d1b26', accent='#ff5fa2', accent2='#3fa7ff', warm='#ff8a3d', gold='#ffd23f', ok='#2fd67b',
             card='#ffffff', card_line='#ffffff', line='#ffffff', muted='#1d1b26', paper='#ffffff', paper_dot='#ffd6e8',
             paper_line='#ffffff', wave='#8fd3ff', shadow='0 12px 0 rgba(29,27,38,.28),0 18px 30px rgba(29,27,38,.18)',
             drop='drop-shadow(0 6px 0 rgba(29,27,38,.28))', glow='#ffffff', radius=.2, stroke=1.4, ease_in='back.out(2.8)',
             label_weight=400, year_weight=400, tracking='0', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W['bungee'].get(c, 75) for c in text) * px / 100 * 1.04


def fit(text, maxw, best, minimum):
    px = min(best, int(maxw / max(width(text, 1), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(COLORS)} or a hex like #ff5fa2")


def ink(hexc):
    """Dark or white text, whichever reads better on this fill."""
    h = hexc.lstrip('#')
    if len(h) == 3: h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return '#1d1b26' if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else '#ffffff'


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
            items.append({'text': ' '.join(str(ln['text']).split()).upper(), 'color': color(ln.get('color'), lw),
                          'hl': ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['black']})
        tip = sc.get('tip')
        if tip is not None:
            if isinstance(tip, bool) or not (isinstance(tip, int) and 1 <= tip <= 99 or isinstance(tip, str) and 1 <= len(tip.strip()) <= 6):
                die(f'{w}: "tip" must be a number 1-99 or a short label up to 6 letters like "BONUS"')
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w}: "icon" must be one of {", ".join(ICONS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and icon: die(f'{w}: use only one of "icon" or "broll"')
        out.append({'lines': items, 'seconds': secs, 'tip': tip, 'icon': icon, 'broll': broll})
    return out


def icon_svg(kind):
    """Icon drawn with a thick white outline so it reads as a die-cut sticker."""
    o = 'stroke="#fff" stroke-width="16" stroke-linejoin="round" paint-order="stroke"'
    k = 'stroke="#1d1b26" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"'
    if kind == 'star':
        pts = ' '.join(f'{(60 if q % 2 == 0 else 26) * math.cos(-math.pi / 2 + math.pi * q / 5):.1f},{(60 if q % 2 == 0 else 26) * math.sin(-math.pi / 2 + math.pi * q / 5) + 6:.1f}' for q in range(10))
        g = f'<polygon points="{pts}" fill="#ffd23f" {o}/><polygon points="{pts}" fill="none" {k}/>'
    elif kind == 'heart':
        d = 'M0 52C-40 24 -62 2 -62 -22C-62 -44 -44 -58 -26 -58C-12 -58 -4 -50 0 -40C4 -50 12 -58 26 -58C44 -58 62 -44 62 -22C62 2 40 24 0 52Z'
        g = f'<path d="{d}" fill="#ff4b6e" {o}/><path d="{d}" fill="none" {k}/><path d="M-40 -30C-38 -40 -30 -44 -22 -44" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/>'
    elif kind == 'bolt':
        d = 'M12 -64L-40 8H-4L-16 64L40 -12H4Z'
        g = f'<path d="{d}" fill="#ffd23f" {o}/><path d="{d}" fill="none" {k}/>'
    elif kind == 'check':
        g = (f'<circle r="58" fill="#2fd67b" {o}/><circle r="58" fill="none" {k}/>'
             '<path d="M-28 2L-8 22L30 -20" fill="none" stroke="#fff" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>')
    elif kind == 'fire':
        d = 'M0 62C-36 62 -54 38 -50 10C-46 -14 -28 -24 -26 -50C-8 -40 4 -24 2 -6C10 -14 14 -26 12 -40C40 -20 54 10 48 30C42 50 24 62 0 62Z'
        g = (f'<path d="{d}" fill="#ff7a2f" {o}/><path d="{d}" fill="none" {k}/>'
             '<path d="M0 54C-18 54 -26 40 -22 26C-18 14 -8 10 -6 -4C8 6 22 20 20 34C18 46 10 54 0 54Z" fill="#ffd23f"/>')
    elif kind == 'bulb':
        d = 'M-22 26C-22 10 -44 0 -44 -22C-44 -46 -24 -62 0 -62C24 -62 44 -46 44 -22C44 0 22 10 22 26Z'
        g = (f'<path d="{d}" fill="#ffe14d" {o}/><rect x="-22" y="26" width="44" height="30" rx="8" fill="#b9c2d0" {o}/>'
             f'<path d="{d}" fill="none" {k}/><rect x="-22" y="26" width="44" height="30" rx="8" fill="none" {k}/>'
             '<path d="M-22 40H22M-12 -6L0 8L12 -6" fill="none" stroke="#1d1b26" stroke-width="4" stroke-linecap="round"/>')
    else:  # smile
        g = (f'<circle r="58" fill="#ffd23f" {o}/><circle r="58" fill="none" {k}/>'
             '<circle cx="-20" cy="-14" r="7" fill="#1d1b26"/><circle cx="20" cy="-14" r="7" fill="#1d1b26"/>'
             '<path d="M-30 12C-18 36 18 36 30 12" fill="none" stroke="#1d1b26" stroke-width="6" stroke-linecap="round"/>')
    return f'<svg width="190" height="190" viewBox="-80 -80 160 160" style="overflow:visible">{g}</svg>'


def sticker_html(l, lid, fill, rot):
    t, hl = l['text'], l['hl']
    fg = ink(fill)
    k = t.find(hl) if hl else -1
    if k < 0: inner = html.escape(t)
    else:
        inner = (html.escape(t[:k]) + f'<span class="tag" style="background:{l["hlc"]};color:{ink(l["hlc"])}">'
                 + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):]))
    pad = max(14, int(l['px'] * .28))
    return (f'<div class="sw" style="transform:rotate({rot}deg)"><div class="stk" id="{lid}" style="font-size:{l["px"]}px;background:{fill};color:{fg};'
            f'padding:{int(pad * .8)}px {pad + 16}px {int(pad * .7)}px {pad + 8}px">{inner}<i class="peel" style="width:{pad + 4}px;height:{pad + 4}px"></i>'
            f'<svg class="imp" id="{lid}i" width="80" height="60" viewBox="0 0 80 60"><path d="M8 50L26 30M30 8L36 34M58 10L44 34" stroke="#fff" stroke-width="7" stroke-linecap="round"/></svg>'
            f'</div></div>')


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.2, 1.6 + chars / 13 + .3 * len(sc['lines']) + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, bgs, start, fi, bcss = '', '', '', 0.0, 0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        bgc = BGS[si % len(BGS)]
        bgs += f'<div class="burst" id="bg{si}" style="background:{bgc}"></div>'
        if si: js += f'tl.fromTo("#bg{si}",{{scale:0}},{{scale:1,duration:.55,ease:"power3.out",immediateRender:false}},{s:.2f});\n'
        br = sc['broll']
        auto = ({1: 80, 2: 60, 3: 46, 4: 38, 5: 32, 6: 28} if br else {1: 150, 2: 120, 3: 96, 4: 80, 5: 68, 6: 58})[n]
        room = 330 if br else 820 - (150 if (sc['tip'] or sc['icon']) and n >= 4 else 0)
        cap = max(24 if br else 34, int((room - 58 * n) / (1.62 * n)))
        tw = 540 if br and sc['tip'] is not None else TEXT_W       # title sticker clears the TIP badge
        for l in lines:
            l['text'], l['px'] = fit(l['text'], tw, min(auto, cap), 24 if br else 34)
            if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
        stk = ''
        for j, l in enumerate(lines):
            fill = l['color']
            if not fill:
                while FILLS[fi % len(FILLS)].lower() == bgc.lower(): fi += 1
                fill = FILLS[fi % len(FILLS)]; fi += 1
            rot = (-3, 2, -2, 3, -2, 2)[(j + si) % 6]
            stk += sticker_html(l, f'{p}t{j}', fill, rot)
        extra = ''
        if sc['tip'] is not None:
            tip = sc['tip']
            if isinstance(tip, int): inner = f'<span class="tt">TIP</span><span class="tn">#{tip}</span>'
            else:
                lab = tip.strip().upper()
                inner = f'<span class="tn" style="font-size:{min(64, int(150 / max(width(lab, 1), .01)))}px">{html.escape(lab)}</span>'
            extra += f'<div class="tip" id="{p}p">{inner}</div>'
        if sc['icon']: extra += f'<div class="ico" id="{p}c">{icon_svg(sc["icon"])}</div>'
        bst = bh = ''
        if br:      # sticker title along the top, cutaway below it
            bst = ' style="top:40px;height:320px;gap:16px' + (';left:120px' if sc['tip'] is not None else '') + '"'
            bh, bcss, bjs = render_broll(br, si, s, d, THEME, (90, 390, 900, 600))
            js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="blk" id="{p}b"{bst}>{stk}</div>{bh}{extra}</div>\n')
        k = min(1.0, (d - .9) / (.4 + .36 * n + .9))
        t = s + .35 * k
        if sc['tip'] is not None:
            js += f'tl.fromTo("#{p}p",{{scale:2.2,rotate:30,opacity:0}},{{scale:1,rotate:-10,opacity:1,duration:.42,ease:"back.out(2.6)",immediateRender:false}},{t:.2f});\n'
            t += .3 * k
        for j in range(n):
            r0 = 16 if j % 2 else -16
            js += f'tl.fromTo("#{p}t{j}",{{scale:1.9,rotate:{r0},opacity:0}},{{scale:1,rotate:0,opacity:1,duration:.4,ease:"back.out(2.8)",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}t{j}i",{{scale:.4,opacity:0}},{{scale:1.15,opacity:1,duration:.14,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{t + .2:.2f});\n'
            t += .36 * k
        if sc['icon']:
            js += f'tl.fromTo("#{p}c",{{scale:0,rotate:-60}},{{scale:1,rotate:12,duration:.5,ease:"back.out(3)",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}c svg",{{rotate:-6}},{{rotate:6,duration:.9,ease:"sine.inOut",yoyo:true,repeat:{max(1, int((s + d - t) / .9))},immediateRender:false}},{t + .5:.2f});\n'
        js += f'tl.fromTo("#{p}b",{{y:-6}},{{y:6,duration:1.3,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(d / 1.3))},immediateRender:false}},{s:.2f});\n'
        if si < N - 1:   # peel the stickers off, last one first
            e = s + d - .45
            for j in reversed(range(n)):
                js += f'tl.to("#{p}t{j}",{{y:-260,x:{90 if j % 2 else -90},rotate:{40 if j % 2 else -40},opacity:0,duration:.3,ease:"power2.in"}},{e:.2f});\n'
                e += .04
            if sc['tip'] is not None: js += f'tl.to("#{p}p",{{scale:0,rotate:-90,duration:.25,ease:"power2.in"}},{s + d - .4:.2f});\n'
            if sc['icon']: js += f'tl.to("#{p}c",{{scale:0,rotate:90,duration:.25,ease:"power2.in"}},{s + d - .4:.2f});\n'
            if br: js += f'tl.to("#br{si}_",{{y:-260,rotate:-12,opacity:0,duration:.3,ease:"power2.in"}},{s + d - .45:.2f});\n'
        start += d

    # doodle confetti in the backdrop, spinning slowly
    deco, djs = '', ''
    shapes = ['<path d="M-20 0H20M0 -20V20" stroke="#fff" stroke-width="9" stroke-linecap="round"/>',
              '<circle r="15" fill="none" stroke="#fff" stroke-width="8"/>',
              '<path d="M-26 6C-16 -10 -6 18 4 0S20 -6 26 -4" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round"/>',
              '<path d="M0 -20L5 -6L20 -6L8 3L12 18L0 9L-12 18L-8 3L-20 -6L-5 -6Z" fill="#fff"/>']
    spots = [(110, 160), (960, 200), (90, 560), (990, 600), (170, 940), (900, 950), (540, 70), (540, 1010), (330, 120), (760, 980)]
    for c, (x, y) in enumerate(spots):
        deco += f'<svg class="dd" id="dd{c}" width="70" height="70" viewBox="-35 -35 70 70" style="left:{x - 35}px;top:{y - 35}px">{shapes[c % 4]}</svg>'
        djs += f'tl.fromTo("#dd{c}",{{rotate:0}},{{rotate:{(1 if c % 2 else -1) * int(total * 14)},duration:{total},ease:"none",immediateRender:false}},0);\n'
        djs += f'tl.fromTo("#dd{c}",{{scale:.8}},{{scale:1.15,duration:{1.1 + .2 * (c % 3):.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / 1.1) + 1},immediateRender:false}},0);\n'
    sets = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#(?:s|bg)[^"]+"),(\{[^{}]*\})', js))
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + js + djs, bgs=bgs, deco=deco, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#ffe066}}
.burst{{position:absolute;left:-330px;top:-330px;width:1740px;height:1740px;border-radius:50%}}
#stripes{{position:absolute;inset:0;background:repeating-linear-gradient(-45deg,rgba(255,255,255,.16) 0 26px,rgba(255,255,255,0) 26px 64px)}}
.dd{{position:absolute;opacity:.75;overflow:visible}}
.scene{{position:absolute;inset:0}}
.blk{{position:absolute;left:0;width:1080px;top:90px;height:900px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:38px}}
.sw{{display:block}}
.stk{{position:relative;font-family:"Bungee",sans-serif;line-height:1.1;white-space:nowrap;border:10px solid #fff;border-radius:30px;
  box-shadow:0 12px 0 rgba(29,27,38,.28),0 18px 30px rgba(29,27,38,.18)}}
.tag{{display:inline-block;padding:0 .18em;border-radius:.18em;transform:rotate(-2deg)}}
.peel{{position:absolute;right:-10px;bottom:-10px;border-radius:0 0 30px 0;background:linear-gradient(315deg,rgba(0,0,0,0) 50%,#eceaf2 50%,#ffffff 72%);
  box-shadow:-4px -4px 8px rgba(0,0,0,.12)}}
.imp{{position:absolute;left:-62px;top:-46px;opacity:0;overflow:visible}}
.tip{{position:absolute;left:46px;top:46px;width:200px;height:200px;border-radius:50%;background:#1d1b26;border:11px solid #fff;
  box-shadow:0 12px 0 rgba(29,27,38,.28);display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:"Bungee",sans-serif;color:#ffd23f;transform:rotate(-10deg)}}
.tt{{font-size:34px;line-height:1;color:#fff}} .tn{{font-size:72px;line-height:1}}
.ico{{position:absolute;right:50px;bottom:50px;width:190px;height:190px;filter:drop-shadow(0 10px 0 rgba(29,27,38,.25))}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
{bgs}<div id="stripes"></div>{deco}
{body}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 19 sticker pop motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm19.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
