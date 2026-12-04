#!/usr/bin/env python3
"""Style 39: Mockup App Explainer. Silent 1:1 (1080x1080) app-tutorial explainer, no footage.
Look: a soft indigo-to-sky backdrop. Left: a step pill ("LANGKAH 1"), the scene's lines (first line bold) and a
segmented progress bar. Right: a white rounded stage card holding a generic, unbranded phone mockup (dark bezel,
status bar, island) showing a generated app screen (login, home, list, form, checkout, success, chart, settings,
chat, map, profile, search) in your accent colour.
Motion: each scene the new screen slides in; a mouse cursor glides to the screen's main control, the camera zooms
into that spot, the cursor clicks (press + ripple) and the UI reacts (button press, toggle flips, message sends,
bars grow, success tick pops); then the camera zooms back out. Fields type themselves.
Use for: app / PWA tutorials, "how to sign up / pay / order" guides, feature walkthroughs.

Usage: python3 scripts/make_m39.py --content content.json [--out engine/m39.html]
Then: python3 scripts/make_offline.py engine/m39.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m39.html --start 0 --end <total> -o ../results/motion/39_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"app_name": "...", "accent": "...", "scenes": [ scene, ... ]} or a bare list of scenes.
Top level (optional):
  app_name  name shown in the app bar / login screen (generic, not a real brand)      default "AppKu"
  accent    app colour: indigo | blue | teal | green | orange | pink | red | purple | "#rrggbb"   default indigo
Each scene:
  lines    1-6 lines of explanation (left column; the first line is bold). A line is a string or an object:   required
             text             the words                                                          required
             color            text colour: name (as accent, plus black, grey) or #hex            optional
             highlight        a word/phrase inside text, on a soft marker                        optional
             highlight_color  marker colour                                                       default the accent
  screen   login | home | list | form | checkout | success | chart | settings | chat | map | profile | search
           default: rotates login, home, list, checkout, success, ...
  button   label of the control that gets clicked (e.g. "Daftar", "Bayar")   optional; each screen has a default
  screen_title  title in the app bar of this screen                          optional; each screen has a default
  label    the step pill text                                                optional; default "LANGKAH <n>"
  tap      false = no cursor click in this scene (screen only)                optional; default true
  zoom     false = no camera zoom in this scene                              optional; default true
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  broll    an animated cutaway as clean app UI (white rounded cards, soft shadow, accent-colour track and pins,
           Inter) on the left: the phone card shrinks to the bottom-right corner (screen, tap and zoom still play),
           the lines (1-2) become a compact title at the top-left and the cutaway fills the space below. The
           text column is the only other field in that area, so it shrinks. +2.4 s on the default scene length.
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"}  2-4 items
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}       2-5 points
             {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}
             (link arrow|plus|none; icons and fields as in scripts/broll_lib.py; label required, year optional)
Example:
  {"app_name":"KedaiKu","accent":"teal","scenes":[
    {"screen":"login","button":"Daftar","lines":["Daftar akaun","Isi emel dan kata laluan."]},
    {"screen":"checkout","lines":["Bayar",{"text":"Tekan Bayar Sekarang","highlight":"Bayar Sekarang"}]}]}
Rules: total length (sum of scenes) has no limit. Text shrinks with length (all lines share one size); anything that
cannot fit at the minimum size is cut with "…" (about 160 characters per scene is comfortable).
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Inter advance widths at 100px (measured in Chromium): 600 body, 800 first line
W6 = json.loads(r'''{" ":25.2,"!":32.1,"\"":52.3,"#":64.4,"$":65.0,"%":100.4,"&":66.2,"'":32.6,"(":37.3,")":37.3,"*":54.0,"+":67.3,",":31.9,"-":46.5,".":31.9,"/":37.9,"0":66.0,"1":42.3,"2":62.3,"3":63.6,"4":66.6,"5":61.2,"6":64.0,"7":59.4,"8":64.0,"9":64.0,":":31.9,";":32.9,"<":67.3,"=":67.3,">":67.3,"?":54.3,"@":99.9,"A":74.1,"B":65.9,"C":73.7,"D":72.2,"E":60.5,"F":58.8,"G":74.9,"H":74.6,"I":27.7,"J":58.0,"K":70.3,"L":56.5,"M":92.2,"N":75.9,"O":76.9,"P":64.5,"Q":77.3,"R":65.2,"S":65.0,"T":66.0,"U":73.6,"V":74.1,"W":104.1,"X":72.0,"Y":71.4,"Z":65.2,"[":37.3,"\\":33.5,"]":37.3,"^":48.2,"_":46.9,"`":35.1,"a":57.4,"b":62.4,"c":58.3,"d":62.4,"e":59.1,"f":35.2,"g":62.6,"h":61.2,"i":26.2,"j":26.2,"k":57.0,"l":26.2,"m":90.0,"n":61.2,"o":60.9,"p":62.4,"q":62.4,"r":40.6,"s":54.9,"t":34.7,"u":61.2,"v":58.7,"w":83.9,"x":56.9,"y":58.9,"z":56.6,"{":45.5,"|":35.9,"}":45.5,"~":67.3,"…":95.6,"é":59.1,"è":59.1,"à":57.4,"â":57.4,"ê":59.1,"î":26.2,"ô":60.9,"û":61.2,"ç":58.3,"ñ":61.2,"ü":61.2,"ö":60.9,"ä":57.4,"É":60.5,"È":60.5,"À":74.1,"’":29.4,"‘":29.4,"“":50.7,"”":50.1,"–":50,"—":100,"•":50.3}''')
W8 = json.loads(r'''{" ":21.9,"!":35.8,"\"":58.6,"#":65.5,"$":66.0,"%":102.9,"&":68.3,"'":35.5,"(":38.2,")":38.2,"*":58.3,"+":68.6,",":35.3,"-":47.1,".":35.3,"/":40.0,"0":69.2,"1":44.1,"2":63.8,"3":65.7,"4":68.8,"5":63.4,"6":66.2,"7":60.5,"8":66.4,"9":66.2,":":35.3,";":36.0,"<":68.6,"=":68.6,">":68.6,"?":57.9,"@":103.6,"A":78.3,"B":66.5,"C":74.4,"D":72.3,"E":61.0,"F":58.5,"G":75.2,"H":74.9,"I":28.6,"J":59.0,"K":73.8,"L":56.5,"M":94.3,"N":76.6,"O":77.3,"P":65.2,"Q":78.2,"R":66.2,"S":66.0,"T":67.7,"U":72.7,"V":78.3,"W":107.7,"X":76.1,"Y":75.2,"Z":67.9,"[":38.2,"\\":35.6,"]":38.2,"^":49.3,"_":48.4,"`":38.2,"a":58.8,"b":63.8,"c":59.5,"d":63.8,"e":60.1,"f":37.1,"g":63.9,"h":63.5,"i":28.3,"j":28.3,"k":59.3,"l":28.3,"m":92.7,"n":63.5,"o":61.9,"p":63.8,"q":63.8,"r":42.3,"s":57.3,"t":36.9,"u":63.5,"v":61.5,"w":86.3,"x":59.4,"y":61.8,"z":58.1,"{":48.6,"|":38.8,"}":48.6,"~":68.6,"…":105.8,"é":60.1,"è":60.1,"à":58.8,"â":58.8,"ê":60.1,"î":28.3,"ô":61.9,"û":63.5,"ç":59.5,"ñ":63.5,"ü":63.5,"ö":61.9,"ä":58.8,"É":61.0,"È":61.0,"À":78.3,"’":33.1,"‘":33.1,"“":58.1,"”":56.9,"–":50,"—":100,"•":43.8}''')
COLORS = {'indigo': '#4f46e5', 'blue': '#2563eb', 'teal': '#0d9488', 'green': '#16a34a', 'orange': '#ea580c',
          'pink': '#db2777', 'red': '#dc2626', 'purple': '#7c3aed', 'violet': '#7c3aed', 'yellow': '#eab308',
          'black': '#0f172a', 'grey': '#64748b', 'gray': '#64748b', 'white': '#ffffff'}
INK, MUTED = '#0f172a', '#475569'
SCREENS = ('login', 'home', 'list', 'form', 'checkout', 'success', 'chart', 'settings', 'chat', 'map', 'profile', 'search')
SCREEN_ORDER = ['login', 'home', 'list', 'checkout', 'success', 'chart', 'settings', 'chat']
DEFAULT_BTN = {'login': 'Log Masuk', 'home': 'Bayar', 'list': '', 'form': 'Hantar', 'checkout': 'Bayar Sekarang',
               'success': 'Selesai', 'chart': 'Bulan', 'settings': '', 'chat': '', 'map': 'Mula', 'profile': 'Edit Profil',
               'search': ''}
DEFAULT_TITLE = {'login': '', 'home': 'Utama', 'list': 'Senarai', 'form': 'Maklumat', 'checkout': 'Troli',
                 'success': '', 'chart': 'Laporan', 'settings': 'Tetapan', 'chat': 'Sembang', 'map': 'Lokasi',
                 'profile': 'Profil', 'search': 'Cari'}
TX, TW, TTOP, TH = 60, 440, 240, 640      # text column
CARD = (556, 50, 480, 980)                 # stage card x, y, w, h
PH_X, PH_Y, PH_W, PH_H = 50, 105, 380, 770 # phone inside card
SW, SH = 348, 738                          # screen inside phone (inset 16)
BR_TOP, BR_TH, BR_BOX, BR_CARD = 150, 150, (40, 320, 680, 640), .6   # b-roll scene: title, cutaway box, card scale


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'violet', 'white'))} or a hex like #4f46e5")


def wd(text, px, bold=False):
    t = W8 if bold else W6
    return sum(t.get(c, 70) for c in text) * px / 100 * 1.02


def short(v, n, where, name):
    if v is None: return None
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


def flag(v, where, name):
    if v is None: return True
    if not isinstance(v, bool): die(f'{where}: "{name}" must be true or false')
    return v


def parse(data):
    app, accent = 'AppKu', COLORS['indigo']
    if isinstance(data, dict):
        app = short(data.get('app_name'), 16, 'app_name', 'app_name') or app
        accent = color(data.get('accent'), 'accent') or accent
        scenes = data.get('scenes')
    else:
        scenes = data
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
            text = ' '.join(str(ln['text']).split())
            if len(text) > 140: text = text[:139].rstrip() + '…'
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'col': color(ln.get('color'), lw), 'hl': hl, 'hlc': color(ln.get('highlight_color'), lw)})
        scr = sc.get('screen')
        if scr is not None:
            scr = str(scr).strip().lower()
            if scr not in SCREENS: die(f'{w}: "screen" must be one of {", ".join(SCREENS)}')
        scr = scr or SCREEN_ORDER[(i - 1) % len(SCREEN_ORDER)]
        btn = short(sc.get('button'), 18, w, 'button')
        label = short(sc.get('label'), 22, w, 'label')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and len(items) > 2: die(f'{w}: a scene with "broll" takes 1-2 lines (they become a compact title)')
        out.append({'lines': items, 'seconds': secs, 'screen': scr, 'broll': broll,
                    'button': btn if btn else DEFAULT_BTN[scr],
                    'title': short(sc.get('screen_title'), 18, w, 'screen_title') or DEFAULT_TITLE[scr],
                    'label': label if label is not None else f'LANGKAH {i}',
                    'tap': flag(sc.get('tap'), w, 'tap'), 'zoom': flag(sc.get('zoom'), w, 'zoom')})
    return app, accent, out


# ---------------------------------------------------------------- text column
def words_of(m):
    t, a, b = m['text'], -1, -1
    if m['hl']:
        a = t.lower().index(m['hl'].lower()); b = a + len(m['hl'])
    out, pos = [], 0
    for wt in t.split(' '):
        s, e = pos, pos + len(wt)
        out.append([wt, a < e and s < b]); pos = e + 1
    return out


def wrap(words, px, bold):
    rows, cur, cw = [], [], 0
    sp = wd(' ', px, bold)
    for wt, hl in words:
        ext = 12 if hl else 0
        ww = wd(wt, px, bold or hl) + ext
        if ww > TW:
            while len(wt) > 1 and wd(wt + '…', px, bold or hl) + ext > TW: wt = wt[:-1]
            wt += '…'; ww = wd(wt, px, bold or hl) + ext
        if cur and cw + sp + ww > TW:
            rows.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wt, hl])
    if cur: rows.append(cur)
    return rows


def fit_text(lines, th=TH):
    lw = [words_of(m) for m in lines]
    px = 58
    while True:
        fpx = int(px * 1.18)
        wrapped = [wrap(w, fpx if i == 0 else px, i == 0) for i, w in enumerate(lw)]
        hgt = sum(len(r) * (fpx if i == 0 else px) * 1.22 for i, r in enumerate(wrapped)) + (len(lw) - 1) * px * 0.55
        whole = all(wd(wt, fpx if i == 0 else px, i == 0 or hl) + 12 <= TW for i, w in enumerate(lw) for wt, hl in w)
        if (hgt <= th and whole) or px <= 24: break
        px -= 2
    if hgt > th:   # cut trailing rows, mark with …
        budget, cut = th, []
        for i, r in enumerate(wrapped):
            lh = (fpx if i == 0 else px) * 1.22
            keep = []
            for row in r:
                if budget < lh: break
                keep.append(row); budget -= lh
            if not keep: break
            cut.append(keep); budget -= px * 0.55
            if len(keep) < len(r): break
        last = cut[-1][-1]
        last[-1][0] = last[-1][0].rstrip('.,;:!?') + '…'
        wrapped = cut
    return px, fpx, wrapped


# ---------------------------------------------------------------- app screens (coordinates inside the 348x738 screen)
def skel(x, y, w, h=12, c='#e2e8f0', r=6):
    return f'<div class="sk" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{c};border-radius:{r}px"></div>'


def box(x, y, w, h, style='', inner='', cls='', id_=''):
    i = f' id="{id_}"' if id_ else ''
    return f'<div class="bx {cls}"{i} style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}">{inner}</div>'


def appbar(title, acc, back=True):
    arrow = (f'<svg width="22" height="22" viewBox="0 0 24 24" style="position:absolute;left:18px;top:19px"><path d="M15 5l-7 7 7 7" fill="none" '
             f'stroke="{INK}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>') if back else ''
    return box(0, 44, SW, 60, 'border-bottom:1px solid #eef2f7', arrow + f'<div class="abt">{html.escape(title)}</div>'
               + f'<div class="dot3" style="background:{acc}"></div>')


ICO = {
    'card': '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M3 10h18"/>',
    'plus': '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    'bag': '<path d="M5 8h14l-1 12H6Z"/><path d="M9 8a3 3 0 0 1 6 0"/>',
    'ticket': '<path d="M4 7h16v3a2 2 0 0 0 0 4v3H4v-3a2 2 0 0 0 0-4Z"/>',
    'gift': '<rect x="4" y="10" width="16" height="10" rx="1"/><path d="M3 7h18v3H3ZM12 7v13"/>',
    'grid': '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
}


def ico(name, colr, size=26):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{colr}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICO[name]}</svg>')


def button(x, y, w, h, label, acc, id_, light=False):
    st = (f'background:{acc};color:#fff;box-shadow:0 6px 14px {acc}55' if not light else f'background:{acc}18;color:{acc}')
    return box(x, y, w, h, st + f';border-radius:{h // 2 if h < 50 else 16}px', f'<span class="bl">{html.escape(label)}</span>', 'btn', id_)


def field(x, y, w, label_w, value, id_, dots=False):
    v = ('•' * 9) if dots else html.escape(value)
    return (skel(x + 4, y, label_w, 10, '#cbd5e1') +
            box(x, y + 20, w, 50, 'border:2px solid #e2e8f0;border-radius:14px;background:#fff',
                f'<div class="fv" id="{id_}">{v}</div>'))


def screen(kind, sid, app, acc, title, btn):
    """Returns (inner html, target centre (x, y) or None, reaction js list given t_tap as {T})."""
    h, tgt, react = [], None, []
    T = '{T}'
    if kind == 'login':
        h.append(box(SW // 2 - 40, 110, 80, 80, f'background:linear-gradient(135deg,{acc},{acc}aa);border-radius:24px',
                     f'<span class="logo">{html.escape(app[:1].upper())}</span>'))
        h.append(f'<div class="ct" style="top:210px;font-size:24px;font-weight:800">{html.escape(app)}</div>')
        h.append(f'<div class="ct" style="top:246px;font-size:15px;color:#64748b;font-weight:500">Selamat datang kembali</div>')
        h.append(field(28, 300, SW - 56, 60, 'nama@contoh.com', f'{sid}f1'))
        h.append(field(28, 390, SW - 56, 90, '', f'{sid}f2', dots=True))
        h.append(skel(SW - 140, 480, 112, 10, f'{acc}55'))
        h.append(button(28, 520, SW - 56, 56, btn or 'Log Masuk', acc, f'{sid}b'))
        h.append(f'<div class="ct" style="top:600px;font-size:14px;color:#94a3b8;font-weight:500">atau</div>')
        h.append(box(28, 630, SW - 56, 50, 'border:2px solid #e2e8f0;border-radius:25px', skel(110, 19, 100, 10, '#cbd5e1')))
        tgt = (SW // 2, 548)
        react = [f'{sid}f1', f'{sid}f2']
    elif kind == 'home':
        h.append(box(0, 44, SW, 70, '', f'<div class="hi">Hai! 👋</div>'.replace(' 👋', '') + skel(20, 48, 120, 10, '#cbd5e1')
                     + f'<div class="av" style="background:{acc}33;border:3px solid {acc}"></div>'))
        h.append(box(20, 124, SW - 40, 150, f'background:linear-gradient(135deg,{acc},{acc}bb);border-radius:22px;box-shadow:0 10px 22px {acc}44',
                     skel(22, 24, 90, 10, '#ffffff88') + '<div class="bal">RM 1,250.00</div>' + skel(22, 112, 140, 10, '#ffffff66')
                     + '<div class="chip"></div>'))
        labels = [btn or 'Bayar', 'Topup', 'Kedai', 'Tiket', 'Hadiah', 'Lagi']
        icons = ['card', 'plus', 'bag', 'ticket', 'gift', 'grid']
        for k in range(6):
            cx, cy = 20 + (k % 3) * 108, 300 + (k // 3) * 116
            idt = f' id="{sid}b"' if k == 0 else ''
            h.append(f'<div class="bx tile"{idt} style="left:{cx}px;top:{cy}px;width:92px;height:100px">'
                     f'<div class="ti" style="background:{acc}18">{ico(icons[k], acc)}</div><div class="tl">{html.escape(labels[k][:9])}</div></div>')
        h.append(skel(20, 552, 140, 14, '#cbd5e1'))
        for k in range(2):
            h.append(box(20, 582 + k * 74, SW - 40, 62, 'background:#f8fafc;border-radius:16px',
                         f'<div class="li" style="background:{acc}22"></div>' + skel(68, 16, 150, 10, '#cbd5e1') + skel(68, 36, 90, 9)))
        tgt = (66, 350)
    elif kind in ('list', 'search'):
        h.append(appbar(title, acc))
        typed = kind == 'search'
        h.append(box(20, 118, SW - 40, 48, f'background:#f1f5f9;border-radius:24px;{"border:2px solid " + acc if typed else ""}',
                     '<svg width="20" height="20" viewBox="0 0 24 24" style="position:absolute;left:16px;top:12px"><circle cx="11" cy="11" r="7" fill="none" stroke="#94a3b8" stroke-width="2.5"/><path d="M16 16l5 5" stroke="#94a3b8" stroke-width="2.5" stroke-linecap="round"/></svg>'
                     + (f'<div class="fv" id="{sid}f1" style="left:46px">durian musang king</div>' if typed else skel(46, 18, 120, 10, '#cbd5e1'))))
        if typed:
            for k, wch in enumerate((70, 90, 60)):
                h.append(box(20 + sum((70, 90, 60)[:k]) + k * 10, 180, wch, 32, f'background:{acc if k == 0 else "#f1f5f9"};border-radius:16px'))
            react = [f'{sid}f1']
        top = 230 if typed else 186
        for k in range(5):
            y = top + k * 92
            sel = k == 1
            idt = f' id="{sid}b"' if sel else ''
            h.append(f'<div class="bx row"{idt} style="left:16px;top:{y}px;width:{SW - 32}px;height:80px">'
                     f'<div class="li2" style="background:{["#fde68a", "#bfdbfe", "#fbcfe8", "#bbf7d0", "#ddd6fe"][k]}"></div>'
                     + skel(84, 20, 150 - k * 12, 12, '#cbd5e1') + skel(84, 44, 100 + k * 8, 10)
                     + f'<div class="pr" style="color:{acc}">RM{[12, 8, 25, 15, 9][k]}.90</div></div>')
        tgt = (SW // 2, top + 92 + 40)
    elif kind == 'form':
        h.append(appbar(title, acc))
        h.append(field(24, 128, SW - 48, 70, 'Ali bin Abu', f'{sid}f1'))
        h.append(field(24, 218, SW - 48, 100, '012-345 6789', f'{sid}f2'))
        h.append(field(24, 308, SW - 48, 80, 'Kuala Lumpur', f'{sid}f3'))
        h.append(box(24, 410, SW - 48, 110, 'border:2px solid #e2e8f0;border-radius:14px', skel(16, 18, 200, 10) + skel(16, 40, 160, 10) + skel(16, 62, 220, 10)))
        h.append(box(24, 540, 26, 26, f'background:{acc};border-radius:8px', '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M6 12l4 4 8-8" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'))
        h.append(skel(62, 548, 190, 10, '#cbd5e1'))
        h.append(button(24, 620, SW - 48, 56, btn or 'Hantar', acc, f'{sid}b'))
        tgt = (SW // 2, 648)
        react = [f'{sid}f1', f'{sid}f2', f'{sid}f3']
    elif kind == 'checkout':
        h.append(appbar(title, acc))
        for k, (c, p) in enumerate((('#fde68a', '12.90'), ('#bfdbfe', '8.50'), ('#fbcfe8', '4.40'))):
            y = 124 + k * 104
            h.append(box(20, y, SW - 40, 90, 'background:#f8fafc;border-radius:18px',
                         f'<div class="th" style="background:{c}"></div>' + skel(92, 22, 130, 12, '#cbd5e1') + skel(92, 46, 80, 10)
                         + f'<div class="pr" style="color:{INK};top:30px">RM {p}</div>'))
        h.append(box(20, 450, SW - 40, 2, 'background:#e2e8f0'))
        h.append(skel(24, 474, 80, 12, '#cbd5e1') + f'<div class="tot" style="top:466px">RM 25.80</div>')
        h.append(skel(24, 512, 110, 10) + f'<div class="tot" style="top:506px;font-size:16px;color:#64748b">Percuma</div>')
        h.append(button(20, 600, SW - 40, 60, btn or 'Bayar Sekarang', acc, f'{sid}b'))
        tgt = (SW // 2, 630)
    elif kind == 'success':
        h.append(box(SW // 2 - 70, 170, 140, 140, f'background:#22c55e;border-radius:70px;box-shadow:0 0 0 18px #22c55e22,0 0 0 36px #22c55e11',
                     '<svg width="140" height="140" viewBox="0 0 140 140"><path d="M44 72l18 18 34-38" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/></svg>',
                     '', f'{sid}ok'))
        h.append(f'<div class="ct" style="top:350px;font-size:28px;font-weight:800">Berjaya!</div>')
        h.append(f'<div class="ct" style="top:392px;font-size:15px;color:#64748b;font-weight:500">Transaksi anda telah diterima</div>')
        h.append(box(28, 440, SW - 56, 110, 'background:#f8fafc;border-radius:18px', skel(18, 22, 120, 10, '#cbd5e1') + skel(18, 48, 180, 10) + skel(18, 74, 90, 10)))
        h.append(button(28, 610, SW - 56, 56, btn or 'Selesai', acc, f'{sid}b'))
        tgt = (SW // 2, 638)
        for k in range(14):   # confetti bits (revealed on the tick pop)
            x, y = 40 + (k * 53) % 270, 120 + (k * 37) % 150
            h.append(f'<div class="cf" style="left:{x}px;top:{y}px;background:{["#f59e0b", "#ec4899", acc, "#22c55e", "#38bdf8"][k % 5]};transform:rotate({k * 33}deg)"></div>')
    elif kind == 'chart':
        h.append(appbar(title, acc))
        h.append(skel(24, 126, 100, 10, '#cbd5e1') + f'<div class="big" style="top:146px;color:{INK}">+24%</div>'
                 + f'<div class="big" style="top:156px;left:150px;font-size:16px;color:#22c55e">▲ naik</div>')
        tabs = ['Hari', 'Minggu', btn or 'Bulan']
        for k, tl_ in enumerate(tabs):
            idt = f'{sid}b' if k == 2 else ''
            h.append(box(24 + k * 102, 216, 94, 38, f'background:{"#f1f5f9"};border-radius:19px', f'<span class="tb">{html.escape(tl_[:8])}</span>', 'tab', idt))
        base = 610
        for k, v in enumerate((90, 150, 120, 210, 170, 260, 230)):
            h.append(f'<div class="bar" style="left:{30 + k * 44}px;top:{base - v}px;height:{v}px;background:{acc if k == 5 else acc + "55"}"></div>')
        h.append(box(24, base, SW - 48, 2, 'background:#e2e8f0'))
        for k in range(7): h.append(skel(36 + k * 44, base + 14, 18, 8))
        tgt = (24 + 2 * 102 + 47, 235)
    elif kind == 'settings':
        h.append(appbar(title, acc))
        for k in range(6):
            y = 124 + k * 84
            on = k in (0, 3)
            idt = f' id="{sid}b"' if k == 1 else ''
            h.append(box(16, y, SW - 32, 72, 'background:#f8fafc;border-radius:16px',
                         f'<div class="li" style="background:{acc}22;top:16px"></div>' + skel(66, 22, 120 - k * 6, 11, '#cbd5e1') + skel(66, 42, 80, 9)
                         + f'<div class="tg"{idt} style="background:{acc if on else "#cbd5e1"}"><div class="kn" style="left:{30 if on else 4}px"></div></div>'))
        tgt = (SW - 32 + 16 - 26 - 16, 124 + 84 + 36)
    elif kind == 'chat':
        h.append(appbar(title, acc))
        bub = [(0, 140, 200, 54), (1, 210, 170, 54), (0, 280, 230, 76), (1, 372, 150, 54)]
        for side, y, w, hh in bub:
            x = 16 if side == 0 else SW - 16 - w
            st = f'background:{"#f1f5f9" if side == 0 else acc};border-radius:20px'
            h.append(box(x, y, w, hh, st, skel(16, 18, w - 40, 10, '#cbd5e1' if side == 0 else '#ffffff88')))
        h.append(box(SW - 16 - 190, 450, 190, 54, f'background:{acc};border-radius:20px', f'<div class="fv" style="color:#fff;left:16px;font-size:15px">Baik, terima kasih!</div>', 'newb', f'{sid}nb'))
        h.append(box(12, 660, SW - 84, 52, 'background:#f1f5f9;border-radius:26px', f'<div class="fv" id="{sid}f1" style="font-size:15px">Baik, terima kasih!</div>'))
        h.append(box(SW - 64, 660, 52, 52, f'background:{acc};border-radius:26px',
                     '<svg width="52" height="52" viewBox="0 0 52 52"><path d="M16 26l22-10-8 22-4-8z" fill="#fff"/></svg>', 'btn', f'{sid}b'))
        tgt = (SW - 38, 686)
        react = [f'{sid}f1']
    elif kind == 'map':
        roads = ''.join(f'<div class="rd" style="left:0;top:{y}px;width:{SW}px;height:14px"></div>' for y in (180, 330, 470)) + \
                ''.join(f'<div class="rd" style="left:{x}px;top:44px;width:14px;height:600px"></div>' for x in (90, 240))
        parks = box(110, 200, 120, 120, 'background:#bbf7d0;border-radius:10px') + box(260, 350, 80, 110, 'background:#bae6fd;border-radius:10px')
        h.append(box(0, 44, SW, 600, 'background:#eef2f7;overflow:hidden', ''))
        h.append(parks + roads)
        h.append(f'<div class="pin" id="{sid}pin" style="left:150px;top:350px"><svg width="48" height="60" viewBox="0 0 48 60"><path d="M24 58C10 40 4 30 4 22a20 20 0 0 1 40 0c0 8-6 18-20 36Z" fill="{acc}"/><circle cx="24" cy="22" r="8" fill="#fff"/></svg></div>')
        h.append(box(0, 520, SW, 218, 'background:#fff;border-radius:26px 26px 0 0;box-shadow:0 -6px 20px rgba(15,23,42,.12)',
                     skel(SW // 2 - 24, 10, 48, 5, '#cbd5e1') + skel(24, 34, 150, 13, '#cbd5e1') + skel(24, 60, 210, 10)))
        h.append(button(24, 640, SW - 48, 56, btn or 'Mula', acc, f'{sid}b'))
        tgt = (SW // 2, 668)
    else:  # profile
        h.append(appbar(title, acc))
        h.append(box(SW // 2 - 60, 130, 120, 120, f'background:linear-gradient(135deg,{acc}55,{acc});border-radius:60px;border:5px solid #fff;box-shadow:0 8px 20px {acc}44',
                     '<svg width="110" height="110" viewBox="0 0 110 110"><circle cx="55" cy="44" r="20" fill="#fff" opacity=".9"/><path d="M20 98c4-22 20-30 35-30s31 8 35 30" fill="#fff" opacity=".9"/></svg>'))
        h.append(skel(SW // 2 - 80, 272, 160, 16, '#cbd5e1') + skel(SW // 2 - 55, 300, 110, 10))
        for k, n in enumerate(('128', '4.9', '36')):
            h.append(box(24 + k * 104, 340, 92, 74, 'background:#f8fafc;border-radius:16px',
                         f'<div class="sn" style="color:{acc}">{n}</div>' + skel(26, 50, 40, 8)))
        for k in range(2):
            h.append(box(24, 436 + k * 70, SW - 48, 58, 'background:#f8fafc;border-radius:14px', skel(18, 22, 160, 11, '#cbd5e1')))
        h.append(button(24, 610, SW - 48, 56, btn or 'Edit Profil', acc, f'{sid}b', light=True))
        tgt = (SW // 2, 638)
    status = ('<div class="sb"><span>9:41</span><div class="isl"></div><span class="sbi">'
              '<svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5" width="3" height="7" rx="1"/><rect x="10" y="2" width="3" height="10" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1" opacity=".35"/></svg>'
              '<svg width="26" height="12" viewBox="0 0 26 12"><rect x=".5" y=".5" width="22" height="11" rx="3" fill="none" stroke="currentColor"/><rect x="2.5" y="2.5" width="15" height="7" rx="1.5"/><rect x="24" y="4" width="2" height="4" rx="1"/></svg></span></div>')
    return ''.join(h) + status, tgt, react


CURSOR = ('<svg width="46" height="54" viewBox="0 0 46 54"><path d="M4 3L4 42L14 33L21 50L29 46L22 30L36 30Z" fill="#fff" stroke="#0f172a" '
          'stroke-width="3.2" stroke-linejoin="round"/></svg>')


def build(app, acc, scenes):
    for sc in scenes:
        chars = sum(len(m['text']) for m in sc['lines'])
        nat = 2.4 + chars / 16
        sc['dur'] = sc['seconds'] or round(min(15, max(3.5, nat)) + (2.4 if sc['broll'] else 0), 2)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    js, texts, screens = [], [], []
    A = js.append
    ns = len(scenes)
    A('tl.fromTo("#card",{x:120,opacity:0},{x:0,opacity:1,duration:.6,ease:"power3.out",immediateRender:false},0);')
    A('tl.fromTo("#phone",{y:80,rotation:4},{y:0,rotation:0,duration:.8,ease:"back.out(1.4)",immediateRender:false},0.1);')
    A('tl.fromTo("#prog",{opacity:0},{opacity:1,duration:.4,immediateRender:false},0.2);')
    # screen-area origin in card coords
    ox, oy = PH_X + 16, PH_Y + 16
    cur = (CARD[2] - 70, CARD[3] - 90)   # cursor start (card coords)
    A(f'tl.set("#cur",{{x:{cur[0]},y:{cur[1]}}},0);')
    start, bhtml, bcss, was_small = 0.0, '', '', False
    theme = dict(font='"Inter",sans-serif', ink=INK, accent=acc, accent2='#38bdf8', warm='#f59e0b', gold='#eab308', ok='#16a34a',
                 card='#ffffff', card_line='#e2e8f0', line='#e2e8f0', muted='#94a3b8', paper='#f8fafc', paper_dot='#e0e7ff',
                 paper_line='#e2e8f0', wave='#c7d2fe', shadow='0 14px 30px rgba(30,41,99,.14)', radius=.22, label_weight=700,
                 year_weight=800, measure=lambda t, px, wt: wd(t, px, wt >= 700) * 1.03)
    for si, sc in enumerate(scenes):
        sid = f'k{si}'
        inner, tgt, typed = screen(sc['screen'], sid, app, acc, sc['title'], sc['button'])
        off = '' if si == 0 else f' style="transform:translateX({SW}px)"'
        screens.append(f'<div class="scr" id="{sid}"{off}>{inner}</div>')
        # text column
        br = sc['broll']
        px, fpx, wrapped = fit_text(sc['lines'], BR_TH if br else TH)
        rows, y = [], 0
        for li, rr in enumerate(wrapped):
            m = sc['lines'][li]
            size = fpx if li == 0 else px
            colr = m['col'] or (INK if li == 0 else MUTED)
            hc = m['hlc'] or acc
            for row in rr:
                parts = []
                for wt, hl in row:
                    if hl: parts.append(f'<b class="hl" style="color:{INK};background:linear-gradient(transparent 12%,{hc}38 12%,{hc}38 92%,transparent 92%);box-shadow:inset 0 -4px 0 {hc}">{html.escape(wt)}</b>')
                    else: parts.append(html.escape(wt))
                rows.append(f'<div class="ln l{li}" style="top:{y:.0f}px;font-size:{size}px;line-height:{size * 1.22:.0f}px;color:{colr};font-weight:{800 if li == 0 else 600}">{" ".join(parts)}</div>')
                y += size * 1.22
            y += px * 0.55
        block_h = y - px * 0.55
        top = TTOP + max(0, (TH - block_h) / 2) * 0.6
        if br:
            top = BR_TOP
            bh, bc, bjs = render_broll(br, si, start, sc['dur'], theme, BR_BOX)
            bhtml, bcss = bhtml + bh, bcss or bc
            A(bjs)
            if si < ns - 1: A(f'tl.to("#br{si}_",{{opacity:0,duration:.3}},{start + sc["dur"]:.2f});')
        if bool(br) != was_small:   # the phone card shrinks to the bottom-right corner while a cutaway owns the left
            was_small = bool(br)
            a, b = (1, BR_CARD) if was_small else (BR_CARD, 1)
            A(f'tl.fromTo("#card",{{scale:{a},transformOrigin:"100% 100%"}},{{scale:{b},duration:.45,ease:"power3.inOut",immediateRender:false}},{start + .05 if si else 0:.2f});')
        pill = f'<div class="pill" style="background:{acc}">{html.escape(sc["label"])}</div>' if sc['label'] else ''
        texts.append(f'<div class="tx" id="t{si}" style="top:{top - 86:.0f}px">{pill}<div class="lines" style="top:86px">{"".join(rows)}</div></div>')

        # ---- timing
        t0 = start
        end = start + sc['dur']
        if si > 0:
            A(f'tl.fromTo("#t{si - 1}",{{x:0,opacity:1}},{{x:-60,opacity:0,duration:.3,ease:"power2.in",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#k{si - 1}",{{x:0,opacity:1}},{{x:-120,opacity:.0,duration:.45,ease:"power2.inOut",immediateRender:false}},{t0:.2f});')
            A(f'tl.fromTo("#{sid}",{{x:{SW}}},{{x:0,duration:.45,ease:"power2.inOut",immediateRender:false}},{t0:.2f});')
        else:
            A(f'tl.fromTo("#{sid}",{{opacity:0}},{{opacity:1,duration:.3,immediateRender:false}},0.3);')
        A(f'tl.fromTo("#seg{si}",{{scaleX:0}},{{scaleX:1,duration:{sc["dur"]:.2f},ease:"none",immediateRender:false}},{t0:.2f});')
        tt = t0 + (0.35 if si == 0 else 0.3)
        A(f'tl.fromTo("#t{si}",{{opacity:0}},{{opacity:1,duration:.01,immediateRender:false}},{tt:.2f});')
        if sc['label']:
            A(f'tl.fromTo("#t{si} .pill",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:.35,ease:"back.out(2.5)",immediateRender:false}},{tt:.2f});')
        A(f'tl.fromTo("#t{si} .ln",{{opacity:0,y:26}},{{opacity:1,y:0,duration:.45,stagger:.12,ease:"power3.out",immediateRender:false}},{tt + 0.15:.2f});')
        # fields type themselves
        for k, fid in enumerate(typed):
            A(f'tl.fromTo("#{fid}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.6,ease:"steps(12)",immediateRender:false}},{t0 + 0.5 + k * 0.45:.2f});')
        # screen-specific idle animation
        if sc['screen'] == 'chart':
            A(f'tl.fromTo("#{sid} .bar",{{scaleY:0}},{{scaleY:1,duration:.5,stagger:.07,ease:"back.out(1.6)",transformOrigin:"50% 100%",immediateRender:false}},{t0 + 0.45:.2f});')
        if sc['screen'] == 'success':
            A(f'tl.fromTo("#{sid}ok",{{scale:0,rotation:-40}},{{scale:1,rotation:0,duration:.55,ease:"back.out(2.2)",immediateRender:false}},{t0 + 0.5:.2f});')
            A(f'tl.fromTo("#{sid} .cf",{{opacity:0,y:40,scale:.3}},{{opacity:1,y:0,scale:1,duration:.5,stagger:.03,ease:"back.out(2)",immediateRender:false}},{t0 + 0.7:.2f});')
            A(f'tl.fromTo("#{sid} .cf",{{y:0}},{{y:30,opacity:0,duration:1.4,stagger:.03,ease:"power1.in",immediateRender:false}},{t0 + 1.5:.2f});')
        if sc['screen'] == 'map':
            A(f'tl.fromTo("#{sid}pin",{{y:-200,opacity:0}},{{y:0,opacity:1,duration:.6,ease:"bounce.out",immediateRender:false}},{t0 + 0.5:.2f});')
        # cursor, zoom, tap
        if sc['tap'] and tgt:
            gx, gy = ox + tgt[0], oy + tgt[1]
            t_go = max(t0 + 0.6, t0 + 0.5 + len(typed) * 0.45)
            t_arr = t_go + 0.7
            t_tap = t_arr + (0.45 if sc['zoom'] else 0.15)
            t_out = max(t_tap + 0.9, end - 0.75)
            A(f'tl.fromTo("#cur",{{x:{cur[0]:.0f},y:{cur[1]:.0f}}},{{x:{gx - 6:.0f},y:{gy - 4:.0f},duration:.7,ease:"power2.inOut",immediateRender:false}},{t_go:.2f});')
            if sc['zoom']:
                A(f'tl.fromTo("#phone",{{scale:1}},{{scale:1.5,duration:.55,ease:"power2.inOut",transformOrigin:"{gx - PH_X:.0f}px {gy - PH_Y:.0f}px",immediateRender:false}},{t_arr - 0.15:.2f});')
                A(f'tl.fromTo("#phone",{{scale:1.5}},{{scale:1,duration:.55,ease:"power2.inOut",transformOrigin:"{gx - PH_X:.0f}px {gy - PH_Y:.0f}px",immediateRender:false}},{t_out:.2f});')
            A(f'tl.fromTo("#cur svg",{{scale:1}},{{scale:.8,duration:.1,yoyo:true,repeat:1,transformOrigin:"10% 10%",immediateRender:false}},{t_tap:.2f});')
            A(f'tl.fromTo("#rip",{{x:{gx - 40:.0f},y:{gy - 40:.0f},scale:.2,opacity:.9}},{{x:{gx - 40:.0f},y:{gy - 40:.0f},scale:1.6,opacity:0,duration:.55,ease:"power2.out",immediateRender:false}},{t_tap:.2f});')
            A(f'tl.fromTo("#{sid}b",{{scale:1}},{{scale:.93,duration:.1,yoyo:true,repeat:1,ease:"power1.out",immediateRender:false}},{t_tap:.2f});')
            if sc['screen'] in ('list', 'search'):
                A(f'tl.fromTo("#{sid}b",{{backgroundColor:"#ffffff"}},{{backgroundColor:"{acc}1f",duration:.2,immediateRender:false}},{t_tap:.2f});')
            if sc['screen'] == 'settings':
                A(f'tl.fromTo("#{sid}b",{{backgroundColor:"#cbd5e1"}},{{backgroundColor:"{acc}",duration:.2,immediateRender:false}},{t_tap + 0.05:.2f});')
                A(f'tl.fromTo("#{sid}b .kn",{{x:0}},{{x:26,duration:.25,ease:"back.out(2)",immediateRender:false}},{t_tap + 0.05:.2f});')
            if sc['screen'] == 'chart':
                A(f'tl.fromTo("#{sid}b",{{backgroundColor:"#f1f5f9",color:"{INK}"}},{{backgroundColor:"{acc}",color:"#ffffff",duration:.2,immediateRender:false}},{t_tap + 0.05:.2f});')
                A(f'tl.fromTo("#{sid} .bar",{{scaleY:1}},{{scaleY:1.18,duration:.4,stagger:.04,ease:"back.out(2)",transformOrigin:"50% 100%",immediateRender:false}},{t_tap + 0.15:.2f});')
            if sc['screen'] == 'chat':
                A(f'tl.fromTo("#{sid}f1",{{opacity:1}},{{opacity:0,duration:.1,immediateRender:false}},{t_tap + 0.1:.2f});')
                A(f'tl.fromTo("#{sid}nb",{{opacity:0,scale:.4,y:40}},{{opacity:1,scale:1,y:0,duration:.4,ease:"back.out(2)",immediateRender:false}},{t_tap + 0.15:.2f});')
            cur = (gx + 70, gy + 90)
            cur = (min(cur[0], CARD[2] - 50), min(cur[1], CARD[3] - 60))
            A(f'tl.fromTo("#cur",{{x:{gx - 6:.0f},y:{gy - 4:.0f}}},{{x:{cur[0]:.0f},y:{cur[1]:.0f},duration:.6,ease:"power2.inOut",immediateRender:false}},{t_out:.2f});')
        start = end

    prog = ''.join(f'<div class="sg"><div class="sgf" id="seg{si}" style="background:{acc}"></div></div>' for si in range(ns))
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{TEXTS}', '\n'.join(texts) + bhtml).replace('{SCREENS}', '\n'.join(screens))
            .replace('{PROG}', prog).replace('{CURSOR}', CURSOR).replace('{ACC}', acc).replace('{JS}', '\n'.join(js))
            .replace('{BCSS}', bcss))
    return total, page


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=block"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#eef2ff;font-family:"Inter",sans-serif}
#stage{position:absolute;inset:0;overflow:hidden;background:radial-gradient(circle at 15% 10%,#ffffff 0%,#e0e7ff 45%,#dbeafe 100%)}
.deco{position:absolute;border-radius:50%;filter:blur(2px)}
.tx{position:absolute;left:''' + str(TX) + '''px;width:''' + str(TW) + '''px;height:760px;opacity:0}
.pill{position:absolute;left:0;top:0;height:50px;line-height:50px;padding:0 24px;border-radius:25px;color:#fff;font-weight:800;font-size:22px;
 letter-spacing:.12em;white-space:nowrap;transform-origin:0 50%;box-shadow:0 8px 18px rgba(79,70,229,.25)}
.lines{position:absolute;left:0;width:''' + str(TW) + '''px}
.ln{position:absolute;left:0;width:''' + str(TW + 40) + '''px;white-space:nowrap;letter-spacing:-.01em}
.hl{font-weight:800;border-radius:6px;padding:0 6px;margin:0 -2px}
#prog{position:absolute;left:''' + str(TX) + '''px;top:972px;width:''' + str(TW) + '''px;height:8px;display:flex;gap:10px}
.sg{flex:1;height:8px;border-radius:4px;background:rgba(15,23,42,.10);overflow:hidden}
.sgf{width:100%;height:8px;border-radius:4px;transform-origin:0 50%;transform:scaleX(0)}
#card{position:absolute;left:''' + str(CARD[0]) + '''px;top:''' + str(CARD[1]) + '''px;width:''' + str(CARD[2]) + '''px;height:''' + str(CARD[3]) + '''px;
 border-radius:40px;background:rgba(255,255,255,.72);box-shadow:0 30px 60px rgba(30,41,99,.16),inset 0 0 0 2px rgba(255,255,255,.9);overflow:hidden}
.grid{position:absolute;inset:0;background-image:radial-gradient(rgba(79,70,229,.16) 2px,transparent 2px);background-size:28px 28px}
#phone{position:absolute;left:''' + str(PH_X) + '''px;top:''' + str(PH_Y) + '''px;width:''' + str(PH_W) + '''px;height:''' + str(PH_H) + '''px;
 border-radius:58px;background:#111827;box-shadow:0 30px 50px rgba(15,23,42,.35),inset 0 0 0 3px #374151}
#screen{position:absolute;left:16px;top:16px;width:''' + str(SW) + '''px;height:''' + str(SH) + '''px;border-radius:44px;background:#fff;overflow:hidden}
.scr{position:absolute;left:0;top:0;width:''' + str(SW) + '''px;height:''' + str(SH) + '''px;background:#fff}
.sb{position:absolute;left:0;top:0;width:''' + str(SW) + '''px;height:44px;display:flex;align-items:center;justify-content:space-between;padding:0 30px;
 font-size:15px;font-weight:700;color:''' + INK + '''}
.sbi{display:flex;gap:6px;align-items:center;fill:''' + INK + ''';color:''' + INK + '''}
.isl{position:absolute;left:''' + str(SW // 2 - 50) + '''px;top:10px;width:100px;height:28px;border-radius:14px;background:#111827}
.bx{position:absolute}
.sk{position:absolute}
.abt{position:absolute;left:0;width:''' + str(SW) + '''px;top:18px;text-align:center;font-weight:700;font-size:18px;color:''' + INK + '''}
.dot3{position:absolute;right:22px;top:24px;width:12px;height:12px;border-radius:6px}
.ct{position:absolute;left:0;width:''' + str(SW) + '''px;text-align:center;color:''' + INK + '''}
.logo{display:block;text-align:center;line-height:80px;color:#fff;font-weight:800;font-size:40px}
.fv{position:absolute;left:16px;top:0;line-height:46px;font-size:17px;font-weight:600;color:''' + INK + ''';white-space:nowrap}
.btn{display:flex;align-items:center;justify-content:center}
.bl{font-weight:700;font-size:18px;white-space:nowrap}
.hi{position:absolute;left:20px;top:14px;font-size:24px;font-weight:800;color:''' + INK + '''}
.av{position:absolute;right:20px;top:14px;width:44px;height:44px;border-radius:22px}
.bal{position:absolute;left:22px;top:46px;font-size:34px;font-weight:800;color:#fff}
.chip{position:absolute;right:22px;top:22px;width:44px;height:32px;border-radius:8px;background:#ffffff55}
.tile{background:#fff;border-radius:18px;box-shadow:0 4px 12px rgba(15,23,42,.06)}
.ti{position:absolute;left:23px;top:10px;width:46px;height:46px;border-radius:14px;display:flex;align-items:center;justify-content:center}
.tl{position:absolute;left:0;top:64px;width:92px;text-align:center;font-size:13px;font-weight:700;color:''' + INK + ''';white-space:nowrap}
.li{position:absolute;left:12px;top:12px;width:40px;height:40px;border-radius:12px}
.row{background:#fff;border-radius:18px}
.li2{position:absolute;left:12px;top:12px;width:56px;height:56px;border-radius:16px}
.pr{position:absolute;right:16px;top:28px;font-weight:800;font-size:16px}
.th{position:absolute;left:12px;top:12px;width:66px;height:66px;border-radius:14px}
.tot{position:absolute;right:24px;font-weight:800;font-size:24px;color:''' + INK + '''}
.cf{position:absolute;width:12px;height:18px;border-radius:3px;opacity:0}
.big{position:absolute;left:24px;font-size:40px;font-weight:800}
.tab{display:flex;align-items:center;justify-content:center;color:''' + INK + '''}
.tb{font-size:15px;font-weight:700}
.bar{position:absolute;width:30px;border-radius:10px 10px 4px 4px}
.tg{position:absolute;right:16px;top:20px;width:56px;height:30px;border-radius:15px}
.kn{position:absolute;top:4px;width:22px;height:22px;border-radius:11px;background:#fff;box-shadow:0 2px 4px rgba(0,0,0,.2)}
.rd{position:absolute;background:#fff}
.pin{position:absolute}
.newb{opacity:0}
.sn{position:absolute;left:0;width:92px;top:12px;text-align:center;font-weight:800;font-size:24px}
#cur{position:absolute;left:0;top:0;width:46px;height:54px;filter:drop-shadow(0 6px 8px rgba(15,23,42,.3));z-index:5}
#rip{position:absolute;left:0;top:0;width:80px;height:80px;border-radius:40px;border:6px solid {ACC};background:{ACC}22;opacity:0;z-index:4}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
<div class="deco" style="left:-120px;top:760px;width:420px;height:420px;background:{ACC}14"></div>
<div class="deco" style="left:380px;top:-160px;width:300px;height:300px;background:#38bdf822"></div>
{TEXTS}
<div id="prog">{PROG}</div>
<div id="card"><div class="grid"></div>
<div id="phone"><div id="screen">{SCREENS}</div></div>
<div id="rip"></div>
<div id="cur">{CURSOR}</div>
</div>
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
    ap = argparse.ArgumentParser(description='Style 39 Mockup App Explainer from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm39.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
