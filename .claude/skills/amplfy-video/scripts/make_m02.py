#!/usr/bin/env python3
"""Style 02: clean corporate notes. Pale blue-grey desk with a faint dot grid, one white note card per scene with a
navy/blue/teal palette (Poppins). The card fades in, the title gets a teal underline, then each point appears with
its icon chip popping in. A page counter (01 / 05) and progress dots sit under the card.
Made for professional notes and business tips. 1:1 1080x1080, silent, no footage.

Usage: python3 scripts/make_m02.py --content content.json [--out engine/m02.html]
Render from engine/: npx --yes hyperframes@0.9.56 render -c m02.html --start 0 --end <total> -o <out>.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 lines (required). Line 1 is the TITLE of the note, lines 2-6 are its points.
           A scene with one line is a big statement card.
  seconds  scene length, 2-15 (optional; default from the amount of text)
  label    small blue kicker above the title, e.g. "TIP 1" or "KESIMPULAN" (optional, max ~24 characters)
  icon     icon in the blue badge next to the title (optional; default none), one of:
           star check bolt fire heart gift tag cart clock chart money alert bulb rocket leaf drop globe
           question phone shield
  bullets  how points are marked: check (default) | number | cross | dot | arrow
  broll    an animated cutaway drawn on the note card (white tiles, navy/blue/teal); lines become a compact title:  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
A line is a string or an object:
  text             the words                                                      required
  color            navy | blue | teal | red | green | orange | grey | black | white | "#rrggbb"
                   (default: title navy, points dark slate)
  highlight        a word/phrase inside text, drawn in colour on a soft marker   optional
  highlight_color  colour of highlight                                            default teal
Example:
  {"scenes": [
    {"label": "TIP 1", "icon": "chart", "lines": [{"text": "Semak aliran tunai", "highlight": "aliran tunai"},
      "Setiap minggu, bukan setiap bulan", "Asingkan duit bisnes"]},
    {"bullets": "cross", "lines": ["Elak 3 kesilapan ini", "Campur akaun peribadi", "Tiada rekod jualan"]}
  ]}
Rules: any total length (no limit). Text size shrinks with length; a too-long line wraps onto 2 rows, then is cut with "…"
(title about 45 characters, points about 75). Errors print one line: content error: <where>: <what to fix>.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'navy': '#0f2a4a', 'blue': '#2563eb', 'teal': '#0fa5a0', 'red': '#e0443a', 'green': '#16a34a',
          'orange': '#f08a24', 'grey': '#6b7a8c', 'gray': '#6b7a8c', 'black': '#111827', 'white': '#ffffff',
          'slate': '#2b3a4e'}
ICONS = {  # 24x24 stroke icons, drawn for this style
    'star': '<path d="M12 2.8l2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2 6.4 20.2l1.1-6.3L2.9 9.5l6.3-.9z"/>',
    'check': '<path d="M4.5 12.5l4.8 4.8L19.5 7"/>',
    'bolt': '<path d="M13.5 2.5L4.5 13.5h6.5l-1 8 9-11h-6.5z"/>',
    'fire': '<path d="M12 21.5c-4 0-6.8-2.7-6.8-6.4 0-3.6 2.6-5.6 3.6-8.6 1.6 1.2 2.2 2.8 2.2 4.4 1.3-1 2.4-3.4 2-6.9 3.6 2.2 6 5.9 6 10.6 0 4-3 6.9-7 6.9z"/>',
    'heart': '<path d="M12 20.5S3.5 15 3.5 8.8A4.4 4.4 0 0 1 12 6.6a4.4 4.4 0 0 1 8.5 2.2C20.5 15 12 20.5 12 20.5z"/>',
    'gift': '<path d="M3.5 8.5h17v4h-17zM5 12.5h14v8H5zM12 8.5v12M12 8.5C10 4 6 5 7.5 7.5 8.3 8.5 12 8.5 12 8.5zM12 8.5c2-4.5 6-3.5 4.5-1 -.8 1-4.5 1-4.5 1z"/>',
    'tag': '<path d="M3.5 3.5h8l9 9-8 8-9-9zM8 8h.01"/>',
    'cart': '<path d="M2.5 3.5h3l2.4 11.5h10.6l2-8H7M9.5 20h.01M17.5 20h.01"/>',
    'clock': '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    'chart': '<path d="M4 20.5h16.5M6.5 17v-5M11 17V7M15.5 17v-7.5M20 17V4.5"/>',
    'money': '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9.5v5M18 9.5v5"/>',
    'alert': '<path d="M12 3.5l9.5 16.5h-19zM12 10v4.5M12 17.5h.01"/>',
    'bulb': '<path d="M9 17.5h6M10 21h4M12 2.8a6.2 6.2 0 0 0-3.7 11.2c.6.5 1 1.3 1 2v1.5h5.4V16c0-.7.4-1.5 1-2A6.2 6.2 0 0 0 12 2.8z"/>',
    'rocket': '<path d="M12 2.5c3.5 2.5 5 6.5 4.2 11.5H7.8C7 9 8.5 5 12 2.5zM7.8 14L5 17.5l3.5.5M16.2 14l2.8 3.5-3.5.5M10 18l2 3.5 2-3.5M12 8.5h.01"/>',
    'leaf': '<path d="M4.5 20C4 11 9 4 20 3.5 20.5 14 14 20 4.5 20zM4.5 20L13 11"/>',
    'drop': '<path d="M12 2.8s6.5 7.2 6.5 11.7a6.5 6.5 0 0 1-13 0C5.5 10 12 2.8 12 2.8z"/>',
    'globe': '<circle cx="12" cy="12" r="8.8"/><path d="M3.2 12h17.6M12 3.2c2.6 2.6 3.6 5.6 3.6 8.8s-1 6.2-3.6 8.8c-2.6-2.6-3.6-5.6-3.6-8.8s1-6.2 3.6-8.8z"/>',
    'question': '<circle cx="12" cy="12" r="8.8"/><path d="M9.3 9.4a2.8 2.8 0 1 1 3.8 2.6c-.7.3-1.1.9-1.1 1.6v.7M12 17.3h.01"/>',
    'phone': '<rect x="6.5" y="2.5" width="11" height="19" rx="2.2"/><path d="M10.5 18.3h3"/>',
    'shield': '<path d="M12 2.8l7.5 3v6c0 4.6-3.2 8.3-7.5 9.7-4.3-1.4-7.5-5.1-7.5-9.7v-6z"/><path d="M8.8 12.2l2.2 2.2 4.4-4.6"/>',
}

BULLETS = ('check', 'number', 'cross', 'dot', 'arrow')
CHIP = {'check': '<path d="M6 12.5l4 4L18 8"/>', 'cross': '<path d="M7.5 7.5l9 9M16.5 7.5l-9 9"/>',
        'arrow': '<path d="M5 12h13M13 7l5 5-5 5"/>', 'dot': '<circle cx="12" cy="12" r="3.2" fill="currentColor"/>'}
CHIP_BG = {'check': '#0fa5a0', 'number': '#2563eb', 'cross': '#e0443a', 'dot': '#0f2a4a', 'arrow': '#2563eb'}
CARD_W, PAD = 900, 64
INNER = CARD_W - 2 * PAD
CONTENT_H = 760
TITLE = (84, 44)
POINT = (46, 29)
SOLO = (118, 52)
TOTAL_MIN, TOTAL_MAX = 0.5, 1e9   # no length limit
BR_H = 420                 # b-roll box height inside the card
# b-roll look: white note tiles with a hairline border, navy ink, blue/teal accents, crisp corporate ease
THEME = dict(font='"Poppins",sans-serif', ink='#0f2a4a', accent='#2563eb', accent2='#0fa5a0', warm='#f08a24', gold='#f5b800',
             ok='#0fa5a0', card='#ffffff', card_line='#e6ecf3', line='#e3eaf2', muted='#9fb3c8', paper='#f3f6fa',
             paper_dot='#c3cfdc', paper_line='#e6ecf3', shadow='0 6px 14px rgba(15,42,74,.12)', radius=.27,
             label_weight=600, year_weight=700, tracking='-.6px', ease_in='back.out(2.4)')


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'slate'))} or a hex like #0fa5a0")


def rgba(hx, a):
    hx = hx.lstrip('#')
    if len(hx) == 3: hx = ''.join(c * 2 for c in hx)
    return f'rgba({int(hx[0:2], 16)},{int(hx[2:4], 16)},{int(hx[4:6], 16)},{a})'


def text_w(s, bold=True):
    """Rough width of s in em for Poppins (700 when bold, else 500)."""
    w = 0.0
    for ch in s:
        if ch == ' ': w += .27
        elif ch in 'iljI.,:;\'!|': w += .29
        elif ch in 'frt()-"': w += .40
        elif ch in 'mwMW': w += .92
        elif ch.isupper(): w += .72
        elif ch.isdigit(): w += .62
        else: w += .60
    return w * (1.04 if bold else 1.07) + .05


def split2(s, bold):
    sp = [i for i, c in enumerate(s) if c == ' ']
    if not sp: return None
    i = min(sp, key=lambda k: abs(text_w(s[:k], bold) - text_w(s[k + 1:], bold)))
    return [s[:i], s[i + 1:]]


def fit(text, width, mx, mn, bold=True, big=False):
    """(rows, px): one row if it fits at >= mn, else two rows, else cut with … until two rows fit at mn."""
    px = min(mx, width / text_w(text, bold))
    rows = split2(text, bold)
    if big and rows and px < mx * .8:   # statement card: two bigger rows read better than one small row
        px2 = min(mx, width / max(text_w(r, bold) for r in rows))
        if px2 > px * 1.25: return rows, int(px2)
    if px >= mn: return [text], int(px)
    t = text
    while True:
        rows = split2(t, bold)
        if rows:
            px = min(mx, width / max(text_w(r, bold) for r in rows))
            if px >= mn: return rows, int(px)
        elif width / text_w(t, bold) >= mn:
            return [t], int(min(mx, width / text_w(t, bold)))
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
        icon = sc.get('icon')
        if icon is not None:
            icon = str(icon).strip().lower()
            if icon not in ICONS: die(f'{w}: icon "{icon}" must be one of {", ".join(ICONS)}')
        bullets = str(sc.get('bullets', 'check')).strip().lower()
        if bullets not in BULLETS: die(f'{w}: bullets "{bullets}" must be one of {", ".join(BULLETS)}')
        label = sc.get('label')
        if label is not None:
            label = ' '.join(str(label).split()).upper() or None
            if label and len(label) > 24: label = label[:23].rstrip() + '…'
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip():
                die(f'{lw}: must be a non-empty string or an object with "text"')
            hl = ln.get('highlight')
            items.append({'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw),
                          'hl': ' '.join(str(hl).split()) if hl else None,
                          'hlc': color(ln.get('highlight_color'), lw) or COLORS['teal']})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'icon': icon, 'label': label, 'bullets': bullets, 'broll': broll})
    return out


def rich(ln, base):
    """HTML of each row of a line; the highlight phrase gets a soft marker even when wrapping split it."""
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
        out.append(''.join(
            f'<span class="hl" style="color:{ln["hlc"]};--mk:{rgba(ln["hlc"], .16)}">{html.escape(t)}</span>' if on
            else f'<span style="color:{c}">{html.escape(t)}</span>' for on, t in parts))
        off += len(r) + 1
    return out


def plan(sc):
    title, pts = sc['lines'][0], sc['lines'][1:]
    head_w = INNER - (88 + 26 if sc['icon'] else 0)
    br = sc['broll']
    if pts:
        title['rows'], title['px'] = fit(title['text'], head_w, 60 if br else TITLE[0], TITLE[1])
    else:
        title['rows'], title['px'] = fit(title['text'], INNER, 64 if br else SOLO[0], SOLO[1] if not br else TITLE[1], big=True)
    for p in pts: p['rows'], p['px'] = fit(p['text'], INNER - 78, 34 if br else POINT[0], POINT[1], bold=False)
    if pts:
        m = min(p['px'] for p in pts)
        for p in pts: p['px'] = m
    lab = 46 if sc['label'] else 0
    icon_solo = 120 if (sc['icon'] and not pts) else 0

    def height():
        h = lab + icon_solo + max(len(title['rows']) * title['px'] * 1.18, 88 if sc['icon'] and pts else 0) + 30
        if pts: h += 20 + sum(max(52, len(p['rows']) * p['px'] * 1.32) + 34 for p in pts)
        return h
    h, ch = height(), CONTENT_H - (BR_H + 24 if br else 0)
    if h > ch:
        k = (ch - lab - icon_solo) / (h - lab - icon_solo)
        title['px'] = int(title['px'] * k)
        for p in pts: p['px'] = int(p['px'] * k)
        sc['tight'] = k
    else:
        sc['tight'] = 1
    t = 0.35
    title['at'] = t
    t += 0.5 + min(0.6, 0.025 * len(title['text']))
    for p in pts:
        p['at'] = t
        t += min(1.1, max(0.45, len(p['text']) / 20))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(3.0, sc['lines'][-1]['at'] + 1.6, 1.0 + chars / 15) + (2.4 if br else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    last = sc['lines'][-1]['at']
    if last > d * 0.6:
        k = d * 0.6 / last
        for l in sc['lines']: l['at'] *= k
    sc['dur'] = d


def chip(kind, n):
    if kind == 'number': return f'<b>{n}</b>'
    return f'<svg viewBox="0 0 24 24">{CHIP[kind]}</svg>'


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if not TOTAL_MIN <= total <= TOTAL_MAX:
        die(f'total length is {total:.1f} s; add at least one scene')
    n = len(scenes)
    body = js = bcss = ''
    start = 0.0
    dots = ''.join(f'<i class="pd" id="pd{i}"></i>' for i in range(n))
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        title, pts = sc['lines'][0], sc['lines'][1:]
        inner = ''
        if sc['label']:
            inner += f'<div class="kick" id="k{si}">{html.escape(sc["label"])}</div>'
        trow = '<br>'.join(rich(title, COLORS['navy']))
        if pts:
            badge = f'<div class="badge" id="ic{si}"><svg viewBox="0 0 24 24">{ICONS[sc["icon"]]}</svg></div>' if sc['icon'] else ''
            inner += (f'<div class="head">{badge}<div class="tt" id="t{si}" style="font-size:{title["px"]}px">{trow}</div></div>'
                      f'<div class="ul" id="u{si}"></div>')
            for li, p in enumerate(pts):
                rows = '<br>'.join(rich(p, COLORS['slate']))
                cs = max(40, min(52, int(p['px'] * 1.15)))
                inner += (f'<div class="pt" id="p{si}_{li}"><div class="chip" style="background:{CHIP_BG[sc["bullets"]]};width:{cs}px;height:{cs}px;font-size:{int(cs * .5)}px">'
                          f'{chip(sc["bullets"], li + 1)}</div><div class="ptx" style="font-size:{p["px"]}px">{rows}</div></div>')
            cls = 'card'
        else:
            badge = f'<div class="badge big" id="ic{si}"><svg viewBox="0 0 24 24">{ICONS[sc["icon"]]}</svg></div>' if sc['icon'] else ''
            inner += f'{badge}<div class="tt solo" id="t{si}" style="font-size:{title["px"]}px">{trow}</div><div class="ul c" id="u{si}"></div>'
            cls = 'card solo'
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, INNER, BR_H))
            inner += f'<div style="position:relative;width:{INNER}px;height:{BR_H}px;margin-top:24px;flex:none">{bh}</div>'
            js += bj
        gap = int(34 * sc['tight'])
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="{cls}" id="c{si}" style="--gap:{gap}px"><i class="strip"></i>{inner}</div><span class="pg">{si + 1:02d} / {n:02d}</span></div>\n')
        js += (f'tl.fromTo("#c{si}",{{opacity:0,scale:.965}},{{opacity:1,scale:1,duration:.55,ease:"power2.out",immediateRender:false}},{s:.2f});'
               f'tl.fromTo("#c{si} .strip",{{scaleY:0}},{{scaleY:1,duration:.6,ease:"power3.out",immediateRender:false}},{s + .15:.2f});'
               f'tl.to("#pd{si}",{{scale:1.45,backgroundColor:"#0fa5a0",duration:.4,ease:"back.out(3)"}},{s + .1:.2f});\n')
        if si: js += f'tl.to("#pd{si - 1}",{{scale:1,backgroundColor:"#9fb3c8",duration:.4}},{s + .1:.2f});\n'
        if sc['label']:
            js += f'tl.fromTo("#k{si}",{{opacity:0,x:-24}},{{opacity:1,x:0,duration:.6,ease:"power2.out",immediateRender:false}},{s + .2:.2f});\n'
        if sc['icon']:
            js += f'tl.fromTo("#ic{si}",{{scale:0}},{{scale:1,duration:.5,ease:"back.out(2.6)",immediateRender:false}},{s + title["at"]:.2f});\n'
        js += (f'tl.fromTo("#t{si}",{{opacity:0,y:18}},{{opacity:1,y:0,duration:.5,ease:"power2.out",immediateRender:false}},{s + title["at"]:.2f});'
               f'tl.fromTo("#u{si}",{{scaleX:0}},{{scaleX:1,duration:.55,ease:"power2.inOut",immediateRender:false}},{s + title["at"] + .35:.2f});'
               f'tl.fromTo("#t{si} .hl",{{backgroundSize:"0% 100%"}},{{backgroundSize:"100% 100%",duration:.5,ease:"power2.out",immediateRender:false}},{s + title["at"] + .45:.2f});\n')
        for li, p in enumerate(pts):
            at = s + p['at']
            js += (f'tl.fromTo("#p{si}_{li} .chip",{{scale:0,rotation:-90}},{{scale:1,rotation:0,duration:.45,ease:"back.out(2.4)",immediateRender:false}},{at:.2f});'
                   f'tl.fromTo("#p{si}_{li} .ptx",{{opacity:0,x:-16}},{{opacity:1,x:0,duration:.45,ease:"power2.out",immediateRender:false}},{at + .08:.2f});'
                   f'tl.fromTo("#p{si}_{li} .hl",{{backgroundSize:"0% 100%"}},{{backgroundSize:"100% 100%",duration:.45,ease:"power2.out",immediateRender:false}},{at + .45:.2f});\n')
        if si < n - 1:
            js += f'tl.to("#c{si}",{{opacity:0,scale:.985,duration:.35,ease:"power1.in"}},{s + d - .38:.2f});\n'
        start += d
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#eaf0f6}}
#bg{{position:absolute;inset:0;background:linear-gradient(180deg,#eef3f8 0%,#e3eaf2 100%)}}
#grid{{position:absolute;inset:0;background-image:radial-gradient(circle,#c3cfdc 1.6px,transparent 1.8px);background-size:36px 36px;opacity:.7}}
#band{{position:absolute;left:0;top:0;width:1080px;height:300px;background:linear-gradient(135deg,#0f2a4a 0%,#173f6e 100%)}}
#band:after{{content:"";position:absolute;right:-80px;top:-140px;width:420px;height:420px;border-radius:50%;border:56px solid rgba(15,165,160,.22)}}
#dots{{position:absolute;right:90px;bottom:56px;height:16px;display:flex;gap:10px;align-items:center}}
.pg{{position:absolute;left:90px;bottom:50px;font-family:"Poppins",sans-serif;font-weight:600;font-size:24px;letter-spacing:3px;color:#0f2a4a}}
.pd{{display:block;width:14px;height:14px;border-radius:7px;background:#9fb3c8}}
.scene{{position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding-bottom:40px}}
.card{{position:relative;width:{CARD_W}px;padding:{PAD - 6}px {PAD}px {PAD - 10}px;border-radius:30px;background:#fff;overflow:hidden;
  box-shadow:0 30px 70px rgba(15,42,74,.18),0 4px 14px rgba(15,42,74,.08);font-family:"Poppins",sans-serif;display:flex;flex-direction:column}}
.card.solo{{align-items:center;text-align:center;padding:{PAD + 30}px {PAD}px {PAD + 20}px}}
.strip{{position:absolute;left:0;top:0;width:12px;height:100%;background:linear-gradient(180deg,#2563eb,#0fa5a0);transform-origin:top}}
.kick{{font-size:24px;font-weight:600;letter-spacing:5px;color:#2563eb;margin-bottom:14px;white-space:nowrap}}
.head{{display:flex;align-items:center;gap:26px}}
.badge{{flex:0 0 88px;width:88px;height:88px;border-radius:24px;background:#e8f0fe;display:flex;align-items:center;justify-content:center}}
.badge.big{{width:120px;height:120px;flex-basis:120px;border-radius:34px;margin-bottom:28px}}
.badge svg{{width:52%;height:52%;fill:none;stroke:#2563eb;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}}
.tt{{font-weight:700;line-height:1.18;white-space:nowrap;letter-spacing:-.6px}}
.ul{{width:110px;height:6px;border-radius:3px;background:#0fa5a0;margin:22px 0 calc(var(--gap) * .6);transform-origin:left}}
.ul.c{{transform-origin:center;margin:30px 0 0}}
.pt{{display:flex;align-items:center;gap:26px;padding:calc(var(--gap) * .5) 0;border-top:1.5px solid #e6ecf3}}
.chip{{flex:0 0 auto;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;box-shadow:0 6px 14px rgba(15,42,74,.18)}}
.chip svg{{width:62%;height:62%;fill:none;stroke:#fff;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}}
.chip b{{font-weight:700;line-height:1}}
.ptx{{font-weight:500;line-height:1.32;white-space:nowrap}}
.hl{{background-image:linear-gradient(var(--mk),var(--mk));background-repeat:no-repeat;background-position:0 85%;background-size:100% 100%;
  border-radius:8px;padding:0 6px;margin:0 -6px;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.tt .hl{{font-weight:700}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0"><div id="grid"></div><div id="band"></div>
<div id="dots">{dots}</div></div>
{body}</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
tl.fromTo("#band",{{scaleY:.6,transformOrigin:"top"}},{{scaleY:1,duration:.8,ease:"power3.out",immediateRender:false}},0);
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 02 motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    scenes = parse(data)
    total, out = build(scenes)
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm02.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  scenes={len(scenes)}  total={total}')


if __name__ == '__main__':
    main()
