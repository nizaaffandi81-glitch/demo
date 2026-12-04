#!/usr/bin/env python3
"""Style 72: newspaper headline motion graphic (no footage, silent), 1:1 1080x1080.
An invented front page (aged paper texture, masthead, columns, halftone photo) spins in onto a dark desk,
lands at a slight tilt, then the camera straightens and zooms into the big black Playfair Display headline.
Each new scene drops a fresh page on top of the last one. A highlighted word gets a red ink underline;
an optional red rubber stamp slams down at the end of the zoom. The paper name is made up (never a real paper).

Usage: python3 scripts/make_m72.py --content content.json [--out engine/m72.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m72.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"paper_name": ..., "date": ..., "scenes": [...]} or a bare list of scenes.
Top level (optional, only with the {"scenes": ...} form):
  paper_name  the masthead, an invented name; never a real newspaper     default "Warta Kita"
  date        printed in the strip above the masthead, e.g. "Isnin, 18 November"   default none
Each scene:
  lines     1-6 short lines: the HEADLINE, stacked, big black serif        required
  seconds   scene length, 2-15                                             optional; default from text amount
  kicker    small red label above the headline, e.g. "EKSKLUSIF"           optional
  subtitle  one sentence in italics under the headline                     optional
  stamp     1-2 words (max 20 chars) stamped in red ink at the end, e.g. "TERKINI"        optional
  broll     an animated cutaway printed on the page under the headline (paper tiles, black ink, red accents,
            Playfair Display); the headline shrinks and the camera frames headline + cutaway; adds 2.4 s to the
            default length. The stamp lands on the same lower area, so a scene has "broll" OR "stamp", not both.
            Same shape as style 14:
            {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4
            {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                2-5
            {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea  (details: scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                required
  color            ink | black | red | blue | green | brown | grey | orange | "#rrggbb"   default ink
  highlight        a word/phrase inside text, drawn in highlight_color with an ink underline
  highlight_color  colour for highlight                                    default red
Example:
  {"paper_name": "Warta Kita", "date": "Isnin, 18 November",
   "scenes": [
    {"kicker": "TERKINI", "lines": ["Harga petrol", {"text": "naik lagi!", "highlight": "naik"}],
     "subtitle": "Pengguna mula berkira-kira setiap kali ke stesen minyak", "stamp": "TERKINI"},
    {"lines": ["Minyak dunia", "melonjak"]},
    {"lines": ["Laluan minyak"], "broll": {"type": "route", "points": [{"label": "Teluk"}, {"label": "Melaka"}]}}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves the page;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'ink': '#17130e', 'black': '#17130e', 'red': '#b3261e', 'blue': '#1d3f8a', 'green': '#2e6b3a',
          'brown': '#6b4a2b', 'grey': '#6b6358', 'gray': '#6b6358', 'orange': '#c25a14', 'white': '#ffffff',
          'yellow': '#c9a227', 'navy': '#14254d', 'purple': '#5b2d82', 'pink': '#b0306a'}
INK, RED = '#17130e', '#b3261e'

# glyph advance widths at 100px, chars 32..126 (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127))
_T = {'pf900': '22 31 42 61 61 72 94 22 33 33 47 57 28 47 28 37 68 39 55 51 55 49 59 49 59 58 31 30 60 63 60 54 89 69 70 72 81 65 61 76 83 40 39 75 63 97 73 83 68 83 72 61 70 69 69 101 73 64 61 34 37 34 52 59 30 53 60 50 61 50 37 57 62 33 32 61 33 92 63 58 61 60 48 47 35 62 52 80 55 53 47 35 27 35 68',
      'pfi': '25 28 33 63 57 78 83 20 37 37 49 58 26 51 26 47 58 35 51 50 52 46 54 49 55 53 29 30 60 66 60 45 85 64 65 68 74 62 57 72 77 36 65 70 59 88 79 75 61 80 68 57 67 69 64 93 71 69 65 32 49 32 53 74 32 54 52 44 55 44 33 46 55 31 28 53 29 83 59 50 56 52 44 39 34 58 53 68 54 48 45 32 34 32 65',
      'in800': '22 36 59 66 66 103 68 35 38 38 58 69 35 47 35 40 69 44 64 66 69 63 66 59 66 66 35 36 69 69 69 58 104 77 66 74 72 61 59 75 75 29 59 74 57 94 77 77 65 78 66 66 68 73 77 106 76 75 68 38 40 38 49 48 38 59 64 60 64 60 41 64 64 28 28 59 28 93 64 62 64 64 42 57 38 64 62 86 59 62 58 49 39 49 69'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): printed on the page, paper tiles ruled in black ink, red accents, no soft shadows
THEME = dict(font='"Playfair Display",serif', ink=INK, accent=RED, accent2='#6b6358', warm='#c25a14', gold='#c9a227', ok='#2e6b3a',
             card='#f6efe0', card_line=INK, line='#b8a98a', muted=INK, paper='#e9dec4', paper_dot='#c9b993', paper_line=INK,
             wave='#8a8070', shadow='4px 4px 0 rgba(23,19,14,.85)', drop='none', radius=.03, stroke=.8, label_weight=900,
             year_weight=900, tracking='-.01em', ease_in='power3.out', measure=lambda t, px, wt: width(t, px))


def width(text, px, f='pf900', track=0.0):
    t = W[f]
    return (sum(t.get(c, 80) for c in text) * px / 100 + track * px * len(text)) * 1.03


def fit(text, maxw, best, minimum, f='pf900', track=0.0):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, f, track), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, f, track) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #b3261e")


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
    meta = {'paper': short(top.get('paper_name'), '"paper_name"', 40) or 'Warta Kita',
            'date': short(top.get('date'), '"date"', 40)}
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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or RED})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and sc.get('stamp') is not None: die(f'{w}: use only one of "broll" or "stamp"')
        out.append({'lines': items, 'seconds': secs, 'broll': broll, 'kicker': short(sc.get('kicker'), f'{w} "kicker"', 40),
                    'subtitle': short(sc.get('subtitle'), f'{w} "subtitle"', 120),
                    'stamp': short(sc.get('stamp'), f'{w} "stamp"', 20)})
    return meta, out


def line_html(l, px, top, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0:
        inner = html.escape(t)
    else:
        a, b, c = t[:k], t[k:k + len(hl)], t[k + len(hl):]
        inner = (html.escape(a) + f'<span class="hl" style="color:{l["hlc"]}">' + html.escape(b)
                 + f'<i class="ul" id="{lid}u" style="background:{l["hlc"]}"></i></span>' + html.escape(c))
    return f'<div class="hd" style="top:{top}px;font-size:{px}px;color:{l["color"]}">{inner}</div>'


PW, PH, TW = 900, 1180, 812          # page size, text width inside the page
LAND = 0.74                          # page scale when it lands on the desk
TILTS = [-4, 3, -2.5, 4, -3, 2]


def page_html(meta, sc, si, N):
    """Returns (inner html, headline block centre x,y in page coords, block height, list of underline ids)."""
    p = f's{si}'
    h = ''
    strip_l = 'EDISI KHAS'
    h += (f'<div class="strip"><span>{strip_l}</span><span>{html.escape(meta["date"] or "")}</span>'
          f'<span>BIL. {si + 1:03d}</span></div><div class="r1" style="top:72px"></div>')
    name, npx = fit(meta['paper'], TW, 112, 44)
    h += f'<div class="mast" style="font-size:{npx}px">{html.escape(name)}</div>'
    h += '<div class="r2" style="top:214px"></div><div class="r1" style="top:224px"></div>'
    y = 252
    if sc['kicker']:
        kt, kpx = fit(sc['kicker'].upper(), TW - 40, 28, 18, 'in800', .12)
        h += f'<div class="kick" style="top:{y}px;font-size:{kpx}px">{html.escape(kt)}</div>'
        y += 58
    lines = sc['lines']
    n = len(lines)
    auto = {1: 96, 2: 80, 3: 68, 4: 58, 5: 52, 6: 46} if sc['broll'] else {1: 180, 2: 132, 3: 108, 4: 90, 5: 78, 6: 66}
    for l in lines:
        l['text'], l['px'] = fit(l['text'], TW, auto[n], 46)
    common = min(l['px'] for l in lines)       # one size for the whole headline; cut only below the minimum
    for l in lines:
        l['text'] = fit(l['text'], TW, common, common)[0]
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
    lh = round(common * 1.04)
    hy0 = y
    uls = []
    for j, l in enumerate(lines):
        h += line_html(l, common, y, f'{p}h{j}')
        if l['hl']: uls.append(f'{p}h{j}u')
        y += lh
    y += 14
    if sc['subtitle']:
        st, spx = fit(sc['subtitle'], TW, 40, 24, 'pfi')
        h += f'<div class="sub" style="top:{y}px;font-size:{spx}px">{html.escape(st)}</div>'
        y += round(spx * 1.35) + 10
    if sc['broll']:                            # cutaway printed under the headline, inside the framed block
        sc['bbox'] = (44, y, TW, round(TW * 2 / 3))
        y += round(TW * 2 / 3) + 14
    hh = y - hy0                               # headline + subtitle block, what the camera frames
    h += f'<div class="r1" style="top:{y}px"></div>'
    y += 22
    room = PH - 46 - y
    if room > 40:
        cols = '<div class="cols" style="top:{0}px;height:{1}px">'.format(y, room)
        if room > 200:
            ph = min(330, room - 56)
            cols += (f'<div class="col w"><div class="photo" style="height:{ph}px"><i class="hill"></i><i class="sun"></i></div>'
                     f'<div class="cap"></div><div class="txt" style="height:{max(0, room - ph - 44)}px"></div></div>')
        else:
            cols += '<div class="col"><div class="txt" style="height:100%"></div></div>'
        cols += '<div class="col"><div class="txt" style="height:100%"></div></div><div class="col"><div class="txt" style="height:100%"></div></div></div>'
        h += cols
    return h, PW / 2, hy0 + hh / 2, hh, uls


def build(meta, scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + len(sc['subtitle'] or '') * .5
        sc['dur'] = sc['seconds'] or round(min(12.0, max(4.0, 3.0 + chars / 14 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        k = min(1.0, (d - .4) / 2.8)            # compress the intro when a short "seconds" is given
        T = lambda x: round(s + x * k, 2)
        inner, hx, hy, hh, uls = page_html(meta, sc, si, N)
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, sc['bbox'])
            inner += bh; js += bjs
        tilt = TILTS[si % len(TILTS)]
        # camera: zoom until the text column nearly fills the frame width, headline block moved to the screen centre
        Z = max(1.0, min(1010 / (LAND * TW), 860 / (LAND * hh)))   # whole text column stays in frame
        dx, dy = (hx - PW / 2) * LAND, (hy - PH / 2) * LAND
        clip_d = round(d + (1.0 * min(1.0, (scenes[si + 1]['dur'] - .4) / 2.8) if si < N - 1 else 0), 2)
        stamp = ''
        if sc['stamp']:
            st, spx = fit(sc['stamp'].upper(), 380, 76, 40, 'in800', .06)
            stamp = f'<div class="stamp" id="{p}st" style="font-size:{spx}px">{html.escape(st)}</div>'
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{clip_d}" data-track-index="{si + 1}" style="z-index:{si + 1}">'
                 f'<div class="cam" id="{p}c"><div class="pw" id="{p}p"><div class="page">{inner}</div></div></div>'
                 f'<div class="dim" id="{p}d"></div>{stamp}</div>\n')
        # spin in, land with a thud
        js += f'tl.fromTo("#{p}p",{{rotation:{tilt - 600},scale:.05}},{{rotation:{tilt},scale:{LAND},duration:{.95 * k:.2f},ease:"power3.out",immediateRender:false}},{s});\n'
        js += f'tl.fromTo("#{p}p",{{scale:{LAND}}},{{scale:{LAND - .025},duration:.08,yoyo:true,repeat:1,ease:"power1.out",immediateRender:false}},{T(.95)});\n'
        # straighten + zoom into the headline, then a slow push for the rest of the scene
        zt = T(1.35)
        zd = round(1.5 * k, 2)
        js += f'tl.to("#{p}p",{{rotation:0,duration:{zd},ease:"power2.inOut"}},{zt});\n'
        js += f'tl.fromTo("#{p}c",{{scale:1,x:0,y:0}},{{scale:{Z:.3f},x:{-Z * dx:.1f},y:{-Z * dy:.1f},duration:{zd},ease:"power2.inOut",immediateRender:false}},{zt});\n'
        hold = round(s + d - (zt + zd), 2)
        if hold > .2:
            Z2 = Z * 1.05
            js += f'tl.to("#{p}c",{{scale:{Z2:.3f},x:{-Z2 * dx:.1f},y:{-Z2 * dy:.1f},duration:{hold},ease:"none"}},{round(zt + zd, 2)});\n'
        for j, u in enumerate(uls):
            js += f'tl.fromTo("#{u}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.45,ease:"power2.out",immediateRender:false}},{round(zt + zd * .8 + .2 * j, 2)});\n'
        if sc['stamp']:
            js += (f'tl.fromTo("#{p}st",{{scale:2.6,opacity:0,rotation:-4}},{{scale:1,opacity:.92,rotation:-11,duration:.28,ease:"power4.in",immediateRender:false}},{round(zt + zd + .15, 2)});\n'
                   f'tl.fromTo("#{p}c",{{rotation:0}},{{rotation:.6,duration:.06,yoyo:true,repeat:1,ease:"power1.inOut",immediateRender:false}},{round(zt + zd + .43, 2)});\n')
        if si < N - 1:      # the next page lands on top: this one sinks into shadow
            js += f'tl.fromTo("#{p}d",{{opacity:0}},{{opacity:.55,duration:.8,ease:"power1.in",immediateRender:false}},{round(s + d, 2)});\n'
            if sc['stamp']: js += f'tl.to("#{p}st",{{opacity:0,duration:.25}},{round(s + d, 2)});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    return total, PAGE.format(total=total, body=body, js=js, bcss=bcss, paper=PAPER, pw=PW, ph=PH, pl=(1080 - PW) // 2, pt=(1080 - PH) // 2)


# paper fibre texture: SVG turbulence as a data URI (generated, no network)
PAPER = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' seed='7'/>"
         "<feColorMatrix values='0 0 0 0 .35  0 0 0 0 .28  0 0 0 0 .18  0 0 0 .22 0'/></filter>"
         "<rect width='320' height='320' filter='url(%23n)'/></svg>")

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#1a1511;font-family:"Playfair Display",serif}}
#desk{{position:absolute;inset:0;background:
  radial-gradient(ellipse at 28% 18%,rgba(255,214,150,.20),rgba(255,214,150,0) 55%),
  repeating-linear-gradient(97deg,rgba(0,0,0,0) 0 14px,rgba(0,0,0,.10) 14px 16px,rgba(0,0,0,0) 16px 41px,rgba(255,255,255,.025) 41px 43px),
  linear-gradient(160deg,#3a2c21,#1d1611 70%)}}
#vig{{position:absolute;inset:0;background:radial-gradient(circle at 50% 50%,rgba(0,0,0,0) 55%,rgba(0,0,0,.55));z-index:50;pointer-events:none}}
.scene{{position:absolute;inset:0}}
.cam{{position:absolute;inset:0;transform-origin:50% 50%}}
.pw{{position:absolute;left:{pl}px;top:{pt}px;width:{pw}px;height:{ph}px;transform-origin:50% 50%}}
.page{{position:absolute;inset:0;overflow:hidden;color:#17130e;
  background:url("{paper}"),radial-gradient(ellipse at 50% 40%,#f3ebd8 40%,#e4d6b8);
  box-shadow:0 40px 90px rgba(0,0,0,.6),0 6px 16px rgba(0,0,0,.35),inset 0 0 60px rgba(120,90,40,.25)}}
.strip{{position:absolute;left:44px;right:44px;top:36px;display:flex;justify-content:space-between;font:600 21px "Inter",sans-serif;letter-spacing:.14em;color:#4e463b;white-space:nowrap}}
.r1,.r2{{position:absolute;left:44px;right:44px;height:2px;background:#17130e}} .r2{{height:7px}}
.mast{{position:absolute;left:0;width:{pw}px;top:84px;height:126px;line-height:126px;text-align:center;font-weight:900;letter-spacing:-.01em;white-space:nowrap}}
.kick{{position:absolute;left:44px;height:44px;line-height:44px;padding:0 18px;background:#b3261e;color:#f6efe0;font-family:"Inter",sans-serif;font-weight:800;letter-spacing:.12em;white-space:nowrap}}
.hd{{position:absolute;left:44px;width:{tw}px;font-weight:900;line-height:1.04;letter-spacing:-.012em;white-space:nowrap}}
.hl{{position:relative;display:inline-block}}
.ul{{position:absolute;left:-.04em;right:-.04em;bottom:.02em;height:.085em;border-radius:.05em;transform:rotate(-1deg);opacity:.9}}
.sub{{position:absolute;left:44px;width:{tw}px;font-style:italic;font-weight:500;color:#3b342b;white-space:nowrap}}
.cols{{position:absolute;left:44px;width:{tw}px;display:flex;gap:26px}}
.col{{flex:1;position:relative;overflow:hidden}} .col.w{{flex:1.9}}
.col+.col{{border-left:1.5px solid rgba(23,19,14,.5);padding-left:22px}}
.txt{{background:repeating-linear-gradient(#8a8070 0 7px,transparent 7px 17px);opacity:.55;
  -webkit-mask:linear-gradient(90deg,#000 82%,rgba(0,0,0,.6));mask:linear-gradient(90deg,#000 82%,rgba(0,0,0,.6))}}
.photo{{position:relative;overflow:hidden;background:#d9ccae}}
.photo:before{{content:"";position:absolute;inset:0;background:radial-gradient(circle,#2b241c 38%,transparent 41%) 0 0/9px 9px;
  -webkit-mask:linear-gradient(170deg,rgba(0,0,0,.15),rgba(0,0,0,.55));mask:linear-gradient(170deg,rgba(0,0,0,.15),rgba(0,0,0,.55))}}
.photo .hill{{position:absolute;left:-10%;right:-10%;bottom:-40%;height:85%;border-radius:50% 50% 0 0;
  background:radial-gradient(circle,#1d1812 45%,transparent 50%) 0 0/9px 9px}}
.photo .sun{{position:absolute;right:16%;top:14%;width:26%;aspect-ratio:1;border-radius:50%;
  background:radial-gradient(circle,#1d1812 30%,transparent 34%) 0 0/9px 9px;opacity:.7}}
.cap{{height:12px;margin:14px 0 18px;width:70%;background:#6b6358;opacity:.6}}
.dim{{position:absolute;inset:0;background:#0d0a07;opacity:0}}
.stamp{{position:absolute;right:70px;bottom:90px;padding:.12em .42em .08em;border:.09em solid #c0281f;border-radius:.12em;color:#c0281f;
  font-family:"Inter",sans-serif;font-weight:800;letter-spacing:.06em;line-height:1.05;white-space:nowrap;
  box-shadow:inset 0 0 0 .04em rgba(192,40,31,.5);mix-blend-mode:multiply;transform-origin:50% 50%}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="desk"></div></div>
{body}<div id="vig" class="clip" data-start="0" data-duration="{total}" data-track-index="99"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{tw}', str(TW))


def main():
    ap = argparse.ArgumentParser(description='Style 72 newspaper headline from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm72.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
