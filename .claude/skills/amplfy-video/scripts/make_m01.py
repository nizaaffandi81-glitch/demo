#!/usr/bin/env python3
"""Style 01: warm dark background with slowly drifting orange bokeh, one frosted-glass card per scene that slides
up into place, a two-colour headline (white + orange) in Poppins Bold, body lines with glowing orange dots.
Made for product ads and promos. 1:1 1080x1080, silent, no footage.

Usage: python3 scripts/make_m01.py --content content.json [--out engine/m01.html]
Render from engine/: npx --yes hyperframes@0.9.56 render -c m01.html --start 0 --end <total> -o <out>.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 lines (required). Line 1 is the HEADLINE, lines 2-6 are the body under it.
  seconds  scene length, 2-15 (optional; default from the amount of text)
  label    small pill above the headline, e.g. "PROMO" or "FAKTA #1" (optional, max ~22 characters)
  icon     icon shown at the top of the card (optional), one of:
           star check bolt fire heart gift tag cart clock chart money alert bulb rocket leaf drop globe
           question phone shield
  broll    an animated cutaway drawn on the glass card (orange glow); lines become a compact title above it:  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
A line is a string or an object:
  text             the words                                                     required
  color            white | orange | yellow | red | green | blue | pink | grey | cream | "#rrggbb"
                   (default: headline white, body cream)
  highlight        a word/phrase inside text drawn in another colour             optional
  highlight_color  colour of highlight                                           default orange
Two-colour headline: if the headline has no "highlight", its LAST word is drawn orange automatically
(set "highlight": "" to switch that off).
Example:
  {"scenes": [
    {"label": "BARU", "icon": "bolt", "lines": [{"text": "Kopi Pagi Laju", "highlight": "Laju"}, "Segar dalam 30 saat"]},
    {"lines": ["Tiga sebab kau suka", "Tak pahit", "Tak manis sangat", {"text": "Harga RM5", "color": "orange"}]}
  ]}
Rules: any total length (no limit). Text size shrinks with length; a too-long line wraps onto 2 rows, then is cut with "…"
(headline about 40 characters, body about 70). Errors print one line: content error: <where>: <what to fix>.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#ffffff', 'orange': '#ff8a1f', 'yellow': '#ffd23f', 'red': '#ff4b3e', 'green': '#46e08c',
          'blue': '#4fb0ff', 'pink': '#ff6fae', 'grey': '#a39a92', 'gray': '#a39a92', 'cream': '#f3e6d6',
          'black': '#120c08'}
ICONS = {  # 24x24 stroke icons, drawn for this style
    'star': '<path d="M12 2.8l2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2 6.4 20.2l1.1-6.3L2.9 9.5l6.3-.9z"/>',
    'check': '<path d="M4.5 12.5l4.8 4.8L19.5 7"/>',
    'bolt': '<path d="M13.5 2.5L4.5 13.5h6.5l-1 8 9-11h-6.5z"/>',
    'fire': '<path d="M12 21.5c-4 0-6.8-2.7-6.8-6.4 0-3.6 2.6-5.6 3.6-8.6 1.6 1.2 2.2 2.8 2.2 4.4 1.3-1 2.4-3.4 2-6.9 3.6 2.2 6 5.9 6 10.6 0 4-3 6.9-7 6.9z"/>',
    'heart': '<path d="M12 20.5S3.5 15 3.5 8.8A4.4 4.4 0 0 1 12 6.6a4.4 4.4 0 0 1 8.5 2.2C20.5 15 12 20.5 12 20.5z"/>',
    'gift': '<path d="M3.5 8.5h17v4h-17zM5 12.5h14v8H5zM12 8.5v12M12 8.5C10 4 6 5 7.5 7.5 8.3 8.5 12 8.5 12 8.5zM12 8.5c2-4.5 6-3.5 4.5-1 -.8 1-4.5 1-4.5 1z"/>',
    'tag': '<path d="M3.5 3.5h8l9 9-8 8-9-9zM8 8h.01"/>',
    'cart': '<path d="M2.5 3.5h3l2.4 11.5h10.6l2-8H7M9.5 20h.01M17.5 20h.01"/>',
    'clock': '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    'chart': '<path d="M4 20.5h16.5M6.5 17v-5M11 17V7M15.5 17v-7.5M20 17V4.5"/>',
    'money': '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9.5v5M18 9.5v5"/>',
    'alert': '<path d="M12 3.5l9.5 16.5h-19zM12 10v4.5M12 17.5h.01"/>',
    'bulb': '<path d="M9 17.5h6M10 21h4M12 2.8a6.2 6.2 0 0 0-3.7 11.2c.6.5 1 1.3 1 2v1.5h5.4V16c0-.7.4-1.5 1-2A6.2 6.2 0 0 0 12 2.8z"/>',
    'rocket': '<path d="M12 2.5c3.5 2.5 5 6.5 4.2 11.5H7.8C7 9 8.5 5 12 2.5zM7.8 14L5 17.5l3.5.5M16.2 14l2.8 3.5-3.5.5M10 18l2 3.5 2-3.5M12 8.5h.01"/>',
    'leaf': '<path d="M4.5 20C4 11 9 4 20 3.5 20.5 14 14 20 4.5 20zM4.5 20L13 11"/>',
    'drop': '<path d="M12 2.8s6.5 7.2 6.5 11.7a6.5 6.5 0 0 1-13 0C5.5 10 12 2.8 12 2.8z"/>',
    'globe': '<circle cx="12" cy="12" r="8.8"/><path d="M3.2 12h17.6M12 3.2c2.6 2.6 3.6 5.6 3.6 8.8s-1 6.2-3.6 8.8c-2.6-2.6-3.6-5.6-3.6-8.8s1-6.2 3.6-8.8z"/>',
    'question': '<circle cx="12" cy="12" r="8.8"/><path d="M9.3 9.4a2.8 2.8 0 1 1 3.8 2.6c-.7.3-1.1.9-1.1 1.6v.7M12 17.3h.01"/>',
    'phone': '<rect x="6.5" y="2.5" width="11" height="19" rx="2.2"/><path d="M10.5 18.3h3"/>',
    'shield': '<path d="M12 2.8l7.5 3v6c0 4.6-3.2 8.3-7.5 9.7-4.3-1.4-7.5-5.1-7.5-9.7v-6z"/><path d="M8.8 12.2l2.2 2.2 4.4-4.6"/>',
}
CARD_W, PAD = 880, 66
INNER = CARD_W - 2 * PAD              # text width inside the card
CONTENT_H = 800                        # most content height the card may hold
HEAD = (112, 50)                       # headline px: max, min
BODY = (54, 31)                        # body px: max, min
TOTAL_MIN, TOTAL_MAX = 0.5, 1e9   # no length limit
BR_H = 440                             # b-roll box height inside the card
# b-roll look: glass tiles on the warm dark card, orange glow, Poppins
THEME = dict(font='"Poppins",sans-serif', ink='#ffffff', accent='#ff8a1f', accent2='#ffb066', warm='#ff6a14', gold='#ffd23f',
             ok='#46e08c', card='#3a2214', card_line='rgba(255,255,255,.24)', line='#5a3820', muted='#ffb066',
             shadow='0 14px 40px rgba(255,110,20,.35),inset 0 1.5px 0 rgba(255,255,255,.3)', glow='rgba(255,138,31,.6)',
             radius=.29, label_weight=600, year_weight=700, tracking='-.5px', ease_in='power3.out')


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ff8a1f")


def text_w(s):
    """Rough width of s in em for Poppins Bold (measured classes of glyphs)."""
    w = 0.0
    for ch in s:
        if ch == ' ': w += .27
        elif ch in 'iljI.,:;\'!|': w += .29
        elif ch in 'frt()-"': w += .40
        elif ch in 'mwMW': w += .92
        elif ch.isupper(): w += .72
        elif ch.isdigit(): w += .62
        else: w += .60
    return w * 1.04 + .05


def split2(s):
    """Split at the space nearest the middle; None if there is no space."""
    sp = [i for i, c in enumerate(s) if c == ' ']
    if not sp: return None
    i = min(sp, key=lambda k: abs(text_w(s[:k]) - text_w(s[k + 1:])))
    return [s[:i], s[i + 1:]]


def fit(text, width, mx, mn, big=False):
    """Return (rows, px): one row if it fits at >= mn, else two rows, else cut with … until two rows fit at mn."""
    px = min(mx, width / text_w(text))
    rows = split2(text)
    if big and rows and px < mx * .8:   # headline: two bigger rows read better than one small row
        px2 = min(mx, width / max(text_w(r) for r in rows))
        if px2 > px * 1.25: return rows, int(px2)
    if px >= mn: return [text], int(px)
    t = text
    while True:
        rows = split2(t)
        if rows:
            px = min(mx, width / max(text_w(r) for r in rows))
            if px >= mn: return rows, int(px)
        elif width / text_w(t) >= mn:
            return [t], int(min(mx, width / text_w(t)))
        t = t[:-2].rstrip() + '…'
        if len(t) <= 2: return [t], mn


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes:
        die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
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
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w}: icon "{icon}" must be one of {", ".join(ICONS)}')
        label = sc.get('label')
        if label is not None:
            label = ' '.join(str(label).split()).upper()
            if not label: label = None
            elif len(label) > 22: label = label[:21].rstrip() + '…'
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip():
                die(f'{lw}: must be a non-empty string or an object with "text"')
            t = ' '.join(str(ln['text']).split())
            hl = ln.get('highlight')
            if hl is None and j == 1 and ' ' in t: hl = t.rsplit(' ', 1)[1]      # automatic two-colour headline
            hl = ' '.join(str(hl).split()) if hl else None
            items.append({'text': t, 'color': color(ln.get('color'), lw), 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['orange']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'icon': icon, 'label': label, 'broll': broll})
    return out


def rich(ln, base):
    """HTML of each row of a line; the highlight phrase is coloured even when wrapping split it over two rows."""
    c = ln['color'] or base
    lo = ln['text'].lower().find(ln['hl'].lower()) if ln['hl'] else -1
    hi = lo + len(ln['hl']) if lo >= 0 else -1
    out, off = [], 0
    for r in ln['rows']:
        parts, cur, buf = [], None, ''
        for k, ch in enumerate(r):
            on = lo <= off + k < hi
            if on != cur and buf: parts.append((cur, buf)); buf = ''
            cur = on; buf += ch
        if buf: parts.append((cur, buf))
        out.append(''.join(f'<span class="hl" style="color:{ln["hlc"]}">{html.escape(t)}</span>' if on
                           else f'<span style="color:{c}">{html.escape(t)}</span>' for on, t in parts))
        off += len(r) + 1
    return out


def plan(sc):
    head, body = sc['lines'][0], sc['lines'][1:]
    br = sc['broll']
    head['rows'], head['px'] = fit(head['text'], INNER, 76 if br else HEAD[0] if body else 140, HEAD[1], big=True)
    for b in body: b['rows'], b['px'] = fit(b['text'], INNER - 44, 40 if br else BODY[0], BODY[1])
    if body:   # one body size for the whole card, the smallest needed
        p = min(b['px'] for b in body)
        for b in body: b['px'] = p
    extra = (110 + 26 if sc['icon'] else 0) + (56 + 22 if sc['label'] else 0)

    def height():
        h = extra + len(head['rows']) * head['px'] * 1.12
        if body: h += 46 + sum(len(b['rows']) * b['px'] * 1.3 for b in body) + 16 * (len(body) - 1)
        return h
    h, ch = height(), CONTENT_H - (BR_H + 30 if br else 0)
    if h > ch:
        k = (ch - extra) / (h - extra)
        head['px'] = int(head['px'] * k)
        for b in body: b['px'] = int(b['px'] * k)
    # reveal times: card .0-.75, label/icon .3, headline .45, body lines one after another
    t = 0.45
    head['at'] = t
    t += 0.35 + min(0.6, 0.03 * len(head['text']))
    for b in body:
        b['at'] = t
        t += min(1.0, max(0.4, len(b['text']) / 22))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(3.0, sc['lines'][-1]['at'] + 1.6, 1.0 + chars / 15) + (2.4 if br else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    last = sc['lines'][-1]['at']
    if last > d * 0.6:   # explicit seconds too short: squeeze the reveals
        k = d * 0.6 / last
        for l in sc['lines']: l['at'] *= k
    sc['dur'] = d


def bokeh():
    """Deterministic bokeh field: (x, y, size, alpha, kind, dx, dy, period)."""
    seed = [1337]

    def rnd():
        seed[0] = (seed[0] * 1103515245 + 12345) & 0x7fffffff
        return seed[0] / 0x7fffffff
    out = []
    for i in range(14):
        out.append((rnd() * 1180 - 50, rnd() * 1180 - 50, 60 + rnd() * 230, .18 + rnd() * .45, 'disc' if i % 3 else 'glow',
                    (rnd() - .5) * 140, (rnd() - .5) * 110 - 30, 6 + rnd() * 7))
    return out


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if not TOTAL_MIN <= total <= TOTAL_MAX:
        die(f'total length is {total:.1f} s; add at least one scene')
    bk, bjs = '', ''
    for i, (x, y, sz, a, kind, dx, dy, per) in enumerate(bokeh()):
        hue = ['255,138,31', '255,176,64', '255,104,30', '255,205,120'][i % 4]
        bg = (f'radial-gradient(circle,rgba({hue},{a:.2f}) 0%,rgba({hue},{a * .55:.2f}) 58%,rgba({hue},0) 70%)' if kind == 'disc'
              else f'radial-gradient(circle,rgba({hue},{a * .9:.2f}) 0%,rgba({hue},0) 68%)')
        bk += f'<i class="bk" id="b{i}" style="left:{x - sz / 2:.0f}px;top:{y - sz / 2:.0f}px;width:{sz:.0f}px;height:{sz:.0f}px;background:{bg}"></i>'
        reps = max(1, int(total / per) + 1)
        bjs += (f'tl.fromTo("#b{i}",{{x:0,y:0}},{{x:{dx:.0f},y:{dy:.0f},duration:{per:.2f},ease:"sine.inOut",repeat:{reps},yoyo:true,immediateRender:false}},0);'
                f'tl.fromTo("#b{i}",{{opacity:.55}},{{opacity:1,duration:{per * .63:.2f},ease:"sine.inOut",repeat:{int(total / (per * .63)) + 1},yoyo:true,immediateRender:false}},0);\n')
    body = js = bcss = ''
    start = 0.0
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        last_scene = si == len(scenes) - 1
        head, rest = sc['lines'][0], sc['lines'][1:]
        inner = ''
        if sc['icon']:
            inner += f'<div class="ic" id="ic{si}"><svg viewBox="0 0 24 24">{ICONS[sc["icon"]]}</svg></div>'
        if sc['label']:
            inner += f'<div class="pill" id="pl{si}">{html.escape(sc["label"])}</div>'
        rows = '<br>'.join(rich(head, '#ffffff'))
        inner += f'<div class="hd" id="h{si}" style="font-size:{head["px"]}px">{rows}</div>'
        if rest:
            inner += f'<div class="rule" id="r{si}"></div>'
            for li, b in enumerate(rest):
                rows = '<br>'.join(rich(b, COLORS['cream']))
                inner += (f'<div class="bl" id="l{si}_{li}" style="font-size:{b["px"]}px"><i class="dot" style="top:{b["px"] * .62 - 7:.0f}px"></i>'
                          f'{rows}</div>')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, INNER, BR_H))
            inner += f'<div style="position:relative;width:{INNER}px;height:{BR_H}px;margin-top:30px;flex:none">{bh}</div>'
            js += bj
        align = 'left' if rest else 'center'
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="card {align}" id="c{si}"><div class="sheen" id="sh{si}"></div>{inner}</div></div>\n')
        js += (f'tl.fromTo("#c{si}",{{y:170,opacity:0,rotationX:14}},{{y:0,opacity:1,rotationX:0,duration:.8,ease:"power3.out",immediateRender:false}},{s:.2f});'
               f'tl.fromTo("#sh{si}",{{x:-900}},{{x:1100,duration:1.3,ease:"power2.inOut",immediateRender:false}},{s + .35:.2f});\n')
        if sc['icon']:
            js += f'tl.fromTo("#ic{si}",{{scale:0,rotation:-25}},{{scale:1,rotation:0,duration:.55,ease:"back.out(2.2)",immediateRender:false}},{s + .3:.2f});\n'
        if sc['label']:
            js += f'tl.fromTo("#pl{si}",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.45,ease:"power2.out",immediateRender:false}},{s + .3:.2f});\n'
        js += (f'tl.fromTo("#h{si}",{{opacity:0,y:34,filter:"blur(8px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.6,ease:"power3.out",immediateRender:false}},{s + head["at"]:.2f});'
               f'tl.fromTo("#h{si} .hl",{{textShadow:"0 0 0px rgba(255,138,31,0)"}},{{textShadow:"0 0 28px rgba(255,138,31,.75)",duration:.5,ease:"power1.out",immediateRender:false}},{s + head["at"] + .4:.2f});\n')
        if rest:
            js += f'tl.fromTo("#r{si}",{{scaleX:0}},{{scaleX:1,duration:.6,ease:"power2.out",immediateRender:false}},{s + rest[0]["at"] - .25:.2f});\n'
            for li, b in enumerate(rest):
                js += (f'tl.fromTo("#l{si}_{li}",{{opacity:0,x:-30}},{{opacity:1,x:0,duration:.5,ease:"power2.out",immediateRender:false}},{s + b["at"]:.2f});'
                       f'tl.fromTo("#l{si}_{li} .dot",{{scale:0}},{{scale:1,duration:.4,ease:"back.out(3)",immediateRender:false}},{s + b["at"] + .1:.2f});\n')
        if not last_scene:
            js += f'tl.to("#c{si}",{{y:-90,opacity:0,duration:.42,ease:"power2.in"}},{s + d - .45:.2f});\n'
        else:
            js += f'tl.to("#c{si}",{{scale:1.03,duration:{max(.5, d - 1.2):.2f},ease:"sine.inOut"}},{s + 1.0:.2f});\n'
        start += d
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#0c0705}}
#bg{{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse at 50% 40%,#2a150a 0%,#140a05 55%,#070403 100%)}}
.bk{{position:absolute;border-radius:50%;mix-blend-mode:screen}}
#vig{{position:absolute;inset:0;background:radial-gradient(circle at 50% 50%,rgba(0,0,0,0) 45%,rgba(0,0,0,.6) 100%)}}
.scene{{position:absolute;inset:0;display:flex;justify-content:center;align-items:center;perspective:1400px}}
.card{{position:relative;width:{CARD_W}px;padding:{PAD - 8}px {PAD}px {PAD}px;border-radius:46px;overflow:hidden;
  background:linear-gradient(160deg,rgba(255,255,255,.16) 0%,rgba(255,255,255,.06) 45%,rgba(255,160,80,.07) 100%);
  border:1.5px solid rgba(255,255,255,.24);backdrop-filter:blur(26px) saturate(1.3);-webkit-backdrop-filter:blur(26px) saturate(1.3);
  box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 1.5px 0 rgba(255,255,255,.35),inset 0 -40px 80px rgba(255,120,30,.06);
  display:flex;flex-direction:column;font-family:"Poppins",sans-serif;font-weight:700}}
.card.center{{align-items:center;text-align:center;padding:{PAD + 16}px {PAD}px}}
.card.left{{align-items:flex-start;text-align:left}}
.sheen{{position:absolute;top:-200px;left:0;width:260px;height:1400px;transform:rotate(22deg);
  background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.13),rgba(255,255,255,0));pointer-events:none}}
.ic{{width:110px;height:110px;border-radius:32px;margin-bottom:26px;display:flex;align-items:center;justify-content:center;
  background:linear-gradient(145deg,#ffa23d,#ff6a14);box-shadow:0 14px 40px rgba(255,110,20,.5),inset 0 2px 0 rgba(255,255,255,.4)}}
.ic svg{{width:62px;height:62px;fill:none;stroke:#fff;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}}
.pill{{font-size:26px;font-weight:600;letter-spacing:5px;color:#ffb066;padding:10px 24px 8px;border-radius:40px;margin-bottom:22px;
  border:1.5px solid rgba(255,150,60,.65);background:rgba(255,130,30,.12);white-space:nowrap}}
.hd{{line-height:1.12;white-space:nowrap;letter-spacing:-.5px;text-shadow:0 4px 30px rgba(0,0,0,.35)}}
.rule{{width:120px;height:5px;border-radius:3px;margin:24px 0 22px;background:linear-gradient(90deg,#ff8a1f,rgba(255,138,31,0));transform-origin:left}}
.bl{{position:relative;padding-left:44px;line-height:1.3;white-space:nowrap;font-weight:500;margin-top:16px}}
.rule+.bl{{margin-top:0}}
.dot{{position:absolute;left:4px;width:14px;height:14px;border-radius:50%;background:#ff8a1f;box-shadow:0 0 14px 3px rgba(255,138,31,.7)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{bk}<div id="vig"></div></div>
{body}</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{bjs}{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 01 motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    scenes = parse(data)
    total, out = build(scenes)
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm01.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  scenes={len(scenes)}  total={total}')


if __name__ == '__main__':
    main()
