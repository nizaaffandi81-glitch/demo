#!/usr/bin/env python3
"""Style 73: tech / AI news update motion graphic (no footage, silent), 1:1 1080x1080.
Black + electric blue, Space Grotesk. Every scene is one news card that whips in from the right in 3D while the
previous card is shoved back into the stack. A scan line sweeps the card, the headline decodes from scrambled
glyphs into text, a tag chip and a line icon sit on top, and an optional big figure decodes at the bottom.
A numbered rail at the bottom lights up the current story.

Usage: python3 scripts/make_m73.py --content content.json [--out engine/m73.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m73.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"channel": ..., "edition": ..., "scenes": [...]} or a bare list of scenes.
Top level (optional, only with the {"scenes": ...} form):
  channel   header label, an invented name (never a real outlet)          default "UPDATE AI"
  edition   small label at the top right, e.g. "MINGGU 47"                 default none
Each scene (one news card):
  lines         1-6 short lines: the headline                              required
  seconds       scene length, 2-15                                         optional; default from text amount
  tag           category chip on the card, e.g. "MODEL BARU"               optional; default "BERITA"
  icon          chip | robot | spark | shield | chart | globe | code | bolt | eye | lock    optional; default by order
  number        a big figure shown at the bottom of the card, e.g. "2x", "RM3.47", "40%"   optional
  number_label  a few words beside the number, e.g. "lebih laju"           optional
  broll         an animated cutaway inside the card under the headline (dark glass tiles, electric-blue line icons
                with glow, Space Grotesk); the headline shrinks; adds 2.4 s to the default length. It fills the
                card's lower half where the number sits, so a scene has "broll" OR "number", not both.
                Same shape as style 14:
                {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4
                {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                2-5
                {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5
                  icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                         clock globe cart phone idea  (details: scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                required
  color            white | blue | cyan | purple | green | red | yellow | orange | grey | "#rrggbb"   default white
  highlight        a word/phrase inside text, drawn in highlight_color with a glow underline
  highlight_color  colour for highlight                                    default blue
Example:
  {"channel": "UPDATE AI", "edition": "MINGGU 47",
   "scenes": [
    {"tag": "MODEL BARU", "icon": "robot", "lines": ["Model AI baru", {"text": "dua kali lebih laju", "highlight": "laju"}],
     "number": "2x", "number_label": "lebih laju"},
    {"tag": "KESELAMATAN", "icon": "shield", "lines": ["Undang-undang AI", "mula digubal"]},
    {"tag": "PASARAN", "lines": ["Siapa guna AI"], "broll": {"type": "icons", "items": [{"icon": "phone", "label": "Telefon"}, {"icon": "building", "label": "Syarikat"}]}}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the card;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#f4f7ff', 'blue': '#3d8bff', 'cyan': '#22d3ee', 'purple': '#8b5cf6', 'green': '#22c55e',
          'red': '#ff4d5e', 'yellow': '#facc15', 'orange': '#ff8a3d', 'grey': '#8a94a8', 'gray': '#8a94a8',
          'black': '#05070d', 'pink': '#f472b6'}
WHITE, BLUE = '#f4f7ff', '#3d8bff'

# glyph advance widths at 100px, chars 32..126 (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127))
_T = {700: '25 30 51 64 61 76 59 29 40 39 54 62 29 43 30 39 65 45 59 61 64 60 62 55 60 62 30 30 62 62 62 58 101 63 66 64 67 55 53 66 66 26 61 63 54 88 67 68 60 68 63 61 59 67 62 90 64 62 58 36 39 36 62 62 30 58 64 59 64 58 44 64 62 27 27 56 27 85 62 61 64 64 40 52 46 62 55 78 59 62 52 47 26 47 62',
      500: '26 28 47 63 61 76 60 27 39 38 53 62 27 44 28 38 64 44 60 61 63 60 62 56 61 62 28 28 62 62 62 58 102 63 66 64 66 56 54 66 66 25 60 62 54 87 67 67 60 67 63 61 59 67 62 89 64 62 58 35 38 35 62 62 29 58 64 59 64 58 44 64 61 26 26 55 26 86 61 61 64 64 39 53 46 61 54 79 59 61 52 45 25 45 62'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}

# line icons, 24x24 viewBox, stroked
ICONS = {
    'chip': '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/><rect x="9.5" y="9.5" width="5" height="5"/>',
    'robot': '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M9 17h6"/><circle cx="12" cy="3" r="1"/>',
    'spark': '<path d="M12 2l2.2 6.3L20 10l-5.8 1.7L12 18l-2.2-6.3L4 10l5.8-1.7z"/><path d="M19 16l.9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9z"/>',
    'shield': '<path d="M12 2l8 3v6c0 5-3.4 9-8 11-4.6-2-8-6-8-11V5z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    'chart': '<path d="M3 21h18"/><path d="M6 17v-5M11 17V7M16 17v-8M21 17V4"/>',
    'globe': '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2c3 3.5 3 16.5 0 20M12 2c-3 3.5-3 16.5 0 20"/>',
    'code': '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"/>',
    'bolt': '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    'eye': '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'lock': '<rect x="4" y="11" width="16" height="11" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>'}
ORDER = ['spark', 'chip', 'robot', 'chart', 'shield', 'globe', 'code', 'bolt', 'eye', 'lock']


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): dark glass tiles, electric-blue outline icons with glow, white Space Grotesk
THEME = dict(font='"Space Grotesk",sans-serif', ink=WHITE, accent=BLUE, accent2='#22d3ee', warm='#ff8a3d', gold='#facc15', ok='#22c55e',
             card='#0a0f1f', card_line='rgba(61,139,255,.6)', line='#1b2340', muted='#7fb2ff', paper='#070b17', paper_dot='#1b2a55',
             paper_line='rgba(61,139,255,.45)', wave='#2a4a8a', shadow='0 0 24px rgba(61,139,255,.25),inset 0 1px 0 rgba(255,255,255,.06)',
             drop='drop-shadow(0 0 8px rgba(61,139,255,.6))', icon_mode='outline', glow='rgba(61,139,255,.6)', radius=.2,
             label_weight=700, year_weight=700, tracking='-.01em', ease_in='expo.out', measure=lambda t, px, wt: width(t, px, 700))


def width(text, px, wt=700, track=0.0):
    t = W[wt]
    return (sum(t.get(c, 70) for c in text) * px / 100 + track * px * len(text)) * 1.03


def fit(text, maxw, best, minimum, wt=700, track=0.0):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, wt, track), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, wt, track) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #3d8bff")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


def parse(data):
    top = data if isinstance(data, dict) else {}
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    meta = {'channel': short(top.get('channel'), '"channel"', 40) or 'UPDATE AI', 'edition': short(top.get('edition'), '"edition"', 24)}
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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or WHITE,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or BLUE})
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w} "icon": must be one of {", ".join(ICONS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and sc.get('number') is not None: die(f'{w}: use only one of "broll" or "number"')
        out.append({'lines': items, 'seconds': secs, 'broll': broll, 'tag': short(sc.get('tag'), f'{w} "tag"', 30) or 'BERITA',
                    'icon': icon or ORDER[(i - 1) % len(ORDER)], 'num': short(sc.get('number'), f'{w} "number"', 14),
                    'numlab': short(sc.get('number_label'), f'{w} "number_label"', 40)})
    return meta, out


DC = []      # texts of every decoding span, index = span id number
GLYPHS = 'ABCDEFGHJKLNPRSTUVXYZ0123456789#%&*+=/<>'


def dc(text, c=None, extra=''):
    """A decoding span: dec_js() flips it from glyph noise into its text."""
    st = f' style="color:{c}"' if c else ''
    DC.append(text)
    return f'<span class="dc{extra}" id="d{len(DC) - 1}"{st}>{html.escape(text)}</span>'


def dec_js(first, last, t0, dur, steps=12):
    """Seek-safe decode as tl.set() steps (Hyperframes seeks with events suppressed, so no onUpdate):
    characters lock in left to right, the rest flicker through seeded glyphs."""
    js = ''
    for d in range(first, last):
        f = DC[d]
        for k in range(steps + 1):
            n = len(f) * k // steps
            txt = ''.join(ch if i < n or ch == ' ' else GLYPHS[(i * 131 + k * 7919 + d * 17) * 2654435761 % 4294967296 % len(GLYPHS)]
                          for i, ch in enumerate(f))
            js += f'tl.set("#d{d}",{{textContent:{json.dumps(txt)}}},{t0 + dur * k / steps:.3f});'
    return js + '\n'


def line_html(l, px, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0:
        inner = dc(t)
    else:
        a, b, c = t[:k], t[k:k + len(hl)], t[k + len(hl):]
        inner = ((dc(a) if a else '') + f'<span class="hl" style="--g:{l["hlc"]}">' + dc(b, l['hlc'])
                 + f'<i class="ul" id="{lid}u" style="background:{l["hlc"]}"></i></span>' + (dc(c) if c else ''))
    return f'<div class="lm"><div class="ln" id="{lid}" style="font-size:{px}px;color:{l["color"]}">{inner}</div></div>'


CW = 808     # text width inside the card


def build(meta, scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (8 if sc['num'] else 0)
        sc['dur'] = sc['seconds'] or round(min(10.0, max(3.2, 2.2 + chars / 14 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        k = min(1.0, (d - .5) / 1.8)
        T = lambda x: round(s + x * k, 2)
        lines, n = sc['lines'], len(sc['lines'])
        budget = 200 if sc['broll'] else 330 if sc['num'] else 500
        auto = {1: 84, 2: 70, 3: 58, 4: 50, 5: 44, 6: 40} if sc['broll'] else {1: 150, 2: 124, 3: 102, 4: 86, 5: 74, 6: 62}
        for l in lines:
            l['text'], l['px'] = fit(l['text'], CW, auto[n], 38)
        common = min(l['px'] for l in lines)
        for l in lines:
            l['text'] = fit(l['text'], CW, common, common)[0]
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        common = min(common, int(budget / (n * 1.1)))
        tag, tpx = fit(sc['tag'].upper(), 560, 26, 16, 700, .1)
        d_tag = len(DC)
        card = (f'<div class="top"><div class="chip" id="{p}g" style="font-size:{tpx}px">{dc(tag)}</div>'
                f'<div class="ico" id="{p}i"><svg viewBox="0 0 24 24">{ICONS[sc["icon"]]}</svg></div></div>'
                f'<div class="head">')
        d_lines = []
        for j, l in enumerate(lines):
            d0 = len(DC); card += line_html(l, common, f'{p}t{j}'); d_lines.append((d0, len(DC)))
        card += '</div>'
        if sc['broll']:   # inside the card, between the compact headline and the footer
            by = 150 + round(common * 1.1 * n) + 24
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (56, by, CW, 740 - 92 - by))
            card += bh; js += bjs
        if sc['num']:
            ntxt, npx = fit(sc['num'], 520, 150, 60)
            lab = ''
            if sc['numlab']:
                lt, lpx = fit(sc['numlab'], CW - width(ntxt, npx) - 40, 40, 22, 500)
                lab = f'<div class="nl" id="{p}l" style="font-size:{lpx}px">{html.escape(lt)}</div>'
            d_num = len(DC)
            card += f'<div class="num"><div class="nv" id="{p}n" style="font-size:{npx}px">{dc(ntxt, None, " nd")}</div>{lab}</div>'
        card += (f'<div class="foot"><span>#{si + 1:02d}</span><span class="dots"><i id="{p}d0"></i><i id="{p}d1"></i><i id="{p}d2"></i></span></div>'
                 f'<div class="scan" id="{p}sc"></div>')
        last = si == N - 1
        clip_d = d if last else round(d + .45, 2)
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{clip_d}" data-track-index="{si + 1}" style="z-index:{si + 1}">'
                 f'<div class="card" id="{p}c">{card}</div></div>\n')
        # card whips in from the right in 3D
        js += f'tl.fromTo("#{p}c",{{x:900,rotationY:-38,opacity:0}},{{x:0,rotationY:0,opacity:1,duration:{.5 * k:.2f},ease:"expo.out",immediateRender:false}},{s});\n'
        js += f'tl.fromTo("#{p}sc",{{y:-40,opacity:1}},{{y:740,opacity:.2,duration:{.7 * k:.2f},ease:"power2.in",immediateRender:false}},{T(.25)});\n'
        js += f'tl.fromTo("#{p}g",{{scaleX:0}},{{scaleX:1,duration:.3,ease:"power3.out",immediateRender:false}},{T(.3)});\n'
        js += f'tl.fromTo("#{p}i",{{scale:0,rotation:-90}},{{scale:1,rotation:0,duration:.45,ease:"back.out(2)",immediateRender:false}},{T(.35)});\n'
        for j in range(n):
            js += f'tl.fromTo("#{p}t{j}",{{x:-30,opacity:0}},{{x:0,opacity:1,duration:.3,ease:"power2.out",immediateRender:false}},{T(.4 + .12 * j)});\n'
            js += dec_js(*d_lines[j], T(.4 + .12 * j), .6 * k + .1)
            if lines[j]['hl']:
                js += f'tl.fromTo("#{p}t{j}u",{{scaleX:0}},{{scaleX:1,duration:.4,ease:"power2.out",immediateRender:false}},{T(1.0 + .12 * j)});\n'
        js += dec_js(d_tag, d_tag + 1, T(.35), .5)
        if sc['num']:
            js += f'tl.fromTo("#{p}n",{{y:40,opacity:0}},{{y:0,opacity:1,duration:.4,ease:"power3.out",immediateRender:false}},{T(.8)});\n'
            js += dec_js(d_num, d_num + 1, T(.8), .8 * k + .1)
            if sc['numlab']:
                js += f'tl.fromTo("#{p}l",{{x:-20,opacity:0}},{{x:0,opacity:1,duration:.4,ease:"power2.out",immediateRender:false}},{T(1.1)});\n'
        for j in range(3):   # "processing" dots pulse for the life of the card
            js += f'tl.fromTo("#{p}d{j}",{{opacity:.25}},{{opacity:1,duration:.4,repeat:{max(1, int(d / .8))},yoyo:true,ease:"sine.inOut",immediateRender:false}},{round(s + .5 + j * .15, 2)});\n'
        if not last:   # shoved back into the stack as the next card arrives
            js += f'tl.to("#{p}c",{{x:-240,scale:.84,rotationY:22,opacity:0,duration:.45,ease:"power3.in"}},{round(s + d, 2)});\n'
        # rail
        js += f'tl.fromTo("#r{si}",{{color:"#3a4560",borderColor:"#1b2340",backgroundColor:"rgba(61,139,255,0)"}},{{color:"#ffffff",borderColor:"#3d8bff",backgroundColor:"rgba(61,139,255,.22)",duration:.25,immediateRender:false}},{s});\n'
        js += f'tl.fromTo("#rf{si}",{{scaleX:0}},{{scaleX:1,duration:{d},ease:"none",immediateRender:false}},{s});\n'
        if not last:
            js += f'tl.to("#r{si}",{{color:"#6f7c99",borderColor:"#2a3556",backgroundColor:"rgba(61,139,255,0)",duration:.25}},{round(s + d, 2)});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    rail = ''.join(f'<div class="rp" id="r{i}">{i + 1:02d}<i id="rf{i}"></i></div>' for i in range(N))
    ch, cpx = fit(meta['channel'].upper(), 520, 30, 18, 700, .14)
    ed = html.escape(meta['edition'].upper()) if meta['edition'] else ''
    return total, PAGE.format(total=total, body=body, js=js, bcss=bcss, rail=rail, channel=html.escape(ch), cpx=cpx, edition=ed)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#05070d;font-family:"Space Grotesk",sans-serif}}
#bg{{position:absolute;inset:0;background:radial-gradient(circle,rgba(61,139,255,.22) 1.4px,transparent 1.6px) 0 0/36px 36px}}
#bg:after{{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 50% 50%,rgba(5,7,13,0) 30%,#05070d 78%)}}
#glow{{position:absolute;width:900px;height:900px;left:-250px;top:-300px;border-radius:50%;background:radial-gradient(circle,rgba(30,90,255,.35),rgba(30,90,255,0) 65%)}}
#glow2{{position:absolute;width:700px;height:700px;right:-300px;bottom:-280px;border-radius:50%;background:radial-gradient(circle,rgba(34,211,238,.16),rgba(34,211,238,0) 65%)}}
.hdr{{position:absolute;left:80px;right:80px;top:56px;height:56px;display:flex;align-items:center;gap:18px;z-index:40}}
.logo{{width:44px;height:44px;border-radius:12px;background:linear-gradient(135deg,#3d8bff,#22d3ee);display:flex;align-items:center;justify-content:center;box-shadow:0 0 24px rgba(61,139,255,.6)}}
.logo svg{{width:26px;height:26px;fill:none;stroke:#05070d;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}}
.ch{{font-weight:700;letter-spacing:.14em;color:#f4f7ff;white-space:nowrap}}
.live{{margin-left:auto;display:flex;align-items:center;gap:12px;font-weight:500;font-size:24px;letter-spacing:.14em;color:#8a94a8;white-space:nowrap}}
.live b{{width:12px;height:12px;border-radius:50%;background:#3d8bff;box-shadow:0 0 14px #3d8bff}}
.stack{{position:absolute;left:108px;width:864px;height:740px;top:178px;border-radius:30px;border:1.5px solid rgba(61,139,255,.16);background:#070b17}}
.scene{{position:absolute;inset:0;perspective:1400px}}
.card{{position:absolute;left:80px;top:150px;width:920px;height:740px;border-radius:30px;overflow:hidden;
  background:linear-gradient(160deg,#0f1730 0%,#0a0f1f 55%,#080c18 100%);border:1.5px solid rgba(61,139,255,.45);
  box-shadow:0 30px 80px rgba(0,0,0,.6),0 0 60px rgba(61,139,255,.12),inset 0 1px 0 rgba(255,255,255,.06);transform-origin:50% 50%}}
.card:before{{content:"";position:absolute;inset:0;background:linear-gradient(rgba(61,139,255,.06) 1px,transparent 1px) 0 0/100% 6px;pointer-events:none}}
.top{{position:absolute;left:56px;right:56px;top:48px;height:64px;display:flex;align-items:center;justify-content:space-between}}
.chip{{height:52px;line-height:52px;padding:0 22px;border-radius:26px;background:#3d8bff;color:#05070d;font-weight:700;letter-spacing:.1em;white-space:nowrap;transform-origin:left center}}
.ico{{width:64px;height:64px;border-radius:50%;border:1.5px solid rgba(61,139,255,.6);display:flex;align-items:center;justify-content:center;background:rgba(61,139,255,.1)}}
.ico svg{{width:34px;height:34px;fill:none;stroke:#7fb2ff;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}}
.head{{position:absolute;left:56px;width:{cw}px;top:150px}}
.lm{{padding:0 0 .02em}}
.ln{{font-weight:700;line-height:1.08;letter-spacing:-.02em;white-space:nowrap}}
.hl{{position:relative;display:inline-block;text-shadow:0 0 28px var(--g)}}
.ul{{position:absolute;left:0;right:0;bottom:.02em;height:.07em;border-radius:.04em;transform-origin:left center;box-shadow:0 0 16px var(--g)}}
.num{{position:absolute;left:56px;right:56px;bottom:104px;display:flex;align-items:flex-end;gap:28px}}
.nv{{font-weight:700;line-height:.95;letter-spacing:-.03em;white-space:nowrap;background:linear-gradient(180deg,#9cc4ff,#3d8bff);-webkit-background-clip:text;background-clip:text;color:transparent}}
.nl{{font-weight:500;color:#b7c3dd;padding-bottom:.35em;white-space:nowrap}}
.foot{{position:absolute;left:56px;right:56px;bottom:36px;height:44px;border-top:1.5px solid rgba(61,139,255,.2);display:flex;align-items:flex-end;justify-content:space-between;font-weight:500;font-size:22px;letter-spacing:.14em;color:#55627f}}
.dots{{display:flex;gap:8px}} .dots i{{width:9px;height:9px;border-radius:50%;background:#3d8bff}}
.scan{{position:absolute;left:0;right:0;top:0;height:3px;background:#7fb2ff;box-shadow:0 0 18px 4px rgba(61,139,255,.8)}}
.rail{{position:absolute;left:80px;right:80px;bottom:56px;height:52px;display:flex;gap:12px;z-index:40}}
.rp{{flex:1;position:relative;overflow:hidden;border:1.5px solid #1b2340;border-radius:12px;color:#3a4560;font-weight:700;font-size:22px;letter-spacing:.08em;display:flex;align-items:center;justify-content:center}}
.rp i{{position:absolute;left:0;right:0;bottom:0;height:4px;background:#3d8bff;transform-origin:left;transform:scaleX(0)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div><div id="glow"></div><div id="glow2"></div><div class="stack"></div>
<div class="hdr"><div class="logo"><svg viewBox="0 0 24 24"><path d="M12 2l2.2 6.3L20 10l-5.8 1.7L12 18l-2.2-6.3L4 10l5.8-1.7z"/></svg></div><div class="ch" style="font-size:{cpx}px">{channel}</div><div class="live"><b id="lv"></b>{edition}</div></div>
<div class="rail">{rail}</div></div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
tl.fromTo("#glow",{{x:0,y:0}},{{x:260,y:180,duration:{total},ease:"sine.inOut"}},0);
tl.fromTo("#glow2",{{x:0,y:0}},{{x:-200,y:-120,duration:{total},ease:"sine.inOut"}},0);
tl.fromTo("#lv",{{opacity:1}},{{opacity:.2,duration:.6,repeat:{total}*1.6|0,yoyo:true,ease:"sine.inOut"}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{cw}', str(CW))


def main():
    ap = argparse.ArgumentParser(description='Style 73 tech/AI news cards from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm73.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
