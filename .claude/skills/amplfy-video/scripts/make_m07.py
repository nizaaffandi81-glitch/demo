#!/usr/bin/env python3
"""Style 07: Swiss Minimal. Silent 1:1 (1080x1080) motion graphic, no footage.
Look: white paper, black Inter, ONE red accent, strict 12-column grid (faint guides), text flush left and
anchored low on the page, a red index square and hairline rules in a header band, optional giant number.
Motion: lines slide up out of their own masks one by one, rules draw from the left, the number counts up,
lines slide out upward between scenes, a thin red progress rule runs along the bottom.
Use for: facts, statistics, clear explanations.

Usage: python3 scripts/make_m07.py --content content.json [--out engine/m07.html]
Then: python3 scripts/make_offline.py engine/m07.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m07.html --start 0 --end <total> -o ../results/motion/07_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (case kept as written). A line is a string, or an object:   required
             text             the words                                             required
             color            black | red | grey | blue | green | orange | yellow | pink | purple | white | "#rrggbb"
                              default black (keep red rare: it is the one accent)
             highlight        a word/phrase inside text drawn in the accent colour  optional
             highlight_color  colour of highlight                                   default red
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  label    small header label for the scene, e.g. "Fakta" or "Punca 02"     optional; default none
  number   a giant number above the lines that counts up from 0                    optional
             {"value": 2.05, "prefix": "RM", "suffix": "/liter"}
             value (required inside number) any number, decimals kept as written (2.05 shows 2 decimals);
             prefix and suffix optional short text (suffix is drawn in red)
  broll    an animated cutaway in the Swiss look (square white tiles, black hairlines, one red accent); lines become
           a compact title above it                                                     optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
             (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required; not with "number")
Example:
  {"scenes":[
    {"label":"Fakta","number":{"value":70,"suffix":"%"},"lines":["minyak kita","diimport"]},
    {"label":"Kesan","lines":["Harga naik,",{"text":"kos hidup naik.","highlight":"kos hidup"}]}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (about 45 characters per line at most). Short lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Inter 700 advance widths at 100px (measured in Chromium), used to fit text exactly
W = json.loads(r'''{"0":67.4,"1":43.1,"2":63,"3":64.5,"4":67.6,"5":62.2,"6":65,"7":59.9,"8":65.1,"9":65," ":23.7,"!":33.8,"\"":55.2,"#":64.9,"$":65.5,"%":101.5,"&":67.2,"'":33.9,"(":37.7,")":37.7,"*":55.9,"+":67.9,",":33.4,"-":46.8,".":33.4,"/":38.8,":":33.4,";":34.3,"=":67.9,"?":55.9,"@":101.6,"A":76,"B":66.2,"C":74,"D":72.2,"E":60.7,"F":58.7,"G":75.1,"H":74.7,"I":28.1,"J":58.4,"K":71.9,"L":56.5,"M":93.2,"N":76.2,"O":77,"P":64.8,"Q":77.7,"R":65.7,"S":65.5,"T":66.8,"U":73.2,"V":76,"W":105.7,"X":73.8,"Y":73.1,"Z":66.4,"a":58.1,"b":63,"c":58.8,"d":63,"e":59.6,"f":36.1,"g":63.2,"h":62.3,"i":27.1,"j":27.1,"k":58,"l":27.1,"m":91.2,"n":62.2,"o":61.3,"p":63,"q":63,"r":41.4,"s":56,"t":35.7,"u":62.3,"v":60,"w":85,"x":58,"y":60.2,"z":57.3,"…":100.2,"é":59.6,"è":59.6,"à":58.1,"â":58.1,"ê":59.6,"î":27.1,"ô":61.3,"û":62.3,"ç":58.8,"ñ":62.2,"ü":62.3,"ö":61.3,"ä":58.1,"É":60.7,"È":60.7,"À":76,"’":31.1,"‘":31.1,"“":54,"”":53.2,"–":50,"—":100}''')
LS = -0.03         # letter-spacing in em (tight, Swiss)
RED = '#e30613'
COLORS = {'black': '#111111', 'red': RED, 'grey': '#8a8a8a', 'gray': '#8a8a8a', 'blue': '#1d4ed8', 'green': '#0f7b48',
          'orange': '#ea580c', 'yellow': '#d4a600', 'pink': '#db2777', 'purple': '#6d28d9', 'white': '#ffffff'}
BASE = {1: 150, 2: 118, 3: 96, 4: 80, 5: 68, 6: 60}
MAXW, MINPX = 936, 34
TOP, BOTTOM = 210, 930          # main block lives between the header band and the bottom rule
BR_H = 460                      # b-roll box height at the bottom of the main block
# b-roll look: square white tiles with a black hairline, no shadow, greys + the one red accent, Inter, expo ease
THEME = dict(font='"Inter",sans-serif', ink='#111111', accent=RED, accent2='#bdbdbd', warm='#111111', gold='#d9d9d9',
             ok='#8a8a8a', card='#ffffff', card_line='#111111', line='#d6d5d0', muted='#8a8a8a', paper='#f6f5f1',
             paper_dot='#e2e1dc', paper_line='#111111', shadow='none', drop='none', radius=0, ease_in='expo.out',
             label_weight=700, year_weight=800, tracking='-.03em', measure=lambda t, px, wt: width(t, px) * (1.04 if wt > 700 else 1))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #e30613")


def width(text, px, ls=LS):
    return sum(W.get(c, 75) for c in text) * px / 100 + ls * px * len(text)


def fit(text, px, maxw=MAXW):
    """Shrink px until text fits maxw; below MINPX cut the text with an ellipsis."""
    w = width(text, px)
    if w > maxw: px = px * maxw / w
    if px >= MINPX: return text, int(px)
    while len(text) > 1 and width(text + '…', MINPX) > maxw: text = text[:-1]
    return text.rstrip() + '…', MINPX


def short(v, n, where, name):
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
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'color': color(ln.get('color'), lw) or COLORS['black'], 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or RED})
        label = short(sc.get('label'), 40, w, 'label').upper()
        while label and width(label, 30, 0.14) > 600: label = label[:-2].rstrip() + '…'
        num = sc.get('number')
        if num is not None:
            if isinstance(num, (int, float)) and not isinstance(num, bool): num = {'value': num}
            if not isinstance(num, dict): die(f'{w}: "number" must be an object like {{"value": 70, "suffix": "%"}}')
            v = num.get('value')
            if isinstance(v, str):
                try: v = float(v.replace(',', '')) if '.' in v else int(v.replace(',', ''))
                except ValueError: v = None
            if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) >= 1e12: die(f'{w}: number "value" must be a plain number like 70 or 2.05')
            raw = str(num.get('value'))
            dec = len(raw.split('.')[1]) if '.' in raw and not isinstance(num.get('value'), int) else 0
            num = {'value': v, 'dec': min(dec, 3), 'prefix': short(num.get('prefix'), 6, w, 'prefix'),
                   'suffix': (' ' if str(num.get('suffix', '')).startswith(' ') else '') + short(num.get('suffix'), 10, w, 'suffix')}
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and num: die(f'{w}: use only one of "broll" or "number"')
        out.append({'lines': items, 'seconds': secs, 'label': label, 'number': num, 'broll': broll})
    return out


def fmt(v, dec):
    s = f'{abs(v):,.{dec}f}'
    return ('-' if v < 0 else '') + s


def plan(sc):
    n = len(sc['lines'])
    base = BASE[n] * (0.72 if sc['number'] else 1)
    if sc['broll']: base = min(base, 80)
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], base)
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
    nh = 0
    if sc['number']:
        m = sc['number']
        full = m['prefix'] + fmt(m['value'], m['dec']) + m['suffix']
        npx = min(300, int(MAXW / max(1, (width(full, 100, -0.05) * 1.04 / 100))))
        m['px'] = max(60, npx)
        nh = m['px'] * 0.95 + 30
    room = BOTTOM - TOP - nh - (BR_H + 24 if sc['broll'] else 0)
    tot = sum(l['px'] * 1.08 for l in sc['lines'])
    if tot > room:
        k = room / tot
        for l in sc['lines']: l['px'] = max(28, int(l['px'] * k))
    t = 0.35 + (0.5 if sc['number'] else 0)
    for l in sc['lines']:
        l['at'] = t
        t += min(0.7, max(0.22, 0.02 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + 0.7 + max(1.5, chars / 14) + (0.8 if sc['number'] else 0) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(2.8, auto)), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.3:  # explicit seconds too short: squeeze the delays
        k = max(0.1, d - 1.3) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
    sc['dur'] = d


def line_html(l):
    t = l['text']
    if not l['hl']: return html.escape(t)
    i = t.lower().index(l['hl'].lower()); j = i + len(l['hl'])
    return f'{html.escape(t[:i])}<span style="color:{l["hlc"]}">{html.escape(t[i:j])}</span>{html.escape(t[j:])}'


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, N, bcss = '', [], 0.0, len(scenes), ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        last = si == N - 1
        parts = ''
        if sc['number']:
            m = sc['number']
            pre = f'<span class="np">{html.escape(m["prefix"])}</span>' if m['prefix'] else ''
            suf = f'<span class="ns">{html.escape(m["suffix"])}</span>' if m['suffix'] else ''
            parts += (f'<div class="mask nmask"><div class="num in" id="n{si}" style="font-size:{m["px"]}px">{pre}'
                      f'<span id="n{si}v">{fmt(0, m["dec"])}</span>{suf}</div></div>')
            js.append(f'tl.fromTo("#n{si}",{{yPercent:105}},{{yPercent:0,duration:.8,ease:"expo.out",immediateRender:false}},{s + .25:.3f});'
                      f'const nv{si}={{v:0}};tl.fromTo(nv{si},{{v:0}},{{v:{m["value"]},duration:1.3,ease:"power3.out",immediateRender:false,'
                      f'onUpdate:()=>{{const x=nv{si}.v;document.getElementById("n{si}v").textContent=(x<0?"-":"")+Math.abs(x).toFixed({m["dec"]}).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,",")}}}},{s + .3:.3f});')
        for li, l in enumerate(sc['lines']):
            idx = f'l{si}_{li}'
            parts += f'<div class="mask"><div class="ln in" id="{idx}" style="font-size:{l["px"]}px;color:{l["color"]}">{line_html(l)}</div></div>'
            js.append(f'tl.fromTo("#{idx}",{{yPercent:110}},{{yPercent:0,duration:.75,ease:"expo.out",immediateRender:false}},{s + l["at"]:.3f});')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, 936, BR_H))
            parts += f'<div style="position:relative;width:936px;height:{BR_H}px;margin-top:24px;flex:none">{bh}</div>'
            js.append(bj)
            if not last: js.append(f'tl.to("#br{si}_",{{opacity:0,y:-30,duration:.38,ease:"power3.in"}},{s + d - .48:.3f});')
        # header: label slides in, rules draw from the left
        hdr = f'<div class="lab" id="b{si}">{html.escape(sc["label"])}</div>' if sc['label'] else ''
        js.append(f'tl.fromTo("#r{si}",{{scaleX:0}},{{scaleX:1,duration:.7,ease:"expo.inOut",immediateRender:false}},{s + .05:.3f});')
        if sc['label']:
            js.append(f'tl.fromTo("#b{si}",{{x:-40,opacity:0}},{{x:0,opacity:1,duration:.6,ease:"expo.out",immediateRender:false}},{s + .15:.3f});')
        if not last:  # slide out upward, rule retracts to the right
            js.append(f'tl.to("#s{si} .in",{{yPercent:-110,duration:.38,ease:"power3.in",stagger:.035}},{s + d - .48:.3f});'
                      f'tl.to("#r{si}",{{scaleX:0,transformOrigin:"right center",duration:.4,ease:"power3.in"}},{s + d - .45:.3f});')
            if sc['label']: js.append(f'tl.to("#b{si}",{{opacity:0,x:30,duration:.3}},{s + d - .38:.3f});')
        # index number inside the red square: old slides up, new slides in
        js.append(f'tl.fromTo("#i{si}",{{yPercent:110}},{{yPercent:0,duration:.5,ease:"expo.out",immediateRender:false}},{s:.3f});')
        if not last: js.append(f'tl.to("#i{si}",{{yPercent:-110,duration:.3,ease:"power3.in"}},{s + d - .3:.3f});')
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="idx"><span class="ii" id="i{si}">{si + 1:02d}</span></div>{hdr}<div class="pg">{si + 1:02d} / {N:02d}</div>'
                 f'<i class="rule" id="r{si}"></i><div class="blk">{parts}</div></div>\n')
        start += d
    return total, PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss)


GUIDES = ''.join(f'<i class="gd" style="left:{72 + c * 82}px"></i><i class="gd" style="left:{72 + c * 82 + 66}px"></i>' for c in range(12))

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#f6f5f1}
#bg{position:absolute;inset:0;background:#f6f5f1}
.gd{position:absolute;top:0;width:1px;height:1080px;background:#111;opacity:.045;transform-origin:top}
#sq{position:absolute;left:72px;top:72px;width:84px;height:84px;background:''' + RED + '''}
#base{position:absolute;left:72px;top:972px;width:936px;height:2px;background:#111}
#prog{position:absolute;left:72px;top:972px;width:936px;height:6px;background:''' + RED + ''';transform-origin:left}
.scene{position:absolute;inset:0;font-family:"Inter",sans-serif}
.idx{position:absolute;left:72px;top:72px;width:84px;height:84px;overflow:hidden;display:flex;align-items:center;justify-content:center}
.ii{display:block;color:#fff;font-weight:800;font-size:38px;letter-spacing:-.03em}
.lab{position:absolute;left:236px;top:96px;font-weight:600;font-size:30px;letter-spacing:.14em;text-transform:uppercase;color:#111;white-space:nowrap}
.pg{position:absolute;right:72px;top:100px;font-weight:500;font-size:24px;letter-spacing:.08em;color:#8a8a8a}
.rule{position:absolute;left:72px;top:190px;width:936px;height:2px;background:#111;transform-origin:left center}
.blk{position:absolute;left:72px;top:''' + str(TOP) + '''px;width:936px;height:''' + str(BOTTOM - TOP) + '''px;display:flex;flex-direction:column;justify-content:flex-end}
.mask{overflow:hidden;padding-bottom:.16em;margin-bottom:-.12em}
.ln{font-weight:700;line-height:1.02;letter-spacing:-.03em;white-space:nowrap}
.nmask{margin-bottom:18px}
.num{font-weight:800;line-height:.95;letter-spacing:-.05em;color:#111;white-space:nowrap}
.ns{color:''' + RED + '''}
.np{font-size:.5em;letter-spacing:-.02em;margin-right:.08em;vertical-align:.62em}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">''' + GUIDES + '''<div id="sq"></div><div id="base"></div><div id="prog"></div></div>
{BODY}</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo(".gd",{scaleY:0},{scaleY:1,duration:.9,ease:"expo.out",stagger:.015,immediateRender:false},0);
tl.fromTo("#sq",{scale:0},{scale:1,duration:.45,ease:"expo.out",immediateRender:false},0);
tl.fromTo("#base",{scaleX:0},{scaleX:1,duration:.9,ease:"expo.inOut",transformOrigin:"left center",immediateRender:false},0);
tl.fromTo("#prog",{scaleX:0},{scaleX:1,duration:{TOTAL},ease:"none",immediateRender:false},0);
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 07 Swiss Minimal motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm07.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
