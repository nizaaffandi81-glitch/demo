#!/usr/bin/env python3
"""Style 24: chibi + stick man explainer (no footage, silent), 1:1 1080x1080. For casual concept explainers.
A bright pastel stage. A cute chibi girl (left) and a round-headed stick man (right) stand on the floor and
explain each scene with a pose: they wave, point, think, shrug, cheer... The one explaining "talks" (mouth moves),
the other listens and blinks. Each scene's lines pop in one by one at the top in chunky Fredoka, then a yellow
karaoke pill bounces word by word through the text at reading speed. An optional prop icon pops up in a speech
bubble between them. Characters stay on stage for the whole video; only their pose changes per scene.

Usage: python3 scripts/make_m24.py --content content.json [--out engine/m24.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m24.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines      1-6 short lines (strings or objects, see below)                                  required
  seconds    scene length, 2-15                                                               optional; default from text
  character  who explains this scene: chibi | stickman | both                                 optional; alternates
  pose       what the explainer does: wave | point | think | shock | happy | explain | shrug | cheer
                                                                                              optional; rotates
  prop       icon in the speech bubble between them: money | fuel | car | idea | question | clock | heart | up |
             down | warning | globe | tree | durian | check | cross | star | none             optional; rotates
  broll      an animated cutaway in this style's bright, rounded, bouncy look; fills the middle of the frame:  optional
             lines become a compact title at the top (1-2 lines), both characters shrink to the bottom corners
             (still posing and talking). The cutaway takes the place of the prop bubble, so a scene has prop OR
             broll, not both. +2.4 s on the default scene length. First element ~0.35 s in, the last by ~72%.
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
              "link": "arrow" | "plus" | "none"}                                        default "none"
               icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                      clock globe cart phone idea
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
              "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words                                                                  required
  color            dark | pink | blue | green | orange | purple | red | yellow | black | "#rrggbb"   default dark
  highlight        a word/phrase inside text, drawn in the highlight colour                   optional
  highlight_color  same colour names or hex                                                   default pink
Example:
  {"scenes": [
    {"lines": ["Kenapa harga", {"text": "petrol naik?", "highlight": "naik"}], "character": "chibi", "pose": "think", "prop": "fuel"},
    {"lines": ["Harga minyak dunia", "tengah mahal"], "character": "stickman", "pose": "point", "prop": "up"},
    {"lines": ["Pelabuhan dirampas"], "character": "chibi", "pose": "shock",
     "broll": {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}]}}]}
Rules: any total length (no limit). Text sits in a fixed zone at the top (characters own the bottom half), one row per
line, one common size from the measured widths and line count; a much longer line shrinks on its own, and below
the minimum size it is cut with "…". Malay by default; any Latin script.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COL = {'dark': '#2b2340', 'pink': '#ff4f8b', 'blue': '#2f7bff', 'green': '#159a48', 'orange': '#ff7a1a',
       'purple': '#7c4dff', 'red': '#e5383b', 'yellow': '#f2b400', 'black': '#151515'}
POSES = ('wave', 'point', 'think', 'shock', 'happy', 'explain', 'shrug', 'cheer')
PROPS = ('money', 'fuel', 'car', 'idea', 'question', 'clock', 'heart', 'up', 'down', 'warning', 'globe', 'tree',
         'durian', 'check', 'cross', 'star', 'none')
WHO = ('chibi', 'stickman', 'both')
BG = ['#fff1c2', '#d6f1ff', '#ffe0ec', '#dcf6df', '#ece3ff']
INK = '#2b2340'
_C = ''.join(chr(i) for i in range(32, 127))
_W = dict(zip(_C, map(int, ('24 25 40 70 44 78 70 19 36 36 47 49 22 40 22 49 57 38 57 57 55 49 52 52 54 52 22 22 58 45 58 48 84 68 61 61 66 60 61 72 65 24 53 60 57 81 67 72 60 76 60 54 64 68 59 95 69 64 60 32 49 32 49 77 45 56 55 49 55 54 37 55 56 25 25 51 30 79 57 56 54 54 43 46 37 57 58 74 54 58 55 35 20 35 56').split())))
ZONE_T, ZONE_H, ZONE_W = 52, 420, 950   # text zone: y 52-472, centred, 950 wide
MAXPX, MINPX = 124, 44
CHIBI_X, STICK_X, GROUND = 255, 825, 1032
BUB_X, BUB_Y = 540, 668
# b-roll scenes: compact title zone at the top, cutaway box in the middle, characters small in the bottom corners
BR_ZONE_T, BR_ZONE_H, BR_MAXPX = 34, 132, 84
BR_BOX = (100, 175, 880, 587)
SMALL, CHIBI_SX, STICK_SX = .5, 140, 940   # scale about the feet, new feet x
THEME = dict(font='"Fredoka",sans-serif', ink=INK, accent='#ff4f8b', accent2='#2f9bff', warm='#ff7a1a', gold='#ffd23f',
             ok='#2fcf78', card='#ffffff', card_line=INK, shadow='0 8px 0 rgba(43,35,64,.16)', radius=.28, stroke=1.2,
             ease_in='back.out(2.2)', label_weight=700, year_weight=700, tracking='0', measure=lambda t, px, wt: tw(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def tw(text, px):
    return sum(_W.get(c, 56) for c in text) * px / 100 * 1.02


def cut(text, maxw, px):
    if tw(text, px) <= maxw: return text
    while len(text) > 1 and tw(text + '…', px) > maxw: text = text[:-1]
    return text.rstrip() + '…'


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COL: return COL[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: colour '{v}' must be one of {', '.join(COL)} or a hex like #2b2340")


def pick(sc, key, allowed, where):
    v = sc.get(key)
    if v is None: return None
    v = str(v).strip().lower()
    if v not in allowed: die(f'{where}: "{key}" must be one of {", ".join(allowed)}')
    return v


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
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), f'{lw} highlight_color') or COL['pink']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and sc.get('prop') is not None: die(f'{w}: use only one of "prop" or "broll" (the b-roll replaces the prop bubble)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'who': pick(sc, 'character', WHO, w), 'pose': pick(sc, 'pose', POSES, w),
                    'prop': pick(sc, 'prop', PROPS, w), 'broll': broll})
    return out


# ---------------------------------------------------------------- props (160x160, outlined cute icons)
def star_pts(cx, cy, r1, r2, n=5):
    return ' '.join(f'{cx + (r1 if k % 2 == 0 else r2) * math.sin(math.pi * k / n):.1f},{cy - (r1 if k % 2 == 0 else r2) * math.cos(math.pi * k / n):.1f}' for k in range(2 * n))


def prop_svg(name):
    o = f'stroke="{INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"'
    if name == 'money':
        g = (f'<ellipse cx="96" cy="112" rx="46" ry="16" fill="#e8a800" {o}/><rect x="50" y="96" width="92" height="16" fill="#e8a800" stroke="none"/>'
             f'<ellipse cx="96" cy="96" rx="46" ry="16" fill="#ffd23f" {o}/><path d="M50 96v16M142 96v16" {o}/>'
             f'<circle cx="66" cy="68" r="46" fill="#ffd23f" {o}/><circle cx="66" cy="68" r="33" fill="none" stroke="#e8a800" stroke-width="5"/>'
             f'<text x="66" y="82" text-anchor="middle" font-family="Fredoka" font-weight="700" font-size="38" fill="{INK}">RM</text>')
    elif name == 'fuel':
        g = (f'<rect x="34" y="28" width="66" height="104" rx="12" fill="#ff5a5f" {o}/><rect x="46" y="42" width="42" height="30" rx="6" fill="#fff" {o}/>'
             f'<rect x="24" y="128" width="86" height="14" rx="5" fill="{INK}"/><path d="M100 56h16c8 0 10 6 10 12v42c0 10 16 10 16 0V60l-14-16" fill="none" {o}/>'
             f'<path d="M67 86c-8 12-10 16-10 21a10 10 0 0 0 20 0c0-5-2-9-10-21z" fill="#ffd23f" {o}/>')
    elif name == 'car':
        g = (f'<path d="M14 112V90c0-8 5-12 12-13l18-3 18-24c4-5 9-7 15-7h28c7 0 11 2 15 7l18 24 10 3c7 2 10 7 10 13v22z" fill="#2f9bff" {o}/>'
             f'<path d="M58 72l12-16c2-3 5-4 9-4h12v20zM100 52h8c4 0 7 1 9 4l11 16h-28z" fill="#d8f1ff" {o}/>'
             f'<circle cx="46" cy="114" r="17" fill="{INK}"/><circle cx="46" cy="114" r="7" fill="#ddd"/><circle cx="118" cy="114" r="17" fill="{INK}"/><circle cx="118" cy="114" r="7" fill="#ddd"/>')
    elif name == 'idea':
        g = (f'<path d="M58 104c0-14-22-24-22-48a44 44 0 0 1 88 0c0 24-22 34-22 48z" fill="#ffe14d" {o}/><rect x="58" y="104" width="44" height="26" rx="6" fill="#b8b3c8" {o}/>'
             f'<path d="M66 140h28M70 66c0-10 6-16 14-18" fill="none" {o}/><path d="M18 30l12 8M10 64h14M142 30l-12 8M150 64h-14" fill="none" stroke="#f2a900" stroke-width="7" stroke-linecap="round"/>')
    elif name == 'question':
        g = (f'<circle cx="80" cy="80" r="60" fill="#8c6cff" {o}/>'
             f'<text x="80" y="116" text-anchor="middle" font-family="Fredoka" font-weight="700" font-size="104" fill="#fff">?</text>')
    elif name == 'clock':
        ticks = ''.join(f'<path d="M{80 + 46 * math.sin(k * math.pi / 6):.1f} {80 - 46 * math.cos(k * math.pi / 6):.1f}L{80 + 52 * math.sin(k * math.pi / 6):.1f} {80 - 52 * math.cos(k * math.pi / 6):.1f}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>' for k in range(12))
        g = (f'<circle cx="80" cy="80" r="62" fill="#fff" {o}/>{ticks}<path d="M80 80V44M80 80l26 14" fill="none" stroke="#ff4f8b" stroke-width="8" stroke-linecap="round"/>'
             f'<circle cx="80" cy="80" r="7" fill="{INK}"/>')
    elif name == 'heart':
        g = (f'<path d="M80 138C40 110 16 86 16 58C16 36 32 22 52 22C64 22 74 28 80 40C86 28 96 22 108 22C128 22 144 36 144 58C144 86 120 110 80 138Z" fill="#ff4f8b" {o}/>'
             f'<path d="M40 54c2-10 8-14 16-14" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/>')
    elif name in ('up', 'down'):
        hs = (40, 62, 88) if name == 'up' else (88, 62, 40)
        bars = ''.join(f'<rect x="{24 + k * 40}" y="{140 - h}" width="30" height="{h}" rx="5" fill="{["#7fd3ff", "#58b8ff", "#2f9bff"][k]}" {o}/>' for k, h in enumerate(hs))
        c = '#18b45b' if name == 'up' else '#ff4a4f'
        ar = ('<path d="M18 92L62 56l22 16 52-48" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/><path d="M108 22h30v30" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
              if name == 'up' else '<path d="M18 24l44 36 22-16 52 48" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/><path d="M108 94h30V64" fill="none" stroke="{c}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>')
        g = bars + ar.format(c=c)
    elif name == 'warning':
        g = (f'<path d="M80 18L148 136H12Z" fill="#ffd23f" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
             f'<path d="M80 58v40" stroke="{INK}" stroke-width="13" stroke-linecap="round"/><circle cx="80" cy="118" r="8" fill="{INK}"/>')
    elif name == 'globe':
        g = (f'<circle cx="80" cy="80" r="62" fill="#4fb3ff" {o}/>'
             f'<path d="M44 46c12-10 30-8 34 4s-8 20-18 22-12 12-20 8-10-24 4-34z" fill="#6fdc6f"/><path d="M98 34c14 4 26 16 30 30-8 4-16-2-22 4s-2 18-12 20-14-14-8-26 0-24 12-28z" fill="#6fdc6f"/>'
             f'<path d="M70 108c10-4 22 0 26 8s-6 18-16 18-18-20-10-26z" fill="#6fdc6f"/><circle cx="80" cy="80" r="62" fill="none" {o}/>')
    elif name == 'tree':
        g = (f'<path d="M70 96h20v44H70z" fill="#a0673c" {o}/><circle cx="80" cy="62" r="42" fill="#47c26a" {o}/>'
             f'<circle cx="50" cy="86" r="26" fill="#47c26a" {o}/><circle cx="110" cy="86" r="26" fill="#47c26a" {o}/><path d="M50 86c8-10 52-10 60 0" fill="#47c26a" stroke="none"/>'
             f'<circle cx="64" cy="52" r="6" fill="#ff5a5f"/><circle cx="98" cy="70" r="6" fill="#ff5a5f"/><circle cx="76" cy="84" r="6" fill="#ff5a5f"/>')
    elif name == 'durian':
        sp = ''
        for k in range(18):
            a = 2 * math.pi * k / 18
            x0, y0 = 80 + 50 * math.cos(a), 90 + 54 * math.sin(a)
            nx, ny = math.cos(a), math.sin(a)
            sp += f'<path d="M{x0 - 7 * ny:.1f} {y0 + 7 * nx:.1f}L{x0 + 13 * nx:.1f} {y0 + 13 * ny:.1f}L{x0 + 7 * ny:.1f} {y0 - 7 * nx:.1f}Z" fill="#8bb535" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
        tex = ''.join(f'<path d="M{x - 6} {y + 4}l6-8 6 8" fill="none" stroke="#5f8a1e" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
                      for x, y in ((62, 72), (92, 70), (78, 94), (56, 108), (100, 104), (80, 120)))
        g = f'{sp}<ellipse cx="80" cy="90" rx="50" ry="54" fill="#a5cc45" {o}/>{tex}<path d="M80 36V14l12-6" fill="none" stroke="#7a4e2a" stroke-width="8" stroke-linecap="round"/>'
    elif name == 'check':
        g = f'<circle cx="80" cy="80" r="60" fill="#2fcf78" {o}/><path d="M48 82l22 22 42-46" fill="none" stroke="#fff" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>'
    elif name == 'cross':
        g = f'<circle cx="80" cy="80" r="60" fill="#ff5a5f" {o}/><path d="M56 56l48 48M104 56l-48 48" fill="none" stroke="#fff" stroke-width="15" stroke-linecap="round"/>'
    else:   # star
        g = f'<polygon points="{star_pts(80, 84, 66, 28)}" fill="#ffd23f" {o}/><path d="M60 70l8-12" stroke="#fff" stroke-width="7" stroke-linecap="round"/>'
    return f'<svg viewBox="0 0 160 160" width="150" height="150" style="overflow:visible">{g}</svg>'


def bubble_svg(side):
    tail = 'M70 196L38 240L108 206Z' if side == 'L' else 'M170 196L202 240L132 206Z'
    return (f'<svg width="240" height="250" viewBox="0 0 240 250" style="position:absolute;left:0;top:0;overflow:visible">'
            f'<path d="{tail}" fill="#fff" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
            f'<circle cx="120" cy="114" r="104" fill="#fff" stroke="{INK}" stroke-width="7"/><path d="{tail}" fill="#fff" stroke="none" transform="translate(0 -9)"/></svg>')


# ---------------------------------------------------------------- characters (HTML parts; origin = feet centre)
CHIBI = f'''<div class="char" id="ch" style="left:{CHIBI_X}px;top:{GROUND}px"><div id="chb"><div id="chj">
<div class="shadow"></div>
<div class="part" style="left:-38px;top:-78px;width:32px;height:76px;border-radius:16px;background:#3b3355"></div>
<div class="part" style="left:6px;top:-78px;width:32px;height:76px;border-radius:16px;background:#3b3355"></div>
<div class="part" style="left:-46px;top:-16px;width:44px;height:22px;border-radius:12px;background:#ff6f91"></div>
<div class="part" style="left:2px;top:-16px;width:44px;height:22px;border-radius:12px;background:#ff6f91"></div>
<div class="part arm" id="chaL" style="left:-74px;top:-186px;transform-origin:15px 15px"><i></i></div>
<div class="part arm" id="chaR" style="left:44px;top:-186px;transform-origin:15px 15px"><i></i></div>
<div class="part" style="left:-64px;top:-196px;width:128px;height:130px;border-radius:56px 56px 26px 26px;background:#ff8fb1;border:6px solid {INK}"></div>
<div class="part" style="left:-20px;top:-196px;width:40px;height:30px;border-radius:0 0 20px 20px;background:#fff;border:5px solid {INK};border-top:none"></div>
<div class="part" id="chh" style="left:-150px;top:-460px;width:300px;height:300px;transform-origin:150px 270px">
<svg width="300" height="300" viewBox="0 0 300 300" style="position:absolute;left:0;top:0;overflow:visible">
<circle cx="52" cy="70" r="40" fill="#5a3527" stroke="{INK}" stroke-width="6"/><circle cx="248" cy="70" r="40" fill="#5a3527" stroke="{INK}" stroke-width="6"/>
<ellipse cx="150" cy="160" rx="128" ry="114" fill="#ffe2c9" stroke="{INK}" stroke-width="6"/>
<path d="M24 170C14 70 80 34 150 34S286 70 276 170C262 130 240 108 214 100C204 120 170 128 150 112C130 128 92 124 84 100C60 108 38 130 24 170Z" fill="#5a3527" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
<path d="M92 66C110 52 130 48 150 48" fill="none" stroke="#8a5a45" stroke-width="8" stroke-linecap="round"/>
<ellipse cx="78" cy="206" rx="22" ry="13" fill="#ff9fb6" opacity=".8"/><ellipse cx="222" cy="206" rx="22" ry="13" fill="#ff9fb6" opacity=".8"/></svg>
<div class="eyes" id="che" style="left:84px;top:142px;width:132px;height:58px;transform-origin:66px 34px">
<b style="left:0"></b><b style="left:94px"></b></div>
<div class="mouth" id="chm" style="left:132px;top:214px;width:36px;height:26px"></div>
</div></div></div></div>'''

STICK = f'''<div class="char" id="sm" style="left:{STICK_X}px;top:{GROUND}px"><div id="smb"><div id="smj">
<div class="shadow"></div>
<div class="part bone" style="left:-7px;top:-156px;height:156px;transform:rotate(14deg);transform-origin:7px 7px"></div>
<div class="part bone" style="left:-7px;top:-156px;height:156px;transform:rotate(-14deg);transform-origin:7px 7px"></div>
<div class="part bone" style="left:-7px;top:-306px;height:158px"></div>
<div class="part bone" id="smuL" style="left:-7px;top:-288px;height:92px;transform-origin:7px 7px"><div class="part bone" id="smfL" style="left:0;top:78px;height:88px;transform-origin:7px 7px"><i class="hand"></i></div></div>
<div class="part bone" id="smuR" style="left:-7px;top:-288px;height:92px;transform-origin:7px 7px"><div class="part bone" id="smfR" style="left:0;top:78px;height:88px;transform-origin:7px 7px"><i class="hand"></i></div></div>
<div class="part" id="smh" style="left:-58px;top:-418px;width:116px;height:116px;transform-origin:58px 116px">
<div class="part" style="left:0;top:0;width:116px;height:116px;border-radius:50%;background:#fff;border:12px solid {INK}"></div>
<div class="part" style="left:6px;top:-14px;width:104px;height:44px;border-radius:52px 52px 8px 8px;background:#ffc93c;border:8px solid {INK}"></div>
<div class="part" style="left:-12px;top:16px;width:72px;height:16px;border-radius:8px;background:#ffc93c;border:7px solid {INK}"></div>
<div class="eyes" id="sme" style="left:30px;top:44px;width:56px;height:20px;transform-origin:28px 10px"><b class="dot" style="left:0"></b><b class="dot" style="left:40px"></b></div>
<div class="mouth" id="smm" style="left:42px;top:70px;width:32px;height:22px"></div>
</div></div></div></div>'''

# pose -> (left arm, right arm) degrees for chibi; (upperL, foreL, upperR, foreR) for stick man; loop kind
CPOSE = {'wave': (20, -128), 'point': (15, -96), 'think': (16, -165), 'shock': (118, -118), 'happy': (32, -32),
         'explain': (55, -70), 'shrug': (80, -80), 'cheer': (128, -128), 'idle': (14, -14)}
SPOSE = {'wave': (14, 6, -130, -20), 'point': (96, 0, -14, -6), 'think': (10, 6, -35, 186), 'shock': (125, 35, -125, -35),
         'happy': (26, 16, -26, -16), 'explain': (50, 50, -50, -50), 'shrug': (60, 90, -60, -90), 'cheer': (130, 20, -130, -20),
         'idle': (12, 8, -12, -8)}
MOUTH = {'smile': {'scaleY': .32, 'scaleX': 1, 'borderRadius': '4px 4px 20px 20px'},
         'o': {'scaleY': 1, 'scaleX': .62, 'borderRadius': '50%'},
         'flat': {'scaleY': .14, 'scaleX': .8, 'borderRadius': '4px'}}


def js_obj(d):
    return '{' + ','.join(f'{k}:{json.dumps(v)}' for k, v in d.items()) + '}'


def yoyo(sel, prop, a, b, period, t0, t1, ease='sine.inOut'):
    n = int((t1 - t0) / period)
    if n < 2: return ''
    if n % 2: n -= 1
    return f'tl.fromTo("{sel}",{{{prop}:{a}}},{{{prop}:{b},duration:{period:.2f},ease:"{ease}",yoyo:true,repeat:{n - 1},immediateRender:false}},{t0:.2f});\n'


def build(scenes):
    N = len(scenes)
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(11.0, max(4.0, 2.4 + chars / 13)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, bcss, was_small = '', '', 0.0, '', False
    cstate, sstate, mstate = CPOSE['idle'], SPOSE['idle'], {'c': 'smile', 's': 'smile'}
    default_pose = ['wave', 'explain', 'point', 'think', 'happy', 'shrug', 'cheer', 'shock']
    default_prop = ['idea', 'question', 'check', 'star', 'heart']
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        who = sc['who'] or ('chibi' if si % 2 == 0 else 'stickman')
        pose = sc['pose'] or default_pose[si % len(default_pose)]
        br = sc['broll']
        prop = 'none' if br else sc['prop'] or default_prop[si % len(default_prop)]
        lines, n = sc['lines'], len(sc['lines'])
        zt, zh, mx = (BR_ZONE_T, BR_ZONE_H, BR_MAXPX) if br else (ZONE_T, ZONE_H, MAXPX)

        # ---- text layout: one row per line; common size, an over-long line shrinks alone (then is cut with …)
        cap = min(mx, int(zh / (1.2 * n)))
        fits = [int(ZONE_W / max(tw(l['text'], 1), 1e-6)) for l in lines]
        base = max(min(cap, *fits), int(cap * .62), MINPX)
        sizes = [max(MINPX, min(base, f)) for f in fits]
        y0 = zt + (zh - sum(px * 1.2 for px in sizes)) / 2
        rows, words = '', []
        for j, l in enumerate(lines):
            px = sizes[j]; lh = px * 1.2
            text = cut(l['text'], ZONE_W, px)
            hl = l['hl'] if l['hl'] and l['hl'].lower() in text.lower() else None
            k = text.lower().find(hl.lower()) if hl else -1
            spans, x = '', 540 - tw(text, px) / 2
            pos = 0
            for wi, word in enumerate(text.split(' ')):
                in_hl = k >= 0 and pos < k + len(hl) and pos + len(word) > k
                ww = tw(word, px)
                wid = f'{p}w{len(words)}'
                spans += (' ' if wi else '') + f'<span class="w" id="{wid}"' + (f' style="color:{l["hlc"]}"' if in_hl else '') + f'>{html.escape(word)}</span>'
                words.append((wid, x, y0, ww, len(word), px))
                x += ww + tw(' ', px)
                pos += len(word) + 1
            rows += f'<div class="row" id="{p}r{j}" style="top:{y0:.0f}px;height:{lh:.0f}px;line-height:{lh:.0f}px;font-size:{px}px;color:{l["color"]}">{spans}</div>'
            y0 += lh
        pill = f'<div class="pill" id="{p}k"></div>'

        # ---- prop bubble + fx
        side = 'R' if who == 'stickman' else 'L'
        bub = ''
        if prop != 'none':
            bub = (f'<div class="bub" id="{p}b" style="left:{BUB_X - 120}px;top:{BUB_Y - 114}px">{bubble_svg(side)}'
                   f'<div class="icon" id="{p}i">{prop_svg(prop)}</div></div>')
        fx = ''
        fx_who = ['chibi', 'stickman'] if who == 'both' else [who]
        for fw in fx_who:
            fxx, fxy, flip = (70, 560, -1) if fw == 'chibi' else (918, 586, 1)
            fid = f'{p}f{fw[0]}'
            fpos = f'left:{fxx}px;top:{fxy}px'
            if br:   # follow the shrunken character
                cx0, cx1 = (CHIBI_X, CHIBI_SX) if fw == 'chibi' else (STICK_X, STICK_SX)
                fpos = f'left:{cx1 + (fxx - cx0) * SMALL:.0f}px;top:{GROUND + (fxy - GROUND) * SMALL:.0f}px;transform:scale({SMALL});transform-origin:0 0'
            if pose == 'think':
                fx += f'<div class="fx" style="{fpos}">' + ''.join(
                    f'<i id="{fid}{q}" style="left:{flip * q * 26 + 30:.0f}px;top:{60 - q * 34}px;width:{16 + q * 10}px;height:{16 + q * 10}px"></i>' for q in range(3)) + '</div>'
            elif pose == 'shock':
                fx += f'<div class="fx" style="{fpos}">' + ''.join(
                    f'<b id="{fid}{q}" style="left:{40 + flip * 10}px;top:30px;transform:rotate({(q - 1) * 38 + flip * 8}deg)"></b>' for q in range(3)) + '</div>'
            elif pose in ('cheer', 'happy'):
                fx += f'<div class="fx" style="{fpos}">' + ''.join(
                    f'<svg id="{fid}{q}" class="spark" width="40" height="40" viewBox="0 0 40 40" style="left:{[0, 52, 18][q] * (1 if flip > 0 else -1) + 30}px;top:{[30, 0, 72][q]}px"><path d="M20 0L25 15L40 20L25 25L20 40L15 25L0 20L15 15Z" fill="{["#ffcc00", "#ff4f8b", "#2f9bff"][q]}"/></svg>' for q in range(3)) + '</div>'
        bh, bc, bjs = render_broll(br, si, s, d, THEME, BR_BOX)
        bcss = bcss or bc
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="2">'
                 f'{pill}{rows}{bub}{bh}{fx}</div>\n')
        js += bjs
        if br and si < N - 1:
            js += f'tl.to("#br{si}_",{{opacity:0,duration:.25}},{s + d - .3:.2f});\n'
        # ---- characters shrink to the bottom corners while a b-roll owns the middle (only emitted on a change)
        small = bool(br)
        if small != was_small:
            for sel, x0, x1 in (('#ch', CHIBI_X, CHIBI_SX), ('#sm', STICK_X, STICK_SX)):
                a, b = (0, x1 - x0) if small else (x1 - x0, 0)
                sa, sb = (1, SMALL) if small else (SMALL, 1)
                js += f'tl.fromTo("{sel}",{{x:{a},scale:{sa},transformOrigin:"0 0"}},{{x:{b},scale:{sb},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{(s + .05 if si else 0):.2f});\n'
            was_small = small

        # ---- background colour
        if si > 0:
            js += f'tl.fromTo("#sky",{{backgroundColor:"{BG[(si - 1) % len(BG)]}"}},{{backgroundColor:"{BG[si % len(BG)]}",duration:.5,ease:"sine.inOut",immediateRender:false}},{s - .1:.2f});\n'

        # ---- text pop in, one line after another
        for j in range(n):
            js += f'tl.fromTo("#{p}r{j}",{{scale:.2,opacity:0,rotation:{(-4 if j % 2 else 4)}}},{{scale:1,opacity:1,rotation:0,duration:.42,ease:"back.out(2.2)",immediateRender:false}},{s + .15 + .17 * j:.2f});\n'
        # ---- karaoke pill word by word
        k0, k1 = s + .3 + .17 * n + .2, s + d - .45
        wsum = sum(wd[4] + 2 for wd in words)
        t, prev = k0, None
        for wid, x, y, ww, ln, px in words:
            pad, ph = px * .16, px * 1.08
            nx, ny, nw = x - pad, y + (px * 1.2 - ph) / 2 + px * .03, ww + 2 * pad
            if prev is None:
                js += f'tl.fromTo("#{p}k",{{x:{nx:.0f},y:{ny:.0f},width:{nw:.0f},height:{ph:.0f},borderRadius:{ph / 2:.0f},opacity:0,scale:.4}},{{opacity:1,scale:1,duration:.2,ease:"back.out(2)",immediateRender:false}},{t:.2f});\n'
            else:
                js += f'tl.fromTo("#{p}k",{{x:{prev[0]:.0f},y:{prev[1]:.0f},width:{prev[2]:.0f},height:{prev[3]:.0f},borderRadius:{prev[3] / 2:.0f}}},{{x:{nx:.0f},y:{ny:.0f},width:{nw:.0f},height:{ph:.0f},borderRadius:{ph / 2:.0f},duration:.13,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
            js += f'tl.fromTo("#{wid}",{{y:0,scale:1}},{{y:{-px * .1:.0f},scale:1.1,duration:.1,ease:"power1.out",yoyo:true,repeat:1,immediateRender:false}},{t:.2f});\n'
            prev = (nx, ny, nw, ph)
            t += (k1 - k0) * (ln + 2) / wsum
        js += f'tl.to("#{p}k",{{opacity:0,duration:.2}},{k1:.2f});\n'

        # ---- characters: pose transition at scene start, then loops
        cpose = CPOSE[pose] if who in ('chibi', 'both') else CPOSE['idle']
        spose = SPOSE[pose] if who in ('stickman', 'both') else SPOSE['idle']
        tr = s + .05 if si else .0
        for sel, a, b in (('#chaL', cstate[0], cpose[0]), ('#chaR', cstate[1], cpose[1])):
            js += f'tl.fromTo("{sel}",{{rotation:{a}}},{{rotation:{b},duration:.38,ease:"back.out(1.6)",immediateRender:false}},{tr:.2f});\n'
        for sel, a, b in zip(('#smuL', '#smfL', '#smuR', '#smfR'), sstate, spose):
            js += f'tl.fromTo("{sel}",{{rotation:{a}}},{{rotation:{b},duration:.38,ease:"back.out(1.6)",immediateRender:false}},{tr:.2f});\n'
        cstate, sstate = cpose, spose
        js += f'tl.set("#chaR",{{zIndex:{9 if cpose == CPOSE["think"] else 0}}},{tr:.2f});\n'
        L0, L1 = s + .5, s + d - .35
        for c, active in (('c', who in ('chibi', 'both')), ('s', who in ('stickman', 'both'))):
            m = ('o' if pose == 'shock' else 'flat' if pose in ('think', 'shrug') else 'smile') if active else 'smile'
            mid = '#chm' if c == 'c' else '#smm'
            js += f'tl.fromTo("{mid}",{js_obj(MOUTH[mstate[c]])},{js_obj({**MOUTH[m], "duration": .2, "immediateRender": False})},{tr:.2f});\n'
            mstate[c] = m
            jump, head = ('#chj', '#chh') if c == 'c' else ('#smj', '#smh')
            if not active:
                js += yoyo(head, 'rotation', 0, -4 if c == 'c' else 4, .7, L0, L1)
                continue
            if m == 'smile':   # talking
                js += yoyo(mid, 'scaleY', .32, 1, .15, k0, k1)
            if pose == 'wave':
                js += yoyo('#chaR' if c == 'c' else '#smfR', 'rotation', cpose[1] if c == 'c' else spose[3], (cpose[1] + 28) if c == 'c' else spose[3] + 40, .3, L0, L1)
            elif pose == 'point':
                js += yoyo('#chaR' if c == 'c' else '#smuL', 'rotation', cpose[1] if c == 'c' else spose[0], (cpose[1] + 9) if c == 'c' else spose[0] - 9, .4, L0, L1)
                js += f'tl.fromTo("{head}",{{rotation:0}},{{rotation:{6 if c == "c" else -6},duration:.3,ease:"power2.out",yoyo:true,repeat:1,repeatDelay:{max(.1, d - 1.6):.2f},immediateRender:false}},{s + .3:.2f});\n'
            elif pose == 'think':
                js += yoyo(head, 'rotation', 0, -7 if c == 'c' else 7, .9, L0, L1)
            elif pose == 'shock':
                js += f'tl.fromTo("{jump}",{{y:0}},{{y:-56,duration:.2,ease:"power2.out",yoyo:true,repeat:1,immediateRender:false}},{s + .1:.2f});\n'
                js += yoyo(head, 'rotation', -2, 2, .07, s + .6, min(s + 1.6, L1), 'none')
            elif pose == 'happy':
                js += yoyo(jump, 'y', 0, -16, .25, L0, L1)
            elif pose == 'explain':
                a = '#chaL' if c == 'c' else '#smfL'
                v = cpose[0] if c == 'c' else spose[1]
                js += yoyo(a, 'rotation', v, v + 22, .5, L0, L1)
                js += yoyo('#chaR' if c == 'c' else '#smfR', 'rotation', cpose[1] if c == 'c' else spose[3], (cpose[1] - 18) if c == 'c' else spose[3] - 22, .62, L0, L1)
            elif pose == 'shrug':
                js += yoyo(jump, 'y', 0, -12, .45, L0, L1)
                js += yoyo(head, 'rotation', 0, 8 if c == 'c' else -8, .9, L0, L1)
            elif pose == 'cheer':
                js += yoyo(jump, 'y', 0, -44, .28, L0, L1, 'power1.out')
        # ---- prop + fx
        if prop != 'none':
            js += f'tl.fromTo("#{p}b",{{scale:0,rotation:{-14 if side == "L" else 14}}},{{scale:1,rotation:0,duration:.5,ease:"back.out(2.4)",immediateRender:false}},{s + .45:.2f});\n'
            js += yoyo(f'#{p}i', 'rotation', -7, 7, .55, s + .95, s + d - .5)
            if si < N - 1:
                js += f'tl.to("#{p}b",{{scale:0,duration:.25,ease:"back.in(2)"}},{s + d - .3:.2f});\n'
        for fw in fx_who:
            fid = f'{p}f{fw[0]}'
            if pose in ('think', 'shock', 'cheer', 'happy'):
                for q in range(3):
                    js += f'tl.fromTo("#{fid}{q}",{{scale:0}},{{scale:1,duration:.3,ease:"back.out(3)",immediateRender:false}},{s + .55 + q * .18:.2f});\n'
                    if pose in ('cheer', 'happy'):
                        js += yoyo(f'#{fid}{q}', 'rotation', 0, 45, .5 + q * .1, s + 1.1, s + d - .4)
        if si < N - 1:
            for j in range(n):
                js += f'tl.to("#{p}r{j}",{{scale:0,opacity:0,duration:.25,ease:"back.in(2)"}},{s + d - .3 + .03 * j:.2f});\n'
        start += d

    # whole-video idle: breathing bob, blinks, cloud drift
    js += yoyo('#chb', 'y', 0, -7, 1.1, 0, total)
    js += yoyo('#smb', 'y', 0, -6, .95, .3, total)
    seed = 7
    for eid in ('#che', '#sme'):
        t = 1.0 + (seed % 5) * .3
        while t < total - .3:
            js += f'tl.fromTo("{eid}",{{scaleY:1}},{{scaleY:.1,duration:.07,ease:"none",yoyo:true,repeat:1,immediateRender:false}},{t:.2f});\n'
            seed = (seed * 1103515245 + 12345) % 2147483648
            t += 2.3 + (seed % 1000) / 700
    for q in range(3):
        js += yoyo(f'#cl{q}', 'x', 0, [60, -50, 40][q], [7, 9, 8][q], 0, total)
    clouds = ''.join(f'<div class="cloud" id="cl{q}" style="left:{x}px;top:{y}px;transform:scale({sz})"></div>'
                     for q, (x, y, sz) in enumerate(((40, 520, .9), (900, 470, .7), (470, 960, .6))))
    seen, sets = set(), ''   # scene elements start in their "from" state, not their CSS state
    for sel, frm in re.findall(r'tl\.fromTo\("(#s\d+[^"]*)",(\{[^{}]*\})', js):
        if sel not in seen:
            seen.add(sel); sets += f'tl.set("{sel}",{frm},0);'
    js = sets + '\n' + js
    return total, PAGE.format(total=total, chibi=CHIBI, stick=STICK, clouds=clouds, body=body, bg0=BG[0],
                              js=js, bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&display=swap" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:{bg0}}}
#sky{{position:absolute;inset:0;background-color:{bg0}}}
#dots{{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.55) 3px,transparent 3.5px);background-size:46px 46px;opacity:.8}}
#glow{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 50% at 50% 34%,rgba(255,255,255,.75),rgba(255,255,255,0))}}
#floor{{position:absolute;left:-120px;top:960px;width:1320px;height:300px;border-radius:50%;background:rgba(255,255,255,.6)}}
.cloud{{position:absolute;width:150px;height:56px;border-radius:28px;background:#fff;opacity:.9;transform-origin:0 0}}
.cloud:before{{content:"";position:absolute;left:26px;top:-34px;width:66px;height:66px;border-radius:50%;background:#fff}}
.cloud:after{{content:"";position:absolute;left:72px;top:-22px;width:50px;height:50px;border-radius:50%;background:#fff}}
.scene{{position:absolute;inset:0}}
.row{{position:absolute;left:0;width:1080px;text-align:center;white-space:nowrap;font-family:"Fredoka",sans-serif;font-weight:700;letter-spacing:0;transform-origin:540px 50%;
  text-shadow:0 4px 0 rgba(255,255,255,.9)}}
.w{{display:inline-block;position:relative;z-index:2}}
.pill{{position:absolute;left:0;top:0;background:#ffe14d;box-shadow:0 5px 0 #f2b400;opacity:0;z-index:1}}
.row{{z-index:2}}
.char{{position:absolute;width:0;height:0}}
.char div{{position:absolute}}
.part{{position:absolute}}
.shadow{{left:-110px;top:-14px;width:220px;height:30px;border-radius:50%;background:rgba(43,35,64,.14)}}
.arm{{width:30px;height:112px;border-radius:15px;background:#ffe2c9;border:6px solid {ink}}}
.arm i{{position:absolute;left:-6px;top:-6px;width:30px;height:34px;border-radius:15px 15px 6px 6px;background:#ff8fb1;border:6px solid {ink}}}
.bone{{width:14px;border-radius:7px;background:{ink}}}
.hand{{position:absolute;left:-6px;bottom:-14px;width:26px;height:26px;border-radius:50%;background:#fff;border:7px solid {ink}}}
.eyes b{{position:absolute;top:0;width:38px;height:52px;border-radius:50%;background:{ink}}}
.eyes b:after{{content:"";position:absolute;left:8px;top:8px;width:14px;height:14px;border-radius:50%;background:#fff}}
.eyes b.dot{{width:16px;height:20px}} .eyes b.dot:after{{display:none}}
.mouth{{position:absolute;background:#7a2338;border:5px solid {ink};border-radius:4px 4px 20px 20px;transform-origin:50% 0;transform:scaleY(.32)}}
.bub{{position:absolute;width:240px;height:250px;transform-origin:120px 220px}}
.icon{{position:absolute;left:45px;top:39px;width:150px;height:150px}}
.fx{{position:absolute;width:120px;height:120px}}
.fx i{{position:absolute;border-radius:50%;background:#fff;border:5px solid {ink};transform:scale(0)}}
.fx b{{position:absolute;width:12px;height:44px;border-radius:6px;background:#ff4f8b;transform-origin:6px 80px}}
.fx .spark{{position:absolute;transform:scale(0)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="sky"></div><div id="dots"></div><div id="glow"></div>{clouds}<div id="floor"></div></div>
<div id="cast" class="clip" data-start="0" data-duration="{total}" data-track-index="1">
{chibi}
{stick}
</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''.replace('{ink}', INK)


def main():
    ap = argparse.ArgumentParser(description='Style 24 chibi + stick man explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm24.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
