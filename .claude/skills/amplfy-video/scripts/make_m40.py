#!/usr/bin/env python3
"""Style 40: 3D Clay Render (pastel clay character). Silent 1:1 (1080x1080) explainer, no footage.
Look: a soft peach-to-sky pastel studio with a few clay pebbles floating at different depths. Each scene has a
cute clay mascot (a thick rounded blob with a face, little feet) standing on a clay pedestal, made of real
stacked 3D layers so you see its clay thickness as it turns. Every line sits on its own soft clay plate (thick,
pillowy edges, inner light) in Nunito Black; a highlight is pressed in as a coloured clay pill.
Motion (real CSS 3D): the mascot drops onto its pedestal and bounces, then hops gently with squash and stretch
and turns slowly left and right; it blinks. The clay plates pop up and flip in one by one with a springy bounce.
The whole studio sways a little so the pebbles parallax. Between scenes the mascot jumps away and the plates
squish out; the next mascot drops in.
Use for: cute products, friendly explainers, kids or soft brands.

Usage: python3 scripts/make_m40.py --content content.json [--out engine/m40.html]
Then: python3 scripts/make_offline.py engine/m40.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m40.html --start 0 --end <total> -o ../results/motion/40_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 lines; each line is one clay plate. A line is a string, or an object:          required
             text             the words (wraps to 2 rows, shrinks to fit)                     required
             color            ink | grey | red | blue | green | orange | purple | peach | mint | lilac | sky |
                              butter | pink | coral | "#rrggbb" (light colours are darkened)   default ink
             highlight        a word/phrase inside text, pressed in as a clay pill            optional
             highlight_color  pill colour (same names or hex)                                  default: scene accent
  mood     the mascot's face: happy | wow | worried | cool                  default: rotates happy, wow, cool
  accent   mascot + plate colour: peach | mint | lilac | sky | butter | pink | coral | "#rrggbb"
                                                                            default: rotates per scene
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway on a flat clay card; the mascot shrinks to the top-left and the lines are joined
           into a compact title beside it, +2.4 s default length:                            optional
           {"type": "icons", "items": [{"icon": "coin", "label": "Harga"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "2022", "label": "Subsidi"}, ...]}  {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"mood":"wow","accent":"peach","lines":[{"text":"Harga petrol naik lagi?","highlight":"naik"}]},
    {"lines":["Minyak dunia makin mahal"],"broll":{"type":"icons","link":"arrow",
      "items":[{"icon":"globe","label":"Dunia"},{"icon":"coin","label":"Harga"}]}},
    {"mood":"happy","lines":["Jimat mula hari ini"],"seconds":4}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length; 1-4 lines keep up to 2 rows each, 5-6
lines 1 row each; anything that cannot fit at the minimum size is cut with "…" (comfortable: about 60
characters on one plate, 30 per plate with 6 lines). Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Nunito 800 advance widths, 1/100 em, ASCII 32..126 then "…" (from make_m13.py, measured in Chromium)
_W = [28,26,48,60,60,95,75,26,38,38,45,60,26,44,26,33,60,60,60,60,60,60,60,60,60,60,26,26,60,60,60,47,95,75,69,68,77,61,57,74,78,30,37,69,57,88,75,80,66,80,70,64,63,74,73,112,68,63,61,38,33,38,60,50,39,56,61,48,61,55,38,61,60,27,27,56,33,89,60,59,61,61,41,49,40,59,53,86,56,53,48,41,30,41,60,78]

INK, GREY = '#3b2a4a', '#7a6c86'
ACCENTS = {'peach': '#ffab80', 'mint': '#74d9b0', 'lilac': '#b39cff', 'sky': '#86c3ff', 'butter': '#ffd263',
           'pink': '#ff99c0', 'coral': '#ff8676'}
COLORS = dict(ACCENTS, ink=INK, black=INK, grey=GREY, gray=GREY, red='#e2525c', blue='#4a7fe0', green='#2fae7a',
              orange='#f08a3c', purple='#8a5cf0', yellow='#ffd263', white='#ffffff')
ROTATE = ('peach', 'mint', 'lilac', 'sky', 'butter', 'pink', 'coral')
MOODS = ('happy', 'wow', 'worried', 'cool')
LH = 1.14
THEME = dict(font='"Nunito",sans-serif', ink=INK, accent='#8a6cf0', accent2=ACCENTS['sky'], warm=ACCENTS['coral'],
             gold=ACCENTS['butter'], ok=ACCENTS['mint'], card='#fffaf5', radius=.3, label_weight=900, year_weight=900,
             shadow='0 10px 0 rgba(120,80,110,.16),inset -6px -8px 14px rgba(90,50,90,.14),inset 6px 6px 12px rgba(255,255,255,.9)',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=900):
    return sum(_W[ord(c) - 32] if 32 <= ord(c) < 127 else 78 if c == '…' else 62 for c in text) * px / 100 * 1.07


def color(v, where, name):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f'{where}: "{name}" "{v}" must be one of {", ".join(k for k in COLORS if k not in ("gray", "black", "yellow"))} or a hex like #ffab80')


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
        mood = str(sc.get('mood') or ('happy', 'wow', 'cool')[(i - 1) % 3]).strip().lower()
        if mood not in MOODS: die(f'{w}: "mood" must be one of {", ".join(MOODS)}')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())[:200]
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            ink = color(ln.get('color'), lw, 'color') or INK
            if lum(ink) > 0.55: ink = mix(ink, '#000000', 0.5)
            items.append({'text': text, 'hl': hl, 'ink': ink,
                          'hlc': color(ln.get('highlight_color'), lw, 'highlight_color') or mix(acc, '#000000', .12)})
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
    return width(wt, px) + (px * .36 if hl else 0)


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


def row_w(row, px):
    return sum(wlen(w_, h_, px) for w_, h_ in row) + width(' ', px) * (len(row) - 1)


def cut(rows, cap, px, maxw):
    if len(rows) <= cap: return rows
    rows = [list(r) for r in rows[:cap]]
    last = rows[-1]
    while len(last) > 1 and row_w(last, px) + width('…', px) > maxw: last.pop()
    last[-1] = [last[-1][0].rstrip('.,;:!?…') + '…', last[-1][1]]
    return rows


def fit(wordlists, maxw, avail, pmax, pmin, cap, box_h):
    """Largest px (step 2) where every line wraps to <= cap rows and sum(box_h(px, rows)) <= avail; then cut."""
    px = pmax
    while True:
        res = [wrap(w_, px, maxw) for w_ in wordlists]
        whole = all(wlen(w_, h_, px) <= maxw for wl in wordlists for w_, h_ in wl)
        if (whole and all(len(r) <= cap for r in res) and sum(box_h(px, len(r)) for r in res) <= avail) or px <= pmin: break
        px -= 2
    return px, [cut(r, cap, px, maxw) for r in res]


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


# ---------------------------------------------------------------- the clay mascot
FACES = {
    'happy': '<g class="ey"><ellipse cx="35" cy="46" rx="5.5" ry="7.5"/><ellipse cx="65" cy="46" rx="5.5" ry="7.5"/></g>'
             '<path d="M39 64 Q50 76 61 64" stroke="{K}" stroke-width="4.5" fill="none" stroke-linecap="round"/>',
    'wow': '<g class="ey"><circle cx="35" cy="45" r="8"/><circle cx="65" cy="45" r="8"/></g><ellipse cx="50" cy="70" rx="6.5" ry="8.5"/>',
    'worried': '<g class="ey"><ellipse cx="35" cy="48" rx="5" ry="7"/><ellipse cx="65" cy="48" rx="5" ry="7"/></g>'
               '<path d="M25 33 L41 37 M75 33 L59 37 M38 71 Q44 65 50 69 T62 67" stroke="{K}" stroke-width="4" fill="none" stroke-linecap="round"/>',
    'cool': '<g class="ey"><path d="M27 48 Q35 38 43 48 M57 48 Q65 38 73 48" stroke="{K}" stroke-width="4.5" fill="none" stroke-linecap="round"/></g>'
            '<path d="M36 61 Q50 82 64 61Z"/>',
}


def mascot(si, acc, mood, S, cx, fy):
    """Clay blob standing on a clay pedestal; (cx, fy) is the pedestal centre."""
    BW, BH, T, N = S, S * 1.08, S * .26, 7
    dk = mix(acc, '#5a2f55', .38)
    rad = 'border-radius:50% 50% 44% 44% / 56% 56% 44% 44%'
    slabs = ''.join(f'<i class="lay" style="width:{BW:.0f}px;height:{BH:.0f}px;{rad};transform:translateZ({-T * k / N:.1f}px);'
                    f'background:{mix(acc, dk, .35 + .5 * k / N)}"></i>' for k in range(N, 0, -1))
    glint = '<circle cx="{0}" cy="41" r="2.3" fill="#fff"/>'
    face = (f'<svg viewBox="0 0 100 108" width="{BW:.0f}" height="{BH:.0f}" fill="{INK}">'
            f'<ellipse cx="22" cy="60" rx="8" ry="4.5" fill="#ff7fa0" opacity=".45"/><ellipse cx="78" cy="60" rx="8" ry="4.5" fill="#ff7fa0" opacity=".45"/>'
            + FACES[mood].replace('{K}', INK) + (glint.format(33) + glint.format(63) if mood in ('happy', 'wow', 'worried') else '') + '</svg>')
    front = (f'<i class="lay clay" style="width:{BW:.0f}px;height:{BH:.0f}px;{rad};'
             f'background:radial-gradient(circle at 34% 26%,{mix(acc, "#ffffff", .55)} 0%,{acc} 46%,{mix(acc, dk, .3)} 100%)">{face}</i>')
    fw = S * .3
    feet = ''.join(f'<i class="lay clay" style="left:{x:.0f}px;top:{BH - fw * .45:.0f}px;width:{fw:.0f}px;height:{fw * .62:.0f}px;border-radius:50%;'
                   f'transform:translateZ({-T * .5:.0f}px);background:{mix(acc, dk, .45)}"></i>' for x in (BW * .2, BW * .8 - fw))
    R, PN = S * .82, 6
    pc = mix(acc, '#ffffff', .62)
    discs = ''.join(f'<i class="disc" style="width:{2 * R:.0f}px;height:{2 * R:.0f}px;transform:translateZ({-k * 5}px);'
                    f'background:{mix(pc, "#6a4a70", .12 + .05 * k) if k else pc}"></i>' for k in range(PN, -1, -1))
    discs += f'<i class="disc" id="ms{si}" style="width:{2 * R:.0f}px;height:{2 * R:.0f}px;transform:translateZ(1px);background:radial-gradient(closest-side,rgba(90,50,90,.32),rgba(90,50,90,0) 62%)"></i>'
    return (f'<div class="pt" id="m{si}" style="left:{cx:.0f}px;top:{fy:.0f}px">'
            f'<div class="pt" id="mp{si}"><div class="ped" style="left:{-R:.0f}px;top:{-R:.0f}px;width:{2 * R:.0f}px;height:{2 * R:.0f}px">{discs}</div></div>'
            f'<div class="pt" id="mh{si}"><div class="pt" id="mq{si}"><div class="pt" id="mr{si}">'
            f'<div class="pt" style="left:{-BW / 2:.0f}px;top:{-BH - fw * .1:.0f}px">{feet}{slabs}{front}</div>'
            f'</div></div></div></div>')


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(c['text']) for c in sc['lines'])
        nat = 1.8 + chars / 14 + 0.35 * len(sc['lines']) + (2.4 if sc['broll'] else 0)
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    rnd = prng(4040)
    js, hide, out, brs, bcss = [], [], [], [], ''
    A = js.append

    def ent(sel, frm, to, t, extra=''):   # entrance tween; its from-state is also set at 0 so nothing flashes early
        hide.append(f'gsap.set("{sel}",{{{frm}}});')
        A(f'tl.fromTo("{sel}",{{{frm}}},{{{to},{extra}immediateRender:false}},{t:.2f});')

    # pebbles: clay balls at different depths, the camera sway gives parallax
    peb = []
    for k in range(8):
        s = int(40 + rnd() * 110); z = int(-700 + rnd() * 600)
        x = int(rnd() * 1080) if k % 2 else int((rnd() * 200) if k % 4 else (880 + rnd() * 200))
        y = int(60 + rnd() * 960)
        c = ACCENTS[ROTATE[k % len(ROTATE)]]
        peb.append(f'<i class="peb clay" id="b{k}" style="left:{x - s / 2}px;top:{y - s / 2}px;width:{s}px;height:{s}px;transform:translateZ({z}px);'
                   f'background:radial-gradient(circle at 34% 28%,{mix(c, "#ffffff", .6)},{c} 55%,{mix(c, "#5a2f55", .25)})"></i>')
        per = 4 + rnd() * 3
        A(f'tl.fromTo("#b{k}",{{y:0}},{{y:{(rnd() - .5) * 80:.0f},duration:{per:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);')
    per = 6.0
    A(f'tl.fromTo("#cam",{{rotationY:-4,rotationX:3}},{{rotationY:4,rotationX:-2,duration:{per},ease:"sine.inOut",yoyo:true,repeat:{int(total / per) + 1},immediateRender:false}},0);')
    A('tl.fromTo("#fade",{opacity:1},{opacity:0,duration:.6,ease:"power1.out",immediateRender:false},0);')

    start, ns = 0.0, len(scenes)
    for si, sc in enumerate(scenes):
        acc, br, end, last = sc['accent'], sc['broll'], start + sc['dur'], si == len(scenes) - 1
        sd = 1 if si % 2 == 0 else -1
        A(f'tl.set("#sc{si}",{{visibility:"visible"}},{start:.2f});')
        if not last: A(f'tl.set("#sc{si}",{{visibility:"hidden"}},{end:.2f});')
        words = [words_of(c) for c in sc['lines']]
        body, S = '', 120 if br else 200
        if br:
            mx, fy = 150, 205
            px, rows = fit([sum(words, [])], 740, 170, 60, 30, 2, lambda p, r: r * p * LH)
            th = len(rows[0]) * px * LH
            c0 = sc['lines'][0]
            body += (f'<div class="ttl" id="t{si}" style="left:270px;top:{40 + (170 - th) / 2:.0f}px;font-size:{px}px;line-height:{px * LH:.0f}px;color:{c0["ink"]}">'
                     f'{rows_html(rows[0], c0["hlc"], c0["ink"])}</div>')
            ent(f'#t{si}', 'opacity:0,y:30,rotationX:-60', 'opacity:1,y:0,rotationX:0,duration:.55,ease:"back.out(1.8)"', start + .3)
            bh_, bcss, bj = render_broll(br, si, start, sc['dur'], THEME, (30, 30, 900, 740))
            brs.append(f'<div class="brc clay" id="bc{si}">{bh_}</div>')   # flat, outside the swaying 3D camera
            ent(f'#bc{si}', 'opacity:0,scale:.82,y:60', 'opacity:1,scale:1,y:0,duration:.55,ease:"back.out(1.6)"', start + .08)
            A(bj.rstrip('\n'))
            if not last: A(f'tl.fromTo("#bc{si},#t{si}",{{opacity:1,scale:1}},{{opacity:0,scale:.85,duration:.35,ease:"back.in(1.6)",immediateRender:false}},{end - .4:.2f});')
        else:
            mx, fy = 540, 400
            n = len(words)
            px, res = fit(words, 840, 570, {1: 96, 2: 80, 3: 68, 4: 58}.get(n, 50), 30, 2 if n <= 4 else 1,
                          lambda p, r: r * p * LH + 44 + 14)
            hh = sum(len(r) * px * LH + 58 for r in res) - 14
            y = 470 + (570 - hh) / 2
            for k, (c, rows) in enumerate(zip(sc['lines'], res)):
                h = len(rows) * px * LH + 44
                w = max(260, max(row_w(r, px) for r in rows) + 76)
                pc = mix(acc, '#ffffff', .7 - .08 * (k % 2))
                slabs = ''.join(f'<i class="lay" style="width:{w:.0f}px;height:{h:.0f}px;border-radius:{h * .42:.0f}px;transform:translateZ({-4 * j}px);'
                                f'background:{mix(pc, "#6a4a70", .1 + .06 * j)}"></i>' for j in range(5, 0, -1))
                body += (f'<div class="pt pl" id="p{si}_{k}" style="left:{540 - w / 2:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px">{slabs}'
                         f'<div class="lay clay pf" style="width:{w:.0f}px;height:{h:.0f}px;border-radius:{h * .42:.0f}px;background:{pc};'
                         f'font-size:{px}px;line-height:{px * LH:.0f}px;color:{c["ink"]}">{rows_html(rows, c["hlc"], c["ink"])}</div></div>')
                t = start + .35 + k * .14
                ent(f'#p{si}_{k}', f'scale:0,rotationX:-70,rotationZ:{sd * 8},y:60', 'scale:1,rotationX:0,rotationZ:0,y:0,duration:.65,ease:"back.out(2.2)"', t)
                if c['hl']:
                    A(f'tl.fromTo("#p{si}_{k} .mk",{{backgroundSize:"0% 100%",color:"{c["ink"]}"}},{{backgroundSize:"100% 100%",color:"{"#ffffff" if lum(c["hlc"]) < .6 else INK}",duration:.4,ease:"back.out(2)",immediateRender:false}},{t + .55:.2f});')
                rest = end - t - .65
                if rest > .5:
                    p2 = 1.3 + rnd() * .6
                    A(f'tl.fromTo("#p{si}_{k}",{{rotationZ:0,rotationY:0}},{{rotationZ:{(rnd() - .5) * 3:.1f},rotationY:{sd * 6},duration:{p2:.2f},ease:"sine.inOut",yoyo:true,repeat:{int(rest / p2)},immediateRender:false}},{t + .65:.2f});')
                if not last: A(f'tl.fromTo("#p{si}_{k}",{{scale:1,rotationX:0}},{{scale:0,rotationX:60,duration:.35,ease:"back.in(1.8)",immediateRender:false}},{end - .45 + k * .04:.2f});')
                y += h + 14
        body = mascot(si, acc, sc['mood'], S, mx, fy) + body
        # mascot: pedestal pops, body drops and bounces, then hops, squashes and turns slowly
        t0 = start + (.2 if si == 0 else .05)
        ent(f'#mp{si}', 'scale:0', 'scale:1,duration:.5,ease:"back.out(2)"', t0)
        ent(f'#mh{si}', 'y:-900', 'y:0,duration:.8,ease:"bounce.out"', t0 + .1)
        land = t0 + .9
        per = .55
        rep = int((end - land - .6) / per)
        rep = max(1, rep - (rep % 2 == 0))   # odd: the hop ends on the ground
        A(f'tl.fromTo("#mh{si}",{{y:0}},{{y:{-S * .2:.0f},duration:{per},ease:"power2.out",yoyo:true,repeat:{rep},immediateRender:false}},{land:.2f});')
        A(f'tl.fromTo("#mq{si}",{{scaleY:.9,scaleX:1.08}},{{scaleY:1.04,scaleX:.97,duration:{per},ease:"power2.out",yoyo:true,repeat:{rep},immediateRender:false}},{land:.2f});')
        A(f'tl.fromTo("#ms{si}",{{z:1,scale:1}},{{z:1,scale:.7,duration:{per},ease:"power2.out",yoyo:true,repeat:{rep},immediateRender:false}},{land:.2f});')
        p3 = 2.6
        A(f'tl.fromTo("#mr{si}",{{rotationY:{-sd * 26}}},{{rotationY:{sd * 26},duration:{p3},ease:"sine.inOut",yoyo:true,repeat:{int((end - t0) / p3) + 1},immediateRender:false}},{t0:.2f});')
        if sc['dur'] > 3:
            A(f'tl.fromTo("#m{si} .ey",{{scaleY:1}},{{scaleY:.12,duration:.08,ease:"power1.inOut",yoyo:true,repeat:1,immediateRender:false}},{start + sc["dur"] * .55:.2f});')
        if not last:
            A(f'tl.fromTo("#mh{si}",{{y:0,rotationZ:0}},{{y:-1000,rotationZ:{sd * 25},duration:.5,ease:"power2.in",immediateRender:false}},{end - .5:.2f});')
            A(f'tl.fromTo("#mp{si}",{{scale:1}},{{scale:0,duration:.35,ease:"back.in(2)",immediateRender:false}},{end - .4:.2f});')
        out.append(f'<div class="sc" id="sc{si}">{body}</div>')
        start = end

    if bcss: bcss += ('.brc{position:absolute;left:60px;top:240px;width:960px;height:800px;border-radius:64px;background:#fffaf5;'
                      'box-shadow:0 16px 0 rgba(150,100,140,.18),0 30px 50px rgba(120,80,110,.18),inset -10px -14px 26px rgba(90,50,90,.12),inset 10px 12px 22px #fff}\n')
    page = (PAGE.replace('{BCSS}', bcss).replace('{TOTAL}', str(total)).replace('{PEB}', ''.join(peb)).replace('{BRS}', ''.join(brs))
            .replace('{SCENES}', '\n'.join(out)).replace('{JS}', '\n'.join(hide + js)))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nunito:wght@900&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#ffeede;font-family:"Nunito",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:linear-gradient(170deg,#ffe7d6 0%,#fff1e8 45%,#e4efff 100%);perspective:1200px;perspective-origin:50% 40%}
#cam,.sc,.pt,.ped{position:absolute;transform-style:preserve-3d}
#cam,.sc{left:0;top:0;width:1080px;height:1080px}
.sc{visibility:hidden}
.pt{left:0;top:0}
.ped{transform:rotateX(76deg)}
.disc{position:absolute;left:0;top:0;border-radius:50%}
.lay{position:absolute;left:0;top:0;display:block}
.clay{box-shadow:inset -8px -12px 20px rgba(80,40,80,.2),inset 9px 10px 18px rgba(255,255,255,.6)}
.peb{position:absolute;border-radius:50%}
.pf{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-weight:900;white-space:nowrap;letter-spacing:-.01em;
 box-shadow:0 10px 18px rgba(110,70,100,.14),inset -6px -9px 16px rgba(80,40,80,.14),inset 7px 8px 14px rgba(255,255,255,.85)}
.ttl{position:absolute;width:760px;font-weight:900;white-space:nowrap;letter-spacing:-.01em}
.row{display:block}
.mk{border-radius:999px;padding:0 .18em;margin:0 -.02em;background-repeat:no-repeat;background-position:0 0;background-size:0% 100%;
 box-shadow:inset -3px -4px 6px rgba(0,0,0,.12),inset 3px 3px 5px rgba(255,255,255,.45)}
.ey{transform-box:fill-box;transform-origin:center}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="cam">{PEB}
{SCENES}
</div>
{BRS}<div id="fade" style="position:absolute;inset:0;background:#fff1e8"></div>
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
    ap = argparse.ArgumentParser(description='Style 40 3D Clay Render (pastel clay mascot) from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm40.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
