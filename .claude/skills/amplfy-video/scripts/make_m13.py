#!/usr/bin/env python3
"""Style 13 "Clay Pastel Card": footage-free 1:1 (1080x1080) silent motion graphic.
Look: soft pastel backgrounds that change colour per scene, puffy clay blobs, and one squishy clay card per scene
(rounded, inner highlight + inner shade + soft drop shadow). Nunito ExtraBold text in a dark plum ink with
candy-coloured accents; highlights sit on little clay pills; an optional clay ball with a chunky icon sits on the
card's top edge and an optional clay tag ("Tip 1") on its corner. A clay progress bar fills along the bottom.
Motion: soft bounces everywhere: the card drops in and squashes on landing, lines pop in with a squash-and-stretch,
the icon ball keeps bouncing gently, the card squashes and hops away at the end of the scene.

Usage: python3 scripts/make_m13.py --content content.json [--out engine/m13.html]
Then:  python3 scripts/make_offline.py engine/m13.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m13.html --start 0 --end <total> -o ../results/motion/13_x.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (required); normal sentence case, about 2-5 words / max ~30 characters each
  seconds  2-15 (optional; default from the amount of text, reading speed)
  icon     clay ball with an icon on top of the card (optional):
           bulb, heart, star, check, clock, money, fuel, leaf, home, chat, alert, gift
  tag      short clay tag on the card's corner, e.g. "Tip 1" (optional; max ~12 characters, longer is cut)
  broll    an animated clay cutaway inside the card (puffy clay tiles, candy colours, squishy bounces); the lines
           become a compact title above it. First element ~0.35 s in, the rest land by ~72% of the scene. (optional)
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
A line is a string (plum ink) or an object:
  text             the words                                                                     required
  color            ink | coral | teal | purple | blue | orange | pink | green | "#rrggbb"            default ink
  highlight        a word/phrase inside text placed on a clay pill                               optional
  highlight_color  pill colour: peach | mint | lavender | butter | sky | rose | "#rrggbb"          default butter
Example:
  {"scenes":[
    {"lines":["Tip pagi ini:",{"text":"minum air dulu","color":"teal"}],"icon":"bulb","tag":"Tip 1"},
    {"lines":[{"text":"Badan segar, otak cergas","highlight":"segar","highlight_color":"mint"}],"seconds":4}]}
Rules: any total length (no limit). Font size shrinks with line length and line count so text always fits the card;
below the minimum size a line is cut with "…".
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

INKS = {'ink': '#3d3350', 'coral': '#f0685a', 'teal': '#1fa58c', 'purple': '#7d5ce6', 'blue': '#3d8ee6',
        'orange': '#f08a2c', 'pink': '#e45c9c', 'green': '#4aa548', 'white': '#ffffff'}
PILLS = {'peach': '#ffc8b4', 'mint': '#bdf0da', 'lavender': '#d9d0ff', 'butter': '#ffe9a0', 'sky': '#c4e2ff',
         'rose': '#ffc4dc'}
BGS = [('#ffe1d3', '#f3b79c'), ('#d6f2e4', '#9fd7bd'), ('#e3defd', '#b6aaf0'), ('#fff1c4', '#ecd07a'), ('#d7eaff', '#a2c8f0')]
# Nunito 800 advance widths, 1/100 em, ASCII 32..126 then "…" (measured in Chromium)
W = [28,26,48,60,60,95,75,26,38,38,45,60,26,44,26,33,60,60,60,60,60,60,60,60,60,60,26,26,60,60,60,47,95,75,69,68,77,61,57,74,78,30,37,69,57,88,75,80,66,80,70,64,63,74,73,112,68,63,61,38,33,38,60,50,39,56,61,48,61,55,38,61,60,27,27,56,33,89,60,59,61,61,41,49,40,59,53,86,56,53,48,41,30,41,60,78]
AUTO = {1: 118, 2: 100, 3: 86, 4: 72, 5: 62, 6: 56}
MIN_PX, TEXT_W, PAD = 34, 700, 70
TAUTO, BW, BH = {1: 68, 2: 54, 3: 44, 4: 38, 5: 32, 6: 28}, 720, 480   # compact title + b-roll box inside the card
ICONS = {  # chunky filled icons, 60x60, drawn white
    'bulb': '<path d="M30 4 C16 4 9 15 11 26 C13 34 20 37 21 45 H39 C40 37 47 34 49 26 C51 15 44 4 30 4Z"/><rect x="21" y="48" width="18" height="8" rx="4"/>',
    'heart': '<path d="M30 54 C10 40 3 30 6 19 C9 8 23 6 30 17 C37 6 51 8 54 19 C57 30 50 40 30 54Z"/>',
    'star': '<path d="M30 3 L38 21 L57 22 L42 35 L47 54 L30 43 L13 54 L18 35 L3 22 L22 21Z" stroke="#fff" stroke-width="4" stroke-linejoin="round"/>',
    'check': '<path d="M8 32 L23 47 L52 16" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>',
    'clock': '<circle cx="30" cy="30" r="25"/><path d="M30 15 V31 L40 37" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round"/>',
    'money': '<rect x="3" y="14" width="54" height="32" rx="8"/><circle cx="30" cy="30" r="8" fill="currentColor"/>',
    'fuel': '<rect x="8" y="6" width="30" height="50" rx="7"/><rect x="14" y="13" width="18" height="12" rx="3" fill="currentColor"/><path d="M38 18 L50 26 V44 C50 50 56 50 56 44 V22" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/>',
    'leaf': '<path d="M6 54 C4 24 22 6 56 4 C56 36 38 54 10 52Z"/><path d="M8 52 L36 24" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>',
    'home': '<path d="M30 5 L56 28 H49 V54 H11 V28 H4Z"/><rect x="24" y="36" width="12" height="18" rx="3" fill="currentColor"/>',
    'chat': '<path d="M8 8 H52 C55 8 57 10 57 13 V38 C57 41 55 43 52 43 H24 L12 54 V43 H8 C5 43 3 41 3 38 V13 C3 10 5 8 8 8Z"/>',
    'alert': '<path d="M30 4 L57 52 H3Z" stroke="#fff" stroke-width="5" stroke-linejoin="round"/><rect x="27" y="20" width="6" height="18" rx="3" fill="currentColor"/><circle cx="30" cy="45" r="3.5" fill="currentColor"/>',
    'gift': '<rect x="5" y="20" width="50" height="14" rx="4"/><rect x="9" y="34" width="42" height="22" rx="4"/><rect x="27" y="20" width="6" height="36" fill="currentColor"/><path d="M30 20 C22 6 10 10 14 18 Z M30 20 C38 6 50 10 46 18Z"/>',
}
BALL = ['#ff8f7e', '#4cc7a8', '#9b82f2', '#ffb347', '#5aa8f2']


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): puffy clay tiles (inner highlight + shade), candy colours, elastic squash
THEME = dict(font='"Nunito",sans-serif', ink='#3d3350', accent='#f0685a', accent2='#9b82f2', warm='#ffb347', gold='#ffd36b',
             ok='#4cc7a8', card='#fffaf5', card_line='#f3e6dc', line='#efe2d8', muted='#c9b4a8', paper='#fff3ea',
             paper_dot='#f3dccd', paper_line='#f0ddd0', wave='#9fd7bd',
             shadow='inset 6px 8px 14px rgba(255,255,255,.9),inset -8px -10px 16px rgba(120,90,80,.14),0 14px 24px rgba(90,60,60,.18)',
             drop='drop-shadow(0 6px 6px rgba(90,60,60,.25))', radius=.3, stroke=1.4, ease_in='elastic.out(1,.45)',
             label_weight=800, year_weight=900, tracking='-.005em', measure=lambda t, px, wt: em(t) * px * (1.03 if wt >= 900 else 1))


def em(text):
    return sum((W[ord(c) - 32] if 32 <= ord(c) <= 126 else 64) for c in text) / 100


def pick(v, table, where, default):
    if v is None: return default
    v = str(v).strip().lower()
    if v in table: return table[v]
    if re.fullmatch(r'#[0-9a-f]{6}|#[0-9a-f]{3}', v):
        return '#' + ''.join(c * 2 for c in v[1:]) if len(v) == 4 else v
    die(f"{where}: color '{v}' must be one of {', '.join(table)} or a hex like #f0685a")


def shade(h, k):
    return '#' + ''.join(f'{min(255, int(int(h[i:i + 2], 16) * k)):02x}' for i in (1, 3, 5))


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
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w}: "icon" must be one of {", ".join(ICONS)}')
        tag = sc.get('tag')
        if tag is not None:
            if not isinstance(tag, (str, int, float)) or not str(tag).strip(): die(f'{w}: "tag" must be a short text like "Tip 1"')
            tag = ' '.join(str(tag).split())
            if len(tag) > 12: tag = tag[:11].rstrip() + '…'
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs "text" (a line is a string or {{"text": ...}})')
            text = ' '.join(str(ln['text']).split())
            hl = ln.get('highlight')
            if hl is not None:
                hl = ' '.join(str(hl).split())
                if not hl or hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" must be a word/phrase that appears in the text "{text}"')
            items.append({'text': text, 'c': pick(ln.get('color'), INKS, lw, INKS['ink']), 'hl': hl,
                          'hc': pick(ln.get('highlight_color'), PILLS, lw, PILLS['butter'])})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'icon': icon, 'tag': tag, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    top_room = 90 if sc['icon'] else 0          # the icon ball sits half over the card top
    max_text_h = 760 - 2 * PAD - top_room // 2
    apx = AUTO
    if sc['broll']: max_text_h, apx = max_text_h - BH - 20, TAUTO
    for l in sc['lines']:
        while em(l['text']) * MIN_PX > TEXT_W and len(l['text']) > 2:
            l['text'] = l['text'][:-2].rstrip() + '…'
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        extra = .5 if l['hl'] else 0             # pill padding, in em
        l['px'] = max(MIN_PX, min(apx[n], int(TEXT_W / max(em(l['text']) + extra, .5))))
    gap = 12
    tot = sum(l['px'] * 1.22 for l in sc['lines']) + gap * (n - 1)
    if tot > max_text_h:
        k = (max_text_h - gap * (n - 1)) / sum(l['px'] * 1.22 for l in sc['lines'])
        for l in sc['lines']: l['px'] = int(l['px'] * k)
        tot = sum(l['px'] * 1.22 for l in sc['lines']) + gap * (n - 1)
    sc['card_h'] = round(tot + 2 * PAD + top_room // 2 + (BH + 20 if sc['broll'] else 0))
    sc['btop'] = round(PAD + top_room // 2 + tot + 20)
    sc['card_y'] = round(530 - sc['card_h'] / 2 + top_room / 3)
    sc['gap'] = gap
    t = 0.85
    for l in sc['lines']:
        l['at'] = t; t += min(1.1, max(0.4, 0.035 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(sc['lines'][-1]['at'] + 1.8, 1.0 + chars / 14, 3.2) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    first, last = sc['lines'][0]['at'], sc['lines'][-1]['at']
    if last > d - 1.2:
        nf = min(first, max(.4, d - 1.6))
        k = max(0.0, d - 1.2 - nf) / max(last - first, .01)
        for l in sc['lines']: l['at'] = nf + (l['at'] - first) * k
    sc['dur'] = d


def clay(base, r=None):
    """box-shadow recipe that makes a flat shape look like soft clay."""
    return (f'background:{base};box-shadow:inset 6px 8px 14px rgba(255,255,255,.65),inset -8px -10px 16px {shade(base, .78)},'
            f'0 14px 24px {shade(base, .6)}55' + (f';border-radius:{r}' if r else ''))


def card_html(sc, si, bh=''):
    inner = ''
    pt = PAD + (45 if sc['icon'] else 0)
    for li, l in enumerate(sc['lines']):
        if l['hl']:
            i = l['text'].lower().index(l['hl'].lower())
            a, h, b = l['text'][:i], l['text'][i:i + len(l['hl'])], l['text'][i + len(l['hl']):]
            t = (f'{html.escape(a)}<span class="pill" style="{clay(l["hc"], ".5em")}">{html.escape(h)}</span>{html.escape(b)}')
        else:
            t = html.escape(l['text'])
        mb = sc['gap'] if li < len(sc['lines']) - 1 else 0
        inner += (f'<div class="ln" id="l{si}_{li}" style="font-size:{l["px"]}px;line-height:{round(l["px"] * 1.22)}px;'
                  f'margin-bottom:{mb}px;color:{l["c"]}">{t}</div>')
    out = (f'<div class="card" id="k{si}" style="top:{sc["card_y"]}px;height:{sc["card_h"]}px;padding-top:{pt}px">{inner}{bh}</div>')
    if sc['icon']:
        b = BALL[si % len(BALL)]
        out += (f'<div class="ball" id="i{si}" style="top:{sc["card_y"] - 70}px;{clay(b, "50%")};color:{b}">'
                f'<svg width="66" height="66" viewBox="0 0 60 60" fill="#fff">{ICONS[sc["icon"]]}</svg></div>')
    if sc['tag']:
        fs = min(36, int(200 / max(em(sc['tag']), 1)))
        out += (f'<div class="tag" id="t{si}" style="top:{sc["card_y"] - 26}px;font-size:{fs}px;{clay("#ff8f7e", "26px")}">'
                f'{html.escape(sc["tag"])}</div>')
    return out


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, bcss = '', [], ''
    start = 0.0
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        bg, deep = BGS[si % len(BGS)]
        bh = ''
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (PAD, sc['btop'], BW, BH))
            js.append(bjs)
        body += f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="2">{card_html(sc, si, bh)}</div>\n'
        js.append(f'tl.to("#bg",{{backgroundColor:"{bg}",duration:.5,ease:"sine.inOut"}},{max(0, s - .2):.2f});')
        js.append(f'tl.to(".blob",{{backgroundColor:"{deep}",duration:.5,ease:"sine.inOut"}},{max(0, s - .2):.2f});')
        # card: drop, squash on landing, settle
        js.append(f'tl.fromTo("#k{si}",{{y:-900,scaleX:.92,scaleY:1.1,opacity:1}},{{y:0,duration:.42,ease:"power2.in",immediateRender:false}},{s:.2f});')
        js.append(f'tl.to("#k{si}",{{scaleX:1.08,scaleY:.86,duration:.1,ease:"power1.out"}},{s + .42:.2f});')
        js.append(f'tl.to("#k{si}",{{scaleX:1,scaleY:1,duration:.7,ease:"elastic.out(1,.35)"}},{s + .52:.2f});')
        if sc['icon']:
            js.append(f'tl.fromTo("#i{si}",{{scale:0}},{{scale:1,duration:.55,ease:"back.out(2.6)",immediateRender:false}},{s + .55:.2f});')
            r = int((d - 1.7) / .55) - 1          # odd repeat count: the bounce ends back on the card before the exit
            r = r - 1 if r % 2 == 0 else r
            if r >= 1:
                js.append(f'tl.fromTo("#i{si}",{{y:0}},{{y:-18,duration:.55,repeat:{r},yoyo:true,ease:"sine.inOut",immediateRender:false}},{s + 1.1:.2f});')
        if sc['tag']:
            js.append(f'tl.fromTo("#t{si}",{{scale:0,rotation:-30}},{{scale:1,rotation:-6,duration:.5,ease:"back.out(2.4)",immediateRender:false}},{s + .7:.2f});')
        for li, l in enumerate(sc['lines']):
            at = s + l['at']
            js.append(f'tl.fromTo("#l{si}_{li}",{{opacity:0,scaleX:.5,scaleY:.3,y:24}},{{opacity:1,scaleX:1,scaleY:1,y:0,duration:.6,ease:"elastic.out(1,.45)",immediateRender:false}},{at:.2f});')
            if l['hl']:
                js.append(f'tl.fromTo("#l{si}_{li} .pill",{{scale:.4}},{{scale:1,duration:.8,ease:"elastic.out(1.1,.35)",immediateRender:false}},{at:.2f});')
        # exit: squash then hop away
        ex = [f'"#k{si}"'] + ([f'"#i{si}"'] if sc['icon'] else []) + ([f'"#t{si}"'] if sc['tag'] else [])
        js.append(f'tl.to([{",".join(ex)}],{{scaleY:.85,scaleX:1.06,duration:.12,ease:"power1.out"}},{s + d - .5:.2f});')
        js.append(f'tl.to([{",".join(ex)}],{{y:-60,scaleY:1.1,scaleX:.9,opacity:0,duration:.3,ease:"back.in(2)"}},{s + d - .36:.2f});')
        start += d
    for k, (dur, dy) in enumerate([(2.2, -26), (2.8, 22), (2.5, -18), (3.1, 24)]):
        js.append(f'tl.fromTo("#b{k}",{{y:0,scaleY:1}},{{y:{dy},scaleY:.94,duration:{dur},repeat:{int(total / dur)},yoyo:true,ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#bar i",{{width:44}},{{width:500,duration:{total},ease:"none",immediateRender:false}},0);')
    js.append('tl.fromTo("#bar",{y:90},{y:0,duration:.6,ease:"back.out(2)",immediateRender:false},.15);')
    blob = 'box-shadow:inset 14px 18px 30px rgba(255,255,255,.55),inset -18px -22px 36px rgba(0,0,0,.08),0 24px 40px rgba(0,0,0,.08)'
    deco = (f'<div class="blob" id="b0" style="left:-90px;top:-70px;width:300px;height:300px;{blob}"></div>'
            f'<div class="blob" id="b1" style="left:860px;top:780px;width:320px;height:320px;{blob}"></div>'
            f'<div class="blob" id="b2" style="left:900px;top:90px;width:120px;height:120px;{blob}"></div>'
            f'<div class="blob" id="b3" style="left:50px;top:850px;width:110px;height:110px;{blob}"></div>'
            '<div id="bar"><i></i></div>')
    bg0, deep0 = BGS[0]
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Nunito:wght@800;900&display=block" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:{bg0}}}
#bg{{position:absolute;inset:0;overflow:hidden;background-color:{bg0};background-image:radial-gradient(circle at 50% 42%,rgba(255,255,255,.55),rgba(255,255,255,0) 70%)}}
.blob{{position:absolute;border-radius:50%;background-color:{deep0}}}
.scene{{position:absolute;inset:0}}
.card{{position:absolute;left:110px;width:860px;padding:{PAD}px;border-radius:64px;text-align:center;opacity:0;transform-origin:50% 100%;
  background:#fffaf5;box-shadow:inset 10px 12px 22px rgba(255,255,255,1),inset -14px -18px 30px rgba(120,90,80,.13),0 34px 60px rgba(90,60,60,.22),0 8px 14px rgba(90,60,60,.08)}}
.ln{{opacity:0;font-family:"Nunito",sans-serif;font-weight:900;white-space:nowrap;letter-spacing:-.005em}}
.pill{{display:inline-block;padding:0 .25em;line-height:1.1;color:#3d3350}}
.ball{{position:absolute;left:470px;width:140px;height:140px;display:flex;align-items:center;justify-content:center;transform:scale(0)}}
.tag{{position:absolute;left:100px;padding:10px 26px;font-family:"Nunito",sans-serif;font-weight:900;color:#fff;white-space:nowrap;transform:scale(0) rotate(-6deg)}}
#bar{{position:absolute;left:280px;top:990px;width:520px;height:44px;border-radius:22px;background:rgba(255,255,255,.6);
  box-shadow:inset 4px 6px 10px rgba(120,90,80,.18),inset -3px -4px 8px rgba(255,255,255,.9)}}
#bar i{{position:absolute;left:10px;top:9px;height:26px;border-radius:13px;background:#ff8f7e;box-shadow:inset 3px 4px 6px rgba(255,255,255,.6),inset -3px -4px 6px rgba(180,70,60,.35)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{deco}</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 13 Clay Pastel Card motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm13.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
