#!/usr/bin/env python3
"""Style 70: Ticker Berita Laju. Silent 1:1 (1080x1080) news-roundup motion graphic, no footage.
Look: an original, unbranded "daily news roundup" (no real station names, logos or graphics). Flat dark navy with
fine diagonal hatching and a giant yellow outline item number; a yellow header band with the roundup title and
date; condensed caps (Oswald) headlines on navy flip cards; a yellow category chip with an item counter; and
THREE layered tickers: a thin fast one under the header, a yellow crawl and a navy crawl running the other way.
Motion: headline cards flip down into place one by one like a departure board, a yellow scan line wipes across
between items while the cards flip away, the giant number rolls to the next item, the tickers never stop, and a
yellow progress bar fills along the bottom.
Use for: daily news summaries, "5 berita hari ini", fast round-ups of several points.

Usage: python3 scripts/make_m70.py --content content.json [--out engine/m70.html]
Then: python3 scripts/make_offline.py engine/m70.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m70.html --start 0 --end <total> -o ../results/motion/70_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"title": "...", "scenes": [ scene, ... ]} or a bare list of scenes.
Top level (all optional):
  title     roundup title in the header band                   default "RUMUSAN BERITA"
  date      small text at the right of the header, e.g. "KHAMIS, 19 NOV"   default none
  ticker    list of short items for the yellow crawl           default: the first line of every scene
  ticker2   list of short items for the navy crawl (runs the other way)   default: each scene's category + last line
Each scene (one news item):
  lines     1-6 headline lines (shown in CAPITALS). A line is a string, or an object:     required
              text             the words                                                 required
              color            white | yellow | red | green | blue | orange | pink | grey | "#rrggbb"   default white
              highlight        a word/phrase inside text drawn in the accent colour      optional
              highlight_color  colour of highlight                                       default yellow
  seconds   item length, 2-15                          optional; default from the amount of text (reading speed)
  category  yellow chip above the headline, e.g. "EKONOMI"   optional; default "BERITA"
  broll     an animated cutaway in the roundup look (navy flip tiles with yellow edges, Oswald caps) under the
            headline cards; the cards shrink to a compact stack at the top; adds 2.4 s to the default length.
            No other field shares that area, so any scene may carry one. Same shape as style 14:
            {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4
            {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                2-5
            {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea  (details: scripts/broll_lib.py)
Example:
  {"title":"RUMUSAN HARIAN","date":"KHAMIS, 19 NOV",
   "scenes":[
    {"category":"EKONOMI","lines":["Petrol naik",{"text":"lagi 5 sen","highlight":"5 sen"}]},
    {"category":"DUNIA","lines":["Minyak mentah","80 USD setong"]},
    {"category":"SEJARAH","lines":["Harga dulu"],"broll":{"type":"timeline","points":[{"year":"2010","label":"RM1.90"},{"year":"2024","label":"RM2.05"}]}}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (about 45 characters per line at most). Short punchy lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Oswald 700 advance widths at 100px (measured in Chromium)
W = json.loads(r'''{" ":25.6,"!":25.7,"\"":36,"#":53.4,"$":48.5,"%":100.6,"&":57,"'":17,"(":33.8,")":32.8,"*":42.3,"+":44.9,",":23.8,"-":32.4,".":24.4,"/":42.2,"0":55,"1":38.5,"2":51.4,"3":51.4,"4":52.4,"5":50.9,"6":53.8,"7":43.9,"8":52.1,"9":53.8,":":27.8,";":28.5,"<":39.8,"=":44.2,">":39.8,"?":48.3,"@":95,"A":55.1,"B":58.8,"C":56.3,"D":58.6,"E":44.7,"F":43.4,"G":58.2,"H":61,"I":30.1,"J":34.9,"K":56.7,"L":44.3,"M":70.4,"N":56.1,"O":58.6,"P":57.1,"Q":58.6,"R":60,"S":51.4,"T":44.5,"U":58.8,"V":52.6,"W":69.7,"X":51.5,"Y":49.3,"Z":43.3,"[":33.2,"\\":42.2,"]":32.4,"^":47.6,"_":36.8,"`":30.7,"a":46,"b":50.6,"c":46.8,"d":50.3,"e":47,"f":32,"g":50.2,"h":50.9,"i":26.5,"j":26.9,"k":51,"l":27.4,"m":75.3,"n":50.7,"o":48.3,"p":50.5,"q":50.4,"r":38.3,"s":42.4,"t":35.1,"u":50.4,"v":42.1,"w":59.7,"x":44.2,"y":44.8,"z":39.2,"{":37.4,"|":26.2,"}":37.9,"~":48.1,"…":66.4,"é":47,"è":47,"à":46,"â":46,"ê":47,"î":28,"ô":48.3,"û":50.4,"ç":46.8,"ñ":50.7,"ü":50.4,"ö":48.3,"ä":46,"É":44.7,"È":44.7,"À":55.1,"’":20.4,"‘":20.4,"“":40.8,"”":40.2,"–":55.8,"—":105.1,"•":47.8}''')
YEL, NAVY, DEEP, CARD = '#ffd21f', '#0a1c4a', '#06122f', '#12296a'
COLORS = {'white': '#ffffff', 'yellow': YEL, 'red': '#ff4d4d', 'green': '#3ee08a', 'blue': '#6cb6ff', 'orange': '#ff9a3c',
          'pink': '#ff6fb1', 'grey': '#a9b4d0', 'gray': '#a9b4d0', 'navy': NAVY, 'black': '#000000'}
BASE = {1: 140, 2: 116, 3: 96, 4: 80, 5: 68, 6: 58}
LEFT, MAXW, PAD, MINPX = 60, 960, 28, 34
TOP, BOTTOM = 318, 852      # cards live between the category chip and the yellow crawl
BBASE, BROOM = {1: 80, 2: 68, 3: 58, 4: 50, 5: 44, 6: 40}, 220   # b-roll scenes: compact cards, cutaway below them


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): navy card tiles with yellow edges, white Oswald caps, yellow accents
THEME = dict(font='"Oswald",sans-serif', ink='#ffffff', accent=YEL, accent2='#6cb6ff', warm='#ff9a3c', gold=YEL, ok='#3ee08a',
             card=CARD, card_line=YEL, line='#1d3a85', muted=YEL, paper=DEEP, paper_dot='#163a8f', paper_line=YEL, wave='#2a4fa8',
             shadow='0 14px 28px rgba(0,0,0,.35)', drop='drop-shadow(0 6px 8px rgba(0,0,0,.45))', radius=.04, label_weight=700,
             year_weight=700, tracking='.03em', ease_in='back.out(1.4)', measure=lambda t, px, wt: width(t, px))


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ffd21f")


def width(text, px, ls=0.0):
    return sum(W.get(c, 55) for c in text) * px / 100 * 1.02 + ls * px * len(text)


def fit(text, px, maxw):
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


def cut(text, px, maxw, ls=0.0):
    while text and width(text, px, ls) > maxw: text = text[:-2].rstrip() + '…'
    return text


def items_of(v, name):
    if v is None: return None
    if isinstance(v, str): v = [v]
    if not isinstance(v, list) or not v: die(f'{name}: must be a list of short news items')
    out = [short(t, 90, f'{name} item {k}', 'item').upper() for k, t in enumerate(v, 1)]
    return [t for t in out if t] or None


def parse(data):
    top = data if isinstance(data, dict) else {}
    scenes = top.get('scenes') if isinstance(data, dict) else data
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
            text = ' '.join(str(ln['text']).split()).upper()
            hl = ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None
            if hl and hl not in text: die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'color': color(ln.get('color'), lw) or '#ffffff', 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or YEL})
        cat = cut(short(sc.get('category'), 24, w, 'category').upper() or 'BERITA', 36, 560, 0.08)
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'cat': cat, 'broll': broll})
    title = cut(short(top.get('title'), 30, 'title', 'title').upper() or 'RUMUSAN BERITA', 40, 560, 0.04)
    date = cut(short(top.get('date'), 24, 'date', 'date').upper(), 30, 330, 0.06)
    t1 = items_of(top.get('ticker'), 'ticker') or [s['lines'][0]['text'] for s in out]
    t2 = items_of(top.get('ticker2'), 'ticker2') or [f"{s['cat']}: {s['lines'][-1]['text']}" for s in out]
    return out, title, date, t1, t2


def plan(sc):
    n = len(sc['lines'])
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], (BBASE if sc['broll'] else BASE)[n], MAXW - 2 * PAD)
        if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
    room = BROOM if sc['broll'] else BOTTOM - TOP
    tot = sum(l['px'] * 1.22 + 12 for l in sc['lines'])
    if tot > room:
        k = room / tot
        for l in sc['lines']: l['px'] = max(28, int(l['px'] * k))
    t = 0.45
    for l in sc['lines']:
        l['at'] = t
        t += min(0.45, max(0.18, 0.015 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + 0.7 + max(1.5, chars / 13) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(3, auto)), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.2:
        k = max(0.15, d - 1.2) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
    sc['dur'] = d


def line_html(l):
    t = l['text']
    if not l['hl']: return html.escape(t)
    i = t.index(l['hl']); j = i + len(l['hl'])
    return f'{html.escape(t[:i])}<span style="color:{l["hlc"]}">{html.escape(t[i:j])}</span>{html.escape(t[j:])}'


def crawl(items, px, ls, speed, total, cls):
    unit = ''.join(f'<span>{html.escape(t)}</span><b class="{cls}"></b>' for t in items)
    unit_w = sum(width(t, px, ls) + 2 * 24 + 16 for t in items)
    reps = max(2, math.ceil((1200 + speed * total) / max(1, unit_w)) + 1)
    return unit * reps, int(speed * total), int(unit_w * reps)


def build(scenes, title, date, t1, t2):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, N, bcss = '', [], 0.0, len(scenes), ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        last = si == N - 1
        hs = [int(l['px'] * 1.22) for l in sc['lines']]
        blk = sum(hs) + 12 * (len(hs) - 1)
        y = TOP if sc['broll'] else TOP + max(0, (BOTTOM - TOP - blk) // 2)
        cards = ''
        for li, l in enumerate(sc['lines']):
            h = hs[li]
            wid = int(min(MAXW, width(l['text'], l['px']) + 2 * PAD))
            idx = f'c{si}_{li}'
            cards += (f'<div class="card" id="{idx}" style="top:{y}px;height:{h}px;width:{wid}px">'
                      f'<div class="ln" style="font-size:{l["px"]}px;line-height:{h}px;color:{l["color"]}">{line_html(l)}</div><i class="lip"></i></div>')
            js.append(f'tl.fromTo("#{idx}",{{rotationX:-100,opacity:0}},{{rotationX:0,opacity:1,duration:.55,ease:"back.out(1.4)",immediateRender:false}},{s + l["at"]:.3f});')
            y += h + 12
        if not last:
            js.append(f'tl.to("#s{si} .card",{{rotationX:100,opacity:0,duration:.32,ease:"power2.in",stagger:.05}},{s + d - .45:.3f});'
                      f'tl.to("#k{si}",{{x:-40,opacity:0,duration:.25,ease:"power2.in"}},{s + d - .3:.3f});'
                      f'tl.fromTo("#scan",{{x:-80,opacity:1}},{{x:1160,opacity:1,duration:.55,ease:"power2.inOut",immediateRender:false}},{s + d - .35:.3f});')
        bh = ''
        if sc['broll']:   # cutaway between the compact cards and the yellow crawl; leaves with the cards
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (LEFT, y + 12, MAXW, BOTTOM + 10 - y - 12))
            js.append(bjs + (f'tl.to("#br{si}_",{{opacity:0,duration:.3,ease:"power2.in"}},{s + d - .45:.3f});' if not last else ''))
        js.append(f'tl.fromTo("#k{si}",{{x:-60,opacity:0}},{{x:0,opacity:1,duration:.4,ease:"expo.out",immediateRender:false}},{s + .1:.3f});')
        # giant number rolls: new number slides up from below, old one leaves upward
        js.append(f'tl.fromTo("#n{si}",{{yPercent:60,opacity:0}},{{yPercent:0,opacity:1,duration:.6,ease:"expo.out",immediateRender:false}},{s + .05:.3f});')
        if not last: js.append(f'tl.to("#n{si}",{{yPercent:-60,opacity:0,duration:.4,ease:"power2.in"}},{s + d - .4:.3f});')
        catw = int(width(sc['cat'], 36, 0.08) + 40)
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="big" id="n{si}">{si + 1:02d}</div>'
                 f'<div class="kick" id="k{si}"><span class="cat" style="width:{catw}px">{html.escape(sc["cat"])}</span>'
                 f'<span class="cnt">{si + 1:02d}<em> / {N:02d}</em></span></div>'
                 f'<div class="deck">{cards}</div>{bh}</div>\n')
        start += d
    c0, d0, _ = crawl(t1 + t2, 26, 0.06, 230, total, 'dt')   # thin fast ticker under the header
    c1, d1, _ = crawl(t1, 36, 0.03, 160, total, 'dy')
    c2, d2, w2 = crawl(t2, 30, 0.04, 110, total, 'dn')
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{JS}', '\n'.join(js))
            .replace('{TITLE}', html.escape(title)).replace('{DATE}', html.escape(date))
            .replace('{C0}', c0).replace('{D0}', str(d0)).replace('{C1}', c1).replace('{D1}', str(d1))
            .replace('{C2}', c2).replace('{D2}', str(d2)).replace('{W2}', str(w2 - 1080))
            .replace('{TW}', str(int(width(title, 40, 0.04) + 60))).replace('{BCSS}', bcss))
    return total, page


HATCH = ''.join(f'<i style="left:{x}px"></i>' for x in range(-1100, 1100, 26))

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:''' + NAVY + ''';font-family:"Oswald",sans-serif}
#bg{position:absolute;inset:0;background:radial-gradient(circle at 75% 55%,#163a8f 0%,''' + NAVY + ''' 55%,''' + DEEP + ''' 100%);overflow:hidden}
#hatch{position:absolute;left:0;top:0;width:2200px;height:1080px;transform:skewX(-35deg)}
#hatch i{position:absolute;top:0;width:2px;height:1080px;background:rgba(255,255,255,.035)}
#hdr{position:absolute;left:0;top:36px;width:1080px;height:76px;background:''' + YEL + ''';transform-origin:left center}
#ttl{position:absolute;left:0;top:0;height:76px;width:{TW}px;background:''' + DEEP + ''';color:''' + YEL + ''';font-weight:700;font-size:40px;line-height:76px;
 letter-spacing:.04em;text-align:center;white-space:nowrap}
#ttl:after{content:"";position:absolute;right:-30px;top:0;border-left:30px solid ''' + DEEP + ''';border-bottom:76px solid transparent}
#date{position:absolute;right:56px;top:0;line-height:76px;font-size:30px;font-weight:700;color:''' + DEEP + ''';letter-spacing:.06em;white-space:nowrap}
#t0{position:absolute;left:0;top:112px;width:1080px;height:44px;background:''' + DEEP + ''';overflow:hidden;border-bottom:2px solid rgba(255,210,31,.5)}
.cr{position:absolute;left:0;top:0;white-space:nowrap;font-weight:700}
#c0{line-height:44px;font-size:26px;color:#cfd8f2;letter-spacing:.06em}
#c0 span{padding:0 24px}
.dt{display:inline-block;width:8px;height:8px;background:''' + YEL + ''';vertical-align:5px}
#t1{position:absolute;left:0;top:878px;width:1080px;height:80px;background:''' + YEL + ''';overflow:hidden}
#c1{line-height:80px;font-size:36px;color:''' + DEEP + ''';letter-spacing:.03em}
#c1 span{padding:0 24px}
.dy{display:inline-block;width:16px;height:16px;background:''' + DEEP + ''';transform:rotate(45deg);vertical-align:6px}
#t2{position:absolute;left:0;top:958px;width:1080px;height:64px;background:''' + DEEP + ''';overflow:hidden;border-top:3px solid ''' + NAVY + '''}
#c2{line-height:61px;font-size:30px;color:#fff;letter-spacing:.04em}
#c2 span{padding:0 24px}
.dn{display:inline-block;width:12px;height:12px;border-radius:50%;background:''' + YEL + ''';vertical-align:5px}
#foot{position:absolute;left:0;top:1022px;width:1080px;height:58px;background:''' + DEEP + '''}
#prog{position:absolute;left:0;top:1062px;width:1080px;height:8px;background:''' + YEL + ''';transform-origin:left center}
#scan{position:absolute;left:0;top:190px;width:10px;height:680px;background:''' + YEL + ''';box-shadow:0 0 30px 8px rgba(255,210,31,.55);opacity:0;z-index:4}
.scene{position:absolute;inset:0}
.big{position:absolute;right:30px;top:300px;font-weight:700;font-size:560px;line-height:560px;color:transparent;-webkit-text-stroke:4px rgba(255,210,31,.28);
 letter-spacing:-.02em;white-space:nowrap}
.kick{position:absolute;left:''' + str(LEFT) + '''px;top:200px;height:64px;display:flex;align-items:center;gap:22px}
.cat{display:block;height:64px;line-height:64px;background:''' + YEL + ''';color:''' + DEEP + ''';font-weight:700;font-size:36px;letter-spacing:.08em;text-align:center;white-space:nowrap}
.cnt{color:#fff;font-weight:700;font-size:38px;letter-spacing:.04em}
.cnt em{font-style:normal;color:rgba(255,255,255,.45)}
.deck{position:absolute;inset:0;perspective:1400px}
.card{position:absolute;left:''' + str(LEFT) + '''px;background:''' + CARD + ''';padding:0 ''' + str(PAD) + '''px;transform-origin:50% 0%;opacity:0;
 box-shadow:0 14px 28px rgba(0,0,0,.35);border-left:8px solid ''' + YEL + ''';overflow:hidden}
.lip{position:absolute;left:0;top:50%;width:100%;height:2px;background:rgba(0,0,0,.28)}
.ln{font-weight:700;white-space:nowrap;letter-spacing:.01em;position:relative;top:-.02em}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0"><div id="hatch">''' + HATCH + '''</div></div>
{BODY}<div id="chrome" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="2">
 <div id="hdr"><div id="ttl">{TITLE}</div><div id="date">{DATE}</div></div>
 <div id="t0"><div class="cr" id="c0">{C0}</div></div>
 <div id="scan"></div>
 <div id="t1"><div class="cr" id="c1">{C1}</div></div>
 <div id="t2"><div class="cr" id="c2">{C2}</div></div>
 <div id="foot"></div><div id="prog"></div>
</div>
</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo("#hatch",{x:0},{x:-260,duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#hdr",{scaleX:0},{scaleX:1,duration:.5,ease:"expo.out",immediateRender:false},0);
tl.fromTo("#ttl",{x:-420},{x:0,duration:.5,ease:"expo.out",immediateRender:false},.15);
tl.fromTo("#t0",{scaleY:0},{scaleY:1,duration:.3,ease:"power2.out",immediateRender:false},.2);
tl.fromTo("#t1",{x:-1080},{x:0,duration:.5,ease:"expo.out",immediateRender:false},.05);
tl.fromTo("#t2",{x:1080},{x:0,duration:.5,ease:"expo.out",immediateRender:false},.12);
tl.fromTo("#c0",{x:0},{x:-{D0},duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#c1",{x:0},{x:-{D1},duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#c2",{x:-{W2}},{x:-{W2}+{D2},duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#prog",{scaleX:0},{scaleX:1,duration:{TOTAL},ease:"none",immediateRender:false},0);
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 70 Ticker Berita Laju from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm70.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
