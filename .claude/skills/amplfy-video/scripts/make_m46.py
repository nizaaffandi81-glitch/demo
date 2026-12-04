#!/usr/bin/env python3
"""Style 46: 3D Kucing Fantasy (cute fantasy cat). Silent 1:1 (1080x1080) explainer, no footage.
Look: a pastel fantasy sky (lilac to pink to peach) with puffy clouds and twinkling sparkles at different depths.
Our mascot is an original chubby lilac cat with tiny fairy wings, a pink-tipped tail and a gold star on its
forehead, built from layered vector parts (wings, tail, body, ears, head, face, paws) stacked at different depths
in real CSS 3D, so you see the layers shift as it turns. The lines sit in a white speech-bubble card with a thick
coloured edge, above the cat.
Motion: the cat drops in, then hops to each new scene and lands with a squash and a burst of sparkles; while it
waits it sways left and right (the layers parallax), breathes, wags its tail, flaps its wings and blinks. The
bubble card flips up from its tail, lines bounce in one by one, a marker paints the highlight; the card flips
away when the scene ends. The sky sways slowly behind it (parallax).
Use for: cute tips, kids content, friendly explainers.

Usage: python3 scripts/make_m46.py --content content.json [--out engine/m46.html]
Then: python3 scripts/make_offline.py engine/m46.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m46.html --start 0 --end <total> -o ../results/motion/46_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 short lines in the bubble card. A line is a string, or an object:                required
             text             the words (wraps, shrinks to fit)                                required
             color            ink | grey | lilac | pink | mint | peach | sky | gold | red | "#rrggbb"
                              (light colours are darkened so they stay readable)              default ink
             highlight        a word/phrase inside text, painted on a marker                  optional
             highlight_color  marker colour (same names or hex)                               default: scene accent
  mood     the cat's face: happy | wink | wow | love                                        default happy
  accent   card edge + marker colour: lilac | pink | mint | peach | sky | gold | "#rrggbb"    default: rotates
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat white card; the cat shrinks to the bottom and the lines become a compact
           title above the card (highlights not shown), +2.4 s default length:                optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Duit"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2020", "label": "Murah"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"mood":"wow","lines":[{"text":"Kucing pun tahu tips ni","highlight":"tips"}]},
    {"lines":["3 langkah mudah"],"broll":{"type":"icons","link":"arrow",
      "items":[{"icon":"idea","label":"Fikir"},{"icon":"check","label":"Buat"},{"icon":"star","label":"Jadi"}]}},
    {"mood":"love","lines":["Cuba hari ini!"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; anything that cannot fit at the minimum
size is cut with "…" (comfortable: about 90 characters for one line, 40 per line with 6 lines).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

INK, GREY = '#3b2a6b', '#7a6f99'
ACCENTS = {'lilac': '#a173ff', 'pink': '#ff5fae', 'mint': '#1fbf98', 'peach': '#ff8a5c', 'sky': '#3f9dff', 'gold': '#f2a900'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e5383b', white='#ffffff', purple='#a173ff')
ROTATE = ('lilac', 'pink', 'mint', 'sky', 'peach', 'gold')
MOODS = ('happy', 'wink', 'wow', 'love')
THEME = dict(font='"Baloo 2",sans-serif', ink=INK, accent=ACCENTS['lilac'], accent2=ACCENTS['pink'], warm=ACCENTS['peach'],
             gold='#ffc93c', ok=ACCENTS['mint'], card='#ffffff', radius=.3, year_weight=800,
             shadow='0 9px 0 rgba(161,115,255,.28),0 18px 30px rgba(59,42,107,.16)')
LH, GAP = 1.12, .28


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):   # conservative em estimate for Baloo 2 ExtraBold
    return sum(.3 if c in " .,:;!|il'`" else .92 if c in 'MWmw' else .74 if c.isupper() or c.isdigit() else .6 for c in text) * px * 1.02


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "purple"))} or a hex like #a173ff')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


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
        acc = color(sc.get('accent'), w, 'accent') or ACCENTS[ROTATE[(i - 1) % len(ROTATE)]]
        mood = str(sc.get('mood', 'happy')).strip().lower()
        if mood not in MOODS: die(f'{w}: "mood" must be one of {", ".join(MOODS)}')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 200: text = text[:199].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or INK
            if lum(ink) > 0.6: ink = mix(ink, '#000000', 0.45)
            items.append({'text': text, 'ink': ink, 'hl': hl, 'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or acc})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'mood': mood, 'broll': broll})
    return out


# ---------------------------------------------------------------- text fit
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
    return width(wt, px) + (16 if hl else 0)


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


def cut(rows, cap, px, maxw):
    if len(rows) <= cap: return rows
    rows = rows[:cap]; last = rows[-1]
    while len(last) > 1 and sum(wlen(w_, h_, px) for w_, h_ in last) + width(' …', px) * len(last) > maxw: last.pop()
    last[-1][0] = last[-1][0].rstrip('.,;:!?…') + '…'
    return rows


def fit_lines(items, mw, mh, pmax, pmin):
    """Largest size where every line wraps inside mw x mh; at the minimum, lines are cut with … -> (px, rows, height)."""
    words = [words_of(c) for c in items]
    hgt = lambda res, px: sum(len(r) for r in res) * px * LH + (len(res) - 1) * px * GAP
    px = pmax
    while True:
        res = [wrap(w_, px, mw) for w_ in words]
        if hgt(res, px) <= mh or px <= pmin: break
        px -= 2
    if hgt(res, px) > mh:
        cap = max(1, int((mh - (len(res) - 1) * GAP * px) / (len(res) * px * LH)))
        res = [cut(r, cap, px, mw) for r in res]
    return px, res, hgt(res, px)


def rows_html(rows, hlc, ink):
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run:
                parts.append(f'<b class="mk" style="background-image:linear-gradient({hlc},{hlc});color:{ink}">{" ".join(run)}</b>'); run = []
            if wt: parts.append(html.escape(wt))
        out.append('<span class="row">' + ' '.join(parts) + '</span>')
    return ''.join(out)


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


# ---------------------------------------------------------------- the cat (viewBox 0 0 400 400, one layer per depth)
def heart(cx, cy):
    return f'M{cx} {cy + 18}C{cx - 30} {cy - 2} {cx - 22} {cy - 28} {cx} {cy - 12}C{cx + 22} {cy - 28} {cx + 30} {cy - 2} {cx} {cy + 18}Z'


def eye(cx, cy, big=1.0):
    return (f'<g class="blink"><ellipse cx="{cx}" cy="{cy}" rx="{26 * big:.0f}" ry="{30 * big:.0f}" fill="url(#k46eye)"/>'
            f'<circle cx="{cx - 8}" cy="{cy - 11}" r="{9 * big:.0f}" fill="#fff"/><circle cx="{cx + 9}" cy="{cy + 11}" r="4" fill="#bff6ff"/></g>')


SMILE = '<path d="M176 212 Q188 224 200 212 Q212 224 224 212" stroke="#4a2f7a" stroke-width="5" fill="none" stroke-linecap="round"/>'
FACES = {
    'happy': eye(150, 170) + eye(250, 170) + SMILE,
    'wink': eye(150, 170) + '<path d="M226 176 Q250 154 274 176" stroke="#3b2a6b" stroke-width="8" fill="none" stroke-linecap="round"/>'
            '<path d="M182 210 Q200 240 218 210Z" fill="#e0527f"/><ellipse cx="200" cy="225" rx="8" ry="5" fill="#ff9ab8"/>',
    'wow': eye(148, 168, 1.18) + eye(252, 168, 1.18) + '<ellipse cx="200" cy="226" rx="11" ry="14" fill="#5a2c5e"/>',
    'love': ''.join(f'<g class="blink"><path d="{heart(x, 172)}" fill="#ff4f9a"/><circle cx="{x - 9}" cy="164" r="5" fill="#fff"/></g>' for x in (150, 250)) + SMILE,
}
SPARK = '<svg viewBox="0 0 20 20" width="100%" height="100%"><path d="M10 0c.8 5.6 3.4 8.2 10 10-6.6 1.8-9.2 4.4-10 10-.8-5.6-3.4-8.2-10-10 6.6-1.8 9.2-4.4 10-10Z" fill="currentColor"/></svg>'


def sv(body):
    return f'<svg width="400" height="400" viewBox="0 0 400 400">{body}</svg>'


def cat_html():
    def ly(z, body, iid='', origin='50% 50%'):
        attr = f' id="{iid}" style="transform-origin:{origin}"' if iid else ''
        inner = f'<div class="ly"{attr}>{sv(body)}</div>'
        return f'<div class="ly" style="transform:translateZ({z}px)">{inner}</div>'
    wing = lambda d, v: (f'<path d="{d}" fill="url(#k46wing)" stroke="#fff" stroke-width="5" stroke-linejoin="round"/>'
                         f'<path d="{v}" stroke="#ffffff" stroke-opacity=".8" stroke-width="3" fill="none" stroke-linecap="round"/>')
    faces = ''.join(f'<div class="ly face" id="f_{m}" style="opacity:{1 if m == "happy" else 0}">{sv(FACES[m])}</div>' for m in MOODS)
    blush = '<ellipse cx="106" cy="206" rx="22" ry="12" fill="#ff8fc8" opacity=".65"/><ellipse cx="294" cy="206" rx="22" ry="12" fill="#ff8fc8" opacity=".65"/><path d="M191 194 H209 L200 204Z" fill="#ff7fb8"/>'
    return ''.join([
        ly(-70, wing('M178 250 C120 160 30 160 44 228 C52 276 120 292 178 270Z', 'M170 256 C130 220 90 210 64 222'), 'wl', '180px 260px'),
        ly(-70, wing('M222 250 C280 160 370 160 356 228 C348 276 280 292 222 270Z', 'M230 256 C270 220 310 210 336 222'), 'wr', '220px 260px'),
        ly(-40, '<path d="M286 336 C356 336 368 262 330 222" stroke="#a68cf3" stroke-width="30" fill="none" stroke-linecap="round"/><circle cx="330" cy="220" r="17" fill="#ffb3dd"/>', 'ctail', '280px 335px'),
        ly(-22, '<ellipse cx="200" cy="384" rx="150" ry="18" fill="#7d5fd6" opacity=".22"/><circle cx="110" cy="380" r="34" fill="#fff"/><circle cx="160" cy="372" r="42" fill="#fff"/>'
                '<circle cx="230" cy="370" r="46" fill="#fff"/><circle cx="292" cy="380" r="34" fill="#fff"/><rect x="80" y="380" width="240" height="20" rx="10" fill="#f3ecff"/>'),
        ly(0, '<ellipse cx="200" cy="300" rx="104" ry="80" fill="url(#k46fur)"/><ellipse cx="200" cy="316" rx="60" ry="52" fill="url(#k46belly)"/>', 'cbody', '200px 380px'),
        ly(16, '<ellipse cx="150" cy="370" rx="40" ry="20" fill="#cdbbff" stroke="#9c82f0" stroke-width="3"/><ellipse cx="250" cy="370" rx="40" ry="20" fill="#cdbbff" stroke="#9c82f0" stroke-width="3"/>'),
        ly(14, '<path d="M86 142 Q82 52 118 34 Q150 58 180 94Z" fill="url(#k46head)"/><path d="M104 122 Q104 72 122 60 Q140 78 160 100Z" fill="#ffb3d9"/>'
               '<path d="M314 142 Q318 52 282 34 Q250 58 220 94Z" fill="url(#k46head)"/><path d="M296 122 Q296 72 278 60 Q260 78 240 100Z" fill="#ffb3d9"/>'),
        ly(30, '<path d="M72 186 L48 196 L70 204 L52 220 L82 220Z M328 186 L352 196 L330 204 L348 220 L318 220Z" fill="#b9a2ff"/>'
               '<ellipse cx="200" cy="172" rx="134" ry="108" fill="url(#k46head)"/>'
               '<path d="M200 76c1.2 9 4 12 13 13-9 1-11.8 4-13 13-1.2-9-4-12-13-13 9-1 11.8-4 13-13Z" fill="#ffd45c" stroke="#f2a900" stroke-width="2"/>' + blush),
        f'<div class="ly" style="transform:translateZ(56px)">{faces}</div>',
        ly(50, '<ellipse cx="166" cy="340" rx="30" ry="22" fill="#e6dcff" stroke="#a68cf3" stroke-width="3"/><ellipse cx="234" cy="340" rx="30" ry="22" fill="#e6dcff" stroke="#a68cf3" stroke-width="3"/>'
               '<path d="M158 352 V344 M174 352 V344 M226 352 V344 M242 352 V344" stroke="#a68cf3" stroke-width="3" stroke-linecap="round"/>'),
    ])


DEFS = ('<svg width="0" height="0" style="position:absolute"><defs>'
        '<linearGradient id="k46fur" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e6dbff"/><stop offset=".6" stop-color="#bba5ff"/><stop offset="1" stop-color="#9c82f0"/></linearGradient>'
        '<radialGradient id="k46head" cx=".42" cy=".34" r=".72"><stop offset="0" stop-color="#f4eeff"/><stop offset=".55" stop-color="#c9b6ff"/><stop offset="1" stop-color="#9f87f0"/></radialGradient>'
        '<radialGradient id="k46belly" cx=".5" cy=".38" r=".62"><stop offset="0" stop-color="#fffbff"/><stop offset="1" stop-color="#ffe2f4"/></radialGradient>'
        '<linearGradient id="k46wing" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b8fff2" stop-opacity=".95"/><stop offset="1" stop-color="#b5c4ff" stop-opacity=".85"/></linearGradient>'
        '<radialGradient id="k46eye" cx=".4" cy=".34" r=".72"><stop offset="0" stop-color="#6447b8"/><stop offset="1" stop-color="#24174d"/></radialGradient>'
        '</defs></svg>')
CLOUD = '<svg viewBox="0 0 200 100" width="100%" height="100%"><path d="M30 90 A28 28 0 0 1 40 40 A36 36 0 0 1 108 28 A30 30 0 0 1 162 48 A22 22 0 0 1 172 90Z" fill="#fff"/></svg>'


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 2.0 + chars / 14 + 0.3 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4646)
    js, space, cards, flat, bcss = [], [], [], [], ''
    A = js.append
    rep = lambda per: int(total / per) + 1
    # ---- sky: clouds + sparkles at depth (few layers on purpose)
    for k in range(6):
        z, w = int(-950 + rnd() * 700), int(260 + rnd() * 220)
        x, y = int(-200 + rnd() * 1300), int(-60 + rnd() * 760)
        space.append(f'<div class="cl" id="cl{k}" style="left:{x}px;top:{y}px;width:{w}px;height:{w // 2}px;transform:translateZ({z}px);opacity:{.55 + rnd() * .35:.2f}">{CLOUD}</div>')
        per = 6 + rnd() * 4
        A(f'tl.fromTo("#cl{k}",{{x:0}},{{x:{(rnd() - .5) * 160:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep(per)},immediateRender:false}},0);')
    for k in range(16):
        z, s = int(-700 + rnd() * 650), int(18 + rnd() * 26)
        x, y = int(-100 + rnd() * 1280), int(-40 + rnd() * 900)
        col = ('#ffffff', '#fff1a8', '#ffd1f0')[k % 3]
        space.append(f'<div class="tw" id="tw{k}" style="left:{x}px;top:{y}px;width:{s}px;height:{s}px;color:{col};transform:translateZ({z}px)"><div>{SPARK}</div></div>')
        per = 1.1 + rnd() * 1.4
        A(f'tl.fromTo("#tw{k} div",{{scale:.35,rotation:0}},{{scale:1.1,rotation:45,duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{rep(per)},immediateRender:false}},{rnd():.2f});')
    A(f'tl.fromTo("#cam",{{rotationY:-4,x:-20}},{{rotationY:4,x:20,duration:6,ease:"sine.inOut",yoyo:true,repeat:{rep(6)},immediateRender:false}},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')
    # ---- cat idle loops
    A(f'tl.fromTo("#cat3d",{{rotationY:-20}},{{rotationY:20,duration:2.6,ease:"sine.inOut",yoyo:true,repeat:{rep(2.6)},immediateRender:false}},0);')
    A(f'tl.fromTo("#cbody",{{scaleY:1}},{{scaleY:1.04,duration:1.2,ease:"sine.inOut",yoyo:true,repeat:{rep(1.2)},immediateRender:false}},0);')
    A(f'tl.fromTo("#ctail",{{rotation:-12}},{{rotation:14,duration:.9,ease:"sine.inOut",yoyo:true,repeat:{rep(.9)},immediateRender:false}},0);')
    A(f'tl.fromTo("#wl",{{rotationY:0}},{{rotationY:55,duration:.5,ease:"sine.inOut",yoyo:true,repeat:{rep(.5)},immediateRender:false}},0);')
    A(f'tl.fromTo("#wr",{{rotationY:0}},{{rotationY:-55,duration:.5,ease:"sine.inOut",yoyo:true,repeat:{rep(.5)},immediateRender:false}},0);')
    t = 1.8
    while t < total - .3:
        A(f'tl.fromTo("#cat .blink",{{scaleY:1,transformOrigin:"50% 50%"}},{{scaleY:.08,duration:.07,ease:"power1.inOut",yoyo:true,repeat:1,immediateRender:false}},{t:.2f});')
        t += 2.2 + rnd() * 2.2
    sparks = ''.join(f'<div class="csp" id="cs{k}" style="color:{("#ffd45c", "#ff8fd0", "#8ff0ff", "#ffffff")[k % 4]}">{SPARK}</div>' for k in range(8))
    ang = [2 * math.pi * k / 8 + rnd() * .5 for k in range(8)]

    start, prev = 0.0, (1.0, 0)
    ns = len(scenes)
    for si, sc in enumerate(scenes):
        acc, br, n = sc['accent'], sc['broll'], len(sc['lines'])
        end = start + sc['dur']
        last = si == ns - 1
        # ---- cat: drop in / hop, change pose, squash, sparkle burst
        pose = (.48, 0) if br else (1.0, 0)
        if si == 0:
            A('tl.fromTo("#cathop",{y:-900},{y:0,duration:.6,ease:"power2.in",immediateRender:false},0);')
            land = .6
        else:
            A(f'tl.fromTo("#cathop",{{y:0}},{{y:-170,duration:.32,ease:"power2.out",immediateRender:false}},{start + .02:.2f});')
            A(f'tl.fromTo("#cathop",{{y:-170}},{{y:0,duration:.3,ease:"power2.in",immediateRender:false}},{start + .34:.2f});')
            land = start + .64
        if si == 0 or pose != prev:
            A(f'tl.fromTo("#catpos",{{scale:{prev[0]},x:{prev[1]}}},{{scale:{pose[0]},x:{pose[1]},duration:.6,ease:"power2.inOut",immediateRender:false}},{start + .02:.2f});')
        prev = pose
        A(f'tl.fromTo("#catsq",{{scaleX:1.16,scaleY:.8}},{{scaleX:1,scaleY:1,duration:.55,ease:"elastic.out(1,.45)",immediateRender:false}},{land:.2f});')
        A(''.join(f'tl.set("#f_{m}",{{opacity:{1 if m == sc["mood"] else 0}}},{start + .3:.2f});' for m in MOODS))
        for k, a in enumerate(ang):
            dist = 180 + rnd() * 90
            A(f'tl.fromTo("#cs{k}",{{x:0,y:0,rotation:0}},{{x:{math.cos(a) * dist:.0f},y:{math.sin(a) * dist * .8 - 40:.0f},rotation:180,duration:.8,ease:"power2.out",immediateRender:false}},{land:.2f});')
            A(f'tl.fromTo("#cs{k}",{{scale:0}},{{scale:1,duration:.4,ease:"power1.out",yoyo:true,repeat:1,immediateRender:false}},{land:.2f});')
        if br:
            # ---- compact title + flat white b-roll card between it and the small cat
            px, res, th = fit_lines([{'text': ' '.join(c['text'] for c in sc['lines']), 'hl': None}], 960, 140, 62, 34)
            flat.append(f'<div class="ttl" id="tt{si}" style="top:{40 + (140 - th) / 2:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px">{rows_html(res[0], acc, INK)}</div>')
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 20, 900, 580))
            flat.append(f'<div class="brc" id="bc{si}" style="border-color:{acc};box-shadow:0 12px 0 {mix(acc, "#3b2a6b", .35)},0 30px 50px rgba(59,42,107,.22)">{bh_}</div>')
            A(f'tl.fromTo("#tt{si}",{{opacity:0,y:-30,scale:.9}},{{opacity:1,y:0,scale:1,duration:.5,ease:"back.out(2)",immediateRender:false}},{start + .15:.2f});')
            A(f'tl.fromTo("#bc{si}",{{opacity:0,y:80,scale:.85}},{{opacity:1,y:0,scale:1,duration:.55,ease:"back.out(1.6)",immediateRender:false}},{start + .1:.2f});')
            A(bj.rstrip('\n'))
            if not last:
                A(f'tl.fromTo("#tt{si},#bc{si}",{{opacity:1,scale:1}},{{opacity:0,scale:.85,duration:.3,ease:"power2.in",immediateRender:false}},{end - .3:.2f});')
        else:
            # ---- speech-bubble card with a thick coloured edge, bottom anchored above the cat
            pad = 54
            pmax = 84 if n == 1 else 68 if n <= 3 else 54
            px, res, th = fit_lines(sc['lines'], 920 - 2 * pad, 600 - 60 - 2 * pad, pmax, 28)
            h = max(240, th + 2 * pad)
            y, lines = (h - th) / 2, []
            for k, (c, rows) in enumerate(zip(sc['lines'], res)):
                lines.append(f'<div class="ln" id="l{si}_{k}" style="top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">{rows_html(rows, c["hlc"], c["ink"])}</div>')
                y += len(rows) * px * LH + px * GAP
            edge = mix(acc, '#3b2a6b', .3)
            slabs = ''.join(f'<div class="sl" style="transform:translateZ(-{k * 6}px);background:{mix(edge, "#241a4a", k / 10)}"></div>' for k in range(6, 0, -1))
            cards.append(f'<div class="bw" id="bw{si}" style="top:{600 - h:.0f}px;height:{h:.0f}px"><div class="hv" id="bh{si}">{slabs}'
                         f'<div class="fc" style="border-color:{acc}"><i class="tail" style="border-color:{acc}"></i>{"".join(lines)}</div></div></div>')
            A(f'tl.fromTo("#bw{si}",{{opacity:0,rotationX:-80,scale:.7}},{{opacity:1,rotationX:6,scale:1,duration:.75,ease:"back.out(1.5)",immediateRender:false}},{start + .3:.2f});')
            hold = end - start - 1.05
            if hold > .5:
                A(f'tl.fromTo("#bh{si}",{{rotationY:-4,y:0}},{{rotationY:4,y:-10,duration:1.8,ease:"sine.inOut",yoyo:true,repeat:{int(hold / 1.8) + 1},immediateRender:false}},{start + 1.05:.2f});')
            stg = min(.35, max(.12, (sc['dur'] * .5 - .55) / n))
            for k, c in enumerate(sc['lines']):
                t0 = start + .55 + k * stg
                A(f'tl.fromTo("#l{si}_{k}",{{opacity:0,y:34,scale:.9}},{{opacity:1,y:0,scale:1,duration:.45,ease:"back.out(2)",immediateRender:false}},{t0:.2f});')
                if c['hl']:
                    hink = '#ffffff' if lum(c['hlc']) < 0.62 else INK
                    A(f'tl.fromTo("#l{si}_{k} .mk",{{backgroundSize:"0% 100%",color:"{c["ink"]}"}},{{backgroundSize:"100% 100%",color:"{hink}",duration:.4,ease:"power2.out",immediateRender:false}},{t0 + .35:.2f});')
            if not last:
                A(f'tl.fromTo("#bw{si}",{{opacity:1,rotationX:6,scale:1}},{{opacity:0,rotationX:70,scale:.8,duration:.35,ease:"power2.in",immediateRender:false}},{end - .35:.2f});')
        start = end

    if bcss: bcss += ('.brc{position:absolute;left:60px;top:196px;width:960px;height:620px;border-radius:48px;border:6px solid;opacity:0;'
                      'background:linear-gradient(170deg,#ffffff 0%,#fff6fc 60%,#f6efff 100%)}\n'
                      '.ttl{position:absolute;left:60px;width:960px;text-align:center;color:#3b2a6b;font-weight:800;white-space:nowrap;opacity:0;'
                      'text-shadow:0 0 18px #fff,0 3px 0 #fff}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{SPACE}', '\n'.join(space)).replace('{CARDS}', '\n'.join(cards))
            .replace('{CAT}', cat_html()).replace('{SPARKS}', sparks).replace('{DEFS}', DEFS).replace('{FLAT}', '\n'.join(flat)).replace('{JS}', '\n'.join(js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#c7b6ff;font-family:"Baloo 2",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;perspective:1200px;perspective-origin:50% 55%;
 background:linear-gradient(180deg,#b6a4ff 0%,#d9b8ff 30%,#ffc4e4 64%,#ffe1c8 100%)}
#cam,#space{position:absolute;left:0;top:0;width:1080px;height:1080px;transform-style:preserve-3d}
.cl,.tw{position:absolute}
.tw div{width:100%;height:100%}
.hill{position:absolute;left:-300px;top:900px;width:1680px;height:420px;border-radius:50%;transform:translateZ(-200px);
 background:radial-gradient(ellipse at 50% 30%,#ffffff 0%,#fbefff 55%,#f1dcff 100%)}
#catpos{position:absolute;left:340px;top:628px;width:400px;height:400px;transform-origin:50% 97%;transform-style:preserve-3d}
#cathop,#catsq,#cat3d{position:absolute;left:0;top:0;width:400px;height:400px;transform-style:preserve-3d}
#catsq{transform-origin:50% 97%}
.ly{position:absolute;left:0;top:0;width:400px;height:400px;transform-style:preserve-3d}
.ly svg{display:block}
.csp{position:absolute;left:182px;top:200px;width:36px;height:36px;transform:scale(0)}
.bw{position:absolute;left:80px;width:920px;opacity:0;transform-origin:50% 100%;transform-style:preserve-3d}
.hv{position:absolute;inset:0;transform-style:preserve-3d}
.sl,.fc{position:absolute;inset:0;border-radius:46px}
.fc{border:6px solid;background:linear-gradient(170deg,#ffffff 0%,#fff6fc 60%,#f6efff 100%);box-shadow:inset 0 4px 0 #fff,inset 0 -10px 20px rgba(161,115,255,.12)}
.tail{position:absolute;left:432px;bottom:-30px;width:52px;height:52px;transform:rotate(45deg);background:#f6efff;border:6px solid;border-top:0;border-left:0;border-radius:0 0 12px 0}
.ln{position:absolute;left:54px;width:812px;text-align:center;font-weight:800;white-space:nowrap;opacity:0;letter-spacing:-.005em}
.row{display:block}
.mk{border-radius:14px;padding:0 8px;margin:0 -2px;background-repeat:no-repeat;background-position:0 0;background-size:0% 100%}
{BCSS}</style></head><body>
{DEFS}
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="cam">
<div id="space"><div class="hill"></div>
{SPACE}
</div>
{CARDS}
<div id="catpos"><div id="cathop"><div id="catsq"><div id="cat3d"><div id="cat">{CAT}</div></div></div></div>{SPARKS}</div>
</div>
{FLAT}
<div id="fade" style="position:absolute;inset:0;background:#b6a4ff"></div>
</div>
</div>
<script>
window.__timelines=window.__timelines||{};
const tl=gsap.timeline({paused:true});
{JS}
tl.to({},{duration:.01},{TOTAL}-.01);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 46 3D Kucing Fantasy (cute fantasy cat) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm46.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
