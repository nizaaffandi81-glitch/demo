#!/usr/bin/env python3
"""Style 43: 3D Pentas Produk (product on a studio stage). Silent 1:1 (1080x1080) explainer / ad, no footage.
Look: a dark studio with warm spotlight beams and dust floating in them. A round turntable stage with real
thickness and a glowing rim holds one generated 3D product (a box, a can or a bottle, built from real 3D faces
and strips, with an optional label on it) and an optional starburst price/claim badge. The text sits above in
Montserrat ExtraBold: the first line is the white headline, the rest are smaller supporting lines.
Motion (real CSS 3D): the lights switch on, the product rises out of the stage spinning and then turns slowly
on the turntable (360 degrees), a fixed studio highlight slides over its surface as it turns, the beams sway
and the camera looks down from slightly above. Text widens in and settles (a tracking-in feel), the highlight turns
gold with an underline sweep. Between scenes the product sinks into the stage and the next one rises.
Use for: product ads, offers, "kenapa pilih ...", price changes, launches.

Usage: python3 scripts/make_m43.py --content content.json [--out engine/m43.html]
Then: python3 scripts/make_offline.py engine/m43.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m43.html --start 0 --end <total> -o ../results/motion/43_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines above the stage; with 2+ lines the FIRST is the headline. A line is a string or an object:  required
             text             the words (wraps, shrinks to fit)                                    required
             color            white | grey | gold | red | cyan | violet | lime | orange | "#rrggbb"
                              (dark colours are lightened so they stay readable)                  default white / grey
             highlight        a word/phrase inside text, turns gold with an underline sweep       optional
             highlight_color  highlight colour (same names or hex)                                default gold
  product  the object on the stage: box | can | bottle                     default: rotates box, can, bottle
  label    short text printed on the product, e.g. "RON95"                 optional (about 10 characters)
  badge    short text in a starburst beside the product, e.g. "+20 sen"   optional (about 10 characters)
  accent   product + rim colour: gold | red | cyan | violet | lime | orange | "#rrggbb"   default: rotates
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat dark glass card; the stage sinks away, the lines are joined into a
           compact title above, +2.4 s default length; not together with product/label/badge:  optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Harga"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2022", "label": "Subsidi"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"product":"can","label":"RON95","badge":"+20 sen","accent":"red",
     "lines":[{"text":"Harga petrol naik","highlight":"naik"},"Apa puncanya?"]},
    {"lines":["Ikut minyak dunia"],"broll":{"type":"icons","items":[{"icon":"globe","label":"Dunia"},{"icon":"coin","label":"Harga"}]}},
    {"product":"box","lines":["Jimat setiap minggu"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; 1-3 lines keep up to 2 rows each, 4-6
lines 1 row each; anything that cannot fit at the minimum size is cut with "…" (comfortable: headline about
35 characters, other lines 50). Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

WHITE, GREY, GOLD = '#ffffff', '#c9c0d6', '#ffc94a'
ACCENTS = {'gold': '#f2b233', 'red': '#e8433f', 'cyan': '#22b8d8', 'violet': '#8d5cf0', 'lime': '#8fd14f', 'orange': '#f27b2a'}
COLORS = dict(ACCENTS, white=WHITE, grey=GREY, gray=GREY, ink=WHITE, yellow=GOLD, blue='#4f8dff', green='#4fd18a', pink='#ff6fae', black='#222222')
ROTATE = ('gold', 'red', 'cyan', 'violet', 'lime', 'orange')
PRODUCTS = ('box', 'can', 'bottle')
LH = 1.22
THEME = dict(font='"Montserrat",sans-serif', ink='#ffffff', accent=GOLD, accent2=ACCENTS['cyan'], warm=ACCENTS['orange'],
             gold=GOLD, ok=ACCENTS['lime'], card='#2a2233', card_line='#463a52', radius=.18, year_weight=800, label_weight=800,
             glow='rgba(255,201,74,.45)', measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    """Conservative Montserrat 800 width (no measured table): em per character class, Montserrat runs wide."""
    em = sum(.32 if c in " .,:;!|il'`" else .98 if c in 'MWmw' else .8 if c.isupper() or c.isdigit() else .64 for c in text)
    return em * px * 1.06


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "ink", "black"))} or a hex like #f2b233')


def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def lum(h):
    r, g, b = (x / 255 for x in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(rgb(a), rgb(b)))


def short(v, where, name, n):
    if v is None: return ''
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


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
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())[:200]
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or (WHITE if j == 1 else GREY)
            if lum(ink) < 0.4: ink = mix(ink, '#ffffff', 0.5)
            items.append({'text': text, 'hl': hl, 'ink': ink, 'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or GOLD})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and any(sc.get(k) is not None for k in ('product', 'label', 'badge')):
            die(f'{w}: use either "broll" or "product"/"label"/"badge", not both')
        prod = str(sc.get('product') or PRODUCTS[(i - 1) % 3]).strip().lower()
        if prod not in PRODUCTS: die(f'{w}: "product" must be one of {", ".join(PRODUCTS)}')
        out.append({'lines': items, 'seconds': secs, 'accent': acc, 'product': prod, 'broll': broll,
                    'label': short(sc.get('label'), w, 'label', 24), 'badge': short(sc.get('badge'), w, 'badge', 24)})
    return out


# ---------------------------------------------------------------- text fit (same approach as make_m40.py)
def words_of(c):
    t, a, b = c['text'], -1, -1
    if c['hl']:
        a = t.lower().index(c['hl'].lower()); b = a + len(c['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px, maxw):
    rows, cur, cw = [], [], 0
    sp = width(' ', px)
    for wt, hl in words:
        ww = width(wt, px)
        if ww > maxw:
            while len(wt) > 1 and width(wt + '…', px) > maxw: wt = wt[:-1]
            wt += '…'; ww = width(wt, px)
        if cur and cw + sp + ww > maxw:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def cut(rows, cap, px, maxw):
    if len(rows) <= cap: return rows
    rows = [list(r) for r in rows[:cap]]
    last = rows[-1]
    while len(last) > 1 and width(' '.join(w_ for w_, _ in last) + ' …', px) > maxw: last.pop()
    last[-1] = [last[-1][0].rstrip('.,;:!?…') + '…', last[-1][1]]
    return rows


def fit(wordlists, maxw, avail, pmax, pmin, cap):
    """Headline at h px, other lines at .62 h; largest h where everything fits, then cut with …"""
    h = pmax
    while True:
        sz = [h if k == 0 else round(h * .62) for k in range(len(wordlists))]
        res = [wrap(w_, p, maxw) for w_, p in zip(wordlists, sz)]
        whole = all(width(w_, p) <= maxw for wl, p in zip(wordlists, sz) for w_, _ in wl)
        hh = sum(len(r) * p * LH for r, p in zip(res, sz)) + .25 * h * (len(res) > 1)
        if (whole and all(len(r) <= cap for r in res) and hh <= avail) or h <= pmin: break
        h -= 2
    res = [cut(r, cap, p, maxw) for r, p in zip(res, sz)]
    return sz, res, sum(len(r) * p * LH for r, p in zip(res, sz)) + .25 * h * (len(res) > 1)


def fit_short(text, maxw, pmax, pmin):
    px = pmax
    while px > pmin and width(text, px) > maxw: px -= 1
    while width(text, px) > maxw and len(text) > 2: text = text[:-2].rstrip() + '…'
    return px, text


def rows_html(rows, hlc):
    out = []
    for row in rows:
        parts, run = [], []
        for wt, hl in row + [['', False]]:
            if hl: run.append(html.escape(wt)); continue
            if run:
                parts.append(f'<b class="mk" style="background-image:linear-gradient({hlc},{hlc})">{" ".join(run)}</b>'); run = []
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


# ---------------------------------------------------------------- 3D product pieces (origin = centre of the stage top)
def disc(r, y, bg, extra=''):
    return f'<i class="f" style="left:{-r:.0f}px;top:{-r:.0f}px;width:{2 * r:.0f}px;height:{2 * r:.0f}px;border-radius:50%;transform:translateY({y:.1f}px) rotateX(90deg);background:{bg};{extra}"></i>'


def cyl(r, h, y0, bg, n):
    """Upright cylinder of n strips from y0 (bottom) up h px, with a top cap."""
    sw = 2 * r * math.tan(math.pi / n) + 1.5
    return (''.join(f'<i class="f bf" style="left:{-sw / 2:.1f}px;top:{y0 - h:.0f}px;width:{sw:.1f}px;height:{h:.0f}px;'
                    f'transform:rotateY({360 * k / n:.2f}deg) translateZ({r}px);background:{bg}"></i>' for k in range(n))
            + disc(r, y0 - h, f'radial-gradient(circle at 40% 35%,#f4f1f7,#9a93a6 70%,#6b6475)'))


def label_html(text, w, h, z, fg):
    px, t = fit_short(text, w - 16, int(h * .5), 14)
    return (f'<i class="f bf lab" style="left:{-w / 2:.0f}px;top:{-h:.0f}px;width:{w:.0f}px;height:{h:.0f}px;transform:translateZ({z:.0f}px);'
            f'font-size:{px}px;line-height:{h:.0f}px;color:{fg}">{html.escape(t)}</i>')


def product(kind, acc, label):
    lt, dk = mix(acc, '#ffffff', .3), mix(acc, '#0c0810', .45)
    if kind == 'box':
        W_, H_ = 220, 270
        stripe = f'linear-gradient(180deg,{lt} 0%,{acc} 40%,{dk} 100%)'
        faces = ''.join(f'<i class="f bf" style="left:{-W_ / 2}px;top:{-H_}px;width:{W_}px;height:{H_}px;transform:rotateY({a}deg) translateZ({W_ / 2}px);'
                        f'background:{stripe};box-shadow:inset 0 0 0 3px rgba(255,255,255,.12),inset 0 -40px 60px rgba(0,0,0,{s})"></i>'
                        for a, s in ((0, .15), (90, .45), (180, .55), (270, .35)))
        faces += disc(W_ / 2 * 1.414, -H_, lt, 'border-radius:0;clip-path:inset(14.6%)')
        band = ''.join(f'<i class="f bf" style="left:{-W_ / 2}px;top:{-H_ * .62:.0f}px;width:{W_}px;height:{H_ * .2:.0f}px;transform:rotateY({a}deg) translateZ({W_ / 2 + 1}px);background:rgba(255,255,255,.88)"></i>'
                       for a in (0, 180))
        lab = label_html(label, W_, H_ * .2, W_ / 2 + 2, dk).replace(f'top:{-H_ * .2:.0f}px', f'top:{-H_ * .62:.0f}px') if label else ''
        return faces + band + lab, H_
    if kind == 'can':
        R, H_ = 96, 260
        bg = f'linear-gradient(180deg,#d9d4de 0%,#8f8899 6%,{lt} 9%,{acc} 50%,{dk} 91%,#8f8899 94%,#cfcad6 100%)'
        lab = label_html(label, R, 64, R + 2, '#ffffff').replace('top:-64px', f'top:{-H_ * .5 - 32:.0f}px') if label else ''
        return cyl(R, H_, 0, bg, 20) + lab, H_
    R, H_ = 78, 220   # bottle
    body = f'linear-gradient(180deg,{lt} 0%,{acc} 30%,{dk} 100%)'
    lab = label_html(label, R, 56, R + 2, '#ffffff').replace('top:-56px', f'top:{-H_ * .45 - 28:.0f}px') if label else ''
    return (cyl(R, H_, 0, body, 18) + cyl(50, 26, -H_, body, 14) + cyl(30, 62, -H_ - 26, body, 12)
            + cyl(34, 30, -H_ - 88, 'linear-gradient(180deg,#f2eef6,#8e8799)', 12) + lab), H_ + 118


STAR = ''.join(f'{"L" if k else "M"}{50 + (48 if k % 2 == 0 else 38) * math.cos(math.pi * k / 12):.1f} {50 + (48 if k % 2 == 0 else 38) * math.sin(math.pi * k / 12):.1f}' for k in range(24)) + 'Z'


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 2.0 + chars / 14 + 0.3 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4343)
    js, hide, texts, prods, brs, bcss = [], [], [], [], [], ''
    A = js.append

    def ent(sel, frm, to, t):   # entrance tween; its from-state is also set up front so nothing flashes early
        hide.append(f'gsap.set("{sel}",{{{frm}}});')
        A(f'tl.fromTo("{sel}",{{{frm}}},{{{to},immediateRender:false}},{t:.2f});')

    # studio: beams switch on and sway, dust drifts up through them
    beams, dust = '', ''
    for k, (x, rot) in enumerate(((300, -16), (540, 0), (780, 16))):
        beams += f'<div class="beam" id="bm{k}" style="left:{x - 230}px;transform:rotate({rot}deg)"></div>'
        ent(f'#bm{k}', 'opacity:0', 'opacity:1,duration:.5,ease:"steps(5)"', .05 + k * .12)
        per = 4 + k
        A(f'tl.fromTo("#bm{k}",{{rotation:{rot - 4}}},{{rotation:{rot + 4},duration:{per},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},.6);')
    for k in range(28):
        x, y, s = 180 + rnd() * 720, 80 + rnd() * 760, 2 + rnd() * 3.5
        dust += f'<i class="dust" id="d{k}" style="left:{x:.0f}px;top:{y:.0f}px;width:{s:.1f}px;height:{s:.1f}px;opacity:{.25 + rnd() * .5:.2f}"></i>'
        per = 3 + rnd() * 3
        A(f'tl.fromTo("#d{k}",{{y:0,x:0}},{{y:{-40 - rnd() * 60:.0f},x:{(rnd() - .5) * 40:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);')
    A('tl.fromTo("#set",{z:-400,rotationX:-17,rotationY:-25},{z:0,rotationX:-17,rotationY:0,duration:1.6,ease:"power3.out",immediateRender:false},0);')
    A(f'tl.fromTo("#rim",{{rotationY:0}},{{rotationY:{int(total * 20)},duration:{total},ease:"none",immediateRender:false}},0);')

    start, ns, down = 0.0, len(scenes), False
    for si, sc in enumerate(scenes):
        acc, br, end, last = sc['accent'], sc['broll'], start + sc['dur'], si == ns - 1
        sd = 1 if si % 2 == 0 else -1
        if bool(br) != down:   # the stage sinks away for b-roll scenes and comes back after
            frm, to = ('0', '520') if br else ('520', '0')
            A(f'tl.fromTo("#lift",{{y:{frm}}},{{y:{to},duration:.6,ease:"power2.inOut",immediateRender:false}},{max(0, start - .25):.2f});')
            down = bool(br)
        words = [words_of(c) for c in sc['lines']]
        if br:
            sz, res, hh = fit([sum(words, [])], 960, 170, 56, 28, 2)
            top, lines = 40 + (170 - hh) / 2, sc['lines'][:1]
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 720))
            brs.append(f'<div class="brc" id="bc{si}" style="box-shadow:0 0 0 2px {acc}88,0 0 60px {acc}40,0 40px 80px rgba(0,0,0,.6)">{bh_}</div>')
            ent(f'#bc{si}', 'opacity:0,y:80,scale:.9', 'opacity:1,y:0,scale:1,duration:.55,ease:"power3.out"', start + .08)
            A(bj.rstrip('\n'))
            if not last: A(f'tl.fromTo("#bc{si}",{{opacity:1,y:0}},{{opacity:0,y:60,duration:.35,ease:"power2.in",immediateRender:false}},{end - .4:.2f});')
        else:
            n = len(words)
            sz, res, hh = fit(words, 960, 330, {1: 92, 2: 84, 3: 76}.get(n, 64), 32, 2 if n <= 3 else 1)
            top, lines = 50 + (330 - hh) / 2, sc['lines']
            # product rises from the stage spinning, then turns slowly on the turntable
            body, ph = product(sc['product'], acc, sc['label'])
            sw, sh_, sz_ = {'can': (182, 260, 98), 'bottle': (148, 220, 80)}.get(sc['product'], (0, 0, 0))   # fixed studio highlight over the turning body
            spec = f'<i class="spec" style="left:{-sw / 2:.0f}px;top:{-sh_}px;width:{sw}px;height:{sh_}px;transform:translateZ({sz_}px)"></i>' if sw else ''
            badge = ''
            if sc['badge']:
                bpx, bt = fit_short(sc['badge'], 128, 40, 16)
                badge = (f'<div class="bdg" id="bg{si}" style="left:{150}px;top:{-ph - 40:.0f}px"><svg viewBox="0 0 100 100" width="170" height="170">'
                         f'<path d="{STAR}" fill="{GOLD if acc != ACCENTS["gold"] else ACCENTS["red"]}"/></svg>'
                         f'<span style="font-size:{bpx}px">{html.escape(bt)}</span></div>')
            prods.append(f'<div class="p3" id="pp{si}">{disc(150, -2, "radial-gradient(closest-side,rgba(0,0,0,.55),rgba(0,0,0,0))")}'
                         f'<div class="p3" id="pt{si}">{body}</div>{spec}{badge}</div>')
            t0 = start + (.3 if si == 0 else .15)
            ent(f'#pp{si}', 'y:340,scale:.3', 'y:0,scale:1,duration:1.0,ease:"back.out(1.3)"', t0)
            A(f'tl.fromTo("#pt{si}",{{rotationY:{-sd * 420}}},{{rotationY:{-sd * 60},duration:1.2,ease:"power3.out",immediateRender:false}},{t0:.2f});')
            spin = end - t0 - 1.2 + (0 if last else .1)
            if spin > .2: A(f'tl.fromTo("#pt{si}",{{rotationY:{-sd * 60}}},{{rotationY:{-sd * 60 + sd * 60 * spin:.1f},duration:{spin:.2f},ease:"none",immediateRender:false}},{t0 + 1.2:.2f});')
            if sc['badge']:
                ent(f'#bg{si}', 'z:60,scale:0,rotation:-40', 'z:60,scale:1,rotation:0,duration:.6,ease:"back.out(2.6)"', t0 + .9)
                rest = end - t0 - 1.5
                if rest > .5: A(f'tl.fromTo("#bg{si}",{{z:60,rotation:0,scale:1}},{{z:60,rotation:{sd * 8},scale:1.06,duration:.9,ease:"sine.inOut",yoyo:true,repeat:{int(rest / .9)},immediateRender:false}},{t0 + 1.5:.2f});')
            if not last: A(f'tl.fromTo("#pp{si}",{{y:0,scale:1}},{{y:360,scale:.3,duration:.5,ease:"power2.in",immediateRender:false}},{end - .45:.2f});')
            (hide if si == 0 else js).append(f'gsap.set("#glow",{{color:"{acc}"}});' if si == 0 else f'tl.set("#glow",{{color:"{acc}"}},{start:.2f});')
        blk, y = '', top
        for k, (c, rows) in enumerate(zip(lines, res)):
            px = sz[k]
            if k: y += .25 * sz[0] if k == 1 else 0
            hlc = c['hlc'] if not br else sc['lines'][0]['hlc']
            blk += (f'<div class="ln" id="l{si}_{k}" style="top:{y:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">'
                    f'{rows_html(rows, hlc)}</div>')
            t = start + .25 + k * .15
            ent(f'#l{si}_{k}', 'opacity:0,scaleX:1.3,y:20', 'opacity:1,scaleX:1,y:0,duration:.7,ease:"power3.out"', t)
            if any(h_ for r in rows for _, h_ in r):
                A(f'tl.fromTo("#l{si}_{k} .mk",{{color:"{c["ink"]}",backgroundSize:"0% .08em"}},{{color:"{hlc}",backgroundSize:"100% .08em",duration:.45,ease:"power2.out",immediateRender:false}},{t + .65:.2f});')
            if not last: A(f'tl.fromTo("#l{si}_{k}",{{opacity:1,y:0}},{{opacity:0,y:-30,duration:.35,ease:"power2.in",immediateRender:false}},{end - .4 + k * .04:.2f});')
            y += len(rows) * px * LH
        texts.append(f'<div class="sc" id="sc{si}">{blk}</div>')
        A(f'tl.set("#sc{si}",{{visibility:"visible"}},{start:.2f});')
        if not last: A(f'tl.set("#sc{si}",{{visibility:"hidden"}},{end:.2f});')
        start = end

    # turntable: stacked discs (thickness) + a glowing rim with marker dots that turn
    R = 300
    stage = ''.join(disc(R - k * .6, 6 * k, mix('#2a2430', '#0c0a10', k / 9)) for k in range(9, 0, -1))
    stage += disc(R, 0, 'radial-gradient(circle,#4a4152 0%,#2b2532 55%,#1d1923 100%)', 'box-shadow:inset 0 0 0 5px rgba(255,255,255,.18)')
    stage += disc(R * .78, -1, 'radial-gradient(ellipse 50% 50%,rgba(255,236,200,.35),rgba(255,236,200,0) 80%)')
    rim = ''.join(f'<i class="f" style="left:-7px;top:-7px;width:14px;height:14px;border-radius:50%;background:#fff3d6;box-shadow:0 0 12px #ffd27a;'
                  f'transform:rotateY({k * 30}deg) translateZ({R - 22}px) translateY(-2px) rotateX(90deg)"></i>' for k in range(12))
    if bcss: bcss += '.brc{position:absolute;left:60px;top:250px;width:960px;height:780px;border-radius:36px;background:linear-gradient(170deg,#2f2738,#1b1621)}\n'
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{BEAMS}', beams).replace('{DUST}', dust)
            .replace('{STAGE}', stage).replace('{RIM}', rim).replace('{PRODS}', ''.join(prods))
            .replace('{TEXT}', '\n'.join(texts)).replace('{BRS}', ''.join(brs)).replace('{JS}', '\n'.join(hide + js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Montserrat:wght@800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#07060a;font-family:"Montserrat",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(ellipse 70% 55% at 50% 62%,#2b2433 0%,#141118 55%,#060508 100%);perspective:1500px;perspective-origin:50% 55%}
#glow{position:absolute;left:140px;top:640px;width:800px;height:420px;opacity:.3;color:#f2b233;background:radial-gradient(closest-side,currentColor,transparent)}
.beam{position:absolute;top:-60px;width:460px;height:1000px;transform-origin:50% 0;opacity:0;clip-path:polygon(44% 0,56% 0,100% 100%,0 100%);
 background:linear-gradient(180deg,rgba(255,238,205,.30) 0%,rgba(255,238,205,.10) 55%,rgba(255,238,205,0) 90%)}
.dust{position:absolute;border-radius:50%;background:#fff1d4}
#lift{position:absolute;left:540px;top:850px;width:0;height:0;transform-style:preserve-3d}
#set{position:absolute;left:0;top:0;transform-style:preserve-3d;transform:rotateX(-17deg)}
#rim,.p3{position:absolute;left:0;top:0;transform-style:preserve-3d}
.f{position:absolute;display:block}
.bf{backface-visibility:hidden}
.lab{text-align:center;font-weight:800;white-space:nowrap;letter-spacing:.04em}
.spec{position:absolute;border-radius:10px;
 background:linear-gradient(90deg,transparent 18%,rgba(255,255,255,.38) 30%,rgba(255,255,255,0) 42%,transparent 74%,rgba(255,255,255,.12) 84%,transparent 92%)}
.bdg{position:absolute;width:170px;height:170px;transform:translateZ(60px)}
.bdg svg{position:absolute;left:0;top:0;filter:drop-shadow(0 8px 14px rgba(0,0,0,.5))}
.bdg span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-weight:800;color:#1a1208;white-space:nowrap}
.sc{position:absolute;inset:0;visibility:hidden}
.ln{position:absolute;left:0;width:1080px;text-align:center;font-weight:800;white-space:nowrap;text-shadow:0 4px 24px rgba(0,0,0,.6)}
.row{display:block}
.mk{background-repeat:no-repeat;background-position:0 96%;background-size:0% .08em}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="glow"></div>
{BEAMS}
<div id="lift"><div id="set">{STAGE}<div id="rim">{RIM}</div>
{PRODS}
</div></div>
{DUST}
{TEXT}
{BRS}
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
    ap = argparse.ArgumentParser(description='Style 43 3D Pentas Produk (product on a studio stage) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm43.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
