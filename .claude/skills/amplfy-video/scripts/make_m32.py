#!/usr/bin/env python3
"""Style 32: comic-panel explainer (no footage, silent), 1:1 1080x1080.
A comic page on halftone paper. Every scene is one page of two panels that slam in one after the other: an ART
panel (a cartoon character in a pose and/or a big prop, over rotating sunburst rays, with a sound-effect burst like
"POW!") and a TEXT panel (the lines, as narration or as a speech bubble). Bangers font, thick black ink, flat colours.
Panels fly off at the end of each page. Art and text never share a panel, so they cannot collide.

Usage: python3 scripts/make_m32.py --content content.json [--out engine/m32.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m32.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene (one comic page):
  lines      1-6 short lines (shown in capitals)                                   required
  seconds    page length, 2-15                                                     optional; default from text amount
  character  abang | kakak | pakcik | none                                         optional; default rotates
  pose       talk | point | cheer | shock | think | sad                            optional; default rotates
  object     a big prop: pump | durian | money | bulb | clock | chart | globe | truck | bomb | heart | house | oil
             (with a character it stands beside them; with "character": "none" it fills the panel)   optional
  sound      sound-effect word in the burst, e.g. "POW!", "DUSH!", "ALAMAK!" (max 12 chars); "" = no burst
                                                                                    optional; default rotates
  caption    small yellow narrator box on the art panel, e.g. "SEMENTARA ITU..."  optional
  speech     true = the lines are a speech bubble from the character; false = narration panel   default false
  broll      an animated cutaway in comic ink (white tiles, thick black outlines, Bangers) on the art panel, which grows;
             the character shrinks to the panel's bottom-left corner and keeps posing; the lines (1-2) become a compact
             text panel. It takes the place of "object" (same spot), so a scene has object OR broll. No sound burst
             unless "sound" is given (then small, top-left). +2.4 s on the default page length.  optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
A line is a string, or an object:
  text             the words                                                       required
  color            black | red | blue | green | orange | purple | pink | yellow | white | "#rrggbb"   default black
  highlight        a word/phrase inside text, drawn in highlight_color with an ink outline
  highlight_color  colour of that word                                             default red
Example:
  {"scenes": [
    {"lines": ["Harga petrol", {"text": "naik lagi!", "highlight": "naik"}], "character": "abang", "pose": "shock",
     "object": "pump", "sound": "ALAMAK!", "caption": "PAGI ISNIN..."},
    {"lines": ["Kenapa jadi macam ni?"], "character": "kakak", "pose": "think", "speech": true},
    {"lines": ["Minyak dunia mahal"], "character": "none", "object": "oil", "sound": "BOOM!"}]}
A scene with only "lines" still gets a character, pose and sound (they rotate for variety).
Rules: any total length (no limit). Text size is computed from the measured width of every line so nothing leaves its
panel; below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'black': '#111111', 'red': '#e8412c', 'blue': '#2b5fc7', 'green': '#2f9e44', 'orange': '#f27d16',
          'purple': '#7b3fc4', 'pink': '#e5539b', 'yellow': '#ffd93b', 'white': '#ffffff', 'grey': '#6d6d6d', 'gray': '#6d6d6d'}
INK = '#111111'
CHARS = ['abang', 'kakak', 'pakcik']
POSES = ['talk', 'point', 'cheer', 'shock', 'think', 'sad']
OBJECTS = ['pump', 'durian', 'money', 'bulb', 'clock', 'chart', 'globe', 'truck', 'bomb', 'heart', 'house', 'oil']
SOUNDS = ['POW!', 'DUSH!', 'WOW!', 'ZAP!', 'BAM!', 'PANG!']
DEFAULT_ART = [('abang', 'talk', None), ('kakak', 'point', None), ('none', None, 'bulb'), ('pakcik', 'think', None),
               ('abang', 'shock', None), ('kakak', 'cheer', None), ('pakcik', 'sad', None), ('none', None, 'globe')]
# art-panel backgrounds: (ray colour A, ray colour B)
BGS = [('#4fb3ff', '#7cc8ff'), ('#ff6b5e', '#ff8f84'), ('#ffcf3a', '#ffe07a'), ('#8f6bff', '#a98cff'),
       ('#30c39e', '#5dd6b6'), ('#ff8f3a', '#ffab6b')]
BURST = [('#ffe14d', '#e8412c'), ('#ffffff', '#2b5fc7'), ('#ff5a8a', '#ffe14d'), ('#7cf0c6', '#7b3fc4')]

# Bangers advance widths at 100px, chars 32..126 (measured in Chromium; lowercase renders as capitals)
_C = ''.join(chr(i) for i in range(32, 127))
_T = ('20 26 42 63 44 80 54 20 33 33 42 33 20 36 21 55 47 32 47 46 46 45 48 34 52 49 20 26 32 35 29 44 99 43 43 41 44 34 34 '
      '50 44 20 28 46 30 62 45 49 38 53 44 43 36 42 38 60 41 38 43 32 51 31 40 40 36 43 43 41 44 34 34 50 44 20 28 46 30 62 '
      '45 49 38 53 44 43 36 42 38 60 41 38 43 28 25 27 42')
W = dict(zip(_C, map(int, _T.split())))
TRACK = 0.03   # letter-spacing in em
THEME = dict(font='"Bangers",sans-serif', ink=INK, accent='#e8412c', accent2='#2b5fc7', warm='#f27d16', gold='#ffd93b',
             ok='#2f9e44', card='#ffffff', card_line=INK, line='#111111', muted=INK, paper='#fff3c4', paper_dot='#f2c14e',
             paper_line=INK, wave='#2b5fc7', shadow='8px 8px 0 #111', drop='drop-shadow(4px 4px 0 #111)', radius=.06,
             stroke=1.6, ease_in='back.out(2.6)', label_weight=400, year_weight=400, tracking='.03em',
             measure=lambda t, px, wt: width(t, px))
BR_CSS = '.br-tile{border-width:6px}.br-panel{border:6px solid #111}.br-dot{box-shadow:4px 4px 0 #111}\n'


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return (sum(W.get(c, 50) for c in text) * px / 100 + TRACK * px * len(text)) * 1.04


def fit(text, maxw, best, minimum):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #e8412c")


def choice(v, where, options, field):
    if v is None: return None
    s = str(v).strip().lower()
    if s not in options: die(f'{where}: "{field}" must be one of {", ".join(options)} (got "{v}")')
    return s


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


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
            items.append({'text': ' '.join(str(ln['text']).split()).upper(), 'color': color(ln.get('color'), lw) or INK,
                          'hl': ' '.join(str(ln['highlight']).split()).upper() if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['red']})
        ch = choice(sc.get('character'), w, CHARS + ['none'], 'character')
        pose = choice(sc.get('pose'), w, POSES, 'pose')
        obj = choice(sc.get('object'), w, OBJECTS, 'object')
        snd = sc.get('sound')
        if snd is False: snd = ''
        snd = short(snd, f'{w} "sound"', 12)
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and obj: die(f'{w}: use only one of "object" or "broll" (the b-roll takes the object\'s place)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact text panel)')
        if broll and ch is None: ch = CHARS[(i - 1) % len(CHARS)]
        if broll and snd is None: snd = ''
        sp = sc.get('speech', False)
        if not isinstance(sp, bool): die(f'{w}: "speech" must be true or false')
        # defaults: rotate through a few looks so a lines-only video still varies
        dch, dpose, dobj = DEFAULT_ART[(i - 1) % len(DEFAULT_ART)]
        if ch is None and obj is None: ch, obj = dch, dobj
        if ch is None: ch = 'abang' if obj is None else 'none'
        if ch != 'none' and pose is None: pose = dpose or POSES[(i - 1) % len(POSES)]
        if ch == 'none' and obj is None and not broll: obj = OBJECTS[(i - 1) % len(OBJECTS)]
        if ch == 'none' and sp: sp = False     # nobody to speak; fall back to narration
        out.append({'lines': items, 'seconds': secs, 'ch': ch, 'pose': pose, 'obj': obj,
                    'sound': SOUNDS[(i - 1) % len(SOUNDS)] if snd is None else snd.upper(),
                    'cap': short(sc.get('caption'), f'{w} "caption"', 40), 'speech': sp, 'broll': broll})
    return out


# ---------------------------------------------------------------- drawings (inline SVG, thick comic ink)
SK = f'stroke="{INK}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"'
LOOK = {'abang': dict(skin='#f2c19a', shirt='#e8412c', pants='#2b5fc7'),
        'kakak': dict(skin='#e8b48a', shirt='#20a39e', pants='#3b3b6b', scarf='#c94fa0'),
        'pakcik': dict(skin='#d9a074', shirt='#3c9a4a', pants='#5a4a3a')}
# arm angles (degrees, 0 = hanging down; left arm + = outward, right arm - = outward)
ARMS = {'talk': (14, -62), 'point': (10, -98), 'cheer': (150, -150), 'shock': (165, -165), 'think': (-38, -168), 'sad': (4, -4)}


def arm(p, side, x, c):
    return (f'<g id="{p}{side}"><line x1="{x}" y1="250" x2="{x}" y2="362" stroke="{INK}" stroke-width="46" stroke-linecap="round"/>'
            f'<line x1="{x}" y1="250" x2="{x}" y2="362" stroke="{c["shirt"]}" stroke-width="32" stroke-linecap="round"/>'
            f'<circle cx="{x}" cy="372" r="21" fill="{c["skin"]}" {SK}/></g>')


def face(p, ch, pose, c):
    o = ''
    if ch == 'kakak':     # headscarf: back drape, then the face oval
        o += (f'<path d="M200 56 C116 56 100 132 108 196 C112 232 120 262 150 270 L250 270 C280 262 288 232 292 196 '
              f'C300 132 284 56 200 56 Z" fill="{c["scarf"]}" {SK}/>'
              f'<ellipse cx="200" cy="156" rx="66" ry="74" fill="{c["skin"]}" {SK}/>'
              f'<path d="M136 120 Q200 70 264 120" fill="none" stroke="{INK}" stroke-width="5" opacity=".35"/>')
    else:
        o += f'<circle cx="200" cy="150" r="78" fill="{c["skin"]}" {SK}/>'
        o += f'<ellipse cx="121" cy="158" rx="12" ry="18" fill="{c["skin"]}" {SK}/><ellipse cx="279" cy="158" rx="12" ry="18" fill="{c["skin"]}" {SK}/>'
        if ch == 'abang':
            o += (f'<path d="M122 140 Q118 68 200 64 Q282 68 278 140 L262 110 L248 128 L232 98 L214 122 L196 94 L178 122 '
                  f'L160 100 L146 128 L136 108 Z" fill="#1d1d1d" {SK}/>')
        else:   # pakcik: white cap, grey sides, moustache and glasses
            o += (f'<path d="M128 116 Q130 62 200 60 Q270 62 272 116 Z" fill="#fafafa" {SK}/>'
                  f'<path d="M126 124 Q122 150 130 168 M274 124 Q278 150 270 168" fill="none" stroke="#9a9a9a" stroke-width="12" stroke-linecap="round"/>')
    eyes = f'<g id="{p}ey">'
    if pose == 'shock':
        eyes += (f'<circle cx="170" cy="146" r="17" fill="#fff" {SK}/><circle cx="230" cy="146" r="17" fill="#fff" {SK}/>'
                 f'<circle cx="170" cy="146" r="5" fill="{INK}"/><circle cx="230" cy="146" r="5" fill="{INK}"/>')
    else:
        dx, dy = (6, -6) if pose == 'think' else (0, 0)
        eyes += (f'<ellipse cx="{172 + dx}" cy="{146 + dy}" rx="9" ry="13" fill="{INK}"/><ellipse cx="{228 + dx}" cy="{146 + dy}" rx="9" ry="13" fill="{INK}"/>'
                 f'<circle cx="{175 + dx}" cy="{141 + dy}" r="3.5" fill="#fff"/><circle cx="{231 + dx}" cy="{141 + dy}" r="3.5" fill="#fff"/>')
    eyes += '</g>'
    if ch == 'pakcik':
        eyes += (f'<circle cx="170" cy="146" r="24" fill="none" stroke="{INK}" stroke-width="5"/><circle cx="230" cy="146" r="24" fill="none" stroke="{INK}" stroke-width="5"/>'
                 f'<line x1="194" y1="146" x2="206" y2="146" stroke="{INK}" stroke-width="5"/>')
    brows = {'shock': 'M150 112 Q170 100 188 110 M212 110 Q230 100 250 112', 'sad': 'M152 124 Q168 114 186 116 M214 116 Q232 114 248 124',
             'think': 'M152 120 L188 116 M212 110 Q232 100 250 108', 'cheer': 'M152 118 Q170 106 188 116 M212 116 Q230 106 248 118'}
    o += eyes + f'<path d="{brows.get(pose, "M152 120 Q170 112 188 118 M212 118 Q230 112 248 120")}" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    o += f'<circle cx="152" cy="178" r="11" fill="#ff7a7a" opacity=".45"/><circle cx="248" cy="178" r="11" fill="#ff7a7a" opacity=".45"/>'
    if ch == 'pakcik':
        o += f'<path d="M170 186 Q200 172 230 186 Q214 196 200 190 Q186 196 170 186 Z" fill="#8a8a8a" stroke="{INK}" stroke-width="4"/>'
    mouths = {'talk': f'<path d="M180 196 Q200 222 220 196 Z" fill="#7a1f1f" {SK}/>',
              'point': f'<path d="M172 192 Q200 224 228 192" fill="none" {SK}/>',
              'cheer': f'<path d="M168 190 Q200 238 232 190 Z" fill="#7a1f1f" {SK}/><path d="M184 214 Q200 226 216 214" fill="#ff8a8a"/>',
              'shock': f'<ellipse cx="200" cy="206" rx="16" ry="22" fill="#7a1f1f" {SK}/>',
              'think': f'<path d="M184 204 Q200 198 216 206" fill="none" {SK}/>',
              'sad': f'<path d="M178 212 Q200 192 222 212" fill="none" {SK}/>'}
    o += f'<g id="{p}mo">{mouths[pose]}</g>'
    if pose == 'sad': o += f'<path id="{p}tr" d="M150 166 Q142 184 150 192 Q158 184 150 166 Z" fill="#7cc8ff" stroke="{INK}" stroke-width="3"/>'
    return o


def character(p, ch, pose):
    c = LOOK[ch]
    extra = ''
    if pose == 'shock':
        extra = (f'<g id="{p}fx"><path d="M300 70 Q290 92 300 102 Q310 92 300 70 Z" fill="#7cc8ff" stroke="{INK}" stroke-width="4"/>'
                 f'<path d="M96 92 Q86 114 96 124 Q106 114 96 92 Z" fill="#7cc8ff" stroke="{INK}" stroke-width="4"/></g>')
    elif pose == 'think':
        extra = (f'<g id="{p}fx"><circle cx="300" cy="74" r="9" fill="#fff" stroke="{INK}" stroke-width="4"/>'
                 f'<circle cx="326" cy="46" r="13" fill="#fff" stroke="{INK}" stroke-width="4"/>'
                 f'<circle cx="360" cy="18" r="17" fill="#fff" stroke="{INK}" stroke-width="4"/></g>')
    elif pose == 'cheer':
        extra = (f'<g id="{p}fx" fill="#ffe14d" stroke="{INK}" stroke-width="4">'
                 f'<path d="M60 70 L68 90 L88 98 L68 106 L60 126 L52 106 L32 98 L52 90 Z"/>'
                 f'<path d="M340 60 L346 76 L362 82 L346 88 L340 104 L334 88 L318 82 L334 76 Z"/></g>')
    elif pose == 'point':
        extra = (f'<g id="{p}fx" stroke="{INK}" stroke-width="6" stroke-linecap="round">'
                 f'<line x1="340" y1="200" x2="372" y2="190"/><line x1="342" y1="232" x2="378" y2="232"/><line x1="340" y1="264" x2="372" y2="274"/></g>')
    return (f'<svg viewBox="0 0 400 520" class="chr"><g id="{p}bd">'
            f'<line x1="172" y1="370" x2="168" y2="512" stroke="{INK}" stroke-width="50" stroke-linecap="round"/>'
            f'<line x1="228" y1="370" x2="232" y2="512" stroke="{INK}" stroke-width="50" stroke-linecap="round"/>'
            f'<line x1="172" y1="370" x2="168" y2="512" stroke="{c["pants"]}" stroke-width="36" stroke-linecap="round"/>'
            f'<line x1="228" y1="370" x2="232" y2="512" stroke="{c["pants"]}" stroke-width="36" stroke-linecap="round"/>'
            f'<rect x="184" y="212" width="32" height="34" fill="{c["skin"]}" {SK}/>'
            f'<path d="M138 240 Q200 220 262 240 L276 384 Q200 400 124 384 Z" fill="{c["shirt"]}" {SK}/>'
            f'<path d="M180 232 L200 262 L220 232" fill="none" stroke="{INK}" stroke-width="5" opacity=".5"/>'
            + arm(p, 'aL', 146, c) + arm(p, 'aR', 254, c) +
            f'<g id="{p}hd">{face(p, ch, pose, c)}</g>{extra}</g></svg>')


def spikes(cx, cy, rx, ry, n, inner, seed):
    pts, s = [], seed
    for k in range(n * 2):
        s = (s * 1103515245 + 12345) & 0x7fffffff
        jit = 0.88 + (s % 1000) / 1000 * 0.24
        r = (1 if k % 2 == 0 else inner) * (jit if k % 2 == 0 else 1)
        a = math.pi * k / n
        pts.append(f'{cx + rx * r * math.cos(a):.1f},{cy + ry * r * math.sin(a):.1f}')
    return ' '.join(pts)


def prop(name):
    S = f'stroke="{INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"'
    d = {
        'pump': (f'<rect x="70" y="250" width="160" height="30" rx="6" fill="#555" {S}/>'
                 f'<rect x="82" y="50" width="136" height="206" rx="18" fill="#e8412c" {S}/>'
                 f'<rect x="102" y="76" width="96" height="60" rx="8" fill="#eaffd6" {S}/>'
                 f'<path d="M114 96 h30 M114 116 h60" stroke="#2f9e44" stroke-width="8" stroke-linecap="round"/>'
                 f'<rect x="112" y="158" width="76" height="70" rx="8" fill="#fff" {S}/><path d="M150 172 Q132 196 150 214 Q168 196 150 172 Z" fill="#111"/>'
                 f'<path d="M218 90 Q262 96 262 150 L262 220 Q262 236 248 236" fill="none" {S}/>'
                 f'<rect x="236" y="60" width="26" height="52" rx="6" fill="#333" {S}/>'),
        'durian': (f'<path d="M150 28 Q156 14 170 12" fill="none" stroke="#6b4a2b" stroke-width="12" stroke-linecap="round"/>'
                   f'<polygon points="{spikes(150, 165, 118, 122, 26, 0.84, 7)}" fill="#8fbf3a" {S}/>'
                   f'<ellipse cx="150" cy="165" rx="92" ry="98" fill="#a8d24a" stroke="#6f9a26" stroke-width="5"/>'
                   + ''.join(f'<path d="M{150 + 70 * math.cos(a):.0f} {165 + 76 * math.sin(a):.0f} l10 -14 l10 14" fill="none" stroke="#6f9a26" stroke-width="5"/>'
                             for a in [k * math.pi / 4 for k in range(8)]) +
                   f'<path d="M150 70 Q120 165 150 262" fill="none" stroke="#6f9a26" stroke-width="6"/>'),
        'money': ''.join(f'<g transform="rotate({r} 150 150) translate(0 {dy})"><rect x="40" y="110" width="220" height="110" rx="10" fill="{f}" {S}/>'
                         f'<circle cx="150" cy="165" r="30" fill="none" stroke="#1d6b30" stroke-width="6"/>'
                         f'<text x="150" y="178" text-anchor="middle" font-family="Bangers" font-size="38" fill="#1d6b30">RM</text></g>'
                         for r, dy, f in [(-12, 40, '#6cc070'), (6, 10, '#7fd283'), (-3, -30, '#95e299')]),
        'bulb': (''.join(f'<line x1="{150 + 108 * math.cos(a):.0f}" y1="{120 + 108 * math.sin(a):.0f}" x2="{150 + 138 * math.cos(a):.0f}" y2="{120 + 138 * math.sin(a):.0f}" {S}/>'
                         for a in [math.pi * (1 + k / 6) for k in range(7)]) +
                 f'<path d="M150 30 C96 30 66 72 70 116 C74 150 102 170 110 200 L190 200 C198 170 226 150 230 116 C234 72 204 30 150 30 Z" fill="#ffe14d" {S}/>'
                 f'<path d="M110 80 Q118 58 140 52" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round"/>'
                 f'<rect x="112" y="200" width="76" height="22" rx="6" fill="#aaa" {S}/><rect x="118" y="222" width="64" height="22" rx="6" fill="#888" {S}/>'
                 f'<rect x="132" y="244" width="36" height="18" rx="8" fill="#555" {S}/>'),
        'clock': (f'<circle cx="86" cy="64" r="34" fill="#e8412c" {S}/><circle cx="214" cy="64" r="34" fill="#e8412c" {S}/>'
                  f'<line x1="96" y1="250" x2="76" y2="280" {S}/><line x1="204" y1="250" x2="224" y2="280" {S}/>'
                  f'<circle cx="150" cy="160" r="106" fill="#fff" stroke="{INK}" stroke-width="10"/>'
                  + ''.join(f'<line x1="{150 + 82 * math.sin(k * math.pi / 6):.0f}" y1="{160 - 82 * math.cos(k * math.pi / 6):.0f}" x2="{150 + 94 * math.sin(k * math.pi / 6):.0f}" y2="{160 - 94 * math.cos(k * math.pi / 6):.0f}" stroke="{INK}" stroke-width="6"/>' for k in range(12)) +
                  f'<line id="HAND" x1="150" y1="160" x2="150" y2="84" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>'
                  f'<line x1="150" y1="160" x2="200" y2="160" stroke="#e8412c" stroke-width="9" stroke-linecap="round"/><circle cx="150" cy="160" r="10" fill="{INK}"/>'),
        'chart': (f'<rect x="40" y="40" width="230" height="230" rx="16" fill="#fff" {S}/>'
                  f'<rect x="70" y="190" width="40" height="60" fill="#4fb3ff" {S}/><rect x="130" y="150" width="40" height="100" fill="#ffd93b" {S}/>'
                  f'<rect x="190" y="100" width="40" height="150" fill="#e8412c" {S}/>'
                  f'<path d="M64 170 L120 120 L160 136 L240 60" fill="none" stroke="{INK}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
                  f'<path d="M206 56 L246 52 L242 92 Z" fill="{INK}"/>'),
        'globe': (f'<circle cx="150" cy="150" r="114" fill="#4fb3ff" {S}/>'
                  f'<path d="M80 92 Q110 66 140 84 Q160 110 130 126 Q108 150 120 180 Q100 196 76 168 Q56 130 80 92 Z" fill="#5fc96a" stroke="{INK}" stroke-width="6"/>'
                  f'<path d="M176 64 Q226 70 240 112 Q214 120 196 108 Q170 102 176 64 Z" fill="#5fc96a" stroke="{INK}" stroke-width="6"/>'
                  f'<path d="M170 170 Q212 150 236 182 Q222 236 186 246 Q168 214 170 170 Z" fill="#5fc96a" stroke="{INK}" stroke-width="6"/>'
                  f'<path d="M70 120 Q76 82 110 58" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" opacity=".7"/>'),
        'truck': (f'<rect x="24" y="90" width="166" height="120" rx="8" fill="#ffd93b" {S}/>'
                  f'<path d="M190 120 L240 120 L274 160 L274 210 L190 210 Z" fill="#e8412c" {S}/>'
                  f'<path d="M204 132 L236 132 L258 160 L204 160 Z" fill="#cfefff" {S}/>'
                  f'<circle cx="74" cy="216" r="28" fill="#333" {S}/><circle cx="74" cy="216" r="10" fill="#ccc"/>'
                  f'<circle cx="226" cy="216" r="28" fill="#333" {S}/><circle cx="226" cy="216" r="10" fill="#ccc"/>'
                  f'<path d="M50 120 h110 M50 150 h80" stroke="{INK}" stroke-width="6" opacity=".25"/>'),
        'bomb': (f'<circle cx="140" cy="170" r="96" fill="#2a2a2a" {S}/>'
                 f'<rect x="168" y="62" width="52" height="40" rx="6" transform="rotate(35 194 82)" fill="#555" {S}/>'
                 f'<path d="M212 66 Q232 30 262 40" fill="none" stroke="#8a6a3a" stroke-width="8" stroke-linecap="round"/>'
                 f'<polygon points="{spikes(266, 36, 30, 30, 8, 0.45, 3)}" fill="#ffd93b" stroke="#e8412c" stroke-width="4"/>'
                 f'<path d="M84 140 Q96 104 130 92" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".6"/>'),
        'heart': (f'<path d="M150 266 C70 210 26 160 34 106 C42 58 100 40 150 92 C200 40 258 58 266 106 C274 160 230 210 150 266 Z" fill="#e8412c" {S}/>'
                  f'<path d="M74 104 Q80 78 106 72" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".7"/>'),
        'house': (f'<rect x="64" y="130" width="172" height="140" fill="#fff3d6" {S}/>'
                  f'<path d="M36 140 L150 40 L264 140 Z" fill="#e8412c" {S}/>'
                  f'<rect x="128" y="190" width="46" height="80" fill="#8a5a2b" {S}/>'
                  f'<rect x="80" y="160" width="36" height="36" fill="#cfefff" {S}/><rect x="186" y="160" width="36" height="36" fill="#cfefff" {S}/>'),
        'oil': (f'<path d="M150 30 C150 30 66 140 66 190 C66 240 104 272 150 272 C196 272 234 240 234 190 C234 140 150 30 150 30 Z" fill="#1d1d1d" {S}/>'
                f'<path d="M104 196 Q104 232 136 246" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" opacity=".65"/>'
                f'<ellipse cx="150" cy="282" rx="80" ry="10" fill="#000" opacity=".25"/>'),
    }[name]
    return f'<svg viewBox="0 0 300 300" class="prop">{d}</svg>'


# ---------------------------------------------------------------- page building
M, G = 34, 26          # page margin, gutter
PW = 1080 - 2 * M      # panel width 1012


def lines_html(lines, px, p):
    out = ''
    for j, l in enumerate(lines):
        t, hl = l['text'], l['hl']
        k = t.find(hl) if hl else -1
        inner = html.escape(t) if k < 0 else (html.escape(t[:k]) + f'<span class="hl" style="color:{l["hlc"]}">'
                                             + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):]))
        out += f'<div class="ln" id="{p}t{j}" style="font-size:{l["px"]}px;color:{l["color"]}">{inner}</div>'
    return out


def fit_lines(lines, maxw, maxh):
    n = len(lines)
    auto = {1: 170, 2: 136, 3: 108, 4: 86, 5: 72, 6: 60}[n]
    best = min(auto, int(maxh / (n * 1.06)))
    for l in lines: l['text'], l['px'] = fit(l['text'], maxw, best, 40)
    common = min(l['px'] for l in lines)
    for l in lines:     # near-uniform lettering: no line more than 1.5x the smallest
        l['px'] = min(l['px'], int(common * 1.5))
        if l['hl'] and l['hl'] not in l['text']: l['hl'] = None
    return common


def build(scenes):
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + len(sc['cap'] or '')
        sc['dur'] = sc['seconds'] or round(round(min(10.0, max(3.5, 2.2 + chars / 13)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, first, bcss = '', [], 0.0, {}, ''

    def ft(sel, frm, to, at):
        if sel not in first: first[sel] = frm
        js.append(f'tl.fromTo("{sel}",{frm},{{{to},immediateRender:false}},{at:.2f});')

    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        T = lambda x: s + x
        art_top = si % 2 == 0
        if art_top: ay, ah, ty, th = M, 560, M + 560 + G, 1080 - 2 * M - 560 - G
        else: ty, th, ay, ah = M, 400, M + 400 + G, 1080 - 2 * M - 400 - G
        br = sc['broll']
        if br:   # bigger art panel for the cutaway, compact text panel
            ah, th = 690, 1080 - 2 * M - 690 - G
            ay, ty = (M, M + ah + G) if art_top else (M + th + G, M)
        ra, rb = BGS[si % len(BGS)]
        bf, bt = BURST[si % len(BURST)]
        # ---- art panel
        art = f'<div class="rays" id="{p}ry" style="background:repeating-conic-gradient(from 0deg,{ra} 0 7.5deg,{rb} 7.5deg 15deg)"></div><div class="dots"></div>'
        has_ch = sc['ch'] != 'none'
        if has_ch:
            chh = ah * 1.04
            cl, ct = (40 if sc["obj"] else 70), ah * .07
            if br: chh, cl, ct = 470, 14, ah - 440   # small, bottom-left corner
            art += f'<div class="cbox" id="{p}cb" style="left:{cl}px;top:{ct:.0f}px;width:{chh * 400 / 520:.0f}px;height:{chh:.0f}px">{character(p, sc["ch"], sc["pose"])}</div>'
        bh, bc, bjs = render_broll(br, si, s, d, THEME, (300, 40, 690, ah - 80) if has_ch else (40, 40, 932, ah - 80))
        art += bh
        bcss = bcss or (bc and bc + BR_CSS)
        if sc['obj']:
            if has_ch: sz, ox, oy = min(290, ah - 270), 640, ah - min(290, ah - 270) - 30
            else: sz, ox, oy = ah - 110, 70, 55
            art += f'<div class="obox" id="{p}ob" style="left:{ox}px;top:{oy}px;width:{sz}px;height:{sz}px">{prop(sc["obj"])}</div>'
        if sc['sound']:
            bw, bh = (400, 250) if has_ch and sc['obj'] else (440, 300)
            bx = 1012 - bw - 30
            by = 26 if has_ch else (ah - bh) / 2
            if br: bw, bh, bx, by = 260, 160, 14, 70
            st, spx = fit(sc['sound'], bw * .66, 130, 50)
            art += (f'<div class="sfx" id="{p}sx" style="left:{bx}px;top:{by:.0f}px;width:{bw}px;height:{bh}px">'
                    f'<svg viewBox="0 0 {bw} {bh}"><polygon points="{spikes(bw / 2, bh / 2, bw / 2 - 8, bh / 2 - 8, 14, .72, si * 31 + 5)}" fill="{bf}" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/></svg>'
                    f'<b style="font-size:{spx}px;color:{bt}">{html.escape(st)}</b></div>')
        if sc['cap']:
            ct, cpx = fit(sc['cap'].upper(), 470, 40, 24)
            art += f'<div class="cap" id="{p}cp" style="font-size:{cpx}px">{html.escape(ct)}</div>'
        # ---- text panel
        if sc['speech']:
            bub_w, bub_h = PW - 70, th - 64
            px = fit_lines(sc['lines'], bub_w - 130, bub_h - 70)
            txt = (f'<div class="tpanel spch"><div class="bub" id="{p}bu" style="width:{bub_w}px;height:{bub_h}px">'
                   f'{lines_html(sc["lines"], px, p)}</div></div>')
        else:
            px = fit_lines(sc['lines'], PW - 96, th - 70)
            txt = f'<div class="tpanel narr"><div class="tx">{lines_html(sc["lines"], px, p)}</div></div>'
        rot_a, rot_t = (-0.7, 0.5) if art_top else (0.6, -0.5)
        tail = ''
        if sc['speech']:   # bubble tail crosses the gutter towards the character's mouth
            mx = 70 + 0.5 * ah * 1.04 * 400 / 520 + M - 10 if not sc['obj'] else 40 + 0.5 * ah * 1.04 * 400 / 520 + M - 10
            if br: mx = 14 + 0.5 * 470 * 400 / 520 + M - 10
            if art_top:
                tip_y, base_y = ay + ah - 70, ty + 40
                pts = f'{mx + 10:.0f},{tip_y} {mx + 60:.0f},{base_y + 2} {mx + 150:.0f},{base_y + 2}'
            else:
                tip_y, base_y = ay + 70, ty + th - 40
                pts = f'{mx + 10:.0f},{tip_y} {mx + 60:.0f},{base_y - 2} {mx + 150:.0f},{base_y - 2}'
            tail = f'<svg class="tail" id="{p}tl" viewBox="0 0 1080 1080"><polygon points="{pts}" fill="#fff" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/></svg>'
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">'
                 f'<div class="panel art" id="{p}A" style="left:{M}px;top:{ay}px;width:{PW}px;height:{ah}px;transform:rotate({rot_a}deg)">{art}</div>'
                 f'<div class="panel txt" id="{p}B" style="left:{M}px;top:{ty}px;width:{PW}px;height:{th}px;transform:rotate({rot_t}deg)">{txt}</div>'
                 f'{tail}</div>\n')
        # ---- motion: panels one by one, then the art comes alive, then the words
        k = min(1.0, (d - .5) / 2.6)
        A0, B0 = (.05, .55 * k + .1) if art_top else (.55 * k + .1, .05)
        ft(f'#{p}A', f'{{scale:.35,rotation:{rot_a - 9},opacity:0}}', f'scale:1,rotation:{rot_a},opacity:1,duration:.42,ease:"back.out(1.8)"', T(A0))
        ft(f'#{p}B', f'{{x:{1150 if art_top else -1150},rotation:{rot_t}}}', f'x:0,rotation:{rot_t},duration:.38,ease:"power3.out"', T(B0))
        ft(f'#{p}ry', '{rotation:0}', f'rotation:{30 if si % 2 else -30},duration:{d:.2f},ease:"none"', T(0))
        a1 = A0 + .3
        if has_ch:
            ft(f'#{p}cb', '{y:260}', 'y:0,duration:.4,ease:"back.out(1.6)"', T(a1))
            l0, r0 = ARMS[sc['pose']]
            ft(f'#{p}aL', '{rotation:0,svgOrigin:"146 250"}', f'rotation:{l0},svgOrigin:"146 250",duration:.35,ease:"back.out(2)"', T(a1 + .35))
            ft(f'#{p}aR', '{rotation:0,svgOrigin:"254 250"}', f'rotation:{r0},svgOrigin:"254 250",duration:.35,ease:"back.out(2)"', T(a1 + .35))
            idle = max(.4, d - a1 - 1.0)
            pose = sc['pose']
            if pose == 'talk':
                reps = int(idle / .32)
                ft(f'#{p}mo', '{scaleY:1,svgOrigin:"200 200"}', f'scaleY:.3,svgOrigin:"200 200",duration:.16,yoyo:true,repeat:{reps | 1},ease:"sine.inOut"', T(a1 + .7))
                ft(f'#{p}aR', f'{{rotation:{r0},svgOrigin:"254 250"}}', f'rotation:{r0 - 22},svgOrigin:"254 250",duration:.45,yoyo:true,repeat:{int(idle / .45) | 1},ease:"sine.inOut"', T(a1 + .75))
            elif pose == 'cheer':
                ft(f'#{p}bd', '{y:0}', f'y:-34,duration:.28,yoyo:true,repeat:{int(idle / .28) | 1},ease:"power1.out"', T(a1 + .7))
            elif pose == 'shock':
                ft(f'#{p}cb', '{x:0}', 'x:9,duration:.05,yoyo:true,repeat:9,ease:"none"', T(a1 + .7))
                ft(f'#{p}fx', '{y:-10,opacity:0}', 'y:8,opacity:1,duration:.5,ease:"power1.in"', T(a1 + .8))
            elif pose == 'think':
                ft(f'#{p}hd', '{rotation:0,svgOrigin:"200 230"}', f'rotation:-6,svgOrigin:"200 230",duration:.9,yoyo:true,repeat:{int(idle / .9) | 1},ease:"sine.inOut"', T(a1 + .7))
                ft(f'#{p}fx', '{scale:0,svgOrigin:"300 80"}', 'scale:1,svgOrigin:"300 80",duration:.4,ease:"back.out(2)"', T(a1 + .8))
            elif pose == 'sad':
                ft(f'#{p}hd', '{rotation:0,svgOrigin:"200 230"}', 'rotation:8,svgOrigin:"200 230",duration:.8,ease:"sine.inOut"', T(a1 + .6))
                ft(f'#{p}tr', '{y:-6,opacity:0}', f'y:40,opacity:1,duration:1.1,repeat:{max(1, int(idle / 1.1))},ease:"power1.in"', T(a1 + .9))
            elif pose == 'point':
                ft(f'#{p}aR', f'{{rotation:{r0},svgOrigin:"254 250"}}', f'rotation:{r0 + 8},svgOrigin:"254 250",duration:.3,yoyo:true,repeat:{int(idle / .3) | 1},ease:"sine.inOut"', T(a1 + .75))
                ft(f'#{p}fx', '{opacity:0,x:-20}', 'opacity:1,x:0,duration:.25,ease:"power2.out"', T(a1 + .8))
            if pose in ('talk', 'point', 'cheer', 'sad'):   # breathing bob
                if pose != 'cheer':
                    ft(f'#{p}bd', '{y:0}', f'y:-8,duration:.7,yoyo:true,repeat:{int(idle / .7) | 1},ease:"sine.inOut"', T(a1 + .5))
            # blinks (not on shocked eyes)
            if pose != 'shock':
                bt_ = a1 + 1.0
                while bt_ < d - .4:
                    ft(f'#{p}ey', '{scaleY:1,svgOrigin:"200 146"}', 'scaleY:.08,svgOrigin:"200 146",duration:.07,yoyo:true,repeat:1,ease:"none"', T(bt_))
                    bt_ += 2.1
        if sc['obj']:
            ft(f'#{p}ob', '{scale:0,rotation:-25}', 'scale:1,rotation:0,duration:.45,ease:"back.out(2.2)"', T(a1 + .15))
            idle = max(.4, d - a1 - .8)
            ft(f'#{p}ob', '{y:0,rotation:0}', f'y:-14,rotation:4,duration:.6,yoyo:true,repeat:{int(idle / .6) | 1},ease:"sine.inOut"', T(a1 + .6))
        if sc['sound']:
            tb = a1 + .6
            ft(f'#{p}sx', '{scale:0,rotation:-30}', 'scale:1,rotation:-6,duration:.35,ease:"back.out(3)"', T(tb))
            ft(f'#{p}sx', '{scale:1}', f'scale:1.07,duration:.18,yoyo:true,repeat:{int(max(.4, d - tb - .8) / .18) | 1},ease:"sine.inOut"', T(tb + .4))
            ft(f'#{p}A', '{x:0}', 'x:7,duration:.04,yoyo:true,repeat:5,ease:"none"', T(tb))
        if sc['cap']:
            ft(f'#{p}cp', '{x:-60,opacity:0}', 'x:0,opacity:1,duration:.3,ease:"power3.out"', T(A0 + .35))
        js.append(bjs)
        tt = B0 + .35
        if sc['speech']:
            ft(f'#{p}bu', '{scale:.2,opacity:0}', 'scale:1,opacity:1,duration:.35,ease:"back.out(2)"', T(tt))
            ft(f'#{p}tl', '{opacity:0}', 'opacity:1,duration:.2,ease:"none"', T(tt + .1))
            tt += .25
        for j in range(len(sc['lines'])):
            ft(f'#{p}t{j}', f'{{scale:.4,opacity:0,rotation:{-5 if j % 2 else 4}}}', 'scale:1,opacity:1,rotation:0,duration:.3,ease:"back.out(2.6)"', T(tt + .14 * j))
        if si < len(scenes) - 1:   # panels fly off before the next page
            ft(f'#{p}A', '{x:0}', f'x:{-1250 if art_top else 1250},duration:.28,ease:"power2.in"', T(d - .3))
            ft(f'#{p}B', '{x:0}', f'x:{1250 if art_top else -1250},duration:.28,ease:"power2.in"', T(d - .3))
            if sc['speech']: ft(f'#{p}tl', '{opacity:1}', 'opacity:0,duration:.1,ease:"none"', T(d - .32))
        start += d
    sets = ''.join(f'gsap.set("{k}",{v});tl.set("{k}",{v},0);' for k, v in first.items())
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + '\n'.join(j for j in js if j), bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#fbf1d6;font-family:"Bangers",sans-serif}}
#paper{{position:absolute;inset:0;background:radial-gradient(circle,rgba(200,120,40,.16) 26%,transparent 28%) 0 0/16px 16px,#fbf1d6}}
.scene{{position:absolute;inset:0}}
.panel{{position:absolute;border:8px solid #111;overflow:hidden;box-shadow:12px 12px 0 #111}}
.art{{background:#4fb3ff}}
.rays{{position:absolute;left:50%;top:50%;width:2000px;height:2000px;margin:-1000px 0 0 -1000px}}
.dots{{position:absolute;inset:0;background:radial-gradient(circle,rgba(0,0,0,.2) 24%,transparent 27%) 0 0/14px 14px;
  -webkit-mask:linear-gradient(160deg,transparent 30%,#000 100%);mask:linear-gradient(160deg,transparent 30%,#000 100%)}}
.cbox,.obox,.sfx{{position:absolute}}
.chr,.prop,.sfx svg{{width:100%;height:100%;display:block;overflow:visible}}
.sfx b{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-weight:400;letter-spacing:.03em;
  -webkit-text-stroke:5px #111;paint-order:stroke fill;text-shadow:6px 6px 0 #111;white-space:nowrap;padding-top:.08em}}
.cap{{position:absolute;left:-2px;top:-2px;background:#ffd93b;border:6px solid #111;padding:.25em .6em .15em;color:#111;letter-spacing:.04em;white-space:nowrap}}
.txt{{background:#fff}}
.narr{{position:absolute;inset:0;background:linear-gradient(#fff,#fff8e2)}}
.tx{{position:absolute;inset:26px 40px;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}}
.spch{{position:absolute;inset:0;background:radial-gradient(circle,rgba(43,95,199,.22) 24%,transparent 27%) 0 0/14px 14px,#dfeaff}}
.bub{{position:absolute;left:27px;top:24px;background:#fff;border:7px solid #111;border-radius:50%/42%;display:flex;flex-direction:column;
  justify-content:center;align-items:center;text-align:center}}
.ln{{line-height:1.06;white-space:nowrap;letter-spacing:.03em;padding-top:.06em}}
.hl{{-webkit-text-stroke:3px #111;paint-order:stroke fill;text-shadow:4px 4px 0 #111}}
.tail{{position:absolute;inset:0;width:1080px;height:1080px;z-index:5;pointer-events:none}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="paper"></div></div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 32 comic-panel explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm32.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
