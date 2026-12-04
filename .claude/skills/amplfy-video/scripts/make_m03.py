#!/usr/bin/env python3
"""Style 03: pastel fantasy. Lilac-to-pink sky with drifting clouds and twinkling stars, a cute original cat sitting
on a cloud at the bottom right (breathes, sways its tail, blinks, hops at every new scene, its eyes change with the
mood). Each scene has a big rounded title (Baloo 2) and up to five paper notes that pop in with a burst of sparkles.
Paw prints at the bottom left count the scenes. Made for friendly tips (e.g. selling tips on Threads).
1:1 1080x1080, silent, no footage.

Usage: python3 scripts/make_m03.py --content content.json [--out engine/m03.html]
Render from engine/: npx --yes hyperframes@0.9.56 render -c m03.html --start 0 --end <total> -o <out>.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 lines (required). Line 1 is the TITLE, lines 2-6 become paper notes under it.
  seconds  scene length, 2-15 (optional; default from the amount of text)
  mood     the cat's face for this scene: normal | happy | love | surprised | sleepy
           (optional; default normal; "sleepy" also floats a little "z")
  broll    an animated cutaway of soft paper tiles (plum, pink, lilac, bubbly pops); lines become a compact title:  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
A line is a string or an object:
  text             the words                                                      required
  color            white | purple | plum | pink | mint | yellow | blue | red | grey | "#rrggbb"
                   (default: title white, notes plum)
  highlight        a word/phrase inside text drawn in another colour             optional
  highlight_color  colour of highlight                                           default pink
Example:
  {"scenes": [
    {"mood": "surprised", "lines": [{"text": "Post tak laku?", "highlight": "tak laku"}]},
    {"mood": "happy", "lines": ["Cuba 3 tip ni", "Hook dalam 3 saat", {"text": "Gambar terang", "highlight": "terang"}]}
  ]}
Rules: any total length (no limit). Text size shrinks with length; a too-long line wraps onto 2 rows, then is cut with "…"
(title about 45 characters, notes about 70). Errors print one line: content error: <where>: <what to fix>.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#ffffff', 'purple': '#8b5cf6', 'plum': '#4b2a6b', 'pink': '#ff5fa2', 'mint': '#2bbf9a',
          'yellow': '#ffc83d', 'blue': '#4c8dff', 'red': '#f0435a', 'grey': '#8a7f99', 'gray': '#8a7f99'}
MOODS = ('normal', 'happy', 'love', 'surprised', 'sleepy')
REGION_W, REGION_H, TOP = 960, 720, 70     # text area: x 60-1020, y 70-790 (cat lives below)
TITLE = (112, 50)
NOTE = (60, 30)
NOTE_PAD_X, NOTE_PAD_Y = 34, 16
NOTE_COLORS = ['#ffe3f0', '#e9e1ff', '#dff7ef', '#fff1cf', '#e1eeff']
TAPE = ['#ff9cc7', '#b9a1ff', '#7fdcc0', '#ffd46b', '#8fb8ff']
TOTAL_MIN, TOTAL_MAX = 0.5, 1e9   # no length limit
BR_H = 440                                 # b-roll box height under the title
# b-roll look: rounded paper-note tiles with a soft purple drop, plum ink, pink/lilac/mint, Baloo 2
THEME = dict(font='"Baloo 2",sans-serif', ink='#4b2a6b', accent='#ff5fa2', accent2='#8b5cf6', warm='#ff9cc7', gold='#ffc83d',
             ok='#2bbf9a', card='#fff7fb', card_line='#ffffff', line='#e9e1ff', muted='#b9a1ff', paper='#fff1f8',
             paper_dot='#ffd3e8', paper_line='#ffffff', shadow='0 8px 0 rgba(122,90,166,.22),0 16px 30px rgba(91,52,160,.18)',
             drop='drop-shadow(0 5px 0 rgba(122,90,166,.3))', radius=.24, label_weight=800, year_weight=800, tracking='0')


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ff5fa2")


def text_w(s, k):
    """Rough width of s in em for Baloo 2 (k: 1.0 for weight 800, .96 for 600)."""
    w = 0.0
    for ch in s:
        if ch == ' ': w += .24
        elif ch in 'iljI.,:;\'!|': w += .27
        elif ch in 'frt()-"': w += .38
        elif ch in 'mwMW': w += .86
        elif ch.isupper(): w += .64
        elif ch.isdigit(): w += .58
        else: w += .54
    return w * k + .05


def split2(s, k):
    sp = [i for i, c in enumerate(s) if c == ' ']
    if not sp: return None
    i = min(sp, key=lambda j: abs(text_w(s[:j], k) - text_w(s[j + 1:], k)))
    return [s[:i], s[i + 1:]]


def fit(text, width, mx, mn, k, big=False):
    """(rows, px): one row if it fits at >= mn, else two rows, else cut with … until two rows fit at mn."""
    px = min(mx, width / text_w(text, k))
    rows = split2(text, k)
    if big and rows and px < mx * .8:   # title: two bigger rows read better than one small row
        px2 = min(mx, width / max(text_w(r, k) for r in rows))
        if px2 > px * 1.25: return rows, int(px2)
    if px >= mn: return [text], int(px)
    t = text
    while True:
        rows = split2(t, k)
        if rows:
            px = min(mx, width / max(text_w(r, k) for r in rows))
            if px >= mn: return rows, int(px)
        elif width / text_w(t, k) >= mn:
            return [t], int(min(mx, width / text_w(t, k)))
        t = t[:-2].rstrip() + '…'
        if len(t) <= 2: return [t], mn


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes:
        die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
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
        mood = str(sc.get('mood', 'normal')).strip().lower()
        if mood not in MOODS: die(f'{w}: mood "{mood}" must be one of {", ".join(MOODS)}')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip():
                die(f'{lw}: must be a non-empty string or an object with "text"')
            hl = ln.get('highlight')
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw),
                          'hl': ' '.join(str(hl).split()) if hl else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['pink']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'mood': mood, 'broll': broll})
    return out


def rich(ln, base):
    """HTML of each row of a line; the highlight phrase is coloured even when wrapping split it."""
    c = ln['color'] or base
    lo = ln['text'].lower().find(ln['hl'].lower()) if ln['hl'] else -1
    hi = lo + len(ln['hl']) if lo >= 0 else -1
    out, off = [], 0
    for r in ln['rows']:
        parts, cur, buf = [], None, ''
        for k, ch in enumerate(r):
            on = lo <= off + k < hi
            if on != cur and buf: parts.append((cur, buf)); buf = ''
            cur = on; buf += ch
        if buf: parts.append((cur, buf))
        out.append(''.join(f'<span class="hl" style="color:{ln["hlc"]}">{html.escape(t)}</span>' if on
                           else f'<span style="color:{c}">{html.escape(t)}</span>' for on, t in parts))
        off += len(r) + 1
    return out


def plan(sc):
    title, notes = sc['lines'][0], sc['lines'][1:]
    br = sc['broll']
    mx = 84 if br else TITLE[0] if notes else 130
    title['rows'], title['px'] = fit(title['text'], REGION_W - 20, mx, TITLE[1], 1.0, big=True)
    for n in notes: n['rows'], n['px'] = fit(n['text'], REGION_W - 60 - 2 * NOTE_PAD_X, 40 if br else NOTE[0], NOTE[1], .96)
    if notes:
        m = min(n['px'] for n in notes)
        for n in notes: n['px'] = m

    def height():
        h = len(title['rows']) * title['px'] * 1.08
        if notes: h += 30 + sum(len(n['rows']) * n['px'] * 1.18 + 2 * NOTE_PAD_Y + 18 for n in notes)
        return h
    h, rh = height(), REGION_H - (BR_H + 18 if br else 0)
    if h > rh:
        k = rh / h
        title['px'] = int(title['px'] * k)
        for n in notes: n['px'] = int(n['px'] * k)
    t = 0.3
    title['at'] = t
    t += 0.55 + min(0.6, 0.025 * len(title['text']))
    for n in notes:
        n['at'] = t
        t += min(1.1, max(0.45, len(n['text']) / 20))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(3.0, sc['lines'][-1]['at'] + 1.6, 1.0 + chars / 15) + (2.4 if br else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    last = sc['lines'][-1]['at']
    if last > d * 0.6:
        k = d * 0.6 / last
        for l in sc['lines']: l['at'] *= k
    sc['dur'] = d


def lcg(seed):
    s = [seed]

    def r():
        s[0] = (s[0] * 1103515245 + 12345) & 0x7fffffff
        return s[0] / 0x7fffffff
    return r


STAR = '<svg viewBox="0 0 20 20"><path d="M10 0C11 7 13 9 20 10 13 11 11 13 10 20 9 13 7 11 0 10 7 9 9 7 10 0z"/></svg>'
PAW = ('<svg viewBox="0 0 24 24"><ellipse cx="12" cy="16" rx="5.5" ry="4.6"/><circle cx="5.2" cy="10.2" r="2.3"/>'
       '<circle cx="9.3" cy="6.4" r="2.4"/><circle cx="14.7" cy="6.4" r="2.4"/><circle cx="18.8" cy="10.2" r="2.3"/></svg>')

CAT = '''<svg id="catsvg" viewBox="0 0 300 300" width="300" height="300">
<g id="tail"><path d="M212 236 C 262 236, 282 196, 268 160 C 260 140, 244 136, 238 148" fill="none" stroke="#7a5aa6" stroke-width="30" stroke-linecap="round"/>
<path d="M212 236 C 262 236, 282 196, 268 160 C 260 140, 244 136, 238 148" fill="none" stroke="#f4eefe" stroke-width="22" stroke-linecap="round"/>
<path d="M262 170 C 258 152, 246 146, 238 148" fill="none" stroke="#c6b2f0" stroke-width="22" stroke-linecap="round"/></g>
<g id="body"><ellipse cx="150" cy="226" rx="84" ry="58" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5"/>
<ellipse cx="150" cy="238" rx="48" ry="38" fill="#ffffff"/>
<ellipse cx="116" cy="276" rx="22" ry="13" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5"/>
<ellipse cx="184" cy="276" rx="22" ry="13" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5"/></g>
<g id="head">
<path d="M76 98 L 70 26 Q 72 18 80 22 L 128 62 Z" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5" stroke-linejoin="round"/>
<path d="M88 78 L 84 40 L 114 64 Z" fill="#ffb3d1"/>
<path d="M224 98 L 230 26 Q 228 18 220 22 L 172 62 Z" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5" stroke-linejoin="round"/>
<path d="M212 78 L 216 40 L 186 64 Z" fill="#ffb3d1"/>
<ellipse cx="150" cy="118" rx="96" ry="76" fill="#f4eefe" stroke="#7a5aa6" stroke-width="5"/>
<path d="M132 52 Q 150 46 168 52" fill="none" stroke="#c6b2f0" stroke-width="6" stroke-linecap="round"/>
<path d="M138 64 Q 150 60 162 64" fill="none" stroke="#c6b2f0" stroke-width="5" stroke-linecap="round"/>
<ellipse cx="94" cy="142" rx="17" ry="10" fill="#ffb3d1" opacity=".85"/><ellipse cx="206" cy="142" rx="17" ry="10" fill="#ffb3d1" opacity=".85"/>
<g id="eyes">
<g class="mood m-normal"><ellipse cx="114" cy="118" rx="15" ry="19" fill="#3b2457"/><ellipse cx="186" cy="118" rx="15" ry="19" fill="#3b2457"/>
<circle cx="119" cy="110" r="6" fill="#fff"/><circle cx="191" cy="110" r="6" fill="#fff"/><circle cx="109" cy="126" r="3" fill="#fff"/><circle cx="181" cy="126" r="3" fill="#fff"/></g>
<g class="mood m-happy" fill="none" stroke="#3b2457" stroke-width="7" stroke-linecap="round"><path d="M98 124 Q 114 102 130 124"/><path d="M170 124 Q 186 102 202 124"/></g>
<g class="mood m-love" fill="#ff4f93"><path d="M114 136 C 92 120, 96 100, 108 102 C 112 102, 114 106, 114 108 C 114 106, 116 102, 120 102 C 132 100, 136 120, 114 136z"/>
<path d="M186 136 C 164 120, 168 100, 180 102 C 184 102, 186 106, 186 108 C 186 106, 188 102, 192 102 C 204 100, 208 120, 186 136z"/></g>
<g class="mood m-surprised"><circle cx="114" cy="118" r="22" fill="#3b2457"/><circle cx="186" cy="118" r="22" fill="#3b2457"/>
<circle cx="121" cy="109" r="8" fill="#fff"/><circle cx="193" cy="109" r="8" fill="#fff"/><circle cx="107" cy="128" r="4" fill="#fff"/><circle cx="179" cy="128" r="4" fill="#fff"/></g>
<g class="mood m-sleepy" fill="none" stroke="#3b2457" stroke-width="7" stroke-linecap="round"><path d="M98 118 Q 114 130 130 118"/><path d="M170 118 Q 186 130 202 118"/></g>
</g>
<path d="M143 140 L 157 140 L 150 148 Z" fill="#ff7fb0" stroke="#ff7fb0" stroke-width="3" stroke-linejoin="round"/>
<g class="mouth"><path d="M150 148 Q 150 160 138 160 M150 148 Q 150 160 162 160" fill="none" stroke="#7a5aa6" stroke-width="4" stroke-linecap="round"/></g>
<g class="mood m-surprised"><ellipse cx="150" cy="170" rx="7" ry="9" fill="#7a5aa6"/></g>
<g stroke="#b9a3dc" stroke-width="3.5" stroke-linecap="round"><path d="M70 136 L 30 128 M70 148 L 32 154 M230 136 L 270 128 M230 148 L 268 154"/></g>
</g></svg>'''


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if not TOTAL_MIN <= total <= TOTAL_MAX:
        die(f'total length is {total:.1f} s; add at least one scene')
    n = len(scenes)
    rnd = lcg(77)
    stars = bjs = ''
    for i in range(16):
        x, y, sz, per = 30 + rnd() * 1020, 20 + rnd() * 760, 16 + rnd() * 26, 1.2 + rnd() * 1.6
        stars += f'<i class="tw" id="tw{i}" style="left:{x:.0f}px;top:{y:.0f}px;width:{sz:.0f}px;height:{sz:.0f}px">{STAR}</i>'
        bjs += (f'tl.fromTo("#tw{i}",{{scale:.25,opacity:.25,rotation:0}},{{scale:1,opacity:.95,rotation:45,duration:{per:.2f},ease:"sine.inOut",'
                f'repeat:{int(total / per) + 1},yoyo:true,immediateRender:false}},{rnd() * 1.2:.2f});\n')
    clouds = ''
    for i, (x, y, w, dx, op) in enumerate([(-120, 140, 420, 160, .45), (700, 70, 360, -140, .4), (380, 560, 480, 120, .28), (-60, 860, 520, 90, .55)]):
        clouds += (f'<div class="cl" id="cl{i}" style="left:{x}px;top:{y}px;width:{w}px;height:{w * .36:.0f}px;opacity:{op}">'
                   f'<i style="left:12%;top:-55%;width:42%;height:120%"></i><i style="left:40%;top:-85%;width:46%;height:150%"></i></div>')
        bjs += f'tl.fromTo("#cl{i}",{{x:0}},{{x:{dx},duration:{total},ease:"none",immediateRender:false}},0);\n'
    show_paws = n <= 10
    paws = ''.join(f'<i class="paw" id="pw{i}">{PAW}</i>' for i in range(n)) if show_paws else ''
    # cat idle motion over the whole video
    cjs = (f'tl.fromTo("#body",{{scaleY:1}},{{scaleY:1.035,duration:1.3,ease:"sine.inOut",repeat:{int(total / 1.3) + 1},yoyo:true,immediateRender:false}},0);'
           f'tl.fromTo("#head",{{rotation:-3,y:0}},{{rotation:3,y:3,duration:1.9,ease:"sine.inOut",repeat:{int(total / 1.9) + 1},yoyo:true,immediateRender:false}},0);'
           f'tl.fromTo("#tail",{{rotation:-10}},{{rotation:12,duration:1.05,ease:"sine.inOut",repeat:{int(total / 1.05) + 1},yoyo:true,immediateRender:false}},0);\n')
    t = 1.6
    while t < total - .3:   # blinks
        cjs += f'tl.to("#eyes",{{scaleY:.1,duration:.07,yoyo:true,repeat:1,ease:"power1.inOut"}},{t:.2f});'
        t += 2.9 + (t * 7 % 1.3)
    cjs += '\n'
    body = js = bcss = ''
    start = 0.0
    zz = ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        title, notes = sc['lines'][0], sc['lines'][1:]
        inner = f'<div class="tt" id="t{si}" style="font-size:{title["px"]}px">{"<br>".join(rich(title, COLORS["white"]))}</div>'
        for li, nt in enumerate(notes):
            rot = [-1.6, 1.2, -0.8, 1.5, -1.2][li % 5]
            sp = ''.join(f'<i class="sp" style="left:{px}%;top:{py}%;width:{sz}px;height:{sz}px;color:{c}">{STAR}</i>'
                         for px, py, sz, c in [(-3, -20, 34, '#fff'), (101, -25, 28, '#ffd46b'), (104, 70, 22, '#fff'),
                                               (-5, 80, 24, '#ffb3d1'), (48, -38, 20, '#fff')])
            inner += (f'<div class="nt" id="n{si}_{li}" style="--r:{rot}deg;background:{NOTE_COLORS[li % 5]};font-size:{nt["px"]}px">'
                      f'<b class="tape" style="background:{TAPE[li % 5]}"></b>{"<br>".join(rich(nt, COLORS["plum"]))}{sp}</div>')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, 900, BR_H))
            inner += f'<div style="position:relative;width:900px;height:{BR_H}px;flex:none">{bh}</div>'
            js += bj
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="col">{inner}</div></div>\n')
        # title: bubbly pop
        js += (f'tl.fromTo("#t{si}",{{scale:.4,opacity:0,y:30}},{{scale:1,opacity:1,y:0,duration:.6,ease:"back.out(2.2)",immediateRender:false}},{s + title["at"]:.2f});'
               f'tl.fromTo("#t{si} .hl",{{y:0}},{{y:-10,duration:.22,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{s + title["at"] + .55:.2f});\n')
        for li, nt in enumerate(notes):
            at = s + nt['at']
            js += (f'tl.fromTo("#n{si}_{li}",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:.5,ease:"back.out(2.4)",immediateRender:false}},{at:.2f});'
                   f'tl.fromTo("#n{si}_{li} .sp",{{scale:0,rotation:-60,opacity:1}},{{scale:1.2,rotation:30,duration:.35,ease:"back.out(3)",stagger:.05,immediateRender:false}},{at + .15:.2f});'
                   f'tl.to("#n{si}_{li} .sp",{{scale:0,opacity:0,rotation:90,duration:.45,ease:"power2.in",stagger:.05}},{at + .75:.2f});\n')
        # cat: hop at scene start, eyes follow the mood, a head tilt on every note
        js += (f'tl.fromTo("#cat",{{y:0}},{{y:-46,duration:.22,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{s + .05:.2f});'
               f'tl.fromTo("#cat",{{scaleX:1,scaleY:1}},{{scaleX:1.08,scaleY:.9,duration:.1,yoyo:true,repeat:1,immediateRender:false}},{s + .49:.2f});')
        for m in MOODS:
            js += f'tl.set("#cat .m-{m}",{{opacity:{1 if m == sc["mood"] else 0}}},{s:.2f});'
        js += f'tl.set("#cat .mouth",{{opacity:{0 if sc["mood"] == "surprised" else 1}}},{s:.2f});\n'
        if sc['mood'] == 'sleepy':
            zz += f'<div class="clip zz" id="z{si}" data-start="{s}" data-duration="{d}" data-track-index="3">z<small>z</small></div>'
            js += f'tl.fromTo("#z{si}",{{y:20,opacity:0}},{{y:-60,opacity:1,duration:{max(1.0, d - .6):.2f},ease:"sine.out",immediateRender:false}},{s + .3:.2f});\n'
        for nt in notes:
            js += f'tl.to("#catsvg",{{rotation:-6,duration:.18,yoyo:true,repeat:1,ease:"sine.inOut"}},{s + nt["at"]:.2f});'
        if show_paws:
            js += f'tl.fromTo("#pw{si}",{{scale:.7,opacity:.35}},{{scale:1.15,opacity:1,duration:.35,ease:"back.out(3)",immediateRender:false}},{s + .1:.2f});\n'
        if si < n - 1:
            js += f'tl.to("#s{si} .col",{{opacity:0,scale:.9,y:-20,duration:.32,ease:"power2.in"}},{s + d - .34:.2f});\n'
        start += d
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#cdb5ff}}
#bg{{position:absolute;inset:0;overflow:hidden;background:linear-gradient(165deg,#b9a2ff 0%,#d8b4fe 38%,#ffc2e2 78%,#ffd9ec 100%)}}
#glow{{position:absolute;left:540px;top:-260px;width:900px;height:900px;margin-left:-450px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.45),rgba(255,255,255,0) 65%)}}
.tw{{position:absolute;display:block;color:#fff}} .tw svg,.sp svg{{width:100%;height:100%;fill:currentColor;display:block}}
.cl{{position:absolute;background:#fff;border-radius:999px}} .cl i{{position:absolute;background:#fff;border-radius:50%}}
#ground{{position:absolute;left:640px;top:968px;width:480px;height:160px;border-radius:50%;background:#fff;opacity:.92}}
#ground:before{{content:"";position:absolute;left:60px;top:-40px;width:200px;height:140px;border-radius:50%;background:#fff}}
#ground:after{{content:"";position:absolute;left:220px;top:-30px;width:180px;height:120px;border-radius:50%;background:#fff}}
#cat{{position:absolute;left:740px;top:732px;width:300px;height:300px}}
#catsvg{{transform-origin:150px 240px;overflow:visible}}
#body{{transform-origin:150px 284px;transform-box:view-box}} #head{{transform-origin:150px 180px;transform-box:view-box}}
#tail{{transform-origin:212px 236px;transform-box:view-box}} #eyes{{transform-origin:150px 118px;transform-box:view-box}}
.mood{{opacity:0}} .m-normal{{opacity:1}}
#paws{{position:absolute;left:64px;bottom:50px;display:flex;gap:14px}}
.paw{{display:block;width:40px;height:40px;color:#7a5aa6;opacity:.35}} .paw svg{{width:100%;height:100%;fill:currentColor;display:block;filter:drop-shadow(0 3px 0 rgba(255,255,255,.6))}}
.scene{{position:absolute;left:60px;top:{TOP}px;width:{REGION_W}px;height:{REGION_H}px;display:flex;align-items:center;justify-content:center}}
.col{{width:100%;display:flex;flex-direction:column;align-items:center;gap:18px}}
.tt{{font-family:"Baloo 2",sans-serif;font-weight:800;line-height:1.08;text-align:center;white-space:nowrap;margin-bottom:12px;
  text-shadow:0 5px 0 #8f6fd1,0 10px 24px rgba(91,52,160,.35)}}
.tt .hl{{display:inline-block;text-shadow:0 5px 0 #b8417b,0 10px 24px rgba(160,52,110,.35)}}
.nt{{position:relative;font-family:"Baloo 2",sans-serif;font-weight:600;line-height:1.18;white-space:nowrap;text-align:center;
  padding:{NOTE_PAD_Y}px {NOTE_PAD_X}px {NOTE_PAD_Y - 4}px;border-radius:22px;rotate:var(--r);box-shadow:0 8px 0 rgba(122,90,166,.22),0 16px 30px rgba(91,52,160,.18)}}
.nt .hl{{font-weight:800}}
.tape{{position:absolute;left:50%;top:-12px;width:90px;height:24px;margin-left:-45px;border-radius:6px;opacity:.85;rotate:-3deg}}
.sp{{position:absolute;display:block;margin:-14px 0 0 -14px;opacity:0}}
.zz{{position:absolute;left:960px;top:700px;font-family:"Baloo 2",sans-serif;font-weight:800;font-size:64px;color:#fff;text-shadow:0 4px 0 #8f6fd1}}
.zz small{{font-size:40px;margin-left:4px}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="glow"></div>{clouds}{stars}<div id="ground"></div><div id="paws">{paws}</div></div>
{body}<div id="cat" class="clip" data-start="0" data-duration="{total}" data-track-index="2">{CAT}</div>
{zz}</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{bjs}{cjs}{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 03 motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    scenes = parse(data)
    total, out = build(scenes)
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm03.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  scenes={len(scenes)}  total={total}')


if __name__ == '__main__':
    main()
