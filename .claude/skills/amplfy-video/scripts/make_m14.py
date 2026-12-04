#!/usr/bin/env python3
"""Style 14: data infographic motion graphic (no footage, silent), 1:1 1080x1080.
White/blue dashboard look, Inter. Bars grow from the baseline, lines draw left to right, donuts sweep round,
numbers count up. A segmented progress bar and a scene counter ("02 / 05") sit at the top.

Usage: python3 scripts/make_m14.py --content content.json [--out engine/m14.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m14.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                        required
  seconds  scene length, 2-15                                                     optional; default from text + chart
  number   one big figure that counts up, written as you want it shown:          optional
           "RM3.47", "45%", "1,200", "2.5 juta", or a plain number 87
           - alone (no chart): shown huge in the middle, the lines become its caption underneath
           - with a bar/line chart: a blue callout on the highlighted bar / last point
           - with a donut: shown in the donut's centre
  chart    a chart that grows in, the lines become its title at the top:          optional
           {"type": "bar" | "line" | "donut",                                     default "bar"
            "values": [2.05, 2.05, 3.47],      2-8 numbers (donut: 2-5, all above 0)   required
            "labels": ["2022", "2023", "2024"], one short label per value            optional
            "prefix": "RM", "suffix": "%",      put around every value label         optional
            "highlight": "2024"}                the label drawn in strong blue;      default last (donut: first)
  broll    an animated cutaway drawn in the style's own flat look; lines become the title, like chart:   optional
           a scene has chart OR broll OR number OR none. The first element appears ~0.35 s in, the rest land
           progressively until ~72% of the scene.
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words                                                       required
  color            navy | blue | sky | teal | green | orange | red | grey | black | white | "#rrggbb"   default navy
  highlight        a word/phrase inside text, drawn in highlight_color with a soft marker under it
  highlight_color  colour for highlight                                            default blue
Example:
  {"scenes": [
    {"lines": ["Harga RON97", {"text": "naik lagi", "highlight": "naik"}], "number": "RM3.47"},
    {"lines": ["Harga seliter, 3 tahun"], "chart": {"type": "bar", "labels": ["2022","2023","2024"],
                                                    "values": [3.35, 3.40, 3.47], "prefix": "RM"}},
    {"lines": ["Dari mana minyak kita?"], "chart": {"type": "donut", "labels": ["Import","Tempatan"], "values": [60, 40], "suffix": "%"}},
    {"lines": ["Pelabuhan dirampas"], "broll": {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}]}}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the frame;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'navy': '#0d1b3e', 'blue': '#1f5eff', 'sky': '#5aa9ff', 'teal': '#0fb5a6', 'green': '#18a957',
          'orange': '#ff8a1f', 'red': '#e5383b', 'grey': '#7a869a', 'gray': '#7a869a', 'black': '#0a0a0a',
          'white': '#ffffff', 'yellow': '#f5b800', 'pink': '#e8488a', 'purple': '#7b4dff'}
NAVY, BLUE, PALE, GREYC = '#0d1b3e', '#1f5eff', '#b9cdfb', '#7a869a'
DONUT = [BLUE, '#5aa9ff', '#0fb5a6', '#8fa6d8', '#d6e2fb']

# glyph advance widths at 100px, chars 32..126 (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127))
_T = {800: '22 36 59 66 66 103 68 35 38 38 58 69 35 47 35 40 69 44 64 66 69 63 66 59 66 66 35 36 69 69 69 58 104 77 66 74 72 61 59 75 75 29 59 74 57 94 77 77 65 78 66 66 68 73 77 106 76 75 68 38 40 38 49 48 38 59 64 60 64 60 41 64 64 28 28 59 28 93 64 62 64 64 42 57 38 64 62 86 59 62 58 49 39 49 69',
      900: '20 38 62 66 67 104 70 37 39 39 61 69 37 47 37 41 71 45 65 67 70 65 67 59 68 67 37 38 69 69 69 60 106 79 67 75 72 61 58 75 75 29 60 76 57 96 77 78 66 79 67 67 69 72 79 108 79 78 69 39 41 39 50 49 40 60 65 60 65 61 42 65 65 30 30 61 30 94 65 63 65 65 43 59 40 65 63 88 61 64 59 51 41 51 69',
      600: '27 30 49 64 65 99 65 31 37 37 52 67 30 46 30 37 65 41 62 63 66 60 63 57 63 63 30 32 67 67 67 53 98 71 66 73 72 60 59 75 74 27 58 69 57 91 76 77 64 77 65 65 65 74 71 100 70 70 64 37 37 37 48 46 34 57 62 58 62 59 38 62 60 25 25 56 25 89 60 60 62 62 39 54 34 60 57 83 56 58 56 44 35 44 67'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, wt=800):
    t = W[wt]
    return sum(t.get(c, 72) for c in text) * px / 100 * 1.03   # 3% safety (kerning, accents)


def fit(text, maxw, best, minimum, wt=800):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, wt), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, wt) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


# b-roll look (scripts/broll_lib.py); exact values so the reference output stays as it was
THEME = dict(font='"Inter",sans-serif', ink=NAVY, accent=BLUE, accent2='#5aa9ff', warm='#ff8a1f', gold='#f5b800', ok='#0fb5a6',
             card='#fff', card_line='#e3eaf6', line='#dde5f3', muted='#8fa6d8', paper='#e8f0ff', paper_dot='#c6d7f7',
             paper_line='#d6e2fb', wave='#b9cdfb', shadow='0 14px 34px rgba(13,27,62,.12)',
             drop='drop-shadow(0 6px 8px rgba(13,27,62,.2))', measure=width)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #1f5eff")


def tint(c, a='26'):
    if len(c) == 4: c = '#' + ''.join(x * 2 for x in c[1:])
    return c + a


def parse_number(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float, str)): die(f'{where}: write it like "RM3.47", "45%" or 1200')
    s = str(v).strip()
    m = re.fullmatch(r'(\D*?)(-?\d[\d,]*(?:\.\d+)?)(.*)', s)
    if not m: die(f'{where}: "{s}" has no digits; write it like "RM3.47", "45%" or 1200')
    pre, num, suf = m.groups()
    dec = len(num.split('.')[1]) if '.' in num else 0
    return {'pre': pre, 'val': float(num.replace(',', '')), 'dec': dec, 'group': ',' in num, 'suf': suf, 'text': s}


def fmt(v, dec, group):
    return f'{v:,.{dec}f}' if group else f'{v:.{dec}f}'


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or NAVY,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or BLUE})
        num = parse_number(sc['number'], f'{w} "number"') if sc.get('number') is not None else None
        chart = None
        if sc.get('chart') is not None:
            c, cw = sc['chart'], f'{w} "chart"'
            if not isinstance(c, dict): die(f'{cw}: must be an object like {{"type": "bar", "values": [1, 2, 3]}}')
            typ = str(c.get('type', 'bar')).strip().lower()
            if typ not in ('bar', 'line', 'donut'): die(f'{cw}: "type" must be "bar", "line" or "donut"')
            vals = c.get('values')
            lo, hi = (2, 5) if typ == 'donut' else (2, 8)
            if not isinstance(vals, list) or not lo <= len(vals) <= hi or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals):
                die(f'{cw}: "values" must be a list of {lo}-{hi} numbers')
            if typ == 'donut' and min(vals) <= 0: die(f'{cw}: donut "values" must all be above 0')
            if typ == 'bar' and min(vals) < 0: die(f'{cw}: bar "values" cannot be negative (use type "line")')
            labels = c.get('labels') or [''] * len(vals)
            if not isinstance(labels, list) or len(labels) != len(vals): die(f'{cw}: "labels" must have one label per value ({len(vals)})')
            labels = [' '.join(str(x).split()) for x in labels]
            hl = c.get('highlight')
            if hl is None: hi_i = 0 if typ == 'donut' else len(vals) - 1
            elif str(hl).strip() in labels: hi_i = labels.index(str(hl).strip())
            else: die(f'{cw}: "highlight" must be one of the labels {labels}')
            dec = max((len(repr(float(x)).split('.')[1].rstrip('0')) if float(x) != int(x) else 0) for x in vals)
            chart = {'type': typ, 'vals': [float(x) for x in vals], 'labels': labels, 'hi': hi_i, 'dec': min(dec, 2),
                     'pre': str(c.get('prefix', '')), 'suf': str(c.get('suffix', ''))}
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and (chart or num): die(f'{w}: use only one of "chart", "broll" or "number"')
        out.append({'lines': items, 'seconds': secs, 'num': num, 'chart': chart, 'broll': broll})
    return out


def line_html(l, px, wt=800, lid=''):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0:
        inner = html.escape(t)
    else:
        a, b, c = t[:k], t[k:k + len(hl)], t[k + len(hl):]
        inner = (html.escape(a) + f'<span class="hl" style="color:{l["hlc"]};background-image:linear-gradient({tint(l["hlc"])},{tint(l["hlc"])})">'
                 + html.escape(b) + '</span>' + html.escape(c))
    return f'<div class="lm"><div class="ln" id="{lid}" style="font-size:{px}px;font-weight:{wt};color:{l["color"]}">{inner}</div></div>'


def size_lines(lines, maxw, auto, minimum, budget):
    n = len(lines)
    for l in lines:
        l['text'], l['px'] = fit(l['text'], maxw, auto[n], minimum)
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
    common = min(l['px'] for l in lines)   # one size per block; a line is only cut below the minimum size
    for l in lines:
        l['text'], l['px'] = fit(l['text'], maxw, common, common)[0], common
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
    tot = sum(l['px'] * 1.18 for l in lines)
    if tot > budget:
        k = budget / tot
        for l in lines: l['px'] = int(l['px'] * k)


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        extra = (2.4 if sc['chart'] or sc['broll'] else 0) + (1.4 if sc['num'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.2, 1.6 + chars / 14 + extra)), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        k = min(1.0, (d - 0.9) / 3.0)          # compress the intro when a short "seconds" is given
        T = lambda x: round(s + x * k, 2)
        lines, num, ch, br = sc['lines'], sc['num'], sc['chart'], sc['broll']
        inner = ''
        if ch or br:    # title on top, chart / b-roll below
            size_lines(lines, 900, {1: 76, 2: 64, 3: 54, 4: 46, 5: 40, 6: 36}, 30, 300)
            inner += '<div class="title">' + ''.join(line_html(l, l['px'], 800, f'{p}t{j}') for j, l in enumerate(lines)) + '</div>'
        elif num:       # big number, caption under it
            size_lines(lines, 900, {1: 64, 2: 56, 3: 48, 4: 42, 5: 38, 6: 34}, 28, 380)
            numtxt = num['text']
            _, npx = fit(numtxt, 920, 300, 60, 900)
            inner += (f'<div class="bignum" style="font-size:{npx}px"><span id="{p}n">{html.escape(num["pre"] + fmt(0, num["dec"], num["group"]) + num["suf"])}</span></div>'
                      f'<div class="rule" id="{p}r"></div><div class="cap">' + ''.join(line_html(l, l['px'], 600 if j else 800, f'{p}t{j}') for j, l in enumerate(lines)) + '</div>')
        else:           # statement: left aligned, accent bar, big ghost index
            size_lines(lines, 860, {1: 130, 2: 110, 3: 92, 4: 78, 5: 66, 6: 58}, 40, 800)
            inner += f'<div class="ghost">{si + 1:02d}</div><div class="stmt"><div class="acc" id="{p}a"></div>' + ''.join(line_html(l, l['px'], 800, f'{p}t{j}') for j, l in enumerate(lines)) + '</div>'
        # lines rise out of their masks one by one
        for j in range(len(lines)):
            js += f'tl.fromTo("#{p}t{j}",{{yPercent:110}},{{yPercent:0,duration:.55,ease:"power3.out",immediateRender:false}},{T(.15 + .22 * j)});\n'
        if not ch and not num and not br:
            js += f'tl.fromTo("#{p}a",{{scaleY:0}},{{scaleY:1,duration:.6,ease:"power2.out",immediateRender:false}},{T(.05)});\n'
            js += f'tl.fromTo("#{p} .ghost",{{opacity:0,x:60}},{{opacity:1,x:0,duration:1.2,ease:"power2.out",immediateRender:false}},{T(.1)});\n'
        if num and not ch:
            t0 = T(.15)
            js += f'tl.fromTo("#{p} .bignum",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.5,ease:"power3.out",immediateRender:false}},{t0});\n'
            js += f'tl.fromTo("#{p}r",{{scaleX:0}},{{scaleX:1,duration:.8,ease:"power2.inOut",immediateRender:false}},{t0 + .2:.2f});\n'
            js += count_js(f'{p}n', num, t0, 1.4 * k)
        if ch:
            cin, cjs = chart_html(ch, num, p, T)
            inner += cin; js += cjs
        if br:
            bh, bcss, bjs = render_broll(br, si, s, d, THEME, (90, 390, 900, 600))
            inner += bh; js += bjs
        js += f'tl.to("#{p} .fade",{{opacity:0,y:-24,duration:.3,ease:"power1.in"}},{round(s + d - .32, 2)});\n' if si < N - 1 else ''
        # progress segment + counter
        js += f'tl.fromTo("#pg{si}",{{scaleX:0}},{{scaleX:1,duration:{d},ease:"none",immediateRender:false}},{s});\n'
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="count">{si + 1:02d} <i>/ {N:02d}</i></div><div class="fade">{inner}</div></div>\n')
        start += d
    # hide every animated-in element from frame 0 (fromTo uses immediateRender:false)
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    segs = ''.join(f'<div class="seg"><div class="pf" id="pg{i}"></div></div>' for i in range(N))
    return total, PAGE.format(total=total, body=body, js=js, segs=segs, bcss=bcss)


def count_js(el, num, t0, dur):
    return (f'(()=>{{const o={{v:0}};tl.to(o,{{v:{num["val"]},duration:{max(.4, dur):.2f},ease:"power2.out",'
            f'onUpdate:()=>{{document.getElementById("{el}").textContent={json.dumps(num["pre"])}+fmt(o.v,{num["dec"]},{str(num["group"]).lower()})+{json.dumps(num["suf"])}}}}},{t0:.2f})}})();\n')


def vfmt(ch, v):
    return ch['pre'] + fmt(v, ch['dec'], False) + ch['suf']


def chart_html(ch, num, p, T):
    """Chart area: x 90..990, y 390..990 (600 tall)."""
    typ, vals, labels, n = ch['type'], ch['vals'], ch['labels'], len(ch['vals'])
    h, js = '', ''
    t0 = T(.15 + .22 * 2 + .2)
    if typ == 'bar':
        top, base = 120, 520                     # inside the 600-tall area: bars span y 120..520, labels below
        slot = 900 / n; bw = min(150, slot * .62)
        vmax = max(vals) or 1
        lab_px = min(30, min(fit(l, slot - 10, 30, 18, 600)[1] for l in labels if l) if any(labels) else 30)
        val_px = min(38, int(slot * 0.9 / max(width(vfmt(ch, max(vals)), 1), 1e-6)))
        h += f'<div class="chart" id="{p}c"><div class="gl" style="top:{base}px"></div>'
        for g in (1, 2, 3):
            h += f'<div class="gl dim" style="top:{base - (base - top) * g / 3:.0f}px"></div>'
        for i, (v, lab) in enumerate(zip(vals, labels)):
            x = slot * i + (slot - bw) / 2
            bh = max(4, (base - top) * v / vmax)
            col = BLUE if i == ch['hi'] else PALE
            lab = fit(lab, slot - 10, lab_px, 18, 600)[0] if lab else ''
            h += (f'<div class="bar" id="{p}b{i}" style="left:{x:.0f}px;top:{base - bh:.0f}px;width:{bw:.0f}px;height:{bh:.0f}px;background:{col}"></div>'
                  f'<div class="bv" id="{p}v{i}" style="left:{slot * i:.0f}px;width:{slot:.0f}px;top:{base - bh - val_px * 1.35:.0f}px;font-size:{val_px}px;color:{NAVY if i == ch["hi"] else GREYC}">{html.escape(vfmt(ch, 0))}</div>'
                  f'<div class="bl" style="left:{slot * i:.0f}px;width:{slot:.0f}px;top:{base + 18}px;font-size:{lab_px}px">{html.escape(lab)}</div>')
            ti = round(t0 + .12 * i, 2)
            js += f'tl.fromTo("#{p}b{i}",{{scaleY:0}},{{scaleY:1,duration:.9,ease:"power3.out",immediateRender:false}},{ti});\n'
            js += f'tl.fromTo("#{p}v{i}",{{y:{bh:.0f}}},{{y:0,duration:.9,ease:"power3.out",immediateRender:false}},{ti});\n'   # value label rides the bar top
            js += count_js(f'{p}v{i}', {'val': v, 'dec': ch['dec'], 'group': False, 'pre': ch['pre'], 'suf': ch['suf']}, ti, .9)
        if num:
            i = ch['hi']; bh = max(4, (base - top) * vals[i] / vmax)
            h += callout(num, p, slot * i + slot / 2, base - bh - val_px * 1.35 - 20)
            js += callout_js(num, p, round(t0 + .12 * n + .6, 2))
        h += '</div>'
        js += f'tl.fromTo("#{p}c .gl",{{scaleX:0}},{{scaleX:1,duration:.7,stagger:.06,ease:"power2.out",immediateRender:false}},{T(.1)});\n'
    elif typ == 'line':
        top, base = 110, 500
        vmin, vmax = min(vals), max(vals)
        pad = (vmax - vmin) * .12 or abs(vmax) * .1 or 1
        lo_, hi_ = vmin - pad, vmax + pad
        xs = [60 + 780 * i / (n - 1) for i in range(n)]
        ys = [base - (base - top) * (v - lo_) / (hi_ - lo_) for v in vals]
        pts = ' '.join(f'{x:.0f},{y:.0f}' for x, y in zip(xs, ys))
        area = f'60,{base} {pts} 840,{base}'
        slot = 780 / (n - 1)
        lab_px = min(30, min(fit(l, slot - 6, 30, 18, 600)[1] for l in labels if l) if any(labels) else 30)
        h += (f'<div class="chart" id="{p}c"><div class="gl" style="top:{base}px"></div>'
              + ''.join(f'<div class="gl dim" style="top:{base - (base - top) * g / 3:.0f}px"></div>' for g in (1, 2, 3))
              + f'<div class="lw" id="{p}w"><svg width="900" height="600" viewBox="0 0 900 600">'
              f'<defs><linearGradient id="{p}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BLUE}" stop-opacity=".28"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></linearGradient></defs>'
              f'<polygon points="{area}" fill="url(#{p}g)"/><polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/></svg></div>')
        for i, (x, y, lab) in enumerate(zip(xs, ys, labels)):
            big = i == ch['hi']
            r = 15 if big else 10
            h += f'<div class="dot" id="{p}d{i}" style="left:{x - r:.0f}px;top:{y - r:.0f}px;width:{2 * r}px;height:{2 * r}px;{"background:" + BLUE + ";border-color:#fff" if big else ""}"></div>'
            if lab:
                h += f'<div class="bl" style="left:{x - slot / 2:.0f}px;width:{slot:.0f}px;top:{base + 18}px;font-size:{lab_px}px">{html.escape(fit(lab, slot - 6, lab_px, 18, 600)[0])}</div>'
            ti = round(t0 + 1.4 * i / (n - 1), 2)
            js += f'tl.fromTo("#{p}d{i}",{{scale:0}},{{scale:1,duration:.35,ease:"back.out(3)",immediateRender:false}},{ti});\n'
        js += f'tl.fromTo("#{p}w",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:1.5,ease:"power1.inOut",immediateRender:false}},{t0});\n'
        js += f'tl.fromTo("#{p}c .gl",{{scaleX:0}},{{scaleX:1,duration:.7,stagger:.06,ease:"power2.out",immediateRender:false}},{T(.1)});\n'
        i = ch['hi']
        cnum = num or {'pre': ch['pre'], 'val': vals[i], 'dec': ch['dec'], 'group': False, 'suf': ch['suf'], 'text': vfmt(ch, vals[i])}
        h += callout(cnum, p, xs[i], ys[i] - 40) + '</div>'
        js += callout_js(cnum, p, round(t0 + 1.4 * i / (n - 1) + .25, 2))
    else:  # donut
        tot = sum(vals); acc = 0; stops = []
        for i, v in enumerate(vals):
            a0, acc = acc, acc + v
            stops.append(f'{DONUT[i]} calc(var(--p)*{a0 / tot * 360:.2f}deg) calc(var(--p)*{acc / tot * 360:.2f}deg)')
        cnum = num or {'pre': ch['pre'], 'val': vals[ch['hi']], 'dec': ch['dec'], 'group': False, 'suf': ch['suf'], 'text': vfmt(ch, vals[ch['hi']])}
        cpx = fit(cnum['text'], 230, 96, 30, 900)[1]
        h += (f'<div class="chart" id="{p}c"><div class="donut" id="{p}o" style="background:conic-gradient({", ".join(stops)}, #e3eaf7 0)"></div>'
              f'<div class="dc" style="font-size:{cpx}px;color:{DONUT[ch["hi"]] if ch["hi"] < 2 else NAVY}"><span id="{p}n">{html.escape(cnum["pre"] + fmt(0, cnum["dec"], cnum["group"]) + cnum["suf"])}</span></div>')
        lab_rows = len(vals)
        rpx = min(40, min(fit(f'{l}  {vfmt(ch, v)}', 320, 40, 22, 600)[1] for l, v in zip(labels, vals)))
        for i, (v, lab) in enumerate(zip(vals, labels)):
            y = 260 - (lab_rows * 92) / 2 + i * 92
            txt = fit(lab, 380 - 66 - width(vfmt(ch, v), rpx, 900), rpx, 18, 600)[0] if lab else ''
            h += (f'<div class="lg" id="{p}l{i}" style="top:{y:.0f}px;font-size:{rpx}px{";font-weight:800" if i == ch["hi"] else ""}">'
                  f'<i style="background:{DONUT[i]}"></i><span>{html.escape(txt)}</span><b>{html.escape(vfmt(ch, v))}</b></div>')
            js += f'tl.fromTo("#{p}l{i}",{{opacity:0,x:40}},{{opacity:1,x:0,duration:.45,ease:"power2.out",immediateRender:false}},{round(t0 + .4 + .15 * i, 2)});\n'
        h += '</div>'
        js += f'tl.fromTo("#{p}o",{{"--p":0,rotate:-40}},{{"--p":1,rotate:0,duration:1.6,ease:"power2.inOut",immediateRender:false}},{t0});\n'
        js += count_js(f'{p}n', cnum, t0, 1.6)
    return h, js


def callout(num, p, cx, bottom):
    px = 40
    w_ = width(num['text'], px, 900) + 56
    cx = min(max(cx, w_ / 2 + 4), 900 - w_ / 2 - 4)
    return (f'<div class="call" id="{p}k" style="left:{cx - w_ / 2:.0f}px;top:{bottom - 74:.0f}px;width:{w_:.0f}px;font-size:{px}px">'
            f'<span id="{p}kn">{html.escape(num["text"])}</span></div>')


def callout_js(num, p, t):
    return f'tl.fromTo("#{p}k",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:.45,ease:"back.out(2.2)",immediateRender:false}},{t});\n'


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#f4f7fc;font-family:"Inter",sans-serif}}
#bg{{position:absolute;inset:0;background-color:#f4f7fc;background-image:linear-gradient(#e3eaf6 2px,transparent 2px),linear-gradient(90deg,#e3eaf6 2px,transparent 2px);background-size:90px 90px;background-position:-2px -2px}}
#bg:after{{content:"";position:absolute;inset:0;background:radial-gradient(circle at 50% 45%,rgba(244,247,252,.2),rgba(244,247,252,.95) 75%)}}
#blob{{position:absolute;width:760px;height:760px;right:-300px;top:-320px;border-radius:50%;background:radial-gradient(circle,#dbe6ff,rgba(219,230,255,0) 70%)}}
.segs{{position:absolute;left:90px;right:90px;top:52px;height:8px;display:flex;gap:10px;z-index:3}}
.seg{{flex:1;background:#dde5f3;border-radius:4px;overflow:hidden}} .pf{{height:100%;background:#1f5eff;transform-origin:left;transform:scaleX(0)}}
.scene{{position:absolute;inset:0}}
.count{{position:absolute;left:90px;top:84px;font-weight:800;font-size:26px;color:#1f5eff;letter-spacing:2px}} .count i{{font-style:normal;color:#9aa8c2}}
.fade{{position:absolute;inset:0}}
.lm{{overflow:hidden;padding:0 .08em .04em 0;margin-bottom:.02em}}
.ln{{line-height:1.12;white-space:nowrap;letter-spacing:-.01em}}
.hl{{background-repeat:no-repeat;background-size:100% 34%;background-position:0 88%;padding:0 .06em;border-radius:3px}}
.stmt{{position:absolute;left:110px;top:50%;transform:translateY(-50%);padding-left:44px}}
.acc{{position:absolute;left:0;top:6px;bottom:6px;width:12px;border-radius:6px;background:#1f5eff;transform-origin:top}}
.ghost{{position:absolute;right:40px;bottom:-60px;font-weight:900;font-size:420px;color:#e6edf9;letter-spacing:-.04em;line-height:1}}
.bignum{{position:absolute;left:0;width:1080px;top:250px;text-align:center;font-weight:900;color:#1f5eff;line-height:1.05;letter-spacing:-.03em;white-space:nowrap}}
.rule{{position:absolute;left:390px;width:300px;height:10px;border-radius:5px;background:#1f5eff;top:610px;transform-origin:center}}
.cap{{position:absolute;left:0;width:1080px;top:660px;display:flex;flex-direction:column;align-items:center;text-align:center}}
.title{{position:absolute;left:90px;top:150px;width:900px}}
.chart{{position:absolute;left:90px;top:390px;width:900px;height:600px}}
.gl{{position:absolute;left:0;width:900px;height:4px;background:#0d1b3e;border-radius:2px;transform-origin:left}} .gl.dim{{height:2px;background:#d3ddee}}
.bar{{position:absolute;border-radius:14px 14px 0 0;transform-origin:bottom}}
.bv,.bl{{position:absolute;text-align:center;white-space:nowrap}}
.bv{{font-weight:800;letter-spacing:-.01em}} .bl{{font-weight:600;color:#5d6b85}}
.lw{{position:absolute;left:0;top:0;width:900px;height:600px}}
.dot{{position:absolute;border-radius:50%;background:#fff;border:6px solid #1f5eff}}
.call{{position:absolute;height:74px;line-height:74px;border-radius:37px;background:#0d1b3e;color:#fff;font-weight:900;text-align:center;white-space:nowrap;box-shadow:0 12px 30px rgba(13,27,62,.25)}}
.call:after{{content:"";position:absolute;left:50%;bottom:-12px;margin-left:-12px;border:12px solid transparent;border-bottom:0;border-top-color:#0d1b3e}}
.donut{{position:absolute;left:0;top:30px;width:460px;height:460px;border-radius:50%;--p:0;
  -webkit-mask:radial-gradient(circle,transparent 128px,#000 130px);mask:radial-gradient(circle,transparent 128px,#000 130px)}}
.dc{{position:absolute;left:0;top:30px;width:460px;height:460px;display:flex;align-items:center;justify-content:center;font-weight:900;letter-spacing:-.03em;white-space:nowrap}}
.lg{{position:absolute;left:520px;width:380px;height:80px;display:flex;align-items:center;gap:18px;font-weight:600;color:#0d1b3e;white-space:nowrap;border-bottom:2px solid #dde5f3}}
{bcss}.lg i{{width:30px;height:30px;border-radius:8px;flex:none}} .lg span{{flex:1;overflow:hidden}} .lg b{{font-weight:900}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div><div id="blob"></div><div class="segs">{segs}</div>
{body}</div></div>
<script>
function fmt(v,d,g){{return g?v.toLocaleString("en-US",{{minimumFractionDigits:d,maximumFractionDigits:d}}):v.toFixed(d)}}
const tl=gsap.timeline({{paused:true}});
tl.fromTo("#blob",{{x:0,y:0}},{{x:-120,y:80,duration:{total},ease:"sine.inOut"}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 14 data infographic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm14.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
