#!/usr/bin/env python3
"""Style 15: elegant Islamic motion graphic (no footage, silent), 1:1 1080x1080.
Deep emerald with gold: a gold pointed-arch frame, a faint geometric star tiling, a large geometric rosette
turning very slowly behind the text. Main lines in Amiri (serif), small note in Poppins. Calm fades only.

Usage: python3 scripts/make_m15.py --content content.json [--out engine/m15.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m15.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below), shown in Amiri       required
  seconds  scene length, 2-15                                                    optional; default from text (calm reading pace)
  note     one small line under a gold divider (a source, a date, a reminder),   optional
           e.g. "Surah Al-Baqarah, 2:286" or "Ramadan 1447H"
  symbol   small gold ornament above the text: star | crescent | lantern | none  default star
  broll    a calm gold-line cutaway inside the arch (emerald tiles, gold outlines, Amiri labels); the lines become a
           compact title on top (no ornament). A scene has note OR broll. First element ~0.35 s in, the rest by ~72%.  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Mekah"}, {"label": "Madinah", "year": "622"}], "ship": true}    2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
A line is a string, or an object:
  text             the words                                                     required
  color            cream | gold | white | mint | rose | sky | "#rrggbb"          default cream
  highlight        a word/phrase inside text, drawn in highlight_color           optional
  highlight_color  colour for highlight                                          default gold
Example:
  {"scenes": [
    {"lines": ["Rezeki itu", {"text": "sudah tertulis", "highlight": "tertulis"}], "symbol": "crescent"},
    {"lines": ["Usaha tetap wajib,", "tawakal tetap perlu."], "note": "Renungan Jumaat", "symbol": "lantern"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so it stays inside the arch;
below the minimum size a line is cut with "…". Latin script only (Malay by default).
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'cream': '#f4ead2', 'gold': '#e3be66', 'white': '#ffffff', 'mint': '#9fe3c4', 'rose': '#f2a7a0',
          'sky': '#a9d4f5', 'emerald': '#0f5a43', 'green': '#2fbf7f', 'red': '#e5575b', 'black': '#0a0a0a',
          'grey': '#a8b5ad', 'gray': '#a8b5ad'}
CREAM, GOLD = COLORS['cream'], COLORS['gold']

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'amiri': '29 26 32 46 51 67 68 18 28 28 43 53 22 37 23 41 53 53 53 53 53 53 53 53 53 53 26 25 48 55 48 39 75 66 60 66 74 59 54 71 72 35 34 70 57 89 74 74 57 74 68 51 62 71 67 93 69 61 63 30 41 30 38 48 24 46 53 44 53 45 35 47 57 31 28 58 30 86 58 52 54 52 44 39 33 55 52 77 54 52 45 29 20 29 54',
      'poppins': '26 32 32 87 65 79 76 17 49 49 50 71 23 59 24 51 64 35 58 59 65 64 64 56 64 64 25 30 61 77 59 54 103 70 63 77 71 52 52 77 71 26 56 63 44 88 72 78 60 79 63 60 56 69 69 100 66 61 56 49 72 48 65 80 25 68 68 60 68 62 33 68 65 26 26 55 26 104 65 64 68 68 38 53 37 65 58 83 50 58 47 52 32 52 55'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
SYMBOLS = ('star', 'crescent', 'lantern', 'none')
TEXT_W = 640          # usable text width inside the arch
TITLE_W, TITLE_BOX, BROLL_BOX = 520, (280, 180), (190, 470, 700, 470)   # compact title (top, height) + b-roll box in the arch


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, font='amiri', spacing=0.0):
    return (sum(W[font].get(c, 66) for c in text) * px / 100 + spacing * px * len(text)) * 1.04


def fit(text, maxw, best, minimum, font='amiri', spacing=0.0):
    px = min(best, int(maxw / max(width(text, 1, font, spacing), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, font, spacing) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


# b-roll look (scripts/broll_lib.py): deep-emerald tiles with thin gold outlines, cream Amiri labels, calm eases
THEME = dict(font='"Amiri",serif', ink=CREAM, accent=GOLD, accent2='#9fe3c4', warm='#d89a4a', gold=GOLD, ok='#2fbf7f',
             card='#0b3b2c', card_line=GOLD, line='#1f5a45', muted=GOLD, paper='#0a3d2e', paper_dot='#155a44',
             paper_line=GOLD, wave='#9fe3c4', shadow='0 0 0 1px rgba(227,190,102,.35),0 18px 34px rgba(0,0,0,.4)',
             drop='drop-shadow(0 0 10px rgba(227,190,102,.45))', icon_mode='outline', radius=.1, stroke=.8,
             ease_in='power2.out', label_weight=700, year_weight=700, tracking='.01em', measure=lambda t, px, wt: width(t, px))


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #e3be66")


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
        note = sc.get('note')
        if note is not None and (not isinstance(note, str) or not note.strip()): die(f'{w}: "note" must be a short non-empty string')
        sym = str(sc.get('symbol', 'star')).strip().lower()
        if sym not in SYMBOLS: die(f'{w}: "symbol" must be one of {", ".join(SYMBOLS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and note: die(f'{w}: use only one of "note" or "broll"')
        out.append({'lines': items, 'seconds': secs, 'note': ' '.join(note.split()) if note else None, 'sym': 'none' if broll else sym, 'broll': broll})
    return out


def star_points(cx, cy, r, n, step, rot=0.0):
    pts = [(cx + r * math.cos(rot + 2 * math.pi * k / n), cy + r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]
    seq, k = [], 0
    for _ in range(n):
        seq.append(pts[k]); k = (k + step) % n
    return ' '.join(f'{x:.1f},{y:.1f}' for x, y in seq)


def rosette():
    """Large geometric rosette (concentric star polygons), drawn in thin gold lines."""
    c = 520
    g = [f'<circle cx="{c}" cy="{c}" r="500"/>', f'<circle cx="{c}" cy="{c}" r="470"/>', f'<circle cx="{c}" cy="{c}" r="150"/>']
    g.append(f'<polygon points="{star_points(c, c, 470, 16, 7)}"/>')
    g.append(f'<polygon points="{star_points(c, c, 330, 8, 3, math.pi / 8)}"/>')
    g.append(f'<polygon points="{star_points(c, c, 330, 8, 3)}"/>')
    g.append(f'<polygon points="{star_points(c, c, 150, 8, 2)}"/>')
    g.append(f'<polygon points="{star_points(c, c, 150, 8, 2, math.pi / 8)}"/>')
    for k in range(16):
        a = 2 * math.pi * k / 16
        g.append(f'<line x1="{c + 150 * math.cos(a):.1f}" y1="{c + 150 * math.sin(a):.1f}" x2="{c + 470 * math.cos(a):.1f}" y2="{c + 470 * math.sin(a):.1f}"/>')
    return f'<svg width="1040" height="1040" viewBox="0 0 1040 1040"><g fill="none" stroke="{GOLD}" stroke-width="2">{"".join(g)}</g></svg>'


TILE = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'>"
        "<g fill='none' stroke='%23e3be66' stroke-width='1.4'>"
        "<rect x='38' y='38' width='44' height='44'/><rect x='38' y='38' width='44' height='44' transform='rotate(45 60 60)'/>"
        "<path d='M0 0L29 29M120 0L91 29M0 120L29 91M120 120L91 91M60 0V29M60 120V91M0 60H29M120 60H91'/></g></svg>\")")

STAR8 = (f'<svg viewBox="-50 -50 100 100" width="84" height="84"><g fill="{GOLD}"><rect x="-30" y="-30" width="60" height="60"/>'
         f'<rect x="-30" y="-30" width="60" height="60" transform="rotate(45)"/></g><circle r="13" fill="#0b3b2c"/><circle r="6" fill="{GOLD}"/></svg>')
CRESCENT = (f'<svg viewBox="-50 -50 100 100" width="92" height="92"><defs><mask id="cm"><rect x="-50" y="-50" width="100" height="100" fill="#fff"/>'
            f'<circle cx="15" cy="-10" r="33" fill="#000"/></mask></defs><circle r="40" fill="{GOLD}" mask="url(#cm)"/>'
            f'<g transform="translate(26,-2) scale(.42)" fill="{GOLD}"><rect x="-20" y="-20" width="40" height="40"/><rect x="-20" y="-20" width="40" height="40" transform="rotate(45)"/></g></svg>')
LANTERN = (f'<svg viewBox="-50 -70 100 140" width="80" height="112"><g fill="none" stroke="{GOLD}" stroke-width="4" stroke-linejoin="round">'
           f'<circle cy="-60" r="7"/><path d="M-6 -53H6L18 -36H-18Z" fill="{GOLD}"/><path d="M-18 -36H18L28 -6L18 34H-18L-28 -6Z"/>'
           f'<path d="M0 -36V34M-28 -6H28M-10 -36L-14 34M10 -36L14 34"/><path d="M-18 34H18L8 48H-8Z" fill="{GOLD}"/><path d="M0 48V62"/></g>'
           f'<ellipse cy="-2" rx="14" ry="22" fill="{GOLD}" opacity=".35"/></svg>')
SYM_SVG = {'star': STAR8, 'crescent': CRESCENT, 'lantern': LANTERN, 'none': ''}


def line_html(l, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0: inner = html.escape(t)
    else: inner = html.escape(t[:k]) + f'<span style="color:{l["hlc"]}">' + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):])
    return f'<div class="ln" id="{lid}" style="font-size:{l["px"]}px;color:{l["color"]}">{inner}</div>'


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (len(sc['note']) * .5 if sc['note'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(4.0, 2.4 + chars / 12 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        br = sc['broll']
        auto = ({1: 80, 2: 64, 3: 52, 4: 44, 5: 38, 6: 34} if br else {1: 112, 2: 96, 3: 80, 4: 68, 5: 58, 6: 52})[n]
        tw = TITLE_W if br else TEXT_W
        for l in lines:
            l['text'], l['px'] = fit(l['text'], tw, auto, 30 if br else 34)
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        common = min(l['px'] for l in lines)   # one size per block; a line is only cut below the minimum size
        for l in lines: l['text'] = fit(l['text'], tw, common, common)[0]
        budget = TITLE_BOX[1] if br else 520 - (90 if sc['note'] else 0) - (0 if sc['sym'] == 'none' else 60)
        common = int(min(common, budget / (n * 1.32)))
        for l in lines: l['px'] = common
        note = ''
        if sc['note']:
            ntxt, npx = fit(sc['note'], TEXT_W - 40, 30, 20, 'poppins', .12)
            note = (f'<div class="div" id="{p}v"><i></i><b></b><i></i></div>'
                    f'<div class="note" id="{p}n" style="font-size:{npx}px">{html.escape(ntxt)}</div>')
        sym = f'<div class="sym" id="{p}y">{SYM_SVG[sc["sym"]]}</div>' if sc['sym'] != 'none' else ''
        bst, bh = '', ''
        if br:
            bst = f' style="top:{TITLE_BOX[0]}px;height:{TITLE_BOX[1]}px"'
            bh, bcss, bjs = render_broll(br, si, s, d, THEME, BROLL_BOX)
            js += bjs
            if si < N - 1: js += f'tl.to("#br{si}_",{{opacity:0,duration:.5,ease:"power1.in"}},{s + d - .55:.2f});\n'
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="blk" id="{p}b"{bst}>'
                 + sym + ''.join(line_html(l, f'{p}t{j}') for j, l in enumerate(lines)) + note + '</div>' + bh + '</div>\n')
        # calm choreography: ornament, then each line fades up while its letter-spacing settles, then divider + note
        k = min(1.0, (d - 1.2) / (0.9 + 0.55 * n + 0.8))
        t = s + .25 * k
        if sym:
            js += f'tl.fromTo("#{p}y",{{opacity:0,scale:.6,rotate:-45}},{{opacity:1,scale:1,rotate:0,duration:1.1,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            t += .45 * k
        for j in range(n):
            js += f'tl.fromTo("#{p}t{j}",{{opacity:0,y:22,scale:1.06}},{{opacity:1,y:0,scale:1,duration:1.2,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            t += .55 * k
        if note:
            js += f'tl.fromTo("#{p}v",{{scaleX:0}},{{scaleX:1,duration:.8,ease:"power2.inOut",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{p}n",{{opacity:0}},{{opacity:1,duration:.8,ease:"power1.out",immediateRender:false}},{t + .3 * k:.2f});\n'
        if si < N - 1:
            js += f'tl.to("#{p}b",{{opacity:0,duration:.5,ease:"power1.in"}},{s + d - .55:.2f});\n'
            js += f'tl.fromTo("#glow",{{opacity:.55}},{{opacity:.9,duration:.6,yoyo:true,repeat:1,ease:"sine.inOut",immediateRender:false}},{s + d - .6:.2f});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    dots = ''.join(f'<i class="dot" style="left:{x}px;top:{y}px"></i>' for x, y in ((84, 84), (996, 84), (84, 996), (996, 996)))
    return total, PAGE.format(total=total, body=body, js=js, rosette=rosette(), tile=TILE, dots=dots, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#06261c}}
#bg{{position:absolute;inset:0;background:radial-gradient(circle at 50% 55%,#11604a 0%,#0a3d2e 45%,#05211a 100%)}}
#tile{{position:absolute;inset:-120px;background-image:{tile};background-size:120px 120px;opacity:.07}}
#ros{{position:absolute;left:20px;top:60px;width:1040px;height:1040px;opacity:.16}}
#glow{{position:absolute;left:190px;top:250px;width:700px;height:700px;border-radius:50%;background:radial-gradient(circle,rgba(227,190,102,.22),rgba(227,190,102,0) 65%);opacity:.55}}
#arch{{position:absolute;inset:0}}
.dot{{position:absolute;width:18px;height:18px;margin:-9px 0 0 -9px;background:#e3be66;transform:rotate(45deg)}}
#vig{{position:absolute;inset:0;background:radial-gradient(circle at 50% 50%,rgba(0,0,0,0) 55%,rgba(0,0,0,.45) 100%)}}
.scene{{position:absolute;inset:0}}
.blk{{position:absolute;left:190px;width:700px;top:250px;height:700px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.ln{{font-family:"Amiri",serif;font-weight:700;line-height:1.3;white-space:nowrap;letter-spacing:.01em;text-shadow:0 3px 18px rgba(0,0,0,.35)}}
.sym{{margin-bottom:26px;filter:drop-shadow(0 0 14px rgba(227,190,102,.45))}} .sym svg{{display:block}}
.div{{display:flex;align-items:center;gap:14px;margin-top:30px;width:340px}}
.div i{{flex:1;height:2px;background:#e3be66}} .div b{{width:14px;height:14px;background:#e3be66;transform:rotate(45deg)}}
.note{{margin-top:22px;font-family:"Poppins",sans-serif;font-weight:500;color:#e3be66;letter-spacing:.12em;white-space:nowrap}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="bg"></div><div id="tile"></div><div id="glow"></div><div id="ros">{rosette}</div><div id="vig"></div>
<svg id="arch" width="1080" height="1080" viewBox="0 0 1080 1080"><g fill="none" stroke="#e3be66" stroke-linejoin="round">
<path d="M150 1010V430Q150 250 540 92Q930 250 930 430V1010" stroke-width="4"/>
<path d="M172 1010V436Q172 270 540 118Q908 270 908 436V1010" stroke-width="1.6" opacity=".8"/>
<path d="M100 1040H980M100 1050H980" stroke-width="2" opacity=".7"/></g></svg>
{dots}
{body}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
tl.fromTo("#ros",{{rotate:0}},{{rotate:{total}*3,duration:{total},ease:"none"}},0);
tl.fromTo("#tile",{{x:0,y:0}},{{x:60,y:-60,duration:{total},ease:"none"}},0);
tl.fromTo("#arch",{{clipPath:"inset(100% 0% 0% 0%)",opacity:.3}},{{clipPath:"inset(0% 0% 0% 0%)",opacity:1,duration:1.6,ease:"power2.inOut"}},0);
tl.fromTo(".dot",{{scale:0}},{{scale:1,duration:.6,stagger:.12,ease:"back.out(2)"}},.6);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 15 elegant Islamic motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm15.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
