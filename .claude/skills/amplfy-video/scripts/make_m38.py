#!/usr/bin/env python3
"""Style 38: Kawaii Makanan (cute food with faces). Silent 1:1 (1080x1080) explainer, no footage.
Look: candy-pastel backgrounds with tiny sprinkles, chunky rounded Mochiy Pop One text with a white sticker edge at
the top, and one to three original cute food characters (big eyes, blush, tiny mouth, thick cocoa outline)
standing on a soft spot at the bottom.
Motion: the food keeps hopping with squash and stretch (its shadow shrinks as it rises), blinks, and shows its
mood with little emotes (floating hearts, sweat drop, tears, anger puff, Zz, sparkles). Words hop in one by one.
A new scene floods in as a colour circle from the food.
Use for: F&B, food facts, menus, fun explainers about anything (the food "tells" it).

Usage: python3 scripts/make_m38.py --content content.json [--out engine/m38.html]
Then: python3 scripts/make_offline.py engine/m38.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m38.html --start 0 --end <total> -o ../results/motion/38_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes.
Each scene:
  lines    1-6 short lines of text (top of the frame). A line is a string, or an object:          required
             text             the words                                                      required
             color            text colour: name (brown, pink, red, orange, green, blue, purple, black) or #hex
             highlight        a word/phrase inside text, put on a coloured blob             optional
             highlight_color  blob colour                                                   default pink
  food     one food or a list of up to 3: durian | nasi | telur | teh | donut | pisang | roti | aiskrim | kek |
           tembikai | cili | epal                          default: one food, rotating through a cheerful set
  mood     one mood, or a list matching "food": happy | love | shocked | sad | angry | sleepy | wink
           default: a scene whose text has "?" or "!" is shocked, otherwise happy / love / wink in turn
  bg       background: pink | mint | butter | lilac | peach | sky        default: rotates scene by scene
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway in candy-pastel kawaii style (white rounded stickers with a cocoa outline, pink
           track, Mochiy Pop One) in the middle of the frame: the food shrinks to the bottom (still hopping and
           blinking), the lines (1-2) become a compact title at the top. Food is the only other field in that
           area, so it shrinks rather than going away. +2.4 s on the default scene length.          optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
Example:
  {"scenes":[
    {"food":"durian","mood":"shocked","lines":["Kalau durian","hilang?"]},
    {"food":["pisang","epal"],"mood":["sad","love"],"lines":[{"text":"Buah lain jadi raja","highlight":"raja"}]}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length (all lines share one size); anything that
cannot fit at the minimum size is cut with "…" (about 120 characters per scene is comfortable).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Mochiy Pop One advance widths at 100px (measured in Chromium)
WM = json.loads(r'''{" ":22.9,"!":38.4,"\"":50.3,"#":97.6,"$":70.5,"%":94.3,"&":85.8,"'":33,"(":44.2,")":42.9,"*":46.8,"+":93,",":27.3,"-":46.9,".":29.1,"/":39,"0":76.5,"1":66.8,"2":73.5,"3":76.3,"4":75,"5":77.4,"6":71,"7":75.1,"8":75.2,"9":76.8,":":29.1,";":29.1,"<":61.1,"=":90.6,">":58.6,"?":92.5,"@":102.6,"A":86.8,"B":83.3,"C":89.2,"D":79.7,"E":83.9,"F":84.1,"G":91.9,"H":87.5,"I":29,"J":72.9,"K":84.7,"L":83,"M":98.1,"N":91.5,"O":91.7,"P":82.2,"Q":91,"R":87,"S":78.9,"T":88.3,"U":82.8,"V":88.8,"W":97.8,"X":93.6,"Y":92.9,"Z":85.9,"[":42.4,"\\":39,"]":41.7,"^":61.9,"_":65.8,"`":60,"a":72.9,"b":67.3,"c":65.7,"d":66,"e":68.8,"f":56.2,"g":61.9,"h":65.7,"i":26.4,"j":57.6,"k":63.1,"l":46.2,"m":91.6,"n":67.9,"o":69.2,"p":70.5,"q":69.8,"r":50.1,"s":66.2,"t":58.7,"u":68.9,"v":71.3,"w":90.9,"x":75.6,"y":72.8,"z":71.4,"{":35.4,"|":33.6,"}":35.4,"~":93.8,"…":100,"é":68.8,"è":68.8,"à":72.9,"â":72.9,"ê":68.8,"î":25.1,"ô":69.2,"û":68.9,"ç":65.7,"ñ":67.9,"ü":68.9,"ö":69.2,"ä":72.9,"É":83.9,"È":83.9,"À":86.8,"’":25.9,"‘":25.9,"“":52.4,"”":52.4,"–":52.9,"—":101.3,"•":38.3}''')
COCOA = '#4a2c2a'
COLORS = {'brown': COCOA, 'pink': '#e8457f', 'red': '#e03b3b', 'orange': '#ee7a12', 'green': '#2f9e5b',
          'blue': '#3577e0', 'purple': '#8a4fd8', 'violet': '#8a4fd8', 'black': '#2a2230', 'yellow': '#ffd23f',
          'white': '#ffffff', 'grey': '#8d8590', 'gray': '#8d8590'}
BGS = {'pink': ('#ffd9e6', '#ffb8d0'), 'mint': ('#cff5e4', '#9fe6c6'), 'butter': ('#fff2ba', '#ffe27a'),
       'lilac': ('#e8defe', '#cdb9fb'), 'peach': ('#ffe2cc', '#ffc49c'), 'sky': ('#d6edff', '#a9d6ff')}
BG_ORDER = ['pink', 'mint', 'butter', 'lilac', 'peach', 'sky']
FOODS = ('durian', 'nasi', 'telur', 'teh', 'donut', 'pisang', 'roti', 'aiskrim', 'kek', 'tembikai', 'cili', 'epal')
FOOD_ORDER = ['donut', 'telur', 'aiskrim', 'roti', 'teh', 'pisang', 'kek', 'epal']
MOODS = ('happy', 'love', 'shocked', 'sad', 'angry', 'sleepy', 'wink')
TEXT_W, TEXT_TOP, TEXT_H = 960, 64, 420
BR_TOP, BR_H, BR_BOX = 40, 150, (90, 200, 900, 580)   # b-roll scene: compact title, cutaway box, food small below
THEME = dict(font='"Mochiy Pop One",sans-serif', ink=COCOA, accent='#e8457f', accent2='#ff9ec4', warm='#ee7a12', gold='#ffd23f',
             ok='#5fd3a0', card='#ffffff', card_line=COCOA, line='#ffc8dc', muted=COCOA, paper='#fff6fa', paper_dot='#ffd9e6',
             paper_line=COCOA, wave='#a9d6ff', shadow='0 9px 0 rgba(74,44,42,.22)', drop='drop-shadow(0 6px 0 rgba(74,44,42,.22))',
             radius=.34, stroke=1.4, ease_in='back.out(2.6)', label_weight=400, year_weight=400, tracking='0',
             measure=lambda t, px, wt: wd(t, px))
BR_CSS = '.br-tile{border-width:5px}.br-panel{border:5px solid ' + COCOA + '}\n'


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'violet'))} or a hex like #e8457f")


def wd(text, px):
    return sum(WM.get(c, 90) for c in text) * px / 100 * 1.02


def one_or_list(v, allowed, where, name, maxn=3):
    if v is None: return None
    vals = v if isinstance(v, list) else [v]
    if not 1 <= len(vals) <= maxn: die(f'{where}: "{name}" must be one name or a list of 1-{maxn}')
    out = []
    for x in vals:
        s = str(x).strip().lower()
        if s not in allowed: die(f'{where}: "{name}" value "{x}" must be one of {", ".join(allowed)}')
        out.append(s)
    return out


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out, auto_m = [], 0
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
            if len(text) > 120: text = text[:119].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'col': color(ln.get('color'), lw) or COCOA, 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or '#ff6fa5'})
        food = one_or_list(sc.get('food'), FOODS, w, 'food') or [FOOD_ORDER[(i - 1) % len(FOOD_ORDER)]]
        mood = one_or_list(sc.get('mood'), MOODS, w, 'mood')
        if mood and len(mood) not in (1, len(food)): die(f'{w}: "mood" must be one mood or a list with one mood per food ({len(food)})')
        if not mood:
            alltext = ' '.join(m['text'] for m in items)
            if '?' in alltext or '!' in alltext: mood = ['shocked']
            else: mood = [('happy', 'love', 'wink')[auto_m % 3]]; auto_m += 1
        if len(mood) == 1 and len(food) > 1:   # vary a single mood a little across several foods
            alt = {'happy': 'wink', 'love': 'happy', 'wink': 'happy', 'shocked': 'shocked', 'sad': 'sad', 'angry': 'shocked', 'sleepy': 'happy'}
            mood = [mood[0] if k % 2 == 0 else alt[mood[0]] for k in range(len(food))]
        bg = sc.get('bg')
        if bg is not None:
            bg = str(bg).strip().lower()
            if bg not in BGS: die(f'{w}: "bg" must be one of {", ".join(BGS)}')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'food': food, 'broll': broll, 'mood': mood, 'bg': bg or BG_ORDER[(i - 1) % len(BG_ORDER)]})
    return out


# ---------------------------------------------------------------- text
def words_of(m):
    t, a, b = m['text'], -1, -1
    if m['hl']:
        a = t.lower().index(m['hl'].lower()); b = a + len(m['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px):
    rows, cur, cw = [], [], 0
    sp = wd(' ', px) + px * 0.18
    for wt, hl in words:
        ext = px * 0.3 if hl else 0
        ww = wd(wt, px) + ext
        if ww > TEXT_W:
            while len(wt) > 1 and wd(wt + '…', px) + ext > TEXT_W: wt = wt[:-1]
            wt += '…'; ww = wd(wt, px) + ext
        if cur and cw + sp + ww > TEXT_W:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def fit_scene(lines, th=TEXT_H):
    lw = [words_of(m) for m in lines]
    px = 96
    while True:
        wrapped = [wrap(w, px) for w in lw]
        nrows = sum(len(r) for r in wrapped)
        whole = all(wd(wt, px) + (px * .3 if hl else 0) <= TEXT_W for w in lw for wt, hl in w)
        if (nrows * px * 1.28 <= th and whole) or px <= 34: break
        px -= 2
    maxrows = int(th / (px * 1.28))
    if nrows > maxrows:   # cut: keep rows in order up to the limit, last kept row ends with …
        left, cut = maxrows, []
        for r in wrapped:
            if left <= 0: break
            keep = r[:left]; left -= len(keep); cut.append(keep)
        last = cut[-1][-1]
        while len(last) > 1 and wd(' '.join(x[0] for x in last) + '…', px) > TEXT_W: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?') + '…'
        wrapped = cut
    return px, wrapped


# ---------------------------------------------------------------- food art (viewBox 0 0 300 300, sits on y=290)
def O(w=6):
    return f'stroke="{COCOA}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'


def food_svg(kind):
    """Return (body svg, face centre x, y, face scale)."""
    if kind == 'donut':
        b = (f'<path d="M150 70A110 104 0 1 0 150.1 70ZM150 112A26 22 0 1 1 149.9 112Z" fill="#f2b36a" fill-rule="evenodd" {O()}/>'
             f'<path d="M62 150Q60 92 150 82Q240 92 238 150Q236 176 214 170Q200 196 178 178Q160 200 140 180Q118 198 104 176Q78 186 62 150Z'
             f'M150 112A26 22 0 1 1 149.9 112Z" fill="#ff8fbe" fill-rule="evenodd" {O(5)}/>'
             + ''.join(f'<rect x="{x}" y="{y}" width="16" height="6" rx="3" fill="{c}" transform="rotate({r} {x + 8} {y + 3})"/>'
                       for x, y, r, c in ((86, 128, 30, '#fff'), (114, 100, -20, '#7fd3ff'), (186, 104, 40, '#ffe066'), (206, 138, -30, '#fff'),
                                          (98, 156, -50, '#ffe066'), (196, 160, 15, '#7fd3ff'), (150, 96, 80, '#fff'))))
        return b, 150, 222, 0.85
    if kind == 'telur':
        b = (f'<path d="M64 196C40 150 70 96 120 92C150 60 214 72 230 112C276 128 274 196 236 222C212 262 140 270 104 246C76 240 62 222 64 196Z" fill="#ffffff" {O()}/>'
             f'<circle cx="152" cy="170" r="66" fill="#ffc531" {O()}/><ellipse cx="128" cy="140" rx="16" ry="10" fill="#fff" opacity=".7"/>')
        return b, 152, 178, 0.9
    if kind == 'nasi':
        b = (f'<path d="M58 150Q60 70 150 66Q240 70 242 150Z" fill="#ffffff" {O()}/>'
             + ''.join(f'<ellipse cx="{x}" cy="{y}" rx="7" ry="4" fill="#efe9e0" transform="rotate({r} {x} {y})"/>' for x, y, r in ((100, 110, 20), (130, 90, -30), (180, 96, 40), (206, 124, -10), (84, 134, 60)))
             + f'<path d="M40 150H260Q256 250 150 262Q44 250 40 150Z" fill="#6fb8ff" {O()}/>'
             f'<path d="M60 182H240" stroke="#ffffff" stroke-width="8" stroke-dasharray="14 12" opacity=".8"/><rect x="110" y="258" width="80" height="22" rx="8" fill="#4f9de8" {O(5)}/>')
        return b, 150, 205, 0.9
    if kind == 'teh':
        b = (f'<path d="M222 140C272 140 272 220 214 222" fill="none" {O(26)}/><path d="M222 140C272 140 272 220 214 222" fill="none" stroke="#ff9f7a" stroke-width="14" stroke-linecap="round"/>'
             f'<path d="M58 112H236V230Q236 280 186 280H108Q58 280 58 230Z" fill="#ff9f7a" {O()}/>'
             f'<ellipse cx="147" cy="112" rx="89" ry="20" fill="#c98a55" {O()}/><ellipse cx="128" cy="108" rx="30" ry="6" fill="#e9b989"/>'
             f'<g class="steam"><path d="M110 82q-14 -20 0 -40t0 -36M150 78q-14 -20 0 -40t0 -36M190 82q-14 -20 0 -40t0 -36" fill="none" stroke="#ffffff" stroke-width="9" stroke-linecap="round" opacity=".85"/></g>')
        return b, 147, 196, 0.85
    if kind == 'pisang':
        b = (f'<path d="M50 120Q46 250 170 262Q252 266 268 206Q262 196 248 200Q220 232 172 226Q96 214 84 118Q80 96 66 96Q50 98 50 120Z" fill="#ffe066" {O()}/>'
             f'<path d="M56 98L58 72Q66 66 74 72L70 98Z" fill="#8a6b3c" {O(5)}/><path d="M86 140Q100 214 170 222" fill="none" stroke="#f2c230" stroke-width="7" stroke-linecap="round"/>')
        return b, 150, 222, 0.75
    if kind == 'roti':
        b = (f'<path d="M64 270V146Q34 136 40 100Q50 54 104 62Q150 30 196 62Q250 54 260 100Q266 136 236 146V270Q236 282 224 282H76Q64 282 64 270Z" fill="#d6914f" {O()}/>'
             f'<path d="M84 258V140Q62 130 66 106Q74 78 110 84Q150 56 190 84Q226 78 234 106Q238 130 216 140V258Z" fill="#ffe1a6"/>')
        return b, 150, 180, 0.95
    if kind == 'aiskrim':
        b = (f'<path d="M92 150L150 290L208 150Z" fill="#eaa75c" {O()}/>'
             f'<path d="M112 170L176 240M132 158L188 212M160 154L196 188M188 162L124 232M168 158L112 206M140 156L104 184" stroke="#c98340" stroke-width="5" stroke-linecap="round"/>'
             f'<path d="M74 150A76 76 0 1 1 226 150Q228 172 208 168Q206 194 186 182Q170 170 160 172Q150 196 132 176Q118 166 106 170Q84 178 82 162Q72 160 74 150Z" fill="#ffb3cf" {O()}/>'
             f'<circle cx="150" cy="52" r="16" fill="#ff4d6d" {O(5)}/><path d="M152 38Q160 18 176 14" fill="none" {O(5)}/>')
        return b, 150, 122, 0.85
    if kind == 'kek':
        b = (f'<path d="M50 150L190 92L252 140V262H50Z" fill="#fff3e2" {O()}/>'
             f'<path d="M50 150H252V262H50Z" fill="#ffd9a8" {O()}/><path d="M50 196H252" stroke="#ff8fb8" stroke-width="16"/>'
             f'<path d="M50 150H252Q252 172 232 168Q220 186 200 170Q184 186 166 170Q150 188 132 170Q114 186 98 170Q80 184 66 168Q50 172 50 150Z" fill="#ffffff" {O(5)}/>'
             f'<circle cx="190" cy="98" r="22" fill="#ff4d6d" {O(5)}/><path d="M192 78Q196 56 214 50" fill="none" {O(5)}/>'
             f'<rect x="50" y="150" width="202" height="112" fill="none" {O()}/>')
        return b, 150, 232, 0.8
    if kind == 'tembikai':
        b = (f'<path d="M30 120H270A120 120 0 0 1 30 120Z" fill="#3fae5a" {O()}/><path d="M48 120H252A102 102 0 0 1 48 120Z" fill="#eaffd8"/>'
             f'<path d="M60 120H240A90 90 0 0 1 60 120Z" fill="#ff5d73"/>'
             + ''.join(f'<ellipse cx="{x}" cy="{y}" rx="5" ry="8" fill="{COCOA}"/>' for x, y in ((92, 140), (208, 140), (116, 176), (184, 176)))
             + f'<path d="M30 120H270" {O()}/>')
        return b, 150, 152, 0.8
    if kind == 'cili':
        b = (f'<path d="M190 70Q250 90 236 160Q218 250 120 280Q70 290 64 270Q60 256 92 244Q170 210 176 140Q178 100 168 84Z" fill="#ef3b3b" {O()}/>'
             f'<path d="M168 84Q170 60 190 70Q196 40 214 34" fill="none" stroke="#3fae5a" stroke-width="16" stroke-linecap="round"/>'
             f'<path d="M168 84Q170 60 190 70Q196 40 214 34" fill="none" {O(4)}/><path d="M200 110Q214 140 206 170" fill="none" stroke="#ff8a8a" stroke-width="8" stroke-linecap="round"/>')
        return b, 186, 176, 0.7
    if kind == 'epal':
        b = (f'<path d="M150 96C110 66 46 84 46 160C46 236 100 280 150 262C200 280 254 236 254 160C254 84 190 66 150 96Z" fill="#ff5a5f" {O()}/>'
             f'<path d="M150 96Q146 62 160 40" fill="none" {O(8)}/><path d="M160 60Q196 30 226 52Q196 84 160 60Z" fill="#5cc26e" {O(5)}/>'
             f'<ellipse cx="96" cy="140" rx="16" ry="26" fill="#ffffff" opacity=".45" transform="rotate(20 96 140)"/>')
        return b, 150, 186, 0.95
    # durian
    spikes = ''
    import math
    for k in range(18):
        a = 2 * math.pi * k / 18
        cx, cy = 150 + 112 * math.cos(a), 170 + 104 * math.sin(a)
        tx, ty = 150 + 140 * math.cos(a), 170 + 130 * math.sin(a)
        p1 = (150 + 108 * math.cos(a - .14), 170 + 100 * math.sin(a - .14))
        p2 = (150 + 108 * math.cos(a + .14), 170 + 100 * math.sin(a + .14))
        spikes += f'<path d="M{p1[0]:.0f} {p1[1]:.0f}L{tx:.0f} {ty:.0f}L{p2[0]:.0f} {p2[1]:.0f}Z" fill="#a9bf3a" {O(5)}/>'
    b = (spikes + f'<ellipse cx="150" cy="170" rx="114" ry="106" fill="#c3d64e" {O()}/>'
         f'<path d="M150 64Q148 40 162 26" fill="none" stroke="#7a5a32" stroke-width="12" stroke-linecap="round"/>'
         + ''.join(f'<path d="M{x} {y}l8 -12l8 12" fill="none" stroke="#9fb32f" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
                   for x, y in ((80, 150), (200, 132), (110, 240), (206, 230), (150, 104))))
    return b, 150, 180, 0.95


def face_svg(mood, fx, fy, s):
    d = 34 * s
    ex1, ex2, ey = fx - d, fx + d, fy - 6 * s
    o = f'stroke="{COCOA}" stroke-linecap="round" stroke-linejoin="round" fill="none"'
    sw = 6 * s

    def dot(x):
        return f'<ellipse cx="{x:.1f}" cy="{ey:.1f}" rx="{11 * s:.1f}" ry="{13 * s:.1f}" fill="{COCOA}"/><circle cx="{x + 4 * s:.1f}" cy="{ey - 5 * s:.1f}" r="{4.5 * s:.1f}" fill="#fff"/>'

    def heart(x):
        r = 12 * s
        return (f'<path d="M{x:.1f} {ey + r:.1f}C{x - 2.2 * r:.1f} {ey - .4 * r:.1f} {x - .9 * r:.1f} {ey - 1.7 * r:.1f} {x:.1f} {ey - .6 * r:.1f}'
                f'C{x + .9 * r:.1f} {ey - 1.7 * r:.1f} {x + 2.2 * r:.1f} {ey - .4 * r:.1f} {x:.1f} {ey + r:.1f}Z" fill="#ff4d7e" stroke="{COCOA}" stroke-width="{3 * s:.1f}"/>')
    my = fy + 22 * s
    cheeks = (f'<ellipse cx="{ex1 - 14 * s:.1f}" cy="{my - 2 * s:.1f}" rx="{14 * s:.1f}" ry="{8 * s:.1f}" fill="#ff7fa0" opacity=".55"/>'
              f'<ellipse cx="{ex2 + 14 * s:.1f}" cy="{my - 2 * s:.1f}" rx="{14 * s:.1f}" ry="{8 * s:.1f}" fill="#ff7fa0" opacity=".55"/>')
    smile = f'<path d="M{fx - 12 * s:.1f} {my - 3 * s:.1f}Q{fx - 6 * s:.1f} {my + 6 * s:.1f} {fx:.1f} {my - 2 * s:.1f}Q{fx + 6 * s:.1f} {my + 6 * s:.1f} {fx + 12 * s:.1f} {my - 3 * s:.1f}" {o} stroke-width="{sw * .8:.1f}"/>'
    open_smile = f'<path d="M{fx - 15 * s:.1f} {my - 4 * s:.1f}Q{fx:.1f} {my + 22 * s:.1f} {fx + 15 * s:.1f} {my - 4 * s:.1f}Z" fill="#b8344f" stroke="{COCOA}" stroke-width="{4 * s:.1f}"/>'
    eyes, mouth, extra = '', '', ''
    if mood == 'happy':
        eyes = dot(ex1) + dot(ex2); mouth = open_smile
    elif mood == 'love':
        eyes = heart(ex1) + heart(ex2); mouth = smile
    elif mood == 'shocked':
        eyes = ''.join(f'<circle cx="{x:.1f}" cy="{ey:.1f}" r="{16 * s:.1f}" fill="#fff" stroke="{COCOA}" stroke-width="{4.5 * s:.1f}"/><circle cx="{x:.1f}" cy="{ey + 2 * s:.1f}" r="{6.5 * s:.1f}" fill="{COCOA}"/>' for x in (ex1, ex2))
        mouth = f'<ellipse cx="{fx:.1f}" cy="{my + 4 * s:.1f}" rx="{10 * s:.1f}" ry="{13 * s:.1f}" fill="#b8344f" stroke="{COCOA}" stroke-width="{4 * s:.1f}"/>'
    elif mood == 'sad':
        eyes = (dot(ex1) + dot(ex2) + f'<path d="M{ex1 - 14 * s:.1f} {ey - 20 * s:.1f}L{ex1 + 8 * s:.1f} {ey - 26 * s:.1f}M{ex2 + 14 * s:.1f} {ey - 20 * s:.1f}L{ex2 - 8 * s:.1f} {ey - 26 * s:.1f}" {o} stroke-width="{sw * .8:.1f}"/>')
        mouth = f'<path d="M{fx - 12 * s:.1f} {my + 6 * s:.1f}Q{fx:.1f} {my - 6 * s:.1f} {fx + 12 * s:.1f} {my + 6 * s:.1f}" {o} stroke-width="{sw * .8:.1f}"/>'
        extra = ''.join(f'<path class="tear" d="M{x:.1f} {ey + 14 * s:.1f}q{-7 * s:.1f} {12 * s:.1f} 0 {17 * s:.1f}q{7 * s:.1f} {-5 * s:.1f} 0 {-17 * s:.1f}Z" fill="#6cc4ff" stroke="{COCOA}" stroke-width="{2.5 * s:.1f}"/>' for x in (ex1, ex2))
    elif mood == 'angry':
        eyes = (dot(ex1) + dot(ex2) + f'<path d="M{ex1 - 14 * s:.1f} {ey - 26 * s:.1f}L{ex1 + 10 * s:.1f} {ey - 16 * s:.1f}M{ex2 + 14 * s:.1f} {ey - 26 * s:.1f}L{ex2 - 10 * s:.1f} {ey - 16 * s:.1f}" {o} stroke-width="{sw:.1f}"/>')
        mouth = f'<path d="M{fx - 12 * s:.1f} {my + 6 * s:.1f}Q{fx:.1f} {my - 6 * s:.1f} {fx + 12 * s:.1f} {my + 6 * s:.1f}" {o} stroke-width="{sw * .8:.1f}"/>'
        cheeks = cheeks.replace('#ff7fa0', '#ff4545').replace('.55', '.7')
    elif mood == 'sleepy':
        eyes = f'<path d="M{ex1 - 12 * s:.1f} {ey:.1f}Q{ex1:.1f} {ey + 9 * s:.1f} {ex1 + 12 * s:.1f} {ey:.1f}M{ex2 - 12 * s:.1f} {ey:.1f}Q{ex2:.1f} {ey + 9 * s:.1f} {ex2 + 12 * s:.1f} {ey:.1f}" {o} stroke-width="{sw:.1f}"/>'
        mouth = f'<ellipse cx="{fx:.1f}" cy="{my + 2 * s:.1f}" rx="{6 * s:.1f}" ry="{7 * s:.1f}" fill="#b8344f" stroke="{COCOA}" stroke-width="{3.5 * s:.1f}"/>'
    else:  # wink
        eyes = dot(ex1) + f'<path d="M{ex2 - 10 * s:.1f} {ey - 9 * s:.1f}L{ex2 + 8 * s:.1f} {ey:.1f}L{ex2 - 10 * s:.1f} {ey + 9 * s:.1f}" {o} stroke-width="{sw:.1f}" transform="translate({ex2 * 2:.1f} 0) scale(-1 1)"/>'
        mouth = open_smile + f'<ellipse cx="{fx + 4 * s:.1f}" cy="{my + 8 * s:.1f}" rx="{7 * s:.1f}" ry="{5 * s:.1f}" fill="#ff8fa3"/>'
    blink = '' if mood in ('sleepy', 'wink') else ' class="eyes"'
    return f'{cheeks}<g{blink}>{eyes}</g>{mouth}{extra}'


def emote_svg(mood):
    if mood == 'love':
        h = lambda x, y, r, c: (f'<path d="M{x} {y + r}C{x - 2.2 * r} {y - .4 * r} {x - .9 * r} {y - 1.7 * r} {x} {y - .6 * r}'
                                f'C{x + .9 * r} {y - 1.7 * r} {x + 2.2 * r} {y - .4 * r} {x} {y + r}Z" fill="{c}" stroke="{COCOA}" stroke-width="4"/>')
        return h(40, 80, 22, '#ff4d7e') + h(96, 40, 15, '#ff8fb8')
    if mood == 'shocked':
        return f'<path d="M60 14C40 50 30 66 30 80A30 30 0 0 0 90 80C90 66 80 50 60 14Z" fill="#8fd8ff" stroke="{COCOA}" stroke-width="5"/>'
    if mood == 'sad':
        return f'<path d="M20 70q20 -30 40 0t40 0" fill="none" stroke="#7aa7ff" stroke-width="9" stroke-linecap="round"/><path d="M30 100q15 -20 30 0t30 0" fill="none" stroke="#7aa7ff" stroke-width="7" stroke-linecap="round"/>'
    if mood == 'angry':
        return ''.join(f'<path d="M{60 + dx * 12} {60 + dy * 12}Q{60 + dx * 36 - dy * 12} {60 + dy * 36 + dx * 12} {60 + dx * 40} {60 + dy * 40}" fill="none" stroke="#ff4545" stroke-width="12" stroke-linecap="round"/>'
                       for dx, dy in ((1, -1), (-1, -1), (-1, 1), (1, 1)))
    if mood == 'sleepy':
        return (f'<text x="20" y="100" font-family="Mochiy Pop One" font-size="50" fill="#7a6cf0" stroke="{COCOA}" stroke-width="3" paint-order="stroke">Z</text>'
                f'<text x="66" y="54" font-family="Mochiy Pop One" font-size="34" fill="#7a6cf0" stroke="{COCOA}" stroke-width="3" paint-order="stroke">z</text>')
    star = lambda x, y, r: f'<path d="M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}Z" fill="#ffd23f" stroke="{COCOA}" stroke-width="4" stroke-linejoin="round"/>'
    return star(48, 60, 32) + star(98, 30, 17) + star(96, 96, 13)


def sprinkles(seed):
    out = []
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        return seed / 0x7fffffff
    cols = ['#ffffff', '#ff8fbe', '#7fd3ff', '#ffe066', '#9fe6c6', '#c7a6ff']
    for k in range(70):
        x, y, r = rnd() * 1080, rnd() * 1080, int(rnd() * 180)
        c = cols[int(rnd() * len(cols))]
        if rnd() < .7: out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="22" height="8" rx="4" fill="{c}" opacity=".85" transform="rotate({r} {x + 11:.0f} {y + 4:.0f})"/>')
        else: out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="6" fill="{c}" opacity=".85"/>')
    return ''.join(out)


# ---------------------------------------------------------------- build
def build(scenes):
    for sc in scenes:
        chars = sum(len(m['text']) for m in sc['lines'])
        nat = 1.6 + chars / 15 + 0.25 * len(sc['lines'])
        sc['dur'] = sc['seconds'] or round(min(15, max(3, nat)) + (2.4 if sc['broll'] else 0), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    js, layers = [], []
    A = js.append
    start, bcss = 0.0, ''
    for si, sc in enumerate(scenes):
        base, deep = BGS[sc['bg']]
        n = len(sc['food'])
        size = {1: 460, 2: 380, 3: 300}[n]
        xs = {1: [540], 2: [330, 750], 3: [200, 540, 880]}[n]
        ground = 1030
        br = sc['broll']
        tt, th = (BR_TOP, BR_H) if br else (TEXT_TOP, TEXT_H)
        if br:   # food small at the bottom, out of the cutaway's way
            size = {1: 230, 2: 210, 3: 180}[n]
            xs = {1: [540], 2: [170, 910], 3: [170, 540, 910]}[n]
        px, rows = fit_scene(sc['lines'], th)
        lh = px * 1.28
        top = tt + (th - len([r for rr in rows for r in rr]) * lh) / 2
        # text rows
        txt, wi = [], 0
        y = top
        for li, rr in enumerate(rows):
            m = sc['lines'][li]
            for row in rr:
                parts = []
                for wt, hl in row:
                    if hl:
                        parts.append(f'<span class="w hl" id="w{si}_{wi}" style="background:{m["hlc"]};padding:0 {px * .15:.0f}px">{html.escape(wt)}</span>')
                    else:
                        parts.append(f'<span class="w" id="w{si}_{wi}">{html.escape(wt)}</span>')
                    wi += 1
                txt.append(f'<div class="row" style="top:{y:.0f}px;font-size:{px}px;line-height:{lh:.0f}px;color:{m["col"]}">{" ".join(parts)}</div>')
                y += lh
        nwords = wi
        foods, emos = [], []
        for k, (kind, mood) in enumerate(zip(sc['food'], sc['mood'])):
            body, fx, fy, fs = food_svg(kind)
            fid = f'f{si}_{k}'
            left = xs[k] - size / 2
            foods.append(f'<div class="shadow" id="{fid}s" style="left:{xs[k] - size * .32:.0f}px;top:{ground - 22}px;width:{size * .64:.0f}px"></div>'
                         f'<div class="food" id="{fid}" style="left:{left:.0f}px;top:{ground - size:.0f}px;width:{size}px;height:{size}px">'
                         f'<div class="hop" id="{fid}h"><svg width="{size}" height="{size}" viewBox="0 0 300 300" style="overflow:visible">{body}{face_svg(mood, fx, fy, fs)}</svg></div></div>')
            ex = min(xs[k] + size * 0.32, 948)
            emos.append(f'<div class="emo" id="{fid}e" style="left:{ex:.0f}px;top:{ground - size - 30:.0f}px"><svg width="120" height="120" viewBox="0 0 120 120" style="overflow:visible">{emote_svg(mood)}</svg></div>')
        bh, bc, bjs = render_broll(br, si, start, sc['dur'], THEME, BR_BOX)
        bcss = bcss or (bc and bc + BR_CSS)
        A(bjs)
        clip0 = f'circle(0px at {xs[n // 2]}px {ground - size / 2:.0f}px)'
        clip1 = f'circle(1600px at {xs[n // 2]}px {ground - size / 2:.0f}px)'
        layers.append(f'<div class="scene" id="s{si}" style="background:{base};{"" if si == 0 else "clip-path:" + clip0 + ";"}z-index:{si + 1}">'
                      f'<svg class="spr" id="sp{si}" width="1080" height="1080">{sprinkles(si * 97 + 38)}</svg>'
                      f'<div class="blob" style="left:{540 - 520}px;top:{ground - 330}px;background:{deep}"></div>'
                      f'{"".join(foods)}{"".join(emos)}{"".join(txt)}{bh}</div>')
        # ---- timing
        t0 = start
        if si > 0:
            A(f'tl.fromTo("#s{si}",{{clipPath:"{clip0}"}},{{clipPath:"{clip1}",duration:.6,ease:"power2.inOut",immediateRender:false}},{t0:.2f});')
        A(f'tl.fromTo("#sp{si}",{{y:0}},{{y:-60,duration:{sc["dur"] + 0.6:.2f},ease:"none",immediateRender:false}},{t0:.2f});')
        # words hop in
        tw = t0 + (0.3 if si == 0 else 0.45)
        step = min(0.14, max(0.05, (sc['dur'] * 0.45) / max(1, nwords)))
        A(f'tl.fromTo("#s{si} .w",{{opacity:0,y:50,scale:.3}},{{opacity:1,y:0,scale:1,duration:.42,stagger:{step:.3f},ease:"back.out(2.6)",immediateRender:false}},{tw:.2f});')
        # foods drop in, then hop with squash/stretch until the scene ends
        for k, mood in enumerate(sc['mood']):
            fid = f'f{si}_{k}'
            tin = t0 + 0.15 + k * 0.15
            A(f'tl.fromTo("#{fid}",{{y:-700}},{{y:0,duration:.55,ease:"bounce.out",immediateRender:false}},{tin:.2f});')
            A(f'tl.fromTo("#{fid}s",{{opacity:0,scaleX:.3}},{{opacity:1,scaleX:1,duration:.5,ease:"power2.out",immediateRender:false}},{tin:.2f});')
            per = {'sleepy': 1.3, 'sad': 1.1, 'angry': 0.55, 'shocked': 0.6}.get(mood, 0.75)
            hgt = {'sleepy': 18, 'sad': 22, 'angry': 40, 'shocked': 70}.get(mood, 60)
            t = tin + 0.75 + k * per / 3
            end = t0 + sc['dur'] + 0.3
            while t + per < end:
                up = per * 0.42
                A(f'tl.fromTo("#{fid}h",{{y:0,scaleX:1,scaleY:1}},{{y:{-hgt},scaleX:.94,scaleY:1.07,duration:{up:.3f},ease:"power2.out",immediateRender:false}},{t:.3f});')
                A(f'tl.fromTo("#{fid}h",{{y:{-hgt},scaleX:.94,scaleY:1.07}},{{y:0,scaleX:1,scaleY:1,duration:{up:.3f},ease:"power2.in",immediateRender:false}},{t + up:.3f});')
                A(f'tl.fromTo("#{fid}h",{{scaleX:1,scaleY:1}},{{scaleX:1.12,scaleY:.86,duration:{per * .08:.3f},yoyo:true,repeat:1,ease:"power1.out",immediateRender:false}},{t + 2 * up:.3f});')
                A(f'tl.fromTo("#{fid}s",{{scaleX:1,opacity:1}},{{scaleX:.7,opacity:.6,duration:{up:.3f},yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t:.3f});')
                t += per
            # blinks
            tb = tin + 1.4 + k * 0.5
            while tb < end - 0.3:
                A(f'tl.fromTo("#{fid} .eyes",{{scaleY:1}},{{scaleY:.1,duration:.07,yoyo:true,repeat:1,transformOrigin:"50% 50%",immediateRender:false}},{tb:.2f});')
                tb += 2.6 + 0.4 * k
            # emote pops and floats
            A(f'tl.fromTo("#{fid}e",{{opacity:0,scale:.2,rotation:-25}},{{opacity:1,scale:1,rotation:0,duration:.45,ease:"back.out(2.5)",immediateRender:false}},{tin + 0.7:.2f});')
            reps = max(1, int((sc['dur'] - 1.4) / 0.7)) | 1
            A(f'tl.fromTo("#{fid}e",{{y:0}},{{y:-18,duration:.7,yoyo:true,repeat:{reps},ease:"sine.inOut",immediateRender:false}},{tin + 1.15:.2f});')
            if sc['food'][k] == 'teh':
                A(f'tl.fromTo("#{fid} .steam",{{y:0,opacity:.9}},{{y:-14,opacity:.4,duration:.8,yoyo:true,repeat:{max(1, int(sc["dur"] / .8)) | 1},ease:"sine.inOut",immediateRender:false}},{tin:.2f});')
        start += sc['dur']

    page = (PAGE.replace('{TOTAL}', str(total)).replace('{LAYERS}', '\n'.join(layers)).replace('{JS}', '\n'.join(j for j in js if j))
            .replace('{BCSS}', bcss))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Mochiy+Pop+One&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#ffd9e6;font-family:"Mochiy Pop One",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden}
.scene{position:absolute;inset:0;overflow:hidden}
.spr{position:absolute;left:0;top:0;height:1180px}
.blob{position:absolute;width:1040px;height:700px;border-radius:50%;opacity:.55}
.food{position:absolute}
.hop{position:absolute;inset:0;transform-origin:50% 100%}
.shadow{position:absolute;height:34px;border-radius:50%;background:rgba(74,44,42,.18)}
.emo{position:absolute;width:120px;height:120px;opacity:0}
.row{position:absolute;left:0;width:1080px;text-align:center;white-space:nowrap}
.w{display:inline-block;margin:0 .09em;text-shadow:0 0 0 #fff,4px 0 0 #fff,-4px 0 0 #fff,0 4px 0 #fff,0 -4px 0 #fff,3px 3px 0 #fff,-3px 3px 0 #fff,3px -3px 0 #fff,-3px -3px 0 #fff,0 9px 0 rgba(74,44,42,.22)}
.hl{line-height:1.12;color:#fff;border-radius:999px;text-shadow:0 4px 0 rgba(74,44,42,.35);box-shadow:0 6px 0 rgba(74,44,42,.18)}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
{LAYERS}
</div>
</div>
<script>
window.__timelines=window.__timelines||{};
const tl=gsap.timeline({paused:true});
{JS}
tl.to({},{duration:.01},{TOTAL}-.01);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 38 Kawaii Makanan explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm38.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
