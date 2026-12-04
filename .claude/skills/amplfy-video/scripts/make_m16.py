#!/usr/bin/env python3
"""Style 16: modern batik motion graphic (no footage, silent), 1:1 1080x1080.
Warm earth tones on cream cloth: a "pucuk rebung" triangle band down the left edge, a large batik medallion
(flower, leaves or cloud scrolls, drawn with canting dots) that unfolds piece by piece in a corner, text in Playfair Display
sliding in line by line. Between scenes a strip of batik cloth slides across the frame.

Usage: python3 scripts/make_m16.py --content content.json [--out engine/m16.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m16.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (strings or objects, see below)                        required
  seconds  scene length, 2-15                                                     optional; default from text
  kicker   a small italic label above the lines, e.g. "Hari Kebangsaan"           optional
  motif    the corner medallion: bunga (flower) | daun (leaves) | awan (cloud scrolls)   default: takes turns
  broll    an animated batik-cloth cutaway (cream tiles with brown outline and ochre offset, terracotta track/route,
           Playfair labels); the lines become a compact title on top. First element ~0.35 s in, the rest by ~72%.   optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
A line is a string, or an object:
  text             the words                                                      required
  color            brown | terracotta | ochre | sage | indigo | cream | red | white | black | "#rrggbb"   default brown
  highlight        a word/phrase inside text, drawn in italic in highlight_color  optional
  highlight_color  colour for highlight                                           default terracotta
Example:
  {"scenes": [
    {"kicker": "Cuba bayangkan", "lines": ["Kalau durian", {"text": "hilang esok", "highlight": "hilang"}], "motif": "bunga"},
    {"lines": ["Pasar malam", "jadi sunyi"], "motif": "daun"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so it stays in the frame;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'brown': '#3d2416', 'terracotta': '#b4532a', 'ochre': '#c98a2e', 'sage': '#6e7d47', 'indigo': '#2f4660',
          'cream': '#f3e8d4', 'red': '#a8322a', 'white': '#ffffff', 'black': '#141010', 'grey': '#8a7d70', 'gray': '#8a7d70'}
BROWN, TERRA, OCHRE, SAGE, INDIGO, CREAM = (COLORS[k] for k in ('brown', 'terracotta', 'ochre', 'sage', 'indigo', 'cream'))
MOTIFS = ('bunga', 'daun', 'awan')

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'pf900': '22 31 42 61 61 72 94 22 33 33 47 57 28 47 28 37 68 39 55 51 55 49 59 49 59 58 31 30 60 63 60 54 89 69 70 72 81 65 61 76 83 40 39 75 63 97 73 83 68 83 72 61 70 69 69 101 73 64 61 34 37 34 52 59 30 53 60 50 61 50 37 57 62 33 32 61 33 92 63 58 61 60 48 47 35 62 52 80 55 53 47 35 27 35 68',
      'pf500i': '25 28 33 63 57 78 83 20 37 37 49 58 26 51 26 47 58 35 51 50 52 46 54 49 55 53 29 30 60 66 60 45 85 64 65 68 74 62 57 72 77 36 65 70 59 88 79 75 61 80 68 57 67 69 64 93 71 69 65 32 49 32 53 74 32 54 52 44 55 44 33 46 55 31 28 53 29 83 59 50 56 52 44 39 34 58 53 68 54 48 45 32 34 32 65'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}
TEXT_W = 800
TITLE_TOP, TITLE_H, BROLL_BOX = 90, 230, (130, 340, 860, 600)   # compact title + b-roll box


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, font='pf900'):
    return sum(W[font].get(c, 70) for c in text) * px / 100 * 1.04


def fit(text, maxw, best, minimum, font='pf900'):
    px = min(best, int(maxw / max(width(text, 1, font), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, font) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


# b-roll look (scripts/broll_lib.py): cream cloth tiles, brown canting outline, flat ochre offset, earth palette
THEME = dict(font='"Playfair Display",serif', ink=BROWN, accent=TERRA, accent2=OCHRE, warm=OCHRE, gold='#e6c48a', ok=SAGE,
             card=CREAM, card_line=BROWN, line='#d9c4a0', muted=BROWN, paper='#efe0c4', paper_dot='#d9c4a0', paper_line=BROWN,
             wave=INDIGO, shadow='7px 7px 0 #c98a2e', drop='drop-shadow(3px 3px 0 #3d2416)', radius=.06, stroke=1.2,
             ease_in='power3.out', label_weight=900, year_weight=900, tracking='-.005em', measure=lambda t, px, wt: width(t, px))


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #b4532a")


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or BROWN,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or TERRA})
        kick = sc.get('kicker')
        if kick is not None and (not isinstance(kick, str) or not kick.strip()): die(f'{w}: "kicker" must be a short non-empty string')
        motif = str(sc.get('motif', MOTIFS[(i - 1) % 3])).strip().lower()
        if motif not in MOTIFS: die(f'{w}: "motif" must be one of {", ".join(MOTIFS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'kicker': ' '.join(kick.split()) if kick else None, 'motif': motif, 'broll': broll})
    return out


# ---------- batik motifs: drawn around (0,0) in a -340..340 box; every piece is a <g class="pc"> that unfolds ----------
def dots_along(x0, y0, x1, y1, n, r, fill):
    return ''.join(f'<circle cx="{x0 + (x1 - x0) * k / (n - 1):.1f}" cy="{y0 + (y1 - y0) * k / (n - 1):.1f}" r="{r}" fill="{fill}"/>' for k in range(n))


def petal(length, wid, fill, line, dotc):
    return (f'<path d="M0 0C{wid:.0f} {-length * .3:.0f} {wid * .7:.0f} {-length * .8:.0f} 0 {-length}C{-wid * .7:.0f} {-length * .8:.0f} {-wid:.0f} {-length * .3:.0f} 0 0Z" '
            f'fill="{fill}" stroke="{line}" stroke-width="4"/>'
            f'<path d="M0 {-length * .12:.0f}C{wid * .45:.0f} {-length * .35:.0f} {wid * .35:.0f} {-length * .7:.0f} 0 {-length * .86:.0f}C{-wid * .35:.0f} {-length * .7:.0f} {-wid * .45:.0f} {-length * .35:.0f} 0 {-length * .12:.0f}Z" '
            f'fill="none" stroke="{line}" stroke-width="2" stroke-dasharray="2 9" stroke-linecap="round"/>'
            + dots_along(0, -length * .2, 0, -length * .78, 6, 4, dotc))


HIDDEN = 'rotate(-35) scale(0.001)'      # pieces start folded into the centre; tweened with the attr plugin (local origin = medallion centre)


def rot(a, inner):
    return f'<g transform="rotate({a:.1f})"><g class="pc" transform="{HIDDEN}">{inner}</g></g>'


def motif_svg(kind, mid):
    g = []
    if kind == 'bunga':
        for k in range(8): g.append(rot(22.5 + 45 * k, petal(300, 70, '#e6c48a', BROWN, TERRA)))
        for k in range(8): g.append(rot(45 * k, petal(215, 62, TERRA, BROWN, CREAM)))
        ring = ''.join(f'<circle cx="{78 * math.cos(math.pi * k / 8):.1f}" cy="{78 * math.sin(math.pi * k / 8):.1f}" r="6" fill="{BROWN}"/>' for k in range(16))
        g.append(f'<g class="pc" transform="{HIDDEN}"><circle r="70" fill="{OCHRE}" stroke="{BROWN}" stroke-width="4"/>{ring}<circle r="34" fill="{BROWN}"/><circle r="12" fill="{CREAM}"/></g>')
    elif kind == 'daun':
        for k, a in enumerate(range(-150, 151, 30)):
            fill = SAGE if k % 2 else '#a9b07a'
            leaf = (f'<path d="M0 0C70 -80 60 -230 0 -310C-60 -230 -70 -80 0 0Z" fill="{fill}" stroke="{BROWN}" stroke-width="4"/>'
                    f'<path d="M0 -10V-290" stroke="{BROWN}" stroke-width="3"/>'
                    + ''.join(f'<path d="M0 {-40 - 45 * v}l{30 - 2 * v} -36M0 {-40 - 45 * v}l{-30 + 2 * v} -36" stroke="{BROWN}" stroke-width="2.4" fill="none"/>' for v in range(5)))
            g.append(rot(a, leaf))
        g.append(f'<g class="pc" transform="{HIDDEN}"><circle r="60" fill="{TERRA}" stroke="{BROWN}" stroke-width="4"/>'
                 + ''.join(f'<circle cx="{38 * math.cos(math.pi * k / 4):.1f}" cy="{38 * math.sin(math.pi * k / 4):.1f}" r="7" fill="{CREAM}"/>' for k in range(8))
                 + f'<circle r="14" fill="{OCHRE}"/></g>')
    else:  # awan larat: cloud scrolls
        def spiral(turns, r0, r1):
            pts = []
            for k in range(0, int(turns * 36) + 1):
                th = 2 * math.pi * k / 36
                r = r1 - (r1 - r0) * k / (turns * 36)
                pts.append(f'{r * math.cos(th):.1f},{r * math.sin(th):.1f}')
            return ' '.join(pts)
        for k in range(6):
            sc = f'<g transform="translate(0,-185)"><polyline points="{spiral(1.6, 12, 110)}" fill="none" stroke="{TERRA}" stroke-width="16" stroke-linecap="round"/>'\
                 f'<polyline points="{spiral(1.6, 12, 110)}" fill="none" stroke="{CREAM}" stroke-width="3" stroke-dasharray="1 12" stroke-linecap="round"/></g>'\
                 f'<path d="M0 -60C40 -100 60 -150 40 -200" fill="none" stroke="{BROWN}" stroke-width="5"/>'
            g.append(rot(60 * k, sc))
        g.append(f'<g class="pc" transform="{HIDDEN}"><circle r="80" fill="{INDIGO}" stroke="{BROWN}" stroke-width="4"/>'
                 + ''.join(f'<circle cx="{54 * math.cos(math.pi * k / 6):.1f}" cy="{54 * math.sin(math.pi * k / 6):.1f}" r="6" fill="{CREAM}"/>' for k in range(12))
                 + f'<circle r="26" fill="{OCHRE}"/></g>')
    return f'<svg class="motif" id="{mid}" viewBox="-340 -340 680 680" width="760" height="760">{"".join(g)}</svg>'


CLOTH = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='140' height='140'>"
         "<rect width='140' height='140' fill='%23b4532a'/>"
         "<g fill='%23e6c48a' stroke='%233d2416' stroke-width='2'><path d='M70 22C86 46 86 58 70 70C54 58 54 46 70 22Z'/><path d='M70 118C86 94 86 82 70 70C54 82 54 94 70 118Z'/>"
         "<path d='M22 70C46 54 58 54 70 70C58 86 46 86 22 70Z'/><path d='M118 70C94 54 82 54 70 70C82 86 94 86 118 70Z'/></g>"
         "<circle cx='70' cy='70' r='8' fill='%233d2416'/><g fill='%23f3e8d4'><circle cx='0' cy='0' r='4'/><circle cx='140' cy='0' r='4'/><circle cx='0' cy='140' r='4'/><circle cx='140' cy='140' r='4'/>"
         "<circle cx='35' cy='35' r='3'/><circle cx='105' cy='35' r='3'/><circle cx='35' cy='105' r='3'/><circle cx='105' cy='105' r='3'/></g></svg>\")")
REBUNG = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='72' height='96'>"
          "<rect width='72' height='96' fill='%233d2416'/><path d='M8 92L36 6L64 92Z' fill='%23c98a2e'/><path d='M22 92L36 40L50 92Z' fill='%23b4532a'/>"
          "<circle cx='36' cy='74' r='4' fill='%23f3e8d4'/></svg>\")")
CORNERS = [(1040, 1040), (1040, 40)]          # medallion centre, by scene parity


def line_html(l, lid):
    t, hl = l['text'], l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0: inner = html.escape(t)
    else: inner = html.escape(t[:k]) + f'<em style="color:{l["hlc"]}">' + html.escape(t[k:k + len(hl)]) + '</em>' + html.escape(t[k + len(hl):])
    return f'<div class="lm"><div class="ln" id="{lid}" style="font-size:{l["px"]}px;color:{l["color"]}">{inner}</div></div>'


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + (len(sc['kicker']) * .5 if sc['kicker'] else 0)
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.6, 2.0 + chars / 13 + (2.4 if sc['broll'] else 0))), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        br = sc['broll']
        auto = ({1: 96, 2: 80, 3: 66, 4: 56, 5: 48, 6: 42} if br else {1: 150, 2: 124, 3: 104, 4: 88, 5: 74, 6: 64})[n]
        for l in lines: l['px'] = fit(l['text'], TEXT_W, auto, 30 if br else 40)[1]
        common = min(l['px'] for l in lines)   # one size per block; a line is only cut below the minimum size
        budget = (TITLE_H if br else 660) - (70 if sc['kicker'] else 0)
        common = int(min(common, budget / (n * 1.2)))
        for l in lines:
            l['text'], l['px'] = fit(l['text'], TEXT_W, common, common)[0], common
            if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        kick = ''
        if sc['kicker']:
            ktxt, kpx = fit(sc['kicker'], TEXT_W - 80, 44, 26, 'pf500i')
            kick = f'<div class="kick" id="{p}k" style="font-size:{kpx}px"><i></i>{html.escape(ktxt)}</div>'
        cx, cy = CORNERS[si % 2]
        top = 'top:130px' if si % 2 == 0 else 'bottom:130px'
        bh = ''
        if br:
            top = f'top:{TITLE_TOP}px;height:{TITLE_H}px'
            bh, bcss, bjs = render_broll(br, si, s, d, THEME, BROLL_BOX)
            js += bjs
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="mw" style="left:{cx - 380}px;top:{cy - 380}px">{motif_svg(sc["motif"], p + "m")}</div>'
                 f'<div class="blk" id="{p}b" style="{top};{"justify-content:flex-start" if si % 2 == 0 and not br else "justify-content:flex-end"}">{kick}'
                 + ''.join(line_html(l, f'{p}t{j}') for j, l in enumerate(lines)) + '</div>' + bh + '</div>\n')
        k = min(1.0, (d - 1.0) / (1.0 + .3 * n + .6))
        t0 = s + (.55 if si else .2) * k            # after the cloth wipe has passed
        js += f'tl.fromTo("#{p}m .pc",{{attr:{{transform:"{HIDDEN}"}}}},{{attr:{{transform:"rotate(0) scale(1)"}},duration:.9,stagger:{.05 * k:.3f},ease:"back.out(1.4)",immediateRender:false}},{t0:.2f});\n'
        js += f'tl.fromTo("#{p}m",{{rotate:0}},{{rotate:{18 if si % 2 == 0 else -18},duration:{d},ease:"none",immediateRender:false}},{s});\n'
        t = t0 + .2 * k
        if kick:
            js += f'tl.fromTo("#{p}k",{{opacity:0,x:-40}},{{opacity:1,x:0,duration:.6,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            t += .25 * k
        for j in range(n):
            js += f'tl.fromTo("#{p}t{j}",{{xPercent:-104}},{{xPercent:0,duration:.75,ease:"power3.out",immediateRender:false}},{t:.2f});\n'
            t += .3 * k
        if si < N - 1:       # cloth strip slides across, covering the cut exactly at the scene boundary
            b = round(s + d, 2)
            js += f'tl.fromTo("#wipe",{{x:1100}},{{x:-1520,duration:1.1,ease:"power2.inOut",immediateRender:false}},{b - .55:.2f});\n'
        start += d
    js = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    return total, PAGE.format(total=total, body=body, js=js, cloth=CLOTH, rebung=REBUNG, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#f1e5cf}}
#bg{{position:absolute;inset:0;background-color:#f1e5cf;background-image:radial-gradient(#d9c4a0 2.2px,transparent 2.6px);background-size:34px 34px}}
#bg:after{{content:"";position:absolute;inset:0;background:radial-gradient(circle at 35% 45%,rgba(246,238,222,.85),rgba(241,229,207,0) 70%)}}
#rebung{{position:absolute;left:0;top:0;width:72px;height:1080px;background-image:{rebung};background-size:72px 96px}}
#edge{{position:absolute;left:72px;top:0;width:10px;height:1080px;background:#c98a2e;border-right:4px solid #3d2416}}
.scene{{position:absolute;inset:0;overflow:hidden}}
.mw{{position:absolute;width:760px;height:760px;opacity:.95}} .motif{{display:block;overflow:visible}}
.blk{{position:absolute;left:130px;width:860px;height:820px;display:flex;flex-direction:column;align-items:flex-start}}
.kick{{font-family:"Playfair Display",serif;font-style:italic;font-weight:500;color:#b4532a;white-space:nowrap;margin-bottom:18px;display:flex;align-items:center;gap:18px}}
.kick i{{width:56px;height:3px;background:#b4532a}}
.lm{{overflow:hidden;padding:0 .1em .06em 0}}
.ln{{font-family:"Playfair Display",serif;font-weight:900;line-height:1.12;white-space:nowrap;letter-spacing:-.005em}}
.ln em{{font-weight:500;font-style:italic}}
#wipe{{position:absolute;top:-40px;left:0;width:1400px;height:1160px;background-image:{cloth};background-size:140px 140px;border-left:14px solid #3d2416;border-right:14px solid #3d2416;transform:translateX(1100px);box-shadow:0 0 0 10px #c98a2e}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div>
{body}<div id="rebung"></div><div id="edge"></div><div id="wipe"></div></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
tl.fromTo("#rebung",{{backgroundPositionY:0}},{{backgroundPositionY:-192,duration:{total},ease:"none"}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 16 modern batik motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm16.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
