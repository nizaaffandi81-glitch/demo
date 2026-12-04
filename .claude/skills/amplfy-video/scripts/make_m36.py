#!/usr/bin/env python3
"""Style 36: Dialog 2 Watak (two characters talking). Silent 1:1 (1080x1080) explainer, no footage.
Look: a warm, flat cartoon set (cafe, house, park, office, classroom or studio) with two original characters
standing waist-up at the bottom, facing each other. Thick plum outlines, soft pastel colours. Every line is one
big comic speech bubble at the top with a tail pointing to whoever says it and their name tag.
Motion: characters slide up and breathe; they blink; the speaker's mouth moves while the words of the bubble
appear one by one and their head bobs; faces change with the mood (happy, shocked, confused, ...), some moods
add a gesture (pointing, hand on chin, hands up) and a little emote (?, !, sparkles, sweat drop, anger mark).
The listener nods at the end of each line. Use for: Q&A, "a friend asks me..." explainers, myth vs fact.

Usage: python3 scripts/make_m36.py --content content.json [--out engine/m36.html]
Then: python3 scripts/make_offline.py engine/m36.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m36.html --start 0 --end <total> -o ../results/motion/36_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"characters": [...], "names": [...], "place": "...", "scenes": [ scene, ... ]} or a bare list of scenes.
Top level (all optional):
  characters  two of: tudung (young woman in a headscarf), abang (young man), budak (boy, spiky hair),
              gadis (girl, ponytail), pakcik (older man, cap + moustache), makcik (older woman, headscarf + glasses)
              first = LEFT, second = RIGHT                                   default ["tudung", "abang"]
  names       two short names shown on the bubbles, left then right         default from the characters (Aina, Ali, ...)
  place       background: kafe | rumah | taman | pejabat | sekolah | studio  default kafe
Each scene:
  lines    1-6 lines; each line is ONE speech bubble. A line is a string, or an object:          required
             text             what is said (long text wraps and shrinks inside the bubble)    required
             speaker          "left" or "right"                     default: alternates left, right, left... over
                                                                     the whole video (a line's own value wins and
                                                                     the alternation continues from it)
             mood             the speaker's face for this line: neutral | happy | laugh | confused | shocked |
                              thinking | sad | angry | explain (explain = pointing up)
                              default: a line ending in "?" is confused, otherwise explain / happy / neutral in turn
             color            text colour: name (red, blue, green, orange, purple, pink, yellow, grey, black) or #hex
             highlight        a word/phrase inside text, underlined with a thick marker      optional
             highlight_color  marker colour                                                 default yellow
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  place    change the background from this scene on (same names as above)                    optional
  broll    an animated cutaway in this set's flat cartoon look (white cards, thick plum outlines, Fredoka) in the
           middle of the frame: both characters shrink to the bottom corners (still talking, blinking, changing
           faces), the scene's 1-2 lines become compact bubbles at the top. Speech bubbles are the only other field
           in that area, so they are what shrinks. +2.4 s on the default scene length.          optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
Example:
  {"characters":["tudung","abang"],"names":["Aina","Ali"],"place":"kafe","scenes":[
    {"lines":["Ali, kenapa petrol naik lagi?",{"text":"Sebab harga minyak dunia naik.","highlight":"minyak dunia"}]},
    {"lines":[{"text":"Serius?!","mood":"shocked"},{"text":"Ringgit pun lemah.","mood":"sad"}]}]}
Rules: total length (sum of scenes) has no limit. Bubble text shrinks with length (up to 7 rows); anything longer is
cut with "…" (about 200 characters per line at most). Short, chatty lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Fredoka advance widths at 100px (measured in Chromium): 600 for text, 700 for highlighted words
W6 = json.loads(r'''{" ":24.1,"!":24.2,"\"":37.8,"#":73,"$":45.0,"%":79.4,"&":70.2,"'":18.9,"(":36.4,")":36.4,"*":47.7,"+":50.5,",":22.4,"-":41.0,".":21.7,"/":49.8,"0":57.2,"1":38.3,"2":57.6,"3":57.2,"4":54.9,"5":50.1,"6":52.6,"7":53.2,"8":54.7,"9":52.6,":":22.5,";":21.8,"<":56.0,"=":45.2,">":56.0,"?":48.1,"@":83.9,"A":68.8,"B":61.9,"C":62.5,"D":66.7,"E":61.0,"F":61.9,"G":71.5,"H":66.2,"I":23.1,"J":53.5,"K":59.5,"L":56.5,"M":81.4,"N":68.2,"O":72.5,"P":59.7,"Q":76.5,"R":61.1,"S":54.6,"T":64.8,"U":68.8,"V":59.2,"W":95.3,"X":69.1,"Y":63.8,"Z":59.0,"[":33,"\\":50.0,"]":33,"^":49.6,"_":78.2,"`":41,"a":56.3,"b":56.3,"c":49.6,"d":56.5,"e":53.7,"f":35.6,"g":55.2,"h":55.4,"i":24.2,"j":23.9,"k":50.4,"l":28.7,"m":80.2,"n":56.3,"o":55.9,"p":55.2,"q":55.1,"r":42.3,"s":45.3,"t":35.1,"u":56.0,"v":56.4,"w":74.6,"x":52.3,"y":55.9,"z":54.0,"{":36.1,"|":20.6,"}":36.1,"~":55.5,"…":73.9,"é":53.7,"è":53.7,"à":56.3,"â":56.3,"ê":53.7,"î":22.4,"ô":55.9,"û":56.0,"ç":48.7,"ñ":56.3,"ü":56.0,"ö":55.9,"ä":56.3,"É":61.0,"È":61.0,"À":68.8,"’":19.9,"‘":20.2,"“":39.6,"”":39.6,"–":54.7,"—":67.2,"•":29.1}''')
W7 = json.loads(r'''{" ":23.5,"!":24.8,"\"":39.9,"#":69.7,"$":44.2,"%":77.9,"&":69.6,"'":19.3,"(":35.7,")":35.7,"*":46.8,"+":49,",":22.3,"-":40.3,".":22,"/":48.9,"0":56.5,"1":37.9,"2":56.6,"3":56.5,"4":55.1,"5":49.3,"6":52.1,"7":52.2,"8":54.1,"9":52.1,":":22.1,";":22,"<":58.3,"=":44.5,">":58.3,"?":47.6,"@":84.4,"A":68.4,"B":60.9,"C":61.3,"D":65.5,"E":60.3,"F":61.3,"G":71.9,"H":65,"I":23.9,"J":53.1,"K":59.7,"L":56.9,"M":80.9,"N":67,"O":72.1,"P":59.5,"Q":75.5,"R":60.4,"S":54.2,"T":64,"U":67.5,"V":59.3,"W":94.7,"X":68.9,"Y":63.8,"Z":59.8,"[":32.4,"\\":49.1,"]":32.4,"^":48.9,"_":76.8,"`":44.8,"a":55.7,"b":55.4,"c":49.4,"d":55.4,"e":53.5,"f":37.4,"g":54.6,"h":56.3,"i":25.1,"j":24.8,"k":51.2,"l":30.1,"m":79.1,"n":56.6,"o":55.8,"p":54.1,"q":54.3,"r":43.2,"s":45.7,"t":36.9,"u":56.8,"v":57.7,"w":73.7,"x":53.8,"y":57.6,"z":54.5,"{":35.4,"|":20.2,"}":35.4,"~":55.6,"…":80.3,"é":53.5,"è":53.5,"à":55.7,"â":55.7,"ê":53.5,"î":23.7,"ô":55.8,"û":56.8,"ç":47.8,"ñ":56.6,"ü":56.8,"ö":55.8,"ä":55.7,"É":60.3,"È":60.3,"À":68.4,"’":22,"‘":22,"“":44.8,"”":44.8,"–":54.2,"—":66.5,"•":31.8}''')
COLORS = {'red': '#d93a3a', 'blue': '#2f6fd6', 'green': '#1f9a5a', 'orange': '#e5740f', 'purple': '#7b45d6',
          'violet': '#7b45d6', 'pink': '#d63c80', 'yellow': '#ffd23f', 'grey': '#8a8597', 'gray': '#8a8597',
          'black': '#2b2342', 'white': '#ffffff'}
INK = '#2b2342'                       # outline + text colour (deep plum)
CHARS = {  # skin, shirt, accent (hair / headscarf), default name
    'tudung': ('#f1c7a0', '#ff8a7a', '#7b6cf6', 'Aina'),
    'abang': ('#d39a6a', '#3fb8a9', '#3a2a2e', 'Ali'),
    'budak': ('#e8b48a', '#ffc94a', '#4a3226', 'Adam'),
    'gadis': ('#f5cfae', '#8fd16a', '#6b3d2e', 'Mia'),
    'pakcik': ('#b9805a', '#6c9cf0', '#1d1a26', 'Pak Mat'),
    'makcik': ('#c98e62', '#c77ddb', '#2fa38a', 'Mak Som'),
}
MOODS = ('neutral', 'happy', 'laugh', 'confused', 'shocked', 'thinking', 'sad', 'angry', 'explain')
PLACES = ('kafe', 'rumah', 'taman', 'pejabat', 'sekolah', 'studio')
TEXT_MAX, BUB_MAXW = 860, 960
SIZES = [(80, 1), (68, 2), (60, 3), (52, 4), (46, 5), (42, 6), (38, 7)]
HEAD_X = {'left': 270, 'right': 810}   # head centre x on stage; head centre y = 750
BR_SIZES = [(46, 1), (40, 2), (34, 2)]   # compact bubbles on a b-roll scene
BR_BOX, BR_SMALL, BR_DX = (160, 200, 760, 600), .5, 150   # cutaway box; characters scale about their feet, move out
THEME = dict(font='"Fredoka",sans-serif', ink=INK, accent='#ff8a7a', accent2='#7b6cf6', warm='#ffc94a', gold='#ffd23f',
             ok='#3fb8a9', card='#ffffff', card_line=INK, muted=INK, paper='#fff6ea', paper_dot='#ffe2c9', paper_line=INK,
             wave='#9ad7f0', shadow='9px 11px 0 rgba(43,35,66,.18)', drop='drop-shadow(5px 6px 0 rgba(43,35,66,.18))',
             radius=.3, stroke=1.2, ease_in='back.out(1.7)', label_weight=700, year_weight=700, tracking='0',
             measure=lambda t, px, wt: wd(t, px, wt >= 700))
BR_CSS = '.br-tile{border-width:5px}.br-panel{border:5px solid ' + INK + '}\n'


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'violet'))} or a hex like #2f6fd6")


def wd(text, px, bold=False):
    t = W7 if bold else W6
    return sum(t.get(c, 70) for c in text) * px / 100 * 1.02


def pick(v, allowed, where, name):
    if v is None: return None
    s = str(v).strip().lower()
    if s not in allowed: die(f'{where}: "{name}" must be one of {", ".join(allowed)}')
    return s


def parse(data):
    chars, names, place = ['tudung', 'abang'], None, 'kafe'
    if isinstance(data, dict):
        if data.get('characters') is not None:
            c = data['characters']
            if not isinstance(c, list) or len(c) != 2: die('characters: must be a list of two, e.g. ["tudung", "abang"]')
            chars = [pick(x, tuple(CHARS), 'characters', 'characters') for x in c]
        if data.get('names') is not None:
            n = data['names']
            if not isinstance(n, list) or len(n) != 2 or not all(isinstance(x, str) and x.strip() for x in n):
                die('names: must be a list of two short names, e.g. ["Aina", "Ali"]')
            names = [' '.join(x.split())[:14] for x in n]
        place = pick(data.get('place'), PLACES, 'place', 'place') or place
        scenes = data.get('scenes')
    else:
        scenes = data
    names = names or [CHARS[chars[0]][3], CHARS[chars[1]][3]]
    if chars[0] == chars[1] and names[0] == names[1]: names[1] = names[1] + ' 2'
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out, turn, auto = [], 'left', 0
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short lines')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        place = pick(sc.get('place'), PLACES, w, 'place') or place
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            if len(text) > 200: text = text[:199].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            who = pick(ln.get('speaker'), ('left', 'right'), lw, 'speaker') or turn
            turn = 'right' if who == 'left' else 'left'
            mood = pick(ln.get('mood'), MOODS, lw, 'mood')
            if not mood:
                if text.rstrip('"\'”').endswith('?'): mood = 'confused'
                else: mood = ('explain', 'happy', 'neutral')[auto % 3]; auto += 1
            items.append({'text': text, 'who': who, 'mood': mood, 'col': color(ln.get('color'), lw) or INK,
                          'hl': hl, 'hlc': color(ln.get('highlight_color'), lw) or '#ffd23f'})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become compact bubbles)')
        out.append({'lines': items, 'seconds': secs, 'place': place, 'broll': broll})
    return chars, names, out


# ---------------------------------------------------------------- text layout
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
    sp = wd(' ', px)
    for wt, hl in words:
        ww = wd(wt, px, hl)
        if ww > TEXT_MAX:
            while len(wt) > 1 and wd(wt + '…', px, hl) > TEXT_MAX: wt = wt[:-1]
            wt += '…'; ww = wd(wt, px, hl)
        if cur and cw + sp + ww > TEXT_MAX:
            rows.append((cur, cw)); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append((cur, cw))
    return rows


def layout(m, sizes=SIZES):
    words = words_of(m)
    for px, maxrows in sizes:
        rows = wrap(words, px)
        if len(rows) <= maxrows: break
    else:
        rows = rows[:7]
        last, _ = rows[-1]
        while len(last) > 1 and wd(' '.join(x[0] for x in last) + '…', px) > TEXT_MAX: last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?') + '…'
        rows[-1] = (last, wd(' '.join(x[0] for x in last), px))
    m['px'], m['rows'] = px, rows
    m['tw'] = max(cw for _, cw in rows)


# ---------------------------------------------------------------- drawing: characters
def hair_back(kind, acc):
    if kind in ('tudung', 'makcik'):
        return (f'<path d="M96 340C92 250 118 120 210 92C302 120 328 250 324 340C290 372 130 372 96 340Z" fill="{acc}" stroke="{INK}" stroke-width="5"/>'
                f'<circle cx="210" cy="192" r="112" fill="{acc}" stroke="{INK}" stroke-width="5"/>')
    if kind == 'gadis':
        return (f'<circle cx="92" cy="236" r="42" fill="{acc}" stroke="{INK}" stroke-width="5"/>'
                f'<rect x="112" y="208" width="22" height="26" rx="8" fill="#ff6f91" stroke="{INK}" stroke-width="4"/>'
                f'<ellipse cx="210" cy="196" rx="108" ry="110" fill="{acc}" stroke="{INK}" stroke-width="5"/>')
    return ''


def hair_front(kind, acc):
    if kind in ('tudung', 'makcik'):
        pin = '#ffd23f' if kind == 'tudung' else '#ffffff'
        return (f'<path d="M120 176C126 112 176 96 210 96C244 96 294 112 300 176C270 140 150 140 120 176Z" fill="{acc}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
                f'<circle cx="262" cy="298" r="8" fill="{pin}" stroke="{INK}" stroke-width="3"/>')
    if kind == 'abang':
        return (f'<path d="M116 186C104 110 160 82 212 84C272 84 316 112 304 186C292 150 268 132 232 136C196 128 150 144 116 186Z" fill="{acc}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
                f'<path d="M120 182L124 214M300 182L296 214" stroke="{acc}" stroke-width="10" stroke-linecap="round"/>')
    if kind == 'budak':
        return (f'<path d="M118 182L108 124L140 138L144 92L176 120L196 76L218 114L248 80L258 120L290 98L284 142L312 134L302 182C280 142 160 142 118 182Z" '
                f'fill="{acc}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>')
    if kind == 'gadis':
        return (f'<path d="M116 178C120 108 186 86 228 92C280 100 308 136 302 180C276 156 254 134 238 128C226 152 172 164 116 178Z" fill="{acc}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>')
    if kind == 'pakcik':
        return (f'<path d="M122 170C120 150 124 140 130 136L290 136C296 140 300 150 298 170Z" fill="#d9d4cf" stroke="{INK}" stroke-width="4"/>'
                f'<rect x="128" y="76" width="164" height="70" rx="12" fill="{acc}" stroke="{INK}" stroke-width="5"/>'
                f'<path d="M140 92H280" stroke="#3b3550" stroke-width="4"/>'
                f'<path d="M190 222C200 212 214 214 216 222C218 214 232 212 242 222C232 232 220 228 216 224C212 228 200 232 190 222Z" fill="#e9e4de" stroke="{INK}" stroke-width="3.5" stroke-linejoin="round"/>')
    return ''


E1, E2, EY = 186, 246, 196   # eye centres (character drawn facing right)


def face(mood, kind):
    s = f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" fill="none"'
    dot = lambda x, y, rx=9, ry=12: f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{INK}"/><circle cx="{x + 3}" cy="{y - 4}" r="3" fill="#fff"/>'
    brow = lambda d: f'<path d="{d}" {s} stroke-width="6"/>'
    eyes = brows = mouth = extra = ''
    if mood == 'neutral':
        eyes = dot(E1, EY) + dot(E2, EY)
        brows = brow('M172 166L198 164') + brow('M234 164L260 166')
        mouth = f'<path d="M202 238Q217 249 232 238" {s} stroke-width="5"/>'
    elif mood == 'happy':
        eyes = f'<path d="M{E1 - 12} {EY + 4}Q{E1} {EY - 14} {E1 + 12} {EY + 4}M{E2 - 12} {EY + 4}Q{E2} {EY - 14} {E2 + 12} {EY + 4}" {s} stroke-width="6"/>'
        brows = brow('M172 160Q185 152 198 158') + brow('M234 158Q247 152 260 160')
        mouth = f'<path d="M196 230Q217 262 238 230Z" fill="#8a2f45" stroke="{INK}" stroke-width="4.5" stroke-linejoin="round"/>'
    elif mood == 'laugh':
        eyes = f'<path d="M{E1 - 10} {EY - 10}L{E1 + 8} {EY}L{E1 - 10} {EY + 10}M{E2 + 10} {EY - 10}L{E2 - 8} {EY}L{E2 + 10} {EY + 10}" {s} stroke-width="6"/>'
        brows = brow('M170 158Q184 148 198 156') + brow('M234 156Q248 148 262 158')
        mouth = (f'<path d="M190 226Q217 280 244 226Z" fill="#8a2f45" stroke="{INK}" stroke-width="4.5" stroke-linejoin="round"/>'
                 f'<ellipse cx="217" cy="245" rx="12" ry="6" fill="#ff8fa3"/>')
    elif mood == 'confused':
        eyes = dot(E1, EY + 2, 8, 10) + dot(E2, EY - 2)
        brows = brow('M172 170L198 170') + brow('M234 158Q248 146 262 156')
        mouth = f'<path d="M200 240q6 -7 12 0t12 0t12 0" {s} stroke-width="5"/>'
    elif mood == 'shocked':
        eyes = ''.join(f'<circle cx="{x}" cy="{EY}" r="17" fill="#fff" stroke="{INK}" stroke-width="4.5"/><circle cx="{x + 2}" cy="{EY}" r="6" fill="{INK}"/>' for x in (E1, E2))
        brows = brow('M170 152Q184 140 198 148') + brow('M234 148Q248 140 262 152')
        mouth = f'<ellipse cx="217" cy="246" rx="13" ry="17" fill="#8a2f45" stroke="{INK}" stroke-width="4.5"/>'
    elif mood == 'thinking':
        eyes = ''.join(f'<ellipse cx="{x}" cy="{EY}" rx="10" ry="13" fill="#fff" stroke="{INK}" stroke-width="4"/><circle cx="{x + 4}" cy="{EY - 5}" r="5.5" fill="{INK}"/>' for x in (E1, E2))
        brows = brow('M172 168L198 166') + brow('M234 160Q248 150 262 158')
        mouth = f'<path d="M208 242L234 236" {s} stroke-width="5"/>'
    elif mood == 'sad':
        eyes = dot(E1, EY + 3, 8, 10) + dot(E2, EY + 3, 8, 10)
        brows = brow('M172 170L198 160') + brow('M234 160L260 170')
        mouth = f'<path d="M202 248Q217 236 232 248" {s} stroke-width="5"/>'
        extra = f'<path d="M{E2 + 2} {EY + 16}q-7 12 0 16q7 -4 0 -16Z" fill="#6cc4ff" stroke="{INK}" stroke-width="2.5"/>'
    elif mood == 'angry':
        eyes = dot(E1, EY + 2, 9, 9) + dot(E2, EY + 2, 9, 9)
        brows = brow('M170 158L198 172') + brow('M234 172L262 158')
        mouth = (f'<rect x="199" y="232" width="36" height="16" rx="6" fill="#fff" stroke="{INK}" stroke-width="4"/>'
                 f'<path d="M199 240H235" stroke="{INK}" stroke-width="2.5"/>')
        extra = f'<ellipse cx="160" cy="226" rx="17" ry="9" fill="#ff5a5a" opacity=".45"/><ellipse cx="272" cy="226" rx="17" ry="9" fill="#ff5a5a" opacity=".45"/>'
    else:  # explain
        eyes = dot(E1, EY) + dot(E2, EY)
        brows = brow('M172 160Q185 154 198 158') + brow('M234 158Q247 154 260 160')
        mouth = f'<path d="M203 234Q218 254 233 234Z" fill="#8a2f45" stroke="{INK}" stroke-width="4.5" stroke-linejoin="round"/>'
    glasses = ''
    if kind == 'makcik':
        glasses = (f'<circle cx="{E1}" cy="{EY}" r="22" fill="#fff" fill-opacity=".18" stroke="{INK}" stroke-width="4"/>'
                   f'<circle cx="{E2}" cy="{EY}" r="22" fill="#fff" fill-opacity=".18" stroke="{INK}" stroke-width="4"/>'
                   f'<path d="M208 194Q216 188 224 194" stroke="{INK}" stroke-width="4" fill="none"/>')
    return f'<g class="eyes">{eyes}</g>{brows}{glasses}<g class="mc">{mouth}</g>{extra}'


def arm(pose, skin, shirt):
    def limb(d):
        return (f'<path d="{d}" stroke="{INK}" stroke-width="52" stroke-linecap="round" fill="none"/>'
                f'<path d="{d}" stroke="{shirt}" stroke-width="42" stroke-linecap="round" fill="none"/>')
    hand = lambda x, y: f'<circle cx="{x}" cy="{y}" r="23" fill="{skin}" stroke="{INK}" stroke-width="5"/>'
    if pose == 'explain':
        return (limb('M322 420Q372 380 378 300') + f'<rect x="366" y="214" width="18" height="50" rx="9" fill="{skin}" stroke="{INK}" stroke-width="5"/>'
                + hand(378, 272))
    if pose == 'thinking':
        return limb('M330 470Q372 380 268 304') + hand(252, 292) + f'<path d="M238 280Q244 268 256 270" stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round"/>'
    if pose == 'shocked':
        return limb('M86 476Q60 360 110 280') + limb('M334 476Q360 360 310 280') + hand(110, 262) + hand(310, 262)
    if pose == 'laugh':
        return limb('M330 480Q352 430 290 420') + hand(280, 420)
    return ''


def character(side, kind, moods):
    skin, shirt, acc, _ = CHARS[kind]
    cid = side[0].upper()
    torso = (f'<rect x="184" y="262" width="52" height="72" fill="{skin}" stroke="{INK}" stroke-width="5"/>'
             f'<path d="M66 540C66 392 118 326 210 322C302 326 354 392 354 540Z" fill="{shirt}" stroke="{INK}" stroke-width="5"/>'
             f'<path d="M176 326L210 368L244 326" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
    ears = ('' if kind in ('tudung', 'makcik') else
            f'<circle cx="122" cy="204" r="18" fill="{skin}" stroke="{INK}" stroke-width="5"/><circle cx="298" cy="204" r="18" fill="{skin}" stroke="{INK}" stroke-width="5"/>')
    head_r = 86 if kind in ('tudung', 'makcik') else 92
    head = f'<circle cx="210" cy="194" r="{head_r}" fill="{skin}" stroke="{INK}" stroke-width="5"/>'
    cheeks = '<ellipse cx="160" cy="228" rx="15" ry="9" fill="#ff7f91" opacity=".35"/><ellipse cx="272" cy="228" rx="15" ry="9" fill="#ff7f91" opacity=".35"/>'
    faces = ''.join(f'<g class="fc" id="{cid}f_{m}" style="opacity:0">{face(m, kind)}</g>' for m in moods)
    talk = (f'<g id="{cid}mo" style="opacity:0"><ellipse cx="217" cy="242" rx="15" ry="13" fill="#8a2f45" stroke="{INK}" stroke-width="4.5"/>'
            f'<ellipse cx="217" cy="249" rx="8" ry="4" fill="#ff8fa3"/></g>')
    arms = ''.join(f'<g id="{cid}a_{p}" style="opacity:0">{arm(p, skin, shirt)}</g>' for p in ('explain', 'thinking', 'shocked', 'laugh') if p in moods)
    flip = ' transform="translate(420 0) scale(-1 1)"' if side == 'right' else ''
    x = HEAD_X[side] - 210
    return (f'<div class="chr" id="{cid}" style="left:{x}px"><svg width="420" height="540" viewBox="0 0 420 540"><g{flip}>'
            f'<g id="{cid}body">{hair_back(kind, acc) if kind == "gadis" else ""}{torso}{hair_back(kind, acc) if kind != "gadis" else ""}'
            f'<g id="{cid}head">{ears}{head}{cheeks}{hair_front(kind, acc)}{faces}{talk}</g>{arms}</g></g></svg></div>')


def emote(kind, cid):
    if kind == 'confused':
        g = f'<text x="60" y="96" text-anchor="middle" font-family="Fredoka" font-weight="700" font-size="104" fill="#7b45d6" stroke="{INK}" stroke-width="4" paint-order="stroke">?</text>'
    elif kind == 'shocked':
        g = f'<text x="60" y="98" text-anchor="middle" font-family="Fredoka" font-weight="700" font-size="110" fill="#ff5a5a" stroke="{INK}" stroke-width="4" paint-order="stroke">!</text>'
    elif kind in ('happy', 'laugh'):
        star = lambda x, y, r: f'<path d="M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}Z" fill="#ffd23f" stroke="{INK}" stroke-width="3.5" stroke-linejoin="round"/>'
        g = star(52, 52, 34) + star(96, 26, 18) + star(92, 92, 14)
    elif kind == 'sad':
        g = f'<path d="M60 18C40 52 30 68 30 82A30 30 0 0 0 90 82C90 68 80 52 60 18Z" fill="#6cc4ff" stroke="{INK}" stroke-width="4"/><ellipse cx="48" cy="80" rx="6" ry="10" fill="#fff" opacity=".8"/>'
    elif kind == 'angry':
        g = ''.join(f'<path d="M{60 + dx * 14} {60 + dy * 14}Q{60 + dx * 40 - dy * 14} {60 + dy * 40 + dx * 14} {60 + dx * 44} {60 + dy * 44}" fill="none" stroke="#ff4545" stroke-width="12" stroke-linecap="round"/>'
                    for dx, dy in ((1, -1), (-1, -1), (-1, 1), (1, 1)))
    elif kind == 'thinking':
        g = (f'<circle cx="26" cy="96" r="9" fill="#fff" stroke="{INK}" stroke-width="4"/><circle cx="50" cy="70" r="14" fill="#fff" stroke="{INK}" stroke-width="4"/>'
             f'<circle cx="84" cy="36" r="22" fill="#fff" stroke="{INK}" stroke-width="4"/>')
    else:  # explain: light bulb
        g = (f'<path d="M60 12A34 34 0 0 0 40 74V88H80V74A34 34 0 0 0 60 12Z" fill="#ffe066" stroke="{INK}" stroke-width="4.5" stroke-linejoin="round"/>'
             f'<rect x="42" y="92" width="36" height="14" rx="5" fill="#b8b2c8" stroke="{INK}" stroke-width="4"/>'
             f'<path d="M52 58L60 70L68 58" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    return f'<svg width="120" height="120" viewBox="0 0 120 120">{g}</svg>'


# ---------------------------------------------------------------- drawing: places
def place_svg(p):
    o = f'stroke="{INK}" stroke-width="5" stroke-linejoin="round"'
    if p == 'kafe':
        return (f'<rect width="1080" height="1080" fill="#ffe2c9"/><rect y="0" width="1080" height="70" fill="#ffd2ad"/>'
                + ''.join(f'<path d="M{x} 0V90" stroke="{INK}" stroke-width="4"/><path d="M{x - 46} 150Q{x} 80 {x + 46} 150Z" fill="#ff8a5c" {o}/><circle cx="{x}" cy="160" r="12" fill="#fff3b0" {o}/>' for x in (190, 540, 890))
                + f'<rect x="700" y="300" width="300" height="200" rx="16" fill="#3d5a4f" {o}/>'
                + ''.join(f'<path d="M740 {y}H{740 + w}" stroke="#e9f5ee" stroke-width="9" stroke-linecap="round" opacity=".8"/>' for y, w in ((350, 150), (395, 210), (440, 120)))
                + f'<rect x="70" y="330" width="170" height="150" rx="14" fill="#fff6ea" {o}/><circle cx="155" cy="405" r="40" fill="#ff8a5c" {o}/>'
                + f'<rect x="0" y="880" width="1080" height="200" fill="#c9875c" {o}/><rect x="0" y="880" width="1080" height="30" fill="#e2a576" {o}/>')
    if p == 'rumah':
        return (f'<rect width="1080" height="1080" fill="#d8f1e6"/>'
                f'<rect x="360" y="190" width="360" height="300" rx="14" fill="#9fdcff" {o}/><path d="M540 190V490M360 340H720" stroke="{INK}" stroke-width="5"/>'
                f'<circle cx="640" cy="260" r="34" fill="#fff3b0"/><path d="M380 300q30 -26 60 0q30 -26 60 0" fill="#fff" opacity=".9"/>'
                f'<path d="M330 170Q380 340 330 520H300V170Z" fill="#ff9aa2" {o}/><path d="M750 170Q700 340 750 520H780V170Z" fill="#ff9aa2" {o}/>'
                f'<rect x="300" y="160" width="480" height="20" rx="10" fill="#c9875c" {o}/>'
                f'<rect x="90" y="250" width="130" height="160" rx="10" fill="#fff" {o}/><path d="M110 380L150 320L180 350L200 330V390H110Z" fill="#8fd16a"/>'
                f'<rect x="860" y="270" width="120" height="120" rx="60" fill="#fff" {o}/><path d="M920 300V330L940 345" stroke="{INK}" stroke-width="6" fill="none" stroke-linecap="round"/>'
                f'<rect x="20" y="820" width="1040" height="300" rx="60" fill="#7b9cf0" {o}/><rect x="0" y="960" width="1080" height="120" fill="#c7a27a"/>')
    if p == 'taman':
        return (f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fd3ff"/><stop offset="1" stop-color="#d9f3ff"/></linearGradient></defs>'
                f'<rect width="1080" height="1080" fill="url(#sky)"/><circle cx="930" cy="140" r="70" fill="#ffe066" {o}/>'
                f'<path d="M80 200q40 -50 90 -10q40 -40 80 10q30 30 -20 40h-140q-50 -10 -10 -40Z" fill="#fff" {o}/>'
                f'<path d="M560 130q40 -50 90 -10q40 -40 80 10q30 30 -20 40h-140q-50 -10 -10 -40Z" fill="#fff" {o}/>'
                f'<path d="M0 640Q270 520 560 620T1080 590V1080H0Z" fill="#9edb7b" {o}/><path d="M0 780Q360 690 700 770T1080 740V1080H0Z" fill="#7cc95e" {o}/>'
                + ''.join(f'<rect x="{x - 14}" y="{y}" width="28" height="120" fill="#a8744f" {o}/><circle cx="{x}" cy="{y - 10}" r="70" fill="#4fb36b" {o}/>' for x, y in ((120, 520), (540, 500), (960, 510))))
    if p == 'pejabat':
        return (f'<rect width="1080" height="1080" fill="#e7e2ff"/>'
                f'<rect x="80" y="150" width="380" height="320" rx="12" fill="#bfe6ff" {o}/>'
                + ''.join(f'<path d="M80 {y}H460" stroke="#ffffff" stroke-width="10"/>' for y in range(190, 470, 40))
                + f'<rect x="80" y="150" width="380" height="320" rx="12" fill="none" {o}/>'
                f'<rect x="640" y="230" width="340" height="16" rx="6" fill="#c9875c" {o}/>'
                f'<rect x="660" y="160" width="40" height="70" fill="#ff8a7a" {o}/><rect x="706" y="176" width="34" height="54" fill="#ffd23f" {o}/><rect x="746" y="150" width="44" height="80" fill="#6c9cf0" {o}/>'
                f'<path d="M880 230q-10 -60 30 -80q30 30 20 80Z" fill="#4fb36b" {o}/>'
                f'<circle cx="810" cy="380" r="60" fill="#fff" {o}/><path d="M810 345V380L835 395" stroke="{INK}" stroke-width="6" fill="none" stroke-linecap="round"/>'
                f'<rect x="0" y="900" width="1080" height="180" fill="#b9b0e6" {o}/>')
    if p == 'sekolah':
        return (f'<rect width="1080" height="1080" fill="#fff1b8"/>'
                f'<rect x="150" y="140" width="780" height="380" rx="16" fill="#2f6b4f" stroke="#a8744f" stroke-width="20"/>'
                f'<path d="M210 220q60 -30 120 0t120 0M220 300h200M600 230l60 60M660 230l-60 60M700 400h160" stroke="#e9f5ee" stroke-width="8" fill="none" stroke-linecap="round" opacity=".55"/>'
                f'<rect x="420" y="520" width="240" height="18" rx="8" fill="#a8744f" {o}/>'
                f'<circle cx="980" cy="110" r="50" fill="#fff" {o}/><path d="M980 80V110L1000 122" stroke="{INK}" stroke-width="6" fill="none" stroke-linecap="round"/>'
                f'<rect x="0" y="920" width="1080" height="160" fill="#e2b77c" {o}/>')
    # studio
    dots = ''.join(f'<circle cx="{x}" cy="{y}" r="6" fill="#ffffff" opacity=".35"/>' for y in range(40, 1080, 80) for x in range(40 + (y // 80 % 2) * 40, 1080, 80))
    return (f'<defs><radialGradient id="st" cx=".5" cy=".4" r=".8"><stop offset="0" stop-color="#ffb3c7"/><stop offset="1" stop-color="#b79cff"/></radialGradient></defs>'
            f'<rect width="1080" height="1080" fill="url(#st)"/>{dots}<ellipse cx="540" cy="1060" rx="640" ry="160" fill="#ffffff" opacity=".35"/>')


# ---------------------------------------------------------------- bubble
def bubble(m, idx):
    pad_x, pad_top, pad_bot, tag_h = 46, 28, 34, 54
    lh = m['px'] * 1.2
    w = int(min(BUB_MAXW, max(m['tw'] + 2 * pad_x, wd(m['name'], 30, True) + 2 * pad_x + 40, 300)))
    h = int(pad_top + tag_h + len(m['rows']) * lh + pad_bot)
    hx = HEAD_X[m['who']]
    cx = 540 + (-1 if m['who'] == 'left' else 1) * min(150, (1040 - w) / 2)
    x0 = int(cx - w / 2)
    y0 = int(max(40, 548 - h))
    tipx = hx + (60 if m['who'] == 'left' else -60)
    basex = min(max(tipx + (40 if m['who'] == 'left' else -40), x0 + 70), x0 + w - 70)
    tipy = 612
    if m.get('br'):   # compact bubble at the top, short tail towards the speaker's corner
        y0 = 24; tipy = y0 + h + 40
        tipx = x0 + 60 if m['who'] == 'left' else x0 + w - 60
        basex = tipx + (50 if m['who'] == 'left' else -50)
    bw, bh = w + 20, tipy - y0 + 20   # svg box (10px margin)
    X = lambda v: v - x0 + 10
    Y = lambda v: v - y0 + 10
    r = 44
    a, b = X(x0), Y(y0)
    rr, bb = X(x0 + w), Y(y0 + h)
    path = (f'M{a + r} {b}H{rr - r}Q{rr} {b} {rr} {b + r}V{bb - r}Q{rr} {bb} {rr - r} {bb}'
            f'H{X(basex) + 34}L{X(tipx)} {Y(tipy)}L{X(basex) - 34} {bb}H{a + r}Q{a} {bb} {a} {bb - r}V{b + r}Q{a} {b} {a + r} {b}Z')
    tagc = m['tagc']
    rows_html = []
    wi = 0
    for row, _ in m['rows']:
        parts = []
        for wt, hl in row:
            cls = 'w hl' if hl else 'w'
            st = f' style="--hc:{m["hlc"]}"' if hl else ''
            parts.append(f'<span class="{cls}" id="w{idx}_{wi}"{st}>{html.escape(wt)}</span>')
            wi += 1
        rows_html.append('<span class="row">' + ' '.join(parts) + '</span>')
    m['nwords'] = wi
    ox, oy = X(tipx) / bw * 100, Y(tipy) / bh * 100
    return (f'<div class="bub" id="bb{idx}" style="left:{x0 - 10}px;top:{y0 - 10}px;width:{bw}px;height:{bh}px;transform-origin:{ox:.1f}% {oy:.1f}%">'
            f'<svg width="{bw}" height="{bh}" style="position:absolute;left:0;top:0;overflow:visible"><path d="{path}" fill="{INK}" opacity=".18" transform="translate(9 11)"/>'
            f'<path d="{path}" fill="#fff" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/></svg>'
            f'<div class="tag" style="left:{10 + pad_x}px;top:{10 + pad_top}px;background:{tagc}">{html.escape(m["name"])}</div>'
            f'<div class="txt" style="left:{10 + pad_x}px;top:{10 + pad_top + tag_h}px;width:{w - 2 * pad_x}px;font-size:{m["px"]}px;line-height:{lh:.1f}px;color:{m["col"]}">'
            f'{"".join(rows_html)}</div></div>')


# ---------------------------------------------------------------- build
def build(chars, names, scenes):
    for sc in scenes:
        for m in sc['lines']:
            if sc['broll']: m['br'] = True
            layout(m, BR_SIZES if sc['broll'] else SIZES)
        nat = sum(0.8 + len(m["text"]) / 16 for m in sc['lines']) + 0.3
        sc['dur'] = sc['seconds'] or round(min(15, max(2.5, nat)) + (2.4 if sc['broll'] else 0), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    side_kind = {'left': chars[0], 'right': chars[1]}
    side_name = {'left': names[0], 'right': names[1]}
    tagcol = {'left': CHARS[chars[0]][1], 'right': CHARS[chars[1]][1]}
    used = {'left': {'neutral'}, 'right': {'neutral'}}
    for sc in scenes:
        for m in sc['lines']: used[m['who']].add(m['mood'])
    places = []
    for sc in scenes:
        if sc['place'] not in places: places.append(sc['place'])

    js, bubbles, emotes = [], [], []
    A = lambda s: js.append(s)
    # intro
    A('tl.fromTo("#L",{y:420},{y:0,duration:.7,ease:"back.out(1.3)",immediateRender:false},0.05);')
    A('tl.fromTo("#R",{y:420},{y:0,duration:.7,ease:"back.out(1.3)",immediateRender:false},0.2);')
    A('tl.fromTo("#bgs",{scale:1.08},{scale:1,duration:%.2f,ease:"none",immediateRender:false},0);' % total)
    for side in ('left', 'right'):
        c = side[0].upper()
        A(f'tl.fromTo("#{c}f_neutral",{{opacity:0}},{{opacity:1,duration:.01,immediateRender:false}},0);')
        n = max(1, int(total / 1.7))
        A(f'tl.fromTo("#{c}body",{{scaleY:1}},{{scaleY:1.014,duration:.85,yoyo:true,repeat:{n * 2 - 1},ease:"sine.inOut",transformOrigin:"50% 100%",immediateRender:false}},0);')
        t = 1.3 if side == 'left' else 2.4
        while t < total - 0.3:   # blinks (every face's eyes, so a mood switch mid-blink still looks right)
            A(f'tl.fromTo("#{c} .eyes",{{scaleY:1}},{{scaleY:.1,duration:.07,yoyo:true,repeat:1,ease:"power1.in",transformOrigin:"50% 50%",immediateRender:false}},{t:.2f});')
            t += 2.9 + (0.7 if side == 'right' else 0.4) * ((int(t * 10) % 3))
    # background places
    bg_html = ''.join(f'<svg class="bg" id="bg_{p}" width="1080" height="1080" viewBox="0 0 1080 1080" style="opacity:{1 if k == 0 else 0}">{place_svg(p)}</svg>'
                      for k, p in enumerate(places))
    cur_place, cur_mood = scenes[0]['place'], {'left': 'neutral', 'right': 'neutral'}
    start, idx, bhtml, bcss, was_small = 0.0, 0, '', '', False
    for si, sc in enumerate(scenes):
        br = sc['broll']
        if br:
            bh, bc, bjs = render_broll(br, si, start, sc['dur'], THEME, BR_BOX)
            bhtml, bcss = bhtml + bh, bcss or bc + BR_CSS
            A(bjs)
            if si < len(scenes) - 1: A(f'tl.to("#br{si}_",{{opacity:0,duration:.25}},{start + sc["dur"] - .3:.2f});')
        if bool(br) != was_small:   # characters shrink to the corners while a cutaway owns the middle
            was_small = bool(br)
            for c, dx in (('L', -BR_DX), ('R', BR_DX)):
                a, b = ((0, 1), (dx, BR_SMALL)) if was_small else ((dx, BR_SMALL), (0, 1))
                A(f'tl.fromTo("#{c}",{{x:{a[0]},scale:{a[1]},transformOrigin:"50% 100%"}},{{x:{b[0]},scale:{b[1]},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{start + .05 if si else 0:.2f});')
        if sc['place'] != cur_place:
            A(f'tl.fromTo("#bg_{sc["place"]}",{{opacity:0}},{{opacity:1,duration:.5,immediateRender:false}},{start:.2f});')
            A(f'tl.fromTo("#bg_{cur_place}",{{opacity:1}},{{opacity:0,duration:.5,immediateRender:false}},{start + 0.3:.2f});')
            cur_place = sc['place']
        weights = [0.8 + len(m["text"]) / 16 for m in sc['lines']]
        lead = 0.45 if si == 0 else 0.1
        k = (sc['dur'] - lead) / sum(weights)
        t = start + lead
        for li, m in enumerate(sc['lines']):
            slot = weights[li] * k
            m['name'], m['tagc'] = side_name[m['who']], tagcol[m['who']]
            bubbles.append(bubble(m, idx))
            c = m['who'][0].upper()
            o = 'R' if c == 'L' else 'L'
            t_in = t + 0.05
            last = si == len(scenes) - 1 and li == len(sc['lines']) - 1
            t_out = t + slot - 0.2
            A(f'tl.fromTo("#bb{idx}",{{opacity:0,scale:.3}},{{opacity:1,scale:1,duration:.38,ease:"back.out(1.7)",immediateRender:false}},{t_in:.2f});')
            if not last:
                A(f'tl.fromTo("#bb{idx}",{{opacity:1,scale:1}},{{opacity:0,scale:.85,duration:.16,ease:"power2.in",immediateRender:false}},{t_out:.2f});')
            # words appear while the mouth talks
            talk = min(max(0.5, slot - 0.75), 0.25 + m['nwords'] * 0.2)
            step = talk / max(1, m['nwords'])
            A(f'tl.fromTo("#bb{idx} .w",{{opacity:0,y:14}},{{opacity:1,y:0,duration:.18,stagger:{step:.3f},ease:"power2.out",immediateRender:false}},{t_in + 0.18:.2f});')
            t_talk = t_in + 0.18
            # mood change (speaker)
            mood = m['mood']
            if mood != cur_mood[m['who']]:
                prev = cur_mood[m['who']]
                A(f'tl.fromTo("#{c}f_{prev}",{{opacity:1}},{{opacity:0,duration:.12,immediateRender:false}},{t:.2f});')
                A(f'tl.fromTo("#{c}f_{mood}",{{opacity:0}},{{opacity:1,duration:.12,immediateRender:false}},{t:.2f});')
                if prev in ('explain', 'thinking', 'shocked', 'laugh'):
                    A(f'tl.fromTo("#{c}a_{prev}",{{opacity:1}},{{opacity:0,duration:.15,immediateRender:false}},{t:.2f});')
                if mood in ('explain', 'thinking', 'shocked', 'laugh'):
                    A(f'tl.fromTo("#{c}a_{mood}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.3,ease:"back.out(2)",immediateRender:false}},{t + 0.05:.2f});')
                cur_mood[m['who']] = mood
            # talking mouth
            A(f'tl.fromTo("#{c} .mc",{{opacity:1}},{{opacity:0,duration:.04,immediateRender:false}},{t_talk:.2f});')
            A(f'tl.fromTo("#{c}mo",{{opacity:0}},{{opacity:1,duration:.04,immediateRender:false}},{t_talk:.2f});')
            flaps = max(1, int(talk / 0.13))
            A(f'tl.fromTo("#{c}mo",{{scaleY:.25}},{{scaleY:1,duration:.13,yoyo:true,repeat:{flaps * 2 - 1},ease:"sine.inOut",transformOrigin:"50% 30%",immediateRender:false}},{t_talk:.2f});')
            A(f'tl.fromTo("#{c}mo",{{opacity:1}},{{opacity:0,duration:.04,immediateRender:false}},{t_talk + talk:.2f});')
            A(f'tl.fromTo("#{c} .mc",{{opacity:0}},{{opacity:1,duration:.04,immediateRender:false}},{t_talk + talk:.2f});')
            A(f'tl.fromTo("#{c}head",{{rotation:0}},{{rotation:3,duration:{talk / 4:.3f},yoyo:true,repeat:3,ease:"sine.inOut",transformOrigin:"50% 85%",immediateRender:false}},{t_talk:.2f});')
            A(f'tl.fromTo("#{c} svg",{{y:0}},{{y:-14,duration:.16,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t:.2f});')
            # listener nods near the end of the line
            if slot > 1.4:
                A(f'tl.fromTo("#{o}head",{{y:0}},{{y:9,duration:.16,yoyo:true,repeat:3,ease:"sine.inOut",immediateRender:false}},{t + slot - 0.85:.2f});')
            # emote
            if mood != 'neutral':
                eid = f'em{idx}'
                ex = 34 if m['who'] == 'left' else 926
                emotes.append(f'<div class="emo" id="{eid}" style="left:{ex}px">{emote(mood, eid)}</div>')
                A(f'tl.fromTo("#{eid}",{{opacity:0,scale:.2,rotation:-20}},{{opacity:1,scale:1,rotation:0,duration:.4,ease:"back.out(2.4)",immediateRender:false}},{t + 0.15:.2f});')
                A(f'tl.fromTo("#{eid}",{{y:0}},{{y:-12,duration:.5,yoyo:true,repeat:{max(1, int((slot - .9) / .5)) | 1},ease:"sine.inOut",immediateRender:false}},{t + 0.55:.2f});')
                if not last:
                    A(f'tl.fromTo("#{eid}",{{opacity:1}},{{opacity:0,duration:.18,immediateRender:false}},{t_out:.2f});')
            t += slot; idx += 1
        start += sc['dur']

    page = (PAGE.replace('{TOTAL}', str(total)).replace('{BG}', bg_html)
            .replace('{CHARS}', character('left', chars[0], sorted(used['left'])) + character('right', chars[1], sorted(used['right'])))
            .replace('{EMOTES}', ''.join(emotes)).replace('{BUBBLES}', ''.join(bubbles) + bhtml).replace('{JS}', '\n'.join(js))
            .replace('{BCSS}', bcss))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#ffe2c9;font-family:"Fredoka",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden}
#bgs{position:absolute;inset:0;transform-origin:50% 60%}
.bg{position:absolute;left:0;top:0}
.chr{position:absolute;top:556px;width:420px;height:540px}
.chr svg{overflow:visible}
.emo{position:absolute;top:566px;width:120px;height:120px;opacity:0}
.bub{position:absolute;opacity:0}
.tag{position:absolute;height:42px;line-height:34px;padding:0 20px;border-radius:21px;color:#fff;font-weight:700;font-size:28px;
 border:4px solid ''' + INK + ''';white-space:nowrap}
.txt{position:absolute;font-weight:600;white-space:nowrap}
.row{display:block}
.w{display:inline-block}
.hl{font-weight:700;background:linear-gradient(transparent 58%,var(--hc) 58%,var(--hc) 92%,transparent 92%);padding:0 4px;margin:0 -4px}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div id="bgs">{BG}</div>
{CHARS}
{EMOTES}
{BUBBLES}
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
    ap = argparse.ArgumentParser(description='Style 36 Dialog 2 Watak explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm36.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
