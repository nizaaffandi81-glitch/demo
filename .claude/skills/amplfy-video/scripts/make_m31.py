#!/usr/bin/env python3
"""Style 31: cat mascot explainer (no footage, silent), 1:1 1080x1080. Made for longer selling tips.
A chubby cream-and-orange cat mascot (original character) stands on a mint hill in a dreamy purple-pink sky full of
twinkling sparkles and drifting clouds. She explains everything in a big white speech bubble (Baloo 2): the bubble
pops out of her mouth, the lines bounce in one by one, key words get a marker swipe. She blinks, swishes her tail,
talks while the text comes in, hops into a new pose each scene and points at a floating prop (price tag, gift,
parcel, phone and more) that spins in on a glowing pedestal with an optional label ribbon.

Usage: python3 scripts/make_m31.py --content content.json [--out engine/m31.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m31.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines       1-6 short lines (strings or objects, see below); long lines wrap       required
  seconds     scene length, 2-15                                                     optional; default from text amount
  pose        what the cat does: point | wave | think | cheer | shrug | present     optional; default rotates
  mood        her face: happy | excited | surprised | wink | sad                     optional; default happy
  prop        the floating item she points at (bottom right):
              tag | gift | bag | coins | phone | star | chart | heart | megaphone | truck | camera | clock |
              bulb | box | fruit | fuel | globe | none (no prop: the bubble gets taller)   optional; default rotates
  prop_label  a few words on a ribbon under the prop, e.g. "DISKAUN 20%", "PERCUMA"  optional
  broll       an animated cutaway in the cat's pastel cartoon look (white tiles, plum outlines, Baloo 2): it takes
              the place of the prop (a scene has prop/prop_label OR broll, not both) and fills the middle of the
              frame; the bubble becomes a compact title (1-2 lines) and the cat shrinks to the bottom-left corner
              (still posing and talking). +2.4 s on the default scene length.                optional
              {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
              {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
              {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea   (icons 2-4 items; full rules in scripts/broll_lib.py)
A line is a string, or an object:
  text             the words                                                         required
  color            plum | pink | purple | teal | orange | red | green | blue | "#rrggbb"   default plum
  highlight        a word/phrase inside text, with a marker swipe behind it
  highlight_color  colour of the marker                                              default yellow
                   (yellow | pink | mint | sky | peach | "#rrggbb")
Example:
  {"scenes": [
    {"lines": ["Nak jualan laku?", {"text": "Mula dengan gambar cantik", "highlight": "gambar cantik"}], "pose": "point", "prop": "camera"},
    {"lines": ["Bagi hadiah kecil"], "prop": "gift", "prop_label": "PERCUMA", "mood": "excited"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every word, lines wrap inside the
bubble; below the minimum size the text is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

PLUM = '#2d1b5e'
COLORS = {'plum': PLUM, 'black': PLUM, 'pink': '#e0447f', 'purple': '#7a3fd1', 'teal': '#0f9488', 'orange': '#ea7a12',
          'red': '#e03a3a', 'green': '#2f9e44', 'blue': '#2f6fe4', 'white': '#ffffff', 'grey': '#7b7393'}
MARKS = {'yellow': '#ffd84d', 'pink': '#ffb3d1', 'mint': '#a6f0cf', 'sky': '#a9dcff', 'peach': '#ffc69e'}

# Baloo 2 (800) advance widths at 100px, chars 32..126 then "…" (measured in Chromium)
_C = ''.join(chr(i) for i in range(32, 127)) + '…'
_T = '20 30 41 71 57 80 67 22 31 31 35 55 24 35 24 34 61 39 52 52 60 52 56 48 56 56 26 27 49 51 49 50 107 63 62 57 67 55 53 66 67 31 41 62 51 80 68 70 58 71 61 55 56 66 63 86 60 57 56 30 36 32 49 51 30 54 59 49 59 55 43 57 59 28 29 56 28 85 58 59 59 59 41 49 40 58 55 79 52 55 48 34 28 34 50 71'
W = dict(zip(_C, map(int, _T.split())))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W.get(c, 58) for c in text) * px / 100 * 1.04


def color(v, where, table):
    if v is None: return None
    v = str(v).strip().lower()
    if v in table: return table[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(table)} or a hex like #ffd84d")


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


def choice(sc, key, vocab, where):
    v = sc.get(key)
    if v is None: return None
    v = str(v).strip().lower()
    if v not in vocab: die(f'{where}: "{key}" must be one of {" | ".join(vocab)}')
    return v


# ---------- text: wrap every line into rows at the largest size that fits the box ----------
def words_of(line):
    t, hl = line['text'], line['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    out, pos = [], 0
    for w in t.split(' '):
        out.append((w, k >= 0 and pos < k + len(hl) and pos + len(w) > k))
        pos += len(w) + 1
    return out


def rw(row, px):
    return width(' '.join(x[0] for x in row), px) + (.24 * px if any(x[1] for x in row) else 0)


def wrap(words, px, maxw):
    rows, cur = [], []
    for w in words:
        if cur and rw(cur + [w], px) > maxw: rows.append(cur); cur = [w]
        else: cur.append(w)
    return rows + [cur] if cur else rows


def balance(words, px, maxw):
    rows = wrap(words, px, maxw)
    lo, hi = maxw * .4, maxw
    for _ in range(14):
        mid = (lo + hi) / 2
        if len(wrap(words, px, mid)) <= len(rows): hi = mid
        else: lo = mid
    return wrap(words, px, hi)


def cut(word, px, maxw):
    while len(word) > 1 and width(word + '…', px) > maxw: word = word[:-1]
    return word + '…'


def fit_block(lines, maxw, maxh, best, minimum, lh, gap):
    ws = [words_of(l) for l in lines]
    tall = lambda rows, px: sum(len(r) for r in rows) * px * lh + gap * px * (len(rows) - 1)
    for px in range(best, max(minimum, int(best * .9)) - 1, -2):
        if all(rw(w, px) <= maxw for w in ws) and tall([[0]] * len(lines), px) <= maxh:
            return px, [[w] for w in ws]
    for px in range(best, minimum - 1, -2):
        rows = [balance(w, px, maxw) for w in ws]
        if any(rw(r, px) > maxw for rr in rows for r in rr): continue
        if tall(rows, px) <= maxh: return px, rows
    px = minimum
    rows = [[[(cut(w, px, maxw) if width(w, px) > maxw else w, h) for w, h in r] for r in wrap(w, px, maxw)] for w in ws]
    out, used = [], 0.0
    for rr in rows:
        keep = []
        for r in rr:
            need = px * lh + (gap * px if out and not keep else 0)
            if used + need > maxh: break
            keep.append(r); used += need
        if keep: out.append(keep)
        if len(keep) < len(rr):
            last = out[-1][-1] if out else None
            if last:
                while len(last) > 1 and rw(last, px) + width('…', px) > maxw: last.pop()
                last[-1] = (last[-1][0].rstrip('.,;:') + '…', last[-1][1])
            break
    return px, out


def row_html(row, hlc, uid):
    parts, i, n = [], 0, 0
    while i < len(row):
        j = i
        while j < len(row) and row[j][1] == row[i][1]: j += 1
        txt = html.escape(' '.join(x[0] for x in row[i:j]))
        if row[i][1]:
            parts.append(f'<span class="hl"><i class="mk" id="{uid}m{n}" style="background:{hlc}"></i><b>{txt}</b></span>'); n += 1
        else: parts.append(txt)
        i = j
    return ' '.join(parts), n


# ---------- props (200x200, flat colours with a dark outline) ----------
O = ' stroke="#2d1b5e" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"'


def _star(cx, cy, r1, r2, fill):
    pts = ' L'.join(f'{cx + (r1 if k % 2 == 0 else r2) * math.cos(math.radians(-90 + k * 36)):.1f} {cy + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(-90 + k * 36)):.1f}' for k in range(10))
    return f'<path d="M{pts} Z" fill="{fill}"{O}/>'


def _spiky():
    d = ''
    for k in range(16):
        a = math.radians(k * 22.5)
        d += (f'M{100 + 62 * math.cos(a - .17):.0f} {110 + 70 * math.sin(a - .17):.0f} L{100 + 84 * math.cos(a):.0f} {110 + 92 * math.sin(a):.0f} '
              f'L{100 + 62 * math.cos(a + .17):.0f} {110 + 70 * math.sin(a + .17):.0f} Z ')
    return (f'<path d="{d}" fill="#7cb342"{O}/><ellipse cx="100" cy="110" rx="66" ry="74" fill="#9ccc65"{O}/>'
            f'<path d="M100 40 C96 24 104 14 116 8" fill="none"{O}/><path d="M78 80 L86 92 M120 76 L112 90 M70 128 L82 132 M128 130 L118 136 M98 150 L100 162" fill="none" stroke="#5f8f2a" stroke-width="5" stroke-linecap="round"/>')


PROPS = {
    'tag': f'<path d="M30 92 L92 30 H170 V108 L108 170 Z" fill="#ff7a8a"{O}/><circle cx="142" cy="58" r="12" fill="#fff"{O}/><text x="98" y="122" text-anchor="middle" font-family="Baloo 2" font-weight="800" font-size="58" fill="#fff" transform="rotate(-45 98 106)">%</text>',
    'gift': f'<rect x="34" y="84" width="132" height="92" rx="8" fill="#ff5d73"{O}/><rect x="24" y="60" width="152" height="32" rx="8" fill="#ff7a8a"{O}/><rect x="88" y="60" width="24" height="116" fill="#ffd84d"{O}/><path d="M100 60 C70 20 40 40 60 60 Z M100 60 C130 20 160 40 140 60 Z" fill="#ffd84d"{O}/>',
    'bag': f'<path d="M72 70 C72 30 128 30 128 70" fill="none"{O} stroke-width="9"/><path d="M38 66 H162 L172 176 H28 Z" fill="#9b6bff"{O}/><path d="M74 96 C74 128 126 128 126 96" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/>',
    'coins': ''.join(f'<ellipse cx="{x}" cy="{y}" rx="44" ry="16" fill="#ffc83d"{O}/>' for x, y in ((70, 168), (70, 150), (70, 132), (130, 168), (130, 150), (130, 132), (130, 114), (130, 96))) + f'<circle cx="104" cy="58" r="36" fill="#ffd84d"{O}/><text x="104" y="72" text-anchor="middle" font-family="Baloo 2" font-weight="800" font-size="36" fill="#c98a00">RM</text>',
    'phone': f'<rect x="58" y="22" width="84" height="160" rx="16" fill="#3d3a5c"{O}/><rect x="68" y="40" width="64" height="118" rx="6" fill="#a9dcff"/><circle cx="100" cy="168" r="5" fill="#fff"/><path d="M112 54 H176 Q186 54 186 64 V96 Q186 106 176 106 H136 L120 120 L124 106 H112 Q102 106 102 96 V64 Q102 54 112 54 Z" fill="#fff"{O}/><circle cx="126" cy="80" r="5" fill="#2d1b5e"/><circle cx="144" cy="80" r="5" fill="#2d1b5e"/><circle cx="162" cy="80" r="5" fill="#2d1b5e"/>',
    'star': _star(100, 106, 84, 36, '#ffd84d') + '<circle cx="78" cy="98" r="7" fill="#2d1b5e"/><circle cx="122" cy="98" r="7" fill="#2d1b5e"/><path d="M86 120 Q100 132 114 120" fill="none" stroke="#2d1b5e" stroke-width="5" stroke-linecap="round"/>',
    'chart': f'<rect x="30" y="120" width="34" height="56" rx="4" fill="#a6f0cf"{O}/><rect x="83" y="90" width="34" height="86" rx="4" fill="#5fd3a0"{O}/><rect x="136" y="54" width="34" height="122" rx="4" fill="#2fb57c"{O}/><path d="M28 96 L80 58 L112 74 L168 22 M140 22 H168 V50" fill="none"{O} stroke-width="8"/>',
    'heart': f'<path d="M100 172 C40 130 20 98 20 70 C20 44 40 26 64 26 C82 26 94 36 100 50 C106 36 118 26 136 26 C160 26 180 44 180 70 C180 98 160 130 100 172 Z" fill="#ff5d8f"{O}/><path d="M50 66 C52 54 60 48 70 48" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round"/>',
    'megaphone': f'<path d="M40 80 L130 36 V164 L40 120 Z" fill="#ff9f43"{O}/><rect x="20" y="78" width="26" height="44" rx="6" fill="#ffd84d"{O}/><path d="M58 124 L70 170 H92 L84 132" fill="#ff9f43"{O}/><path d="M150 70 Q166 100 150 130 M166 52 Q192 100 166 148" fill="none"{O}/>',
    'truck': f'<rect x="16" y="56" width="110" height="88" rx="8" fill="#4d8dff"{O}/><path d="M126 82 H162 L186 110 V144 H126 Z" fill="#7fb0ff"{O}/><path d="M136 92 H158 L172 110 H136 Z" fill="#fff"/><circle cx="54" cy="150" r="18" fill="#3d3a5c"{O}/><circle cx="152" cy="150" r="18" fill="#3d3a5c"{O}/><path d="M40 84 H90 M40 104 H76" stroke="#fff" stroke-width="8" stroke-linecap="round"/>',
    'camera': f'<rect x="22" y="58" width="156" height="112" rx="16" fill="#3fc1b0"{O}/><path d="M70 58 L82 36 H118 L130 58" fill="#3fc1b0"{O}/><circle cx="100" cy="114" r="36" fill="#fff"{O}/><circle cx="100" cy="114" r="18" fill="#2d1b5e"/><circle cx="92" cy="106" r="6" fill="#fff"/><circle cx="152" cy="80" r="7" fill="#ffd84d"/>',
    'clock': f'<path d="M42 40 L66 22 M158 40 L134 22" fill="none"{O} stroke-width="10"/><circle cx="100" cy="106" r="70" fill="#ff7a8a"{O}/><circle cx="100" cy="106" r="54" fill="#fff"/><path d="M100 70 V106 L126 120" fill="none"{O}/><path d="M60 174 L72 160 M140 174 L128 160" fill="none"{O}/>',
    'bulb': f'<path d="M100 20 C62 20 40 48 40 80 C40 108 58 122 68 138 V152 H132 V138 C142 122 160 108 160 80 C160 48 138 20 100 20 Z" fill="#ffe066"{O}/><rect x="70" y="152" width="60" height="30" rx="8" fill="#b8b2cc"{O}/><path d="M82 120 V96 L100 80 L118 96 V120" fill="none" stroke="#e8a400" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>',
    'box': f'<path d="M24 66 L100 34 L176 66 V150 L100 182 L24 150 Z" fill="#d9a066"{O}/><path d="M24 66 L100 98 L176 66 M100 98 V182" fill="none"{O}/><path d="M62 50 L138 82 V112" fill="none" stroke="#fff3c4" stroke-width="12"/>',
    'fruit': _spiky(),
    'fuel': f'<rect x="38" y="30" width="92" height="146" rx="12" fill="#ff5d5d"{O}/><rect x="54" y="48" width="60" height="44" rx="6" fill="#fff"{O}/><path d="M130 72 H150 Q162 72 162 84 V140 Q162 152 170 152 Q178 152 178 140 V88 L160 66" fill="none"{O}/><rect x="28" y="170" width="112" height="14" rx="5" fill="#3d3a5c"{O}/>',
    'globe': f'<circle cx="100" cy="100" r="76" fill="#6cc6ff"{O}/><path d="M60 52 C80 60 72 84 92 88 C110 92 104 116 86 124 C70 130 64 150 72 166 M140 46 C126 64 140 76 154 78 C168 80 172 100 166 120" fill="none" stroke="#2fb57c" stroke-width="14" stroke-linecap="round"/><circle cx="100" cy="100" r="76" fill="none"{O}/>',
}
PROP_NAMES = tuple(PROPS) + ('none',)
DEF_PROPS = ('bulb', 'star', 'heart', 'gift')

# ---------- the cat (viewBox 400x520); arms hang down and rotate at the shoulder ----------
SHL, SHR = (122, 330), (278, 330)
POSES = {'point': (14, -104), 'wave': (12, -128), 'think': (12, 150), 'cheer': (128, -128), 'shrug': (58, -58),
         'present': (36, -128), 'rest': (8, -8)}
POSE_NAMES = ('point', 'wave', 'think', 'cheer', 'shrug', 'present')
DEF_POSES = ('wave', 'point', 'present', 'think', 'point', 'cheer')
MOODS = ('happy', 'excited', 'surprised', 'wink', 'sad')
CREAM, PATCH, PINK = '#fff3e2', '#ffa94d', '#ff9ec4'
K = ' stroke="#2d1b5e" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"'


def paw(side):
    x, y = SHL if side == 'L' else SHR
    return (f'<g id="a{side}"><rect x="{x - 24}" y="{y - 20}" width="48" height="112" rx="24" fill="{CREAM}"{K}/>'
            f'<path d="M{x - 10} {y + 78} v10 M{x + 10} {y + 78} v10" stroke="#e6cdb0" stroke-width="5" stroke-linecap="round"/></g>')


def star_eye(cx, cy):
    pts = ' L'.join(f'{cx + (24 if k % 2 == 0 else 10) * math.cos(math.radians(-90 + k * 36)):.1f} {cy + (24 if k % 2 == 0 else 10) * math.sin(math.radians(-90 + k * 36)):.1f}' for k in range(10))
    return f'<path d="M{pts} Z" fill="#ffd84d" stroke="#2d1b5e" stroke-width="4" stroke-linejoin="round"/>'


CAT = f'''<svg viewBox="0 0 400 520" width="400" height="520" overflow="visible">
<ellipse cx="200" cy="506" rx="150" ry="16" fill="rgba(45,27,94,.25)"/>
<g id="cb">
<path id="tail" d="M290 440 C372 446 392 356 352 304 C336 284 352 262 372 276" fill="none" stroke="#2d1b5e" stroke-width="40" stroke-linecap="round"/>
<path id="tail2" d="M290 440 C372 446 392 356 352 304 C336 284 352 262 372 276" fill="none" stroke="{PATCH}" stroke-width="26" stroke-linecap="round"/>
<ellipse cx="200" cy="392" rx="118" ry="104" fill="{CREAM}"{K}/>
<ellipse cx="200" cy="410" rx="70" ry="64" fill="#ffffff"/>
<ellipse cx="148" cy="490" rx="42" ry="22" fill="{CREAM}"{K}/><ellipse cx="252" cy="490" rx="42" ry="22" fill="{CREAM}"{K}/>
<path d="M118 300 Q200 336 282 300 L286 326 Q200 362 114 326 Z" fill="#20c4b0"{K}/><path d="M230 330 L262 376 L238 384 L222 340 Z" fill="#20c4b0"{K}/>
{paw('L')}{paw('R')}
<g id="hd">
<path d="M78 140 L92 34 L172 94 Z" fill="{CREAM}"{K}/><path d="M96 120 L104 66 L146 98 Z" fill="{PINK}"/>
<path d="M322 140 L308 34 L228 94 Z" fill="{PATCH}"{K}/><path d="M304 120 L296 66 L254 98 Z" fill="{PINK}"/>
<ellipse cx="200" cy="196" rx="142" ry="118" fill="{CREAM}"{K}/>
<path d="M232 82 C282 86 330 120 338 176 C312 168 292 148 280 128 C268 150 246 156 226 150 C236 128 238 104 232 82 Z" fill="{PATCH}"/>
<path d="M150 92 Q160 112 152 128 M176 86 Q184 104 178 120" fill="none" stroke="{PATCH}" stroke-width="9" stroke-linecap="round"/>
<ellipse cx="200" cy="196" rx="142" ry="118" fill="none"{K}/>
<ellipse cx="124" cy="236" rx="22" ry="13" fill="{PINK}" opacity=".8"/><ellipse cx="276" cy="236" rx="22" ry="13" fill="{PINK}" opacity=".8"/>
<path d="M56 214 L106 222 M58 240 L106 236 M344 214 L294 222 M342 240 L294 236" stroke="#2d1b5e" stroke-width="4" stroke-linecap="round"/>
<g id="eyes">
<g id="e_norm"><ellipse cx="150" cy="200" rx="22" ry="28" fill="#2d1b5e"/><ellipse cx="250" cy="200" rx="22" ry="28" fill="#2d1b5e" id="eRn"/>
<circle cx="158" cy="189" r="8" fill="#fff"/><circle cx="143" cy="210" r="4" fill="#fff"/><g id="eRh"><circle cx="258" cy="189" r="8" fill="#fff"/><circle cx="243" cy="210" r="4" fill="#fff"/></g></g>
<g id="e_star" opacity="0">{star_eye(150, 200)}{star_eye(250, 200)}</g>
<g id="e_surp" opacity="0"><circle cx="150" cy="200" r="16" fill="#fff" stroke="#2d1b5e" stroke-width="6"/><circle cx="150" cy="200" r="7" fill="#2d1b5e"/><circle cx="250" cy="200" r="16" fill="#fff" stroke="#2d1b5e" stroke-width="6"/><circle cx="250" cy="200" r="7" fill="#2d1b5e"/></g>
</g>
<path id="e_wink" d="M228 204 Q250 184 272 204" fill="none" stroke="#2d1b5e" stroke-width="7" stroke-linecap="round" opacity="0"/>
<path id="e_sad" d="M124 176 L168 162 M276 176 L232 162" fill="none" stroke="#2d1b5e" stroke-width="7" stroke-linecap="round" opacity="0"/>
<path d="M190 226 H210 L200 238 Z" fill="#ff7aa8" stroke="#2d1b5e" stroke-width="4" stroke-linejoin="round"/>
<path id="m_smile" d="M178 246 Q189 260 200 246 Q211 260 222 246" fill="none" stroke="#2d1b5e" stroke-width="6" stroke-linecap="round"/>
<path id="m_talk" d="M180 246 Q200 244 220 246 Q216 278 200 278 Q184 278 180 246 Z" fill="#c2335f" stroke="#2d1b5e" stroke-width="6" stroke-linejoin="round" opacity="0"/>
<ellipse id="m_o" cx="200" cy="260" rx="12" ry="15" fill="#c2335f" stroke="#2d1b5e" stroke-width="6" opacity="0"/>
<path id="m_sad" d="M182 264 Q200 248 218 264" fill="none" stroke="#2d1b5e" stroke-width="6" stroke-linecap="round" opacity="0"/>
</g></g></svg>'''


def rnd(seed):
    """Small seeded pseudo-random generator (deterministic scatter)."""
    x = seed
    while True:
        x = (x * 1103515245 + 12345) % 2147483648
        yield x / 2147483648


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
            if isinstance(ln, (int, float)) and not isinstance(ln, bool): ln = str(ln)
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: needs non-empty "text"')
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw, COLORS) or PLUM,
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw, MARKS) or MARKS['yellow']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and (sc.get('prop') not in (None, 'none') or sc.get('prop_label')): die(f'{w}: use only one of "prop"/"prop_label" or "broll" (the b-roll replaces the prop)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'pose': choice(sc, 'pose', POSE_NAMES, w), 'mood': choice(sc, 'mood', MOODS, w),
                    'prop': 'none' if broll else choice(sc, 'prop', PROP_NAMES, w), 'label': short(sc.get('prop_label'), f'{w} "prop_label"', 24),
                    'broll': broll})
    return out


BX, BY, BW = 350, 56, 690           # speech bubble box
SMALL = .62                         # cat scale (about her bottom-left) in b-roll scenes
BR_BOX = (60, 345, 960, 395)        # b-roll under the compact bubble (clear of its tail), above the small cat
THEME = dict(font='"Baloo 2",sans-serif', ink=PLUM, accent=COLORS['pink'], accent2=COLORS['purple'], warm='#ffa94d', gold='#ffd84d',
             ok='#45cf9c', card='#ffffff', card_line=PLUM, shadow='0 10px 0 rgba(45,27,94,.22)', radius=.3, stroke=1.3,
             ease_in='back.out(2.2)', label_weight=800, year_weight=800, tracking='0', measure=lambda t, px, wt: width(t, px))
# labels sit on the purple-pink sky: white (plum again on the light route panel)
BR_CSS = ('.br-tlab,.br-v{color:#fff;text-shadow:0 3px 0 rgba(45,27,94,.45)}.br-ty{color:#ffd84d}'
          '.br-panel~.br-v{color:#2d1b5e;text-shadow:none}.br-panel~.br-ty{color:#e0447f}\n')


def build(scenes):
    N = len(scenes)
    for k, sc in enumerate(scenes):
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(round(min(12.0, max(3.5, 2.4 + chars / 14)), 1) + (2.4 if sc['broll'] else 0), 1)
        sc['pose'] = sc['pose'] or DEF_POSES[k % len(DEF_POSES)]
        sc['mood'] = sc['mood'] or 'happy'
        if sc['prop'] is None: sc['prop'] = DEF_PROPS[k % len(DEF_PROPS)]
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    body, js, start, talk, bcss, was_small = '', '', 0.0, [], '', False
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        T = lambda x: round(s + x, 2)
        has = sc['prop'] != 'none'
        br = sc['broll']
        bh = 190 if br else 500 if has else 700
        px, rows = fit_block(sc['lines'], BW - 96, bh - 90, 90, 30, 1.14, .24)
        inner, ri, mks = '', 0, []
        for li, rr in enumerate(rows):
            l = sc['lines'][li]
            inner += f'<div class="ln" style="color:{l["color"]};margin-top:{0 if li == 0 else round(px * .24)}px">'
            for r in rr:
                h_, n = row_html(r, l['hlc'], f'{p}r{ri}')
                inner += f'<div class="row" id="{p}r{ri}">{h_}</div>'
                mks += [(ri, k) for k in range(n)]; ri += 1
            inner += '</div>'
        bub = (f'<div class="bub" id="{p}b" style="height:{bh}px"><div class="txt" style="font-size:{px}px;height:{bh - 90}px">{inner}</div>'
               f'<svg class="tail" viewBox="0 0 120 110" width="120" height="110" style="top:{bh - 14}px"><path d="M20 0 L100 0 C80 40 40 80 0 108 C26 70 30 36 20 0 Z" fill="#fff"/>'
               f'<path d="M100 0 C80 40 40 80 0 108 C26 70 30 36 20 0" fill="none" stroke="#2d1b5e" stroke-width="7" stroke-linejoin="round"/></svg></div>')
        prop = ''
        if has:
            lab = ''
            if sc['label']:
                lt, lpx = sc['label'].upper(), 40
                while lpx > 22 and width(lt, lpx) > 330: lpx -= 1
                if width(lt, lpx) > 330: lt = cut(lt, lpx, 330)
                lab = f'<div class="rib" id="{p}l" style="font-size:{lpx}px">{html.escape(lt)}</div>'
            prop = (f'<div class="prop" id="{p}p"><div class="glow"></div><div class="ped"></div>'
                    f'<div class="pi" id="{p}pi"><svg viewBox="0 0 200 200" width="250" height="250" overflow="visible">{PROPS[sc["prop"]]}</svg></div>{lab}</div>')
        brh, bc, bjs = render_broll(br, si, s, d, THEME, BR_BOX)
        bcss = bcss or (bc and bc + BR_CSS); js += bjs
        if br and si < N - 1:
            js += f'tl.to("#br{si}_",{{opacity:0,duration:.25}},{round(s + d - .3, 2)});\n'
        if bool(br) != was_small:   # the cat shrinks to the bottom-left corner while a b-roll owns the middle
            a, b = (1, SMALL) if br else (SMALL, 1)
            js += f'tl.fromTo("#cat",{{scale:{a},transformOrigin:"0% 100%"}},{{scale:{b},duration:.45,ease:"back.out(1.6)",immediateRender:false}},{(s + .05 if si else 0):.2f});\n'
            was_small = bool(br)
        body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">{prop}{bub}{brh}</div>\n'
        # bubble pops from the tail corner, rows bounce in, markers swipe
        js += f'tl.fromTo("#{p}b",{{scale:0,rotation:-6}},{{scale:1,rotation:0,duration:.5,ease:"back.out(1.7)",immediateRender:false}},{T(.2)});\n'
        t0 = .55
        step = min(.28, max(.12, (d - 2.2) / max(ri, 1) / 2))
        for r in range(ri):
            js += f'tl.fromTo("#{p}r{r}",{{opacity:0,y:30,scale:.85}},{{opacity:1,y:0,scale:1,duration:.4,ease:"back.out(2.2)",immediateRender:false}},{T(t0 + step * r)});\n'
        talk.append((T(t0), T(t0 + step * ri + .4)))
        for r, k in mks:
            js += f'tl.fromTo("#{p}r{r}m{k}",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power2.out",immediateRender:false}},{T(t0 + step * ri + .2)});\n'
        if has:
            js += f'tl.fromTo("#{p}p",{{scale:0,rotation:-25,y:60}},{{scale:1,rotation:0,y:0,duration:.6,ease:"back.out(1.8)",immediateRender:false}},{T(.45)});\n'
            live = d - 1.3
            if live > 1:
                rep = max(1, int(live / 1.3) // 2 * 2 - 1)
                js += f'tl.fromTo("#{p}pi",{{y:0,rotation:-3}},{{y:-18,rotation:3,duration:.65,yoyo:true,repeat:{rep},ease:"sine.inOut",immediateRender:false}},{T(1.05)});\n'
            if sc['label']:
                js += f'tl.fromTo("#{p}l",{{scaleX:0}},{{scaleX:1,duration:.4,ease:"back.out(2)",immediateRender:false}},{T(.9)});\n'
        if si < N - 1:
            js += f'tl.to("#{p}b",{{scale:0,opacity:0,duration:.25,ease:"back.in(2)"}},{round(s + d - .3, 2)});'
            if has: js += f'tl.to("#{p}p",{{scale:0,rotation:20,duration:.25,ease:"back.in(2)"}},{round(s + d - .3, 2)});'
            js += '\n'
        # the cat hops into this scene's pose
        a = POSES[sc['pose']]
        js += f'tl.to("#cat",{{keyframes:[{{y:-46,duration:.2,ease:"power2.out"}},{{y:0,duration:.22,ease:"bounce.out"}}]}},{s});\n'
        js += (f'tl.to("#aL",{{rotation:{a[0]},svgOrigin:"{SHL[0]} {SHL[1]}",duration:.45,ease:"back.out(1.8)"}},{T(.05)});'
               f'tl.to("#aR",{{rotation:{a[1]},svgOrigin:"{SHR[0]} {SHR[1]}",duration:.45,ease:"back.out(1.8)"}},{T(.05)});\n')
        if sc['pose'] == 'wave':
            n = max(1, int((d - 1.0) / .5) // 2 * 2 - 1)
            js += f'tl.to("#aR",{{rotation:{a[1] + 28},svgOrigin:"{SHR[0]} {SHR[1]}",duration:.25,yoyo:true,repeat:{n},ease:"sine.inOut"}},{T(.55)});\n'
        if sc['pose'] == 'think':
            js += f'tl.to("#hd",{{rotation:-7,svgOrigin:"200 300",duration:.4}},{T(.1)});'
        else:
            js += f'tl.to("#hd",{{rotation:0,svgOrigin:"200 300",duration:.4}},{T(.1)});'
        m = sc['mood']
        vis = {'e_norm': m in ('happy', 'wink', 'sad'), 'e_star': m == 'excited', 'e_surp': m == 'surprised', 'e_wink': m == 'wink',
               'e_sad': m == 'sad', 'm_smile': m in ('happy', 'excited', 'wink'), 'm_o': m == 'surprised', 'm_sad': m == 'sad'}
        js += ''.join(f'tl.set("#{k}",{{opacity:{1 if v else 0}}},{s});' for k, v in vis.items())
        js += f'tl.set(["#eRn","#eRh"],{{opacity:{0 if m == "wink" else 1}}},{s});\n'
        start += d
    for a_, b_ in talk:            # mouth flaps while the lines come in (plain sets: seek-safe)
        x, op = a_, True
        while x < b_ - .05:
            js += f'tl.set("#m_talk",{{opacity:{1 if op else 0}}},{x:.2f});'
            x += .14 if op else .11; op = not op
        js += f'tl.set("#m_talk",{{opacity:0}},{b_:.2f});\n'
    bt = 1.1
    while bt < total - .3:
        js += f'tl.set("#eyes",{{scaleY:.1,svgOrigin:"200 200"}},{bt:.2f});tl.set("#eyes",{{scaleY:1,svgOrigin:"200 200"}},{bt + .12:.2f});'
        bt += 3.1 if int(bt * 10) % 2 else 2.4
    js = ''.join(f'gsap.set({m_[0]},{m_[1]});tl.set({m_[0]},{m_[1]},0);' for m_ in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js)) + '\n' + js
    # sky decoration: seeded sparkles that twinkle and clouds that drift
    r = rnd(31)
    deco, djs = '', ''
    for i in range(16):
        x, y, sz = int(30 + next(r) * 1020), int(20 + next(r) * 560), int(14 + next(r) * 22)
        deco += f'<div class="spk" id="k{i}" style="left:{x}px;top:{y}px;width:{sz}px;height:{sz}px"></div>'
        per = round(1.2 + next(r) * 1.4, 2)
        djs += f'tl.fromTo("#k{i}",{{scale:.3,opacity:.25,rotation:0}},{{scale:1,opacity:.95,rotation:45,duration:{per},yoyo:true,repeat:{max(1, int(total / per))},ease:"sine.inOut",immediateRender:false}},{round(next(r) * 1.5, 2)});\n'
    for i, (x, y, w) in enumerate(((60, 120, 220), (720, 640, 260), (420, 40, 180))):
        deco += f'<div class="cloud" id="cl{i}" style="left:{x}px;top:{y}px;width:{w}px;height:{int(w * .42)}px"></div>'
        djs += f'tl.fromTo("#cl{i}",{{x:0}},{{x:{-60 if i % 2 else 70},duration:{total},ease:"sine.inOut",immediateRender:false}},0);\n'
    return total, PAGE.format(total=total, body=body, js=djs + js, cat=CAT, deco=deco, tails=max(1, int(total / .9)), bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#7b55e0;font-family:"Baloo 2",sans-serif}}
#sky{{position:absolute;inset:0;background:radial-gradient(circle at 78% 18%,rgba(255,255,255,.35),transparent 30%),
  linear-gradient(165deg,#6a4be0 0%,#a35ee8 38%,#ff8fc8 72%,#ffc4a3 100%)}}
.spk{{position:absolute;background:#fff;clip-path:polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%);opacity:.6}}
.cloud{{position:absolute;border-radius:999px;background:rgba(255,255,255,.55);filter:blur(1px)}}
.cloud:before,.cloud:after{{content:"";position:absolute;background:inherit;border-radius:50%}}
.cloud:before{{width:55%;height:120%;left:14%;top:-55%}}.cloud:after{{width:40%;height:95%;left:48%;top:-38%}}
#hill{{position:absolute;left:-160px;top:930px;width:900px;height:400px;border-radius:50%;background:linear-gradient(#8ff0c8,#45cf9c);box-shadow:inset 0 14px 0 rgba(255,255,255,.35)}}
#hill2{{position:absolute;left:560px;top:990px;width:760px;height:300px;border-radius:50%;background:linear-gradient(#b5f5da,#6edbb0)}}
.scene{{position:absolute;inset:0}}
.bub{{position:absolute;left:350px;top:56px;width:690px;background:#fff;border:7px solid #2d1b5e;border-radius:48px;
  box-shadow:0 14px 0 rgba(45,27,94,.22);padding:38px 41px;transform-origin:60px 100%}}
.tail{{position:absolute;left:22px;overflow:visible}}
.txt{{display:flex;flex-direction:column;justify-content:center;text-align:center;line-height:1.14;font-weight:800;color:#2d1b5e}}
.row{{white-space:nowrap}}
.hl{{position:relative;display:inline-block;padding:0 .12em}}
.hl b{{position:relative;font-weight:800}}
.mk{{position:absolute;left:0;right:0;top:.22em;bottom:.08em;border-radius:.3em;transform-origin:left center;rotate:-1.5deg}}
.prop{{position:absolute;left:600px;top:600px;width:400px;height:420px;transform-origin:50% 80%}}
.glow{{position:absolute;left:40px;top:10px;width:320px;height:320px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.85),rgba(255,255,255,0) 68%)}}
.ped{{position:absolute;left:80px;top:300px;width:240px;height:54px;border-radius:50%;background:#ffd84d;border:7px solid #2d1b5e;box-shadow:0 10px 0 rgba(45,27,94,.25)}}
.pi{{position:absolute;left:75px;top:40px;width:250px;height:250px}}
.rib{{position:absolute;left:20px;top:356px;width:360px;height:58px;line-height:62px;text-align:center;color:#fff;background:#e0447f;
  border:6px solid #2d1b5e;border-radius:14px;white-space:nowrap;box-shadow:0 8px 0 rgba(45,27,94,.25)}}
#cat{{position:absolute;left:14px;top:548px;width:400px;height:520px}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="sky"></div>{deco}<div id="hill2"></div><div id="hill"></div></div>
<div id="clay" class="clip" data-start="0" data-duration="{total}" data-track-index="70"><div id="cat">{cat}</div></div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
// tail swish + breathing, all video long
tl.fromTo(["#tail","#tail2"],{{rotation:-6,svgOrigin:"290 440"}},{{rotation:8,svgOrigin:"290 440",duration:.9,yoyo:true,repeat:{tails},ease:"sine.inOut",immediateRender:false}},0);
tl.fromTo("#cb",{{scaleY:1,svgOrigin:"200 510"}},{{scaleY:1.025,svgOrigin:"200 510",duration:1,yoyo:true,repeat:{tails},ease:"sine.inOut",immediateRender:false}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 31 cat mascot explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm31.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
