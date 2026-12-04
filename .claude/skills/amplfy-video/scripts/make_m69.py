#!/usr/bin/env python3
"""Style 69: Breaking News Merah. Silent 1:1 (1080x1080) news-style motion graphic, no footage.
Look: an original, unbranded newsroom look (no real station names, logos or graphics). Deep navy-black studio
backdrop with a red glow, a slowly turning wireframe globe and scan lines; a red slanted BREAKING bar with an
optional white dateline box; the headline stacked on white strips in condensed caps (Roboto Condensed Bold);
a blinking LANGSUNG bug, scene progress pips, and a ticker crawling along the bottom.
Motion: a white flash sweeps in and the red bar slams in from the left, headline strips wipe open one by one
with their text sliding in, a light glint runs across the red bar, the ticker crawls the whole time, and a
red-and-navy diagonal stinger wipes the frame between scenes.
Use for: viral news, important updates, "breaking" style announcements.

Usage: python3 scripts/make_m69.py --content content.json [--out engine/m69.html]
Then: python3 scripts/make_offline.py engine/m69.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m69.html --start 0 --end <total> -o ../results/motion/69_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"ticker": [...], "scenes": [ scene, ... ]} or a bare list of scenes.
Top level (all optional):
  ticker        list of short news items crawling along the bottom   default: the first line of every scene
  ticker_label  red label at the left of the ticker                  default "TERKINI"
  live_label    text of the blinking live bug, top left              default "LANGSUNG"
Each scene:
  lines    1-6 headline lines (shown in CAPITALS). A line is a string, or an object:      required
             text             the words                                                  required
             color            navy | red | black | blue | green | orange | purple | grey | "#rrggbb"   default navy
             highlight        a word/phrase inside text shown white on a red block        optional
             highlight_color  colour of that block                                        default red
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  tag      text on the red bar                         optional; default "BREAKING NEWS"
  place    small dateline box next to the red bar, e.g. "KUALA LUMPUR" or "HARI INI"     optional
  broll    an animated cutaway in the newsroom look (black tiles, red edges, white condensed labels) in the open
           area above the red bar; the headline shrinks to a compact strip stack at the bottom; adds 2.4 s to the
           default length. No other field shares that area, so any scene may carry one. Same shape as style 14:
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                2-5
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                    clock globe cart phone idea  (details: scripts/broll_lib.py)
Example:
  {"ticker":["Harga minyak dunia naik 3%","Ringgit dibuka lemah"],
   "scenes":[
    {"tag":"BREAKING NEWS","place":"KUALA LUMPUR","lines":["Harga petrol",{"text":"naik lagi","highlight":"naik"}]},
    {"tag":"PUNCA","lines":["Minyak mentah","80 USD setong"]},
    {"tag":"KESAN","lines":["Siapa terkesan"],"broll":{"type":"icons","items":[{"icon":"cart","label":"Peniaga"},{"icon":"people","label":"Rakyat"}]}}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (about 45 characters per line at most). Short punchy lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

# Roboto Condensed 700 advance widths at 100px (measured in Chromium)
W = json.loads(r'''{" ":23,"!":26.1,"\"":32.1,"#":52.8,"$":50.5,"%":63.8,"&":57.9,"'":16.2,"(":32.3,")":32.4,"*":45.4,"+":47.6,",":24.5,"-":36.1,".":29.1,"/":33.2,"0":50.5,"1":50.5,"2":50.5,"3":50.5,"4":50.5,"5":50.5,"6":50.5,"7":50.5,"8":50.5,"9":50.5,":":27.3,";":25.3,"<":44.7,"=":50.3,">":45.4,"?":44.7,"@":76.6,"A":59.7,"B":56.1,"C":57,"D":56.5,"E":49.1,"F":47.6,"G":58.5,"H":61.4,"I":27,"J":49,"K":55.3,"L":47.9,"M":75.8,"N":61.2,"O":60.4,"P":56.8,"Q":60.4,"R":55.3,"S":54,"T":54.2,"U":57.1,"V":57.8,"W":75,"X":56,"Y":54.2,"Z":53,"[":26.4,"\\":38.1,"]":26.4,"^":39.1,"_":40,"`":33.1,"a":47.1,"b":49.5,"c":46,"d":49.6,"e":47.9,"f":32.8,"g":50.3,"h":49.2,"i":25.2,"j":24.5,"k":47.8,"l":25.2,"m":74.2,"n":49.2,"o":49.8,"p":49.5,"q":49.7,"r":33.1,"s":45.4,"t":30.7,"u":49.2,"v":44.9,"w":63.3,"x":45.2,"y":44.5,"z":45.2,"{":29.8,"|":25.3,"}":29.8,"~":55.8,"…":66.1,"é":47.9,"è":47.9,"à":47.1,"â":47.1,"ê":47.9,"î":26.2,"ô":49.8,"û":49.2,"ç":45.9,"ñ":49.3,"ü":49.2,"ö":49.8,"ä":47.1,"É":49.1,"È":49.1,"À":59.7,"’":22.5,"‘":22.9,"“":38.6,"”":38.9,"–":54.8,"—":66.1,"•":36}''')
RED, NAVY = '#d7001d', '#0b1838'
COLORS = {'navy': NAVY, 'red': RED, 'black': '#111111', 'blue': '#1747c9', 'green': '#0d7a43', 'orange': '#e05a00',
          'purple': '#5b21b6', 'grey': '#5d6577', 'gray': '#5d6577', 'yellow': '#b88a00', 'pink': '#c2185b'}
BASE = {1: 128, 2: 108, 3: 90, 4: 76, 5: 64, 6: 56}
LEFT, MAXW, MINPX = 60, 960, 36   # strips start at LEFT; text width = strip width - padding
PAD = 26                          # horizontal padding inside a strip
BOTTOM, TOPLIM = 918, 300         # headline block sits on BOTTOM, never above TOPLIM (+ tag bar)
BBASE, BROOM, BTOP = {1: 72, 2: 62, 3: 54, 4: 48, 5: 44, 6: 40}, 300, 130   # b-roll scenes: compact headline, cutaway from BTOP


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): black tiles with red edges, white condensed caps, red accents, sharp corners
THEME = dict(font='"Roboto Condensed",sans-serif', ink='#ffffff', accent=RED, accent2='#ff5a6a', warm='#ff7a1a', gold='#ffc400',
             ok='#3fd17a', card='#111111', card_line=RED, line='#3a3f50', muted='#ffffff', paper='#0b1838', paper_dot='#24345f',
             paper_line=RED, wave='#3a5094', shadow='0 10px 30px rgba(215,0,29,.35)', drop='drop-shadow(0 6px 8px rgba(0,0,0,.5))',
             radius=.04, label_weight=700, year_weight=700, tracking='.04em', ease_in='expo.out', measure=lambda t, px, wt: width(t, px))


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #d7001d")


def width(text, px, ls=0.0):
    return sum(W.get(c, 60) for c in text) * px / 100 * 1.02 + ls * px * len(text)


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
            items.append({'text': text, 'color': color(ln.get('color'), lw) or NAVY, 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or RED})
        tag = cut(short(sc.get('tag'), 30, w, 'tag').upper() or 'BREAKING NEWS', 50, 560, 0.04)
        place = cut(short(sc.get('place'), 30, w, 'place').upper(), 30, 330, 0.08)
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'tag': tag, 'place': place, 'broll': broll})
    tick = top.get('ticker')
    if tick is not None:
        if isinstance(tick, str): tick = [tick]
        if not isinstance(tick, list) or not tick: die('ticker: must be a list of short news items')
        tick = [short(t, 90, f'ticker item {k}', 'ticker item') for k, t in enumerate(tick, 1)]
        tick = [t for t in tick if t]
    if not tick: tick = [s['lines'][0]['text'] for s in out]
    tlabel = cut(short(top.get('ticker_label'), 14, 'ticker_label', 'ticker_label').upper() or 'TERKINI', 34, 200, 0.06)
    live = cut(short(top.get('live_label'), 12, 'live_label', 'live_label').upper() or 'LANGSUNG', 28, 200, 0.1)
    return out, tick, tlabel, live


def plan(sc):
    n = len(sc['lines'])
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], (BBASE if sc['broll'] else BASE)[n], MAXW - 2 * PAD)
        if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
    room = BROOM if sc['broll'] else BOTTOM - TOPLIM
    tot = sum(l['px'] * 1.16 + 10 for l in sc['lines'])
    if tot > room:
        k = room / tot
        for l in sc['lines']: l['px'] = max(30, int(l['px'] * k))
    t = 0.75
    for l in sc['lines']:
        l['at'] = t
        t += min(0.55, max(0.2, 0.018 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + 0.8 + max(1.6, chars / 13) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(3, auto)), 1)
    last = sc['lines'][-1]['at']
    if last > d - 1.2:
        k = max(0.2, d - 1.2) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
    sc['dur'] = d


def line_html(l):
    t = l['text']
    if not l['hl']: return html.escape(t)
    i = t.index(l['hl']); j = i + len(l['hl'])
    return (f'{html.escape(t[:i])}<span class="hl" style="background:{l["hlc"]}">{html.escape(t[i:j])}</span>'
            f'{html.escape(t[j:])}')


def globe():
    cx, cy, r = 790, 330, 330
    g = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gg)" stroke="rgba(255,255,255,.16)" stroke-width="2"/>']
    for lat in (-60, -40, -20, 0, 20, 40, 60):
        y = cy + r * math.sin(math.radians(lat)); rx = r * math.cos(math.radians(lat))
        g.append(f'<ellipse cx="{cx}" cy="{y:.1f}" rx="{rx:.1f}" ry="{rx * .12:.1f}" fill="none" stroke="rgba(255,255,255,.10)" stroke-width="1.6"/>')
    mer = ''.join(f'<ellipse class="mer" cx="{cx}" cy="{cy}" rx="{r * abs(math.cos(math.radians(a))):.1f}" ry="{r}" fill="none" '
                  f'stroke="rgba(255,255,255,.10)" stroke-width="1.6"/>' for a in (0, 30, 60, 90, 120, 150))
    seed, dots = 69, []
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        return seed / 0x7fffffff
    for _ in range(140):
        a, rr = rnd() * 6.2832, math.sqrt(rnd()) * (r - 14)
        dots.append(f'<circle cx="{cx + rr * math.cos(a):.0f}" cy="{cy + rr * math.sin(a):.0f}" r="{1.5 + rnd() * 2.5:.1f}" fill="rgba(255,90,100,{.18 + rnd() * .35:.2f})"/>')
    return ('<svg id="globe" width="1080" height="1080" viewBox="0 0 1080 1080"><defs><radialGradient id="gg" cx=".4" cy=".35" r=".7">'
            '<stop offset="0" stop-color="rgba(60,90,170,.35)"/><stop offset="1" stop-color="rgba(10,20,50,.05)"/></radialGradient></defs>'
            + ''.join(g) + f'<g id="mers" style="transform-origin:{cx}px {cy}px">{mer}</g><g id="dots" style="transform-origin:{cx}px {cy}px">' + ''.join(dots) + '</g></svg>')


def build(scenes, tick, tlabel, live):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, N, bcss = '', [], 0.0, len(scenes), ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        strips, y = '', BOTTOM
        rows = []
        for li, l in reversed(list(enumerate(sc['lines']))):
            h = int(l['px'] * 1.16)
            y -= h
            rows.append((li, l, y, h))
            y -= 10
        top = y + 10
        for li, l, yy, h in sorted(rows):
            wid = int(min(MAXW, width(l['text'], l['px']) + 2 * PAD + (16 if l['hl'] else 0)))
            idx = f'l{si}_{li}'
            strips += (f'<div class="strip" id="{idx}" style="top:{yy}px;height:{h}px;width:{wid}px">'
                       f'<div class="ln" id="{idx}t" style="font-size:{l["px"]}px;line-height:{h}px;color:{l["color"]}">{line_html(l)}</div></div>')
            js.append(f'tl.fromTo("#{idx}",{{scaleX:0}},{{scaleX:1,duration:.45,ease:"expo.out",immediateRender:false}},{s + l["at"]:.3f});'
                      f'tl.fromTo("#{idx}t",{{x:-140,opacity:0}},{{x:0,opacity:1,duration:.55,ease:"expo.out",immediateRender:false}},{s + l["at"] + .1:.3f});')
        ty = top - 92
        tagw = int(width(sc['tag'], 50, 0.04) + 70)
        place = ''
        if sc['place']:
            pw = int(width(sc['place'], 30, 0.08) + 44)
            place = f'<div class="place" id="p{si}" style="top:{ty + 14}px;left:{LEFT + tagw + 14}px;width:{pw}px">{html.escape(sc["place"])}</div>'
            js.append(f'tl.fromTo("#p{si}",{{opacity:0,x:-30}},{{opacity:1,x:0,duration:.4,ease:"power3.out",immediateRender:false}},{s + .55:.3f});')
        js.append(f'tl.fromTo("#f{si}",{{scaleX:0,opacity:1}},{{scaleX:1,duration:.25,ease:"power2.out",immediateRender:false}},{s + .02:.3f});'
                  f'tl.to("#f{si}",{{opacity:0,duration:.3}},{s + .27:.3f});'
                  f'tl.fromTo("#g{si}",{{x:-760}},{{x:0,duration:.5,ease:"expo.out",immediateRender:false}},{s + .15:.3f});'
                  f'tl.fromTo("#gs{si}",{{x:-160}},{{x:{tagw + 60},duration:.7,ease:"power2.inOut",immediateRender:false}},{s + 1.3:.3f});')
        bh = ''
        if sc['broll']:   # cutaway in the open area between the top bugs and the red bar
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (LEFT, BTOP, MAXW, ty - 24 - BTOP))
            js.append(bjs)
        if si == N - 1:  # final scene: hold, then everything settles with a small push-in
            js.append(f'tl.to("#s{si} .hb",{{scale:1.03,duration:{max(1, d - 1):.2f},ease:"none",transformOrigin:"0% 100%"}},{s + 1:.3f});')
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1"><div class="hb">'
                 f'<i class="flash" id="f{si}" style="top:{ty - 6}px"></i>'
                 f'<div class="tag" id="g{si}" style="top:{ty}px;width:{tagw}px"><span>{html.escape(sc["tag"])}</span><i class="shine" id="gs{si}"></i></div>'
                 f'{place}{strips}{bh}</div></div>\n')
        # stinger at every scene change, centred on the cut
        if si > 0:
            js.append(f'tl.fromTo("#stA",{{x:-1900,skewX:-18}},{{x:1900,skewX:-18,duration:.8,ease:"power2.inOut",immediateRender:false}},{s - .4:.3f});'
                      f'tl.fromTo("#stB",{{x:-1900,skewX:-18}},{{x:1900,skewX:-18,duration:.8,ease:"power2.inOut",immediateRender:false}},{s - .32:.3f});')
        # progress pips
        js.append(f'tl.fromTo("#pp{si} i",{{scaleX:0}},{{scaleX:1,duration:{d:.2f},ease:"none",immediateRender:false}},{s:.3f});')
        start += d

    # ticker: repeat items until the crawl never runs out
    sep = '<b class="sq"></b>'
    unit = sep.join(f'<span>{html.escape(t.upper())}</span>' for t in tick) + sep
    unit_w = sum(width(t.upper(), 34, 0.02) + 70 for t in tick)
    speed = 150
    reps = max(2, math.ceil((900 + speed * total) / max(1, unit_w)) + 1)
    crawl = unit * reps
    pips = ''.join(f'<div class="pip" id="pp{k}"><i></i></div>' for k in range(N))
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{JS}', '\n'.join(js))
            .replace('{GLOBE}', globe()).replace('{CRAWL}', crawl).replace('{DIST}', str(int(speed * total)))
            .replace('{TLABEL}', html.escape(tlabel)).replace('{LIVE}', html.escape(live)).replace('{PIPS}', pips)
            .replace('{TLW}', str(int(width(tlabel, 34, 0.06) + 64))).replace('{BCSS}', bcss))
    return total, page


SCAN = ''.join(f'<i style="top:{y}px"></i>' for y in range(0, 1080, 6))

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#070b16;font-family:"Roboto Condensed",sans-serif}
#bg{position:absolute;inset:0;background:radial-gradient(circle at 18% 78%,rgba(215,0,29,.42),rgba(215,0,29,0) 55%),
 radial-gradient(circle at 80% 25%,rgba(40,80,190,.35),rgba(0,0,0,0) 60%),linear-gradient(160deg,#0d1630,#060912 70%)}
#globe{position:absolute;left:0;top:0}
#scan i{position:absolute;left:0;width:1080px;height:2px;background:rgba(255,255,255,.025)}
.streak{position:absolute;top:-200px;width:70px;height:1500px;transform:rotate(24deg);background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.07),rgba(255,255,255,0))}
.scene{position:absolute;inset:0}
.hb{position:absolute;inset:0}
.tag{position:absolute;left:''' + str(LEFT) + '''px;height:76px;background:''' + RED + ''';transform:skewX(-12deg);overflow:hidden;
 box-shadow:0 8px 30px rgba(215,0,29,.45)}
.tag span{display:block;transform:skewX(12deg);color:#fff;font-weight:700;font-size:50px;line-height:76px;letter-spacing:.04em;padding-left:34px;white-space:nowrap}
.shine{position:absolute;top:0;left:0;width:90px;height:76px;background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.55),rgba(255,255,255,0))}
.flash{position:absolute;left:0;width:1080px;height:88px;background:#fff;transform-origin:left center;opacity:0}
.place{position:absolute;height:48px;background:#fff;color:''' + NAVY + ''';font-weight:700;font-size:30px;line-height:48px;letter-spacing:.08em;
 text-align:center;white-space:nowrap;border-left:8px solid ''' + NAVY + '''}
.strip{position:absolute;left:''' + str(LEFT) + '''px;background:#fff;overflow:hidden;transform-origin:left center;box-shadow:0 10px 30px rgba(0,0,0,.35);
 padding:0 ''' + str(PAD) + '''px}
.ln{font-weight:700;white-space:nowrap;letter-spacing:0}
.hl{color:#fff;padding:0 8px;margin:0 -2px}
#top{position:absolute;inset:0;z-index:20}
#live{position:absolute;left:60px;top:56px;height:52px;display:flex;align-items:center;background:rgba(0,0,0,.45);border:2px solid rgba(255,255,255,.18)}
#live b{display:block;width:20px;height:20px;border-radius:50%;background:''' + RED + ''';margin:0 14px 0 16px;box-shadow:0 0 14px #ff2a3f}
#live span{color:#fff;font-weight:700;font-size:28px;letter-spacing:.1em;padding-right:18px;line-height:48px}
#pips{position:absolute;right:60px;top:74px;display:flex;gap:10px}
.pip{width:46px;height:8px;background:rgba(255,255,255,.2);overflow:hidden}
.pip i{display:block;width:100%;height:100%;background:#fff;transform-origin:left center;transform:scaleX(0)}
#tick{position:absolute;left:0;top:972px;width:1080px;height:72px;background:#fff;overflow:hidden;border-top:5px solid ''' + RED + '''}
#crawl{position:absolute;left:{TLW}px;top:0;white-space:nowrap;line-height:67px;font-weight:700;font-size:34px;color:''' + NAVY + ''';letter-spacing:.02em}
#crawl span{padding:0 26px}
.sq{display:inline-block;width:14px;height:14px;background:''' + RED + ''';vertical-align:4px}
#tl{position:absolute;left:0;top:0;width:{TLW}px;height:67px;background:''' + NAVY + ''';color:#fff;font-weight:700;font-size:34px;line-height:67px;
 letter-spacing:.06em;text-align:center;box-shadow:12px 0 18px rgba(0,0,0,.25)}
#under{position:absolute;left:0;top:1044px;width:1080px;height:36px;background:''' + NAVY + '''}
.sting{position:absolute;left:-310px;top:0;width:1700px;height:1080px;transform:skewX(-18deg);z-index:15}
#stA{background:''' + RED + '''}
#stB{background:''' + NAVY + ''';border-left:24px solid #fff;width:1500px}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">{GLOBE}<div id="scan">''' + SCAN + '''</div>
<i class="streak" id="sk1" style="left:-300px"></i><i class="streak" id="sk2" style="left:-500px;width:30px"></i></div>
{BODY}<div id="stw" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="2"><div class="sting" id="stA" style="transform:translateX(-1900px) skewX(-18deg)"></div><div class="sting" id="stB" style="transform:translateX(-1900px) skewX(-18deg)"></div></div>
<div id="top" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="3">
 <div id="live"><b id="dot"></b><span>{LIVE}</span></div><div id="pips">{PIPS}</div>
 <div id="tick"><div id="crawl">{CRAWL}</div><div id="tl">{TLABEL}</div></div><div id="under"></div>
</div>
</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo("#mers",{rotation:0},{rotation:24,duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#dots",{rotation:0,scale:1},{rotation:-10,scale:1.04,duration:{TOTAL},ease:"none",immediateRender:false},0);
tl.fromTo("#sk1",{x:0},{x:1900,duration:5,ease:"none",repeat:Math.ceil({TOTAL}/5),immediateRender:false},0);
tl.fromTo("#sk2",{x:0},{x:2100,duration:7,ease:"none",repeat:Math.ceil({TOTAL}/7),immediateRender:false},1);
tl.fromTo("#dot",{opacity:1},{opacity:.15,duration:.5,ease:"steps(1)",yoyo:true,repeat:Math.ceil({TOTAL}/.5),immediateRender:false},0);
tl.fromTo("#tick",{y:120},{y:0,duration:.5,ease:"expo.out",immediateRender:false},0);
tl.fromTo("#under",{y:60},{y:0,duration:.5,ease:"expo.out",immediateRender:false},0);
tl.fromTo("#live",{x:-260},{x:0,duration:.5,ease:"expo.out",immediateRender:false},.1);
tl.fromTo("#crawl",{x:0},{x:-{DIST},duration:{TOTAL},ease:"none",immediateRender:false},0);
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 69 Breaking News Merah from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm69.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
