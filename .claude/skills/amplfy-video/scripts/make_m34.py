#!/usr/bin/env python3
"""Style 34: flat icon-grid explainer (no footage, silent), 1:1 1080x1080.
Swiss-style flat design: a light page with a faint layout grid, a bold left-aligned headline (Inter) at the top, and
below it a grid of flat coloured icon tiles with short labels. Tiles pop in along the grid in a diagonal wave, the
icon spins into place, then each icon breathes gently; a "highlight" tile gets a pulsing ring. Between scenes the
tiles collapse to dots. Headline zone and grid zone are separate, so text never sits on the icons.

Usage: python3 scripts/make_m34.py --content content.json [--out engine/m34.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m34.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines     1-6 short lines: the headline                                              required
  seconds   scene length, 2-15                                                         optional; default from text amount
  items     1-9 grid tiles. Each is a short label string, or an object:                optional
              label      a few words under the tile, e.g. "Harga minyak"               optional
              icon       one of the icon names below                                   optional; guessed from the label
              color      red | amber | green | blue | violet | teal | pink | charcoal | "#rrggbb"   optional; rotates
              highlight  true = this tile is the one that matters (pulsing ring)       optional
            Without items, the scene shows one big tile (icon guessed from the lines) framed by four small ones.
  icon      the big tile's icon for a scene without items                              optional; guessed from the lines
  broll     an animated cutaway in the grid zone, flat Swiss look (white tiles with flat-colour icons, blue track,
            red/amber pins): it complements the coloured tile grid, so a scene has items/icon OR broll. The headline
            (1-2 lines) stays on top as a compact title. +2.4 s on the default scene length.   optional
            {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
            {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
            {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
            (link arrow|plus|none; b-roll icon names are broll_lib's, listed in scripts/broll_lib.py, not the grid's)
Icons: fuel money coin chart_up chart_down globe truck ship plane car factory leaf tree fruit home people person clock
  calendar star heart shield bolt cart tag warning check cross bulb phone chat gift sun water fire search lock
A line is a string, or an object:
  text             the words                                                            required
  color            ink | red | amber | green | blue | violet | teal | pink | grey | "#rrggbb"   default ink
  highlight        a word/phrase inside text, printed white on a highlight_color block
  highlight_color  colour of that block                                                 default blue
Example:
  {"scenes": [
    {"lines": ["4 sebab harga", {"text": "petrol naik", "highlight": "naik"}],
     "items": [{"label": "Minyak dunia", "icon": "globe"}, {"label": "Ringgit lemah", "icon": "chart_down", "highlight": true},
               "Kos penghantaran", {"label": "Subsidi", "icon": "shield"}]},
    {"lines": ["Jimat dengan", "rancang perjalanan"], "icon": "car"}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line and label so nothing leaves
its zone; below the minimum size text is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

PAL = {'red': '#ff5a4e', 'amber': '#ffaa1f', 'green': '#22b46e', 'blue': '#2f6bff', 'violet': '#8b5cf6', 'teal': '#12b0bf',
       'pink': '#ff6fae', 'charcoal': '#262b36'}
COLORS = dict(PAL, ink='#161a22', grey='#7b8190', gray='#7b8190', white='#ffffff', black='#161a22')
INK = '#161a22'
ROT = ['blue', 'red', 'amber', 'green', 'violet', 'teal', 'pink', 'charcoal']
ICONS = ['fuel', 'money', 'coin', 'chart_up', 'chart_down', 'globe', 'truck', 'ship', 'plane', 'car', 'factory', 'leaf', 'tree',
         'fruit', 'home', 'people', 'person', 'clock', 'calendar', 'star', 'heart', 'shield', 'bolt', 'cart', 'tag', 'warning',
         'check', 'cross', 'bulb', 'phone', 'chat', 'gift', 'sun', 'water', 'fire', 'search', 'lock']
# keyword -> icon guess (Malay + English stems, matched at word start)
KEYS = [('petrol', 'fuel'), ('minyak', 'fuel'), ('diesel', 'fuel'), ('fuel', 'fuel'), ('stesen', 'fuel'),
        ('ringgit', 'coin'), ('duit', 'money'), ('wang', 'money'), ('rm', 'money'), ('harga', 'tag'), ('kos', 'money'), ('bayar', 'money'),
        ('untung', 'chart_up'), ('naik', 'chart_up'), ('meningkat', 'chart_up'), ('tinggi', 'chart_up'), ('turun', 'chart_down'),
        ('lemah', 'chart_down'), ('jatuh', 'chart_down'), ('rugi', 'chart_down'), ('hilang', 'cross'), ('dunia', 'globe'), ('global', 'globe'),
        ('eksport', 'ship'), ('import', 'ship'), ('kapal', 'ship'), ('pelabuhan', 'ship'), ('lori', 'truck'), ('hantar', 'truck'),
        ('penghantaran', 'truck'), ('logistik', 'truck'), ('kereta', 'car'), ('jalan', 'car'), ('perjalanan', 'car'), ('pelancong', 'plane'),
        ('terbang', 'plane'), ('kilang', 'factory'), ('industri', 'factory'), ('pokok', 'tree'), ('hutan', 'tree'), ('dusun', 'tree'),
        ('daun', 'leaf'), ('alam', 'leaf'), ('hijau', 'leaf'), ('lebah', 'leaf'), ('durian', 'fruit'), ('buah', 'fruit'), ('makan', 'fruit'),
        ('rumah', 'home'), ('keluarga', 'people'), ('rakyat', 'people'), ('orang', 'people'), ('pekebun', 'person'), ('petani', 'person'),
        ('masa', 'clock'), ('jam', 'clock'), ('hari', 'calendar'), ('tahun', 'calendar'), ('bulan', 'calendar'), ('subsidi', 'shield'),
        ('kerajaan', 'shield'), ('lindung', 'shield'), ('selamat', 'shield'), ('tenaga', 'bolt'), ('elektrik', 'bolt'), ('kuasa', 'bolt'),
        ('beli', 'cart'), ('pasar', 'cart'), ('kedai', 'cart'), ('jual', 'tag'), ('bahaya', 'warning'), ('risiko', 'warning'), ('awas', 'warning'),
        ('krisis', 'warning'), ('perang', 'fire'), ('api', 'fire'), ('panas', 'sun'), ('cuaca', 'sun'), ('air', 'water'), ('hujan', 'water'),
        ('idea', 'bulb'), ('tips', 'bulb'), ('jimat', 'bulb'), ('cara', 'bulb'), ('telefon', 'phone'), ('app', 'phone'), ('cakap', 'chat'),
        ('tanya', 'chat'), ('hadiah', 'gift'), ('suka', 'heart'), ('sayang', 'heart'), ('jaga', 'heart'), ('hargai', 'heart'), ('cari', 'search'),
        ('kenapa', 'search'), ('apa', 'search'), ('kunci', 'lock'), ('ya', 'check'), ('betul', 'check'), ('boleh', 'check'), ('tidak', 'cross'),
        ('bintang', 'star'), ('terbaik', 'star')]
DEFAULT_ICONS = ['star', 'bulb', 'globe', 'chart_up', 'heart', 'check', 'clock', 'people', 'gift']

# Inter advance widths at 100px, chars 32..126: weight 800 (headline) and 600 (labels), measured in Chromium
_C = ''.join(chr(i) for i in range(32, 127))
_T8 = ('22 36 59 66 66 103 68 35 38 38 58 69 35 47 35 40 69 44 64 66 69 63 66 59 66 66 35 36 69 69 69 58 104 77 66 74 72 61 59 75 75 29 '
       '59 74 57 94 77 77 65 78 66 66 68 73 77 106 76 75 68 38 40 38 49 48 38 59 64 60 64 60 41 64 64 28 28 59 28 93 64 62 64 64 42 57 '
       '38 64 62 86 59 62 58 49 39 49 69')
_T6 = ('25 32 52 64 65 100 66 33 37 37 54 67 32 47 32 38 66 42 62 64 67 61 64 58 64 64 32 33 67 67 67 54 100 73 66 74 72 61 59 75 75 28 '
       '58 70 57 92 76 77 64 77 65 65 66 74 73 102 72 71 65 37 38 37 48 47 35 57 62 58 62 59 39 63 61 26 26 57 26 90 61 61 62 62 40 55 '
       '35 61 59 84 57 59 57 45 36 45 67')
W8, W6 = dict(zip(_C, map(int, _T8.split()))), dict(zip(_C, map(int, _T6.split())))
TRACK = -0.02   # headline letter-spacing (em)
THEME = dict(font='"Inter",sans-serif', ink=INK, accent=PAL['blue'], accent2=PAL['teal'], warm=PAL['red'], gold=PAL['amber'],
             ok=PAL['green'], card='#ffffff', card_line='#ffffff', line='#e4e1d8', muted='#9aa0ad', paper='#ffffff',
             paper_dot='#e4e1d8', paper_line='#e4e1d8', wave='#b9c9f5', shadow='0 14px 0 rgba(22,26,34,.1)', radius=.24,
             ease_in='back.out(2.2)', label_weight=600, year_weight=800, tracking='-.02em',
             measure=lambda t, px, wt: width(t, px, W8 if wt >= 700 else W6, 0))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px, tab=W8, track=TRACK):
    return (sum(tab.get(c, 66) for c in text) * px / 100 + track * px * len(text)) * 1.04


def fit(text, maxw, best, minimum, tab=W8, track=TRACK):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(width(text, 1, tab, track), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum, tab, track) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where, table=COLORS):
    if v is None: return None
    v = str(v).strip().lower()
    if v in table: return table[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in table if k not in ('gray', 'black'))} or a hex like #2f6bff")


def guess(text, fallback):
    words = re.findall(r'[a-z0-9]+', text.lower())
    for k, ic in KEYS:
        if any(w.startswith(k) for w in words): return ic
    return fallback


def short(v, where, maxlen):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool) or not str(v).strip(): die(f'{where}: must be a short text')
    s = ' '.join(str(v).split())
    if len(s) > maxlen: die(f'{where}: "{s}" is too long; keep it under {maxlen} characters')
    return s


def icon_name(v, where):
    if v is None: return None
    s = str(v).strip().lower().replace('-', '_').replace(' ', '_')
    if s not in ICONS: die(f'{where}: "icon" must be one of {" ".join(ICONS)} (got "{v}")')
    return s


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    out, rot = [], 0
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
                          'hlc': color(ln.get('highlight_color'), lw) or PAL['blue']})
        tiles = sc.get('items')
        if tiles is not None and (not isinstance(tiles, list) or not 1 <= len(tiles) <= 9): die(f'{w}: "items" must be a list of 1-9 tiles')
        tl = []
        for k, t in enumerate(tiles or [], 1):
            tw = f'{w} item {k}'
            if isinstance(t, (str, int, float)) and not isinstance(t, bool): t = {'label': t}
            if not isinstance(t, dict): die(f'{tw}: must be a label string or an object with "label"/"icon"')
            lab = short(t.get('label'), f'{tw} "label"', 30)
            ic = icon_name(t.get('icon'), tw) or guess(lab or '', DEFAULT_ICONS[(rot + k) % len(DEFAULT_ICONS)])
            hl = t.get('highlight', False)
            if not isinstance(hl, bool): die(f'{tw}: "highlight" must be true or false')
            tl.append({'label': lab, 'icon': ic, 'color': color(t.get('color'), tw, PAL) or PAL[ROT[(rot + k - 1) % len(ROT)]], 'hl': hl})
        rot += 3
        big = icon_name(sc.get('icon'), w) or guess(' '.join(l['text'] for l in items), DEFAULT_ICONS[(i - 1) % len(DEFAULT_ICONS)])
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and (tiles is not None or sc.get('icon') is not None): die(f'{w}: use only one of "items"/"icon" or "broll" (the b-roll takes the grid zone)')
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'items': tl, 'big': big, 'broll': broll, 'bigc': PAL[ROT[(i * 3) % len(ROT)]]})
    return out


# ---------------------------------------------------------------- flat icons (white on the tile colour, 100x100)
def icon(name):
    F = 'fill="#fff"'
    S = 'fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"'
    D = 'fill="rgba(0,0,0,.18)"'   # soft inner shade
    return {
        'fuel': f'<rect x="22" y="18" width="38" height="66" rx="6" {F}/><rect x="29" y="26" width="24" height="16" rx="3" {D}/><path d="M60 34 H70 L78 44 V70 Q78 78 70 78" {S}/><rect x="16" y="80" width="50" height="8" rx="4" {F}/>',
        'money': f'<rect x="12" y="28" width="76" height="46" rx="7" {F}/><circle cx="50" cy="51" r="12" {D}/><circle cx="24" cy="51" r="4" {D}/><circle cx="76" cy="51" r="4" {D}/>',
        'coin': f'<ellipse cx="50" cy="68" rx="30" ry="12" {F}/><rect x="20" y="40" width="60" height="28" {F}/><ellipse cx="50" cy="40" rx="30" ry="12" {F}/><ellipse cx="50" cy="40" rx="18" ry="6" {D}/><path d="M20 54 Q50 66 80 54" fill="none" stroke="rgba(0,0,0,.18)" stroke-width="4"/>',
        'chart_up': f'<rect x="16" y="60" width="16" height="24" rx="3" {F}/><rect x="42" y="46" width="16" height="38" rx="3" {F}/><rect x="68" y="30" width="16" height="54" rx="3" {F}/><path d="M16 46 L40 26 L54 34 L78 14" {S}/><path d="M66 12 H80 V26" {S}/>',
        'chart_down': f'<rect x="16" y="30" width="16" height="54" rx="3" {F}/><rect x="42" y="46" width="16" height="38" rx="3" {F}/><rect x="68" y="62" width="16" height="22" rx="3" {F}/><path d="M16 14 L40 32 L54 26 L80 46" {S}/><path d="M66 48 H80 V34" {S}/>',
        'globe': f'<circle cx="50" cy="50" r="34" {F}/><path d="M30 34 Q40 28 46 36 Q42 46 34 48 Q26 46 30 34 Z M56 26 Q70 30 74 44 Q64 46 58 40 Q52 34 56 26 Z M52 58 Q66 54 70 64 Q62 80 52 78 Q48 68 52 58 Z" {D}/>',
        'truck': f'<rect x="8" y="26" width="52" height="40" rx="4" {F}/><path d="M60 38 H76 L90 52 V66 H60 Z" {F}/><path d="M66 43 H74 L82 52 H66 Z" {D}/><circle cx="26" cy="72" r="9" {F} stroke="rgba(0,0,0,.18)" stroke-width="5"/><circle cx="74" cy="72" r="9" {F} stroke="rgba(0,0,0,.18)" stroke-width="5"/>',
        'ship': f'<path d="M10 56 H90 L78 76 H22 Z" {F}/><rect x="28" y="38" width="40" height="18" rx="2" {F}/><rect x="52" y="22" width="10" height="16" {F}/><rect x="34" y="43" width="7" height="7" {D}/><rect x="46" y="43" width="7" height="7" {D}/><path d="M8 86 Q20 80 32 86 T56 86 T80 86 T96 84" {S}/>',
        'plane': f'<path d="M50 10 Q56 10 56 22 V40 L88 58 V66 L56 56 V74 L66 82 V88 L50 84 L34 88 V82 L44 74 V56 L12 66 V58 L44 40 V22 Q44 10 50 10 Z" {F}/>',
        'car': f'<path d="M12 64 V52 Q12 46 18 45 L28 44 L38 30 H64 L76 44 L86 46 Q90 48 90 54 V64 Z" {F}/><path d="M42 35 H52 V44 H35 Z M57 35 H63 L71 44 H57 Z" {D}/><circle cx="30" cy="66" r="9" {F} stroke="rgba(0,0,0,.18)" stroke-width="5"/><circle cx="72" cy="66" r="9" {F} stroke="rgba(0,0,0,.18)" stroke-width="5"/>',
        'factory': f'<path d="M10 84 V48 L30 60 V48 L50 60 V48 L70 60 V22 H84 V84 Z" {F}/><rect x="22" y="68" width="10" height="9" {D}/><rect x="42" y="68" width="10" height="9" {D}/><rect x="62" y="68" width="10" height="9" {D}/><circle cx="80" cy="12" r="5" {F} opacity=".6"/>',
        'leaf': f'<path d="M20 80 C18 40 44 16 84 16 C84 56 60 82 20 80 Z" {F}/><path d="M24 76 Q46 52 70 30" fill="none" stroke="rgba(0,0,0,.2)" stroke-width="5" stroke-linecap="round"/>',
        'tree': f'<circle cx="50" cy="38" r="26" {F}/><circle cx="32" cy="52" r="16" {F}/><circle cx="68" cy="52" r="16" {F}/><rect x="44" y="56" width="12" height="32" rx="3" {F}/><circle cx="42" cy="32" r="6" {D}/>',
        'fruit': f'<circle cx="50" cy="58" r="30" {F}/><path d="M50 28 Q50 16 58 10" {S}/><path d="M54 20 Q70 10 80 20 Q66 30 54 20 Z" {F}/><circle cx="38" cy="48" r="7" {D}/>',
        'home': f'<path d="M12 50 L50 16 L88 50 H78 V86 H22 V50 Z" {F}/><rect x="42" y="60" width="16" height="26" {D}/>',
        'people': f'<circle cx="34" cy="34" r="12" {F}/><circle cx="66" cy="34" r="12" {F}/><path d="M12 82 Q12 54 34 54 Q48 54 52 66 Q56 54 66 54 Q88 54 88 82 Z" {F}/>',
        'person': f'<circle cx="50" cy="30" r="16" {F}/><path d="M20 88 Q20 54 50 54 Q80 54 80 88 Z" {F}/>',
        'clock': f'<circle cx="50" cy="50" r="36" {F}/><path d="M50 28 V50 L64 60" fill="none" stroke="rgba(0,0,0,.3)" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>',
        'calendar': f'<rect x="14" y="22" width="72" height="64" rx="8" {F}/><rect x="14" y="22" width="72" height="18" rx="8" {D}/><rect x="28" y="12" width="8" height="18" rx="4" {F}/><rect x="64" y="12" width="8" height="18" rx="4" {F}/><rect x="26" y="50" width="12" height="10" {D}/><rect x="44" y="50" width="12" height="10" {D}/><rect x="62" y="50" width="12" height="10" {D}/><rect x="26" y="66" width="12" height="10" {D}/>',
        'star': f'<path d="M50 10 L61 36 L89 38 L67 56 L74 84 L50 69 L26 84 L33 56 L11 38 L39 36 Z" {F}/>',
        'heart': f'<path d="M50 86 C22 66 10 50 12 34 C14 18 36 10 50 28 C64 10 86 18 88 34 C90 50 78 66 50 86 Z" {F}/>',
        'shield': f'<path d="M50 10 L84 22 V48 Q84 74 50 90 Q16 74 16 48 V22 Z" {F}/><path d="M34 50 L46 62 L68 38" fill="none" stroke="rgba(0,0,0,.25)" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>',
        'bolt': f'<path d="M56 8 L22 56 H46 L40 92 L78 40 H54 Z" {F}/>',
        'cart': f'<path d="M8 18 H22 L32 64 H78 L88 30 H26" {S}/><circle cx="38" cy="80" r="8" {F}/><circle cx="72" cy="80" r="8" {F}/><path d="M30 30 H86 L78 56 H34 Z" {F}/>',
        'tag': f'<path d="M14 18 H50 L88 56 L56 88 L14 50 Z" {F}/><circle cx="32" cy="36" r="7" {D}/>',
        'warning': f'<path d="M50 10 L92 84 H8 Z" {F} stroke="#fff" stroke-width="6" stroke-linejoin="round"/><rect x="45" y="36" width="10" height="26" rx="5" {D}/><circle cx="50" cy="72" r="6" {D}/>',
        'check': f'<circle cx="50" cy="50" r="38" {F}/><path d="M32 52 L45 65 L70 36" fill="none" stroke="rgba(0,0,0,.28)" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>',
        'cross': f'<circle cx="50" cy="50" r="38" {F}/><path d="M35 35 L65 65 M65 35 L35 65" fill="none" stroke="rgba(0,0,0,.28)" stroke-width="10" stroke-linecap="round"/>',
        'bulb': f'<path d="M50 10 C30 10 18 26 20 42 C22 56 32 62 34 72 H66 C68 62 78 56 80 42 C82 26 70 10 50 10 Z" {F}/><rect x="36" y="76" width="28" height="7" rx="3" {F}/><rect x="40" y="86" width="20" height="6" rx="3" {F}/><path d="M38 30 Q42 22 50 20" fill="none" stroke="rgba(0,0,0,.18)" stroke-width="6" stroke-linecap="round"/>',
        'phone': f'<rect x="28" y="8" width="44" height="84" rx="9" {F}/><rect x="34" y="18" width="32" height="56" rx="3" {D}/><circle cx="50" cy="83" r="4" {D}/>',
        'chat': f'<path d="M14 20 H86 V66 H44 L26 82 V66 H14 Z" {F}/><circle cx="34" cy="43" r="5" {D}/><circle cx="50" cy="43" r="5" {D}/><circle cx="66" cy="43" r="5" {D}/>',
        'gift': f'<rect x="14" y="40" width="72" height="18" rx="3" {F}/><rect x="20" y="58" width="60" height="30" rx="3" {F}/><rect x="45" y="40" width="10" height="48" {D}/><path d="M50 40 Q34 18 26 28 Q22 38 50 40 Q66 18 74 28 Q78 38 50 40" {S}/>',
        'sun': f'<circle cx="50" cy="50" r="20" {F}/>' + ''.join(f'<rect x="46" y="8" width="8" height="16" rx="4" {F} transform="rotate({a} 50 50)"/>' for a in range(0, 360, 45)),
        'water': f'<path d="M50 10 C50 10 20 48 20 64 C20 80 34 90 50 90 C66 90 80 80 80 64 C80 48 50 10 50 10 Z" {F}/><path d="M34 64 Q34 76 46 80" fill="none" stroke="rgba(0,0,0,.18)" stroke-width="6" stroke-linecap="round"/>',
        'fire': f'<path d="M50 90 C26 90 16 72 20 56 C24 42 36 38 34 20 C48 26 54 38 52 50 C58 46 60 38 60 32 C74 42 84 58 80 70 C76 84 64 90 50 90 Z" {F}/><path d="M50 84 C40 84 36 76 38 70 C40 64 46 62 46 54 C54 60 62 68 60 76 C58 82 54 84 50 84 Z" {D}/>',
        'search': f'<circle cx="42" cy="42" r="24" fill="none" stroke="#fff" stroke-width="10"/><path d="M60 60 L84 84" {S} stroke-width="12"/>',
        'lock': f'<path d="M32 44 V32 Q32 14 50 14 Q68 14 68 32 V44" fill="none" stroke="#fff" stroke-width="9"/><rect x="20" y="42" width="60" height="46" rx="8" {F}/><circle cx="50" cy="62" r="7" {D}/><rect x="47" y="64" width="6" height="12" {D}/>',
    }[name]


def tile(tid, name, c, size, ring=False):
    return (f'<div class="tile" id="{tid}" style="width:{size:.0f}px;height:{size:.0f}px;background:{c};border-radius:{size * .24:.0f}px">'
            + (f'<i class="ring" id="{tid}r" style="border-color:{c};border-radius:{size * .3:.0f}px"></i>' if ring else '')
            + f'<i class="shine" style="border-radius:{size * .24:.0f}px"></i>'
            f'<svg viewBox="0 0 100 100" id="{tid}i" style="width:{size * .58:.0f}px;height:{size * .58:.0f}px">{icon(name)}</svg></div>')


# ---------------------------------------------------------------- page building
GRID = {1: (1, 1), 2: (2, 1), 3: (3, 1), 4: (2, 2), 5: (3, 2), 6: (3, 2), 7: (3, 3), 8: (3, 3), 9: (3, 3)}
X0, TW = 80, 920


def build(scenes):
    for sc in scenes:
        chars = sum(len(l['text']) for l in sc['lines']) + sum(len(t['label'] or '') for t in sc['items'])
        sc['dur'] = sc['seconds'] or round(round(min(10.0, max(3.5, 2.2 + chars / 15)), 1) + (2.4 if sc['broll'] else 0), 1)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    N = len(scenes)
    first, js = {}, []

    def ft(sel, frm, to, at):
        if sel not in first: first[sel] = frm
        js.append(f'tl.fromTo("{sel}",{frm},{{{to},immediateRender:false}},{at:.2f});')

    body, start, bcss = '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p = round(start, 2), sc['dur'], f's{si}'
        lines, n = sc['lines'], len(sc['lines'])
        accent = sc['items'][0]['color'] if sc['items'] else sc['bigc']
        # ---- headline zone (top), size by line count, capped so the grid keeps >= 520 px
        best = {1: 120, 2: 92, 3: 72, 4: 58, 5: 50, 6: 44}[n]
        best = min(best, int(330 / (n * 1.12)))
        if sc['broll']: best = min(best, 84)
        for l in lines:
            pad = .24 if l['hl'] else 0
            l['text'], l['px'] = fit(l['text'], TW - 10 - pad * 60, best, 30)
        common = min(l['px'] for l in lines)
        hh = 0
        lh = ''
        for j, l in enumerate(lines):
            px = min(l['px'], int(common * 1.4))
            hh += px * 1.12
            t, hl = l['text'], l['hl']
            k = t.find(hl) if hl else -1
            inner = html.escape(t) if k < 0 else (html.escape(t[:k]) + f'<span class="hl" style="background:{l["hlc"]}">' + html.escape(t[k:k + len(hl)]) + '</span>' + html.escape(t[k + len(hl):]))
            lh += f'<div class="lnw"><div class="ln" id="{p}t{j}" style="font-size:{px}px;color:{l["color"]}">{inner}</div></div>'
        top = 130
        gy0 = top + hh + 56
        gy1 = 1020
        art = ''
        tiles_sel = []
        if sc['broll']:
            bh, bc, bjs = render_broll(sc['broll'], si, s, d, THEME, (X0, gy0, TW, gy1 - gy0))
            art, bcss = bh, bcss or bc
            js.append(bjs)
            if si < N - 1: js.append(f'tl.to("#br{si}_",{{opacity:0,duration:.25}},{s + d - .3:.2f});')
        elif sc['items']:
            m = len(sc['items'])
            cols, rows = GRID[m]
            cw, rh = TW / cols, (gy1 - gy0) / rows
            has_lab = any(t['label'] for t in sc['items'])
            labh = min(54, rh * .2) if has_lab else 0
            size = min(cw * .66, (rh - labh - 22) * .9, 250)
            lpx_best = max(20, min(40, int(size * .2)))
            labs = [fit(t['label'], cw - 18, lpx_best, 18, W6, 0)[1] if t['label'] else 99 for t in sc['items']]
            lpx = min(labs)
            for k, t in enumerate(sc['items']):
                r, c = divmod(k, cols)
                inrow = cols if r < rows - 1 or m % cols == 0 else m % cols
                ox = X0 + (TW - inrow * cw) / 2 + c * cw
                cx = ox + cw / 2
                cy = gy0 + r * rh + (rh - labh) / 2
                tid = f'{p}k{k}'
                art += f'<div class="cell" style="left:{cx - size / 2:.0f}px;top:{cy - size / 2:.0f}px;width:{size:.0f}px">{tile(tid, t["icon"], t["color"], size, t["hl"])}'
                if t['label']:
                    lt, own = fit(t['label'], cw - 18, min(lpx_best, int(lpx * 1.35)), 18, W6, 0)
                    art += f'<div class="lab" id="{tid}l" style="font-size:{own}px;width:{cw - 10:.0f}px;margin-left:{(size - cw + 10) / 2:.0f}px">{html.escape(lt)}</div>'
                art += '</div>'
                tiles_sel.append((tid, r + c, t['hl'], bool(t['label'])))
        else:   # one big tile framed by four small ones (a 3x3 grid with the centre filled)
            zh = gy1 - gy0
            big = min(330, zh * .62)
            cy, cx = gy0 + zh / 2, 540
            art += f'<div class="cell" style="left:{cx - big / 2:.0f}px;top:{cy - big / 2:.0f}px;width:{big:.0f}px">{tile(f"{p}k0", sc["big"], sc["bigc"], big, True)}</div>'
            tiles_sel.append((f'{p}k0', 1, True, False))
            sm = big * .42
            off = big / 2 + sm * .9
            for k, (dx, dy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
                ic = DEFAULT_ICONS[(si * 2 + k) % len(DEFAULT_ICONS)]
                if ic == sc['big']: ic = DEFAULT_ICONS[(si * 2 + k + 4) % len(DEFAULT_ICONS)]
                col = PAL[ROT[(si + k + 1) % len(ROT)]]
                art += (f'<div class="cell" style="left:{cx + dx * off - sm / 2:.0f}px;top:{cy + dy * (zh / 2 - sm * .62) - sm / 2:.0f}px;width:{sm:.0f}px;opacity:.9">'
                        f'{tile(f"{p}k{k + 1}", ic, col, sm)}</div>')
                tiles_sel.append((f'{p}k{k + 1}', 0 if dy < 0 else 2, False, False))
        body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="{si + 1}">'
                 f'<div class="idx" id="{p}x"><b style="background:{accent}"></b>{si + 1:02d}<span>/{N:02d}</span></div>'
                 f'<div class="bar" id="{p}b" style="background:{accent};top:{top}px;height:{hh:.0f}px"></div>'
                 f'<div class="head" style="top:{top}px">{lh}</div>{art}</div>\n')
        # ---- motion
        ft(f'#{p}x', '{x:-60,opacity:0}', 'x:0,opacity:1,duration:.35,ease:"power3.out"', s + .05)
        ft(f'#{p}b', '{scaleY:0}', 'scaleY:1,duration:.4,ease:"power3.out"', s + .1)
        for j in range(n):
            ft(f'#{p}t{j}', '{yPercent:105}', 'yPercent:0,duration:.5,ease:"power4.out"', s + .15 + .09 * j)
        t0 = s + .45 + .09 * n
        for tid, diag, hl, lab in tiles_sel:
            at = t0 + .12 * diag + (.05 if hl else 0)
            ft(f'#{tid}', '{scale:0}', 'scale:1,duration:.5,ease:"back.out(2.2)"', at)
            ft(f'#{tid}i', '{rotation:-120,scale:.3}', 'rotation:0,scale:1,duration:.55,ease:"back.out(1.6)"', at + .08)
            if lab: ft(f'#{tid}l', '{y:16,opacity:0}', 'y:0,opacity:1,duration:.35,ease:"power2.out"', at + .2)
            idle = d - (at - s) - 1.0
            if idle > .8:
                ft(f'#{tid}i', '{scale:1}', f'scale:1.08,duration:.75,yoyo:true,repeat:{int(idle / .75) | 1},ease:"sine.inOut"', at + .7 + .1 * diag)
            if hl:
                ft(f'#{tid}r', '{scale:1,opacity:.9}', f'scale:1.3,opacity:0,duration:1.1,repeat:{max(1, int(max(.5, idle) / 1.1))},ease:"power1.out"', at + .6)
        if si < N - 1:   # collapse: tiles to dots, headline slides away
            te = s + d - .42
            for k2, (tid, diag, _, lab) in enumerate(tiles_sel):
                ft(f'#{tid}', '{scale:1}', 'scale:0,duration:.25,ease:"back.in(2)"', te + .03 * k2)
                if lab: ft(f'#{tid}l', '{opacity:1}', 'opacity:0,duration:.15,ease:"none"', te)
            for j in range(n):
                ft(f'#{p}t{j}', '{yPercent:0}', 'yPercent:-105,duration:.3,ease:"power3.in"', te + .03 * j)
            ft(f'#{p}b', '{scaleY:1}', 'scaleY:0,duration:.3,ease:"power3.in"', te + .05)
        start += d
    sets = ''.join(f'gsap.set("{k}",{v});tl.set("{k}",{v},0);' for k, v in first.items())
    return total, PAGE.format(total=total, body=body, js=sets + '\n' + '\n'.join(js), bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#f4f2ed;font-family:"Inter",sans-serif}}
#bg{{position:absolute;inset:0;background:linear-gradient(90deg,rgba(22,26,34,.05) 1px,transparent 1px) 80px 0/115px 115px,
  linear-gradient(rgba(22,26,34,.05) 1px,transparent 1px) 0 20px/115px 115px}}
.scene{{position:absolute;inset:0}}
.idx{{position:absolute;left:80px;top:52px;font-weight:800;font-size:30px;color:#161a22;letter-spacing:.02em;display:flex;align-items:center;gap:14px}}
.idx b{{display:inline-block;width:22px;height:22px;border-radius:6px}}
.idx span{{color:#9aa0ad;font-weight:600;margin-left:-8px}}
.bar{{position:absolute;left:44px;width:12px;border-radius:6px;transform-origin:50% 0}}
.head{{position:absolute;left:80px;width:920px}}
.lnw{{overflow:hidden;padding:0 .05em}}
.ln{{font-weight:800;line-height:1.12;letter-spacing:-.02em;white-space:nowrap}}
.hl{{color:#fff;padding:0 .12em;border-radius:.14em}}
.cell{{position:absolute}}
.tile{{position:relative;display:flex;align-items:center;justify-content:center;box-shadow:0 14px 0 rgba(22,26,34,.1)}}
.tile svg{{position:relative;display:block;overflow:visible}}
.shine{{position:absolute;inset:0;background:linear-gradient(135deg,rgba(255,255,255,.22),transparent 55%)}}
.ring{{position:absolute;inset:-14px;border:6px solid}}
.lab{{font-weight:600;color:#161a22;text-align:center;white-space:nowrap;margin-top:18px;line-height:1.2}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="bg"></div></div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 34 flat icon-grid explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm34.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
