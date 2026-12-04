#!/usr/bin/env python3
"""Style 12 "Glass Ungu Gelap": footage-free 1:1 (1080x1080) silent motion graphic.
Look: deep-purple night with slow glowing orbs (violet, magenta, indigo), small frosted UI chips floating at the
edges, and one big frosted-glass card per scene (app style: optional icon tile + label chip + three dots),
white Outfit text with a violet-pink glow gradient for accents, and a glass "page dots" dock at the bottom.
Motion: three parallax depths (orbs drift slowly, chips faster, the card floats); each card rises in with depth,
its lines un-blur and slide up one by one, then the card lifts away while the next one rises.

Usage: python3 scripts/make_m12.py --content content.json [--out engine/m12.html]
Then:  python3 scripts/make_offline.py engine/m12.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m12.html --start 0 --end <total> -o ../results/motion/12_x.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (required); normal sentence case, about 2-6 words / max ~32 characters each
  seconds  2-15 (optional; default from the amount of text, reading speed)
  icon     icon tile at the top of the card (optional): chart, bolt, shield, phone, clock, money,
           globe, check, alert, heart, fuel, leaf
  label    short chip text beside the icon, e.g. "Fakta #1" (optional; max ~18 characters, longer is cut)
  broll    an animated frosted-glass cutaway inside the card (glass tiles, violet/pink glow); the lines become a compact
           title above it. First element ~0.35 s in, the rest land by ~72% of the scene. (optional)
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}  2-4 items
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}                     2-5 points
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}], "ship": true}  2-5 points
             icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
A line is a string (white) or an object:
  text             the words                                                                 required
  color            white | glow (violet-pink gradient) | lilac | violet | pink | cyan | mint | yellow | grey | "#rrggbb"
                                                                                             default white
  highlight        a word/phrase inside text drawn in another colour                         optional
  highlight_color  colour for highlight (same names)                                         default glow
Example:
  {"scenes":[
    {"lines":["Kenapa harga",{"text":"petrol naik?","color":"glow"}],"icon":"fuel","label":"Soalan"},
    {"lines":[{"text":"Minyak dunia makin mahal","highlight":"makin mahal"}],"seconds":4}]}
Rules: any total length (no limit). Font size shrinks with line length and line count so text always fits the card;
below the minimum size a line is cut with "…".
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLS = {'white': '#ffffff', 'lilac': '#d6c8ff', 'violet': '#a98bff', 'pink': '#ff8ad8', 'cyan': '#86e6ff',
        'mint': '#8ff0c8', 'yellow': '#ffe08a', 'grey': '#a59bbb', 'gray': '#a59bbb', 'glow': 'glow'}
GLOW = 'linear-gradient(90deg,#b99bff,#ff86d6 60%,#ffb38a)'
# Outfit 600 advance widths, 1/100 em, ASCII 32..126 then "…" (measured in Chromium)
W = [20,27,44,65,59,67,68,25,30,30,49,56,28,46,29,39,66,37,55,55,60,55,57,52,56,57,28,27,56,56,56,50,75,72,63,69,75,60,58,78,72,28,51,69,56,85,73,80,62,82,64,57,63,70,70,99,71,68,60,34,39,34,46,49,31,59,59,49,59,54,42,58,56,25,26,53,25,87,56,57,59,59,43,44,39,53,52,77,52,53,47,33,29,33,56,80]
AUTO = {1: 112, 2: 98, 3: 84, 4: 72, 5: 62, 6: 55}
MIN_PX, TEXT_W, PAD = 34, 760, 56
TAUTO, BW, BH = {1: 76, 2: 64, 3: 54, 4: 46, 5: 40, 6: 36}, 768, 512   # compact title + b-roll box inside the card
ICONS = {
    'chart': '<path d="M8 40 V20 M20 40 V10 M32 40 V26 M44 40 V16"/><path d="M4 44 H48"/>',
    'bolt': '<path d="M28 4 L10 28 H24 L20 48 L40 20 H26 Z"/>',
    'shield': '<path d="M26 4 L44 11 V24 C44 36 36 44 26 48 C16 44 8 36 8 24 V11 Z"/><path d="M18 26 L24 32 L35 20"/>',
    'phone': '<rect x="14" y="4" width="24" height="44" rx="5"/><path d="M22 41 H30"/>',
    'clock': '<circle cx="26" cy="26" r="20"/><path d="M26 14 V26 L34 31"/>',
    'money': '<rect x="4" y="13" width="44" height="26" rx="5"/><circle cx="26" cy="26" r="6"/><path d="M11 20 V32 M41 20 V32"/>',
    'globe': '<circle cx="26" cy="26" r="20"/><path d="M6 26 H46 M26 6 C16 18 16 34 26 46 C36 34 36 18 26 6"/>',
    'check': '<circle cx="26" cy="26" r="20"/><path d="M16 26 L23 33 L37 19"/>',
    'alert': '<path d="M26 5 L48 44 H4 Z"/><path d="M26 19 V31 M26 37 V38"/>',
    'heart': '<path d="M26 45 C10 34 4 25 6 17 C8 9 19 6 26 15 C33 6 44 9 46 17 C48 25 42 34 26 45 Z"/>',
    'fuel': '<rect x="8" y="6" width="24" height="40" rx="4"/><path d="M12 18 H28 M32 16 L40 22 V38 C40 42 46 42 46 38 V20 L40 12"/>',
    'leaf': '<path d="M8 44 C8 20 22 8 46 6 C46 30 34 44 12 42"/><path d="M8 44 L30 22"/>',
}


def die(msg):
    sys.exit('content error: ' + msg)


# b-roll look (scripts/broll_lib.py): frosted dark-glass tiles, white Outfit, violet/pink glow, outline icons
THEME = dict(font='"Outfit",sans-serif', ink='#ffffff', accent='#b99bff', accent2='#ff86d6', warm='#ffb38a', gold='#ffe08a',
             ok='#86e6ff', card='#2a1a4d', card_line='#5a4790', line='#3a2a62', muted='#a59bbb', paper='#1a0f33',
             paper_dot='#3a2a62', paper_line='#4a3a78', wave='#86e6ff',
             shadow='inset 0 1.5px 0 rgba(255,255,255,.35),0 20px 40px rgba(5,0,20,.5)', drop='drop-shadow(0 8px 14px rgba(5,0,20,.55))',
             glow='#a98bff', icon_mode='outline', radius=.3, ease_in='power3.out', label_weight=600, year_weight=800,
             tracking='-.005em', measure=lambda t, px, wt: em(t) * px * (1.06 if wt >= 700 else 1))


def em(text):
    return sum((W[ord(c) - 32] if 32 <= ord(c) <= 126 else 66) for c in text) / 100


def colour(v, where, default):
    if v is None: return default
    v = str(v).strip().lower()
    if v in COLS: return COLS[v]
    if re.fullmatch(r'#[0-9a-f]{6}|#[0-9a-f]{3}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLS if k != 'gray')} or a hex like #a98bff")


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
        label = sc.get('label')
        if label is not None:
            if not isinstance(label, (str, int, float)) or not str(label).strip(): die(f'{w}: "label" must be a short text like "Fakta #1"')
            label = ' '.join(str(label).split())
            if len(label) > 18: label = label[:17].rstrip() + '…'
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
            items.append({'text': text, 'c': colour(ln.get('color'), lw, '#ffffff'), 'hl': hl,
                          'hc': colour(ln.get('highlight_color'), lw, 'glow')})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'icon': icon, 'label': label, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    head = 104 if (sc['icon'] or sc['label']) else 0
    max_text_h = 850 - 2 * PAD - head
    apx = AUTO
    if sc['broll']: max_text_h, apx = max_text_h - BH - 20, TAUTO
    for l in sc['lines']:
        while em(l['text']) * MIN_PX > TEXT_W and len(l['text']) > 2:
            l['text'] = l['text'][:-2].rstrip() + '…'
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
        l['px'] = max(MIN_PX, min(apx[n], int(TEXT_W / max(em(l['text']), .5))))
    gap = 10
    tot = sum(l['px'] * 1.2 for l in sc['lines']) + gap * (n - 1)
    if tot > max_text_h:
        k = (max_text_h - gap * (n - 1)) / sum(l['px'] * 1.2 for l in sc['lines'])
        for l in sc['lines']: l['px'] = int(l['px'] * k)
        tot = sum(l['px'] * 1.2 for l in sc['lines']) + gap * (n - 1)
    sc['card_h'] = round(tot + 2 * PAD + head + (BH + 20 if sc['broll'] else 0))
    sc['btop'] = round(PAD + head + tot + 20)
    sc['card_y'] = round(505 - sc['card_h'] / 2)
    sc['head'] = head
    sc['gap'] = gap
    t = 0.75
    for l in sc['lines']:
        l['at'] = t; t += min(1.1, max(0.4, 0.035 * len(l['text'])))
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = max(sc['lines'][-1]['at'] + 1.8, 0.9 + chars / 14, 3.2) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(15, auto), 1)
    first, last = sc['lines'][0]['at'], sc['lines'][-1]['at']
    if last > d - 1.2:
        nf = min(first, max(.35, d - 1.6))
        k = max(0.0, d - 1.2 - nf) / max(last - first, .01)
        for l in sc['lines']: l['at'] = nf + (l['at'] - first) * k
    sc['dur'] = d


def span(txt, c):
    if c == 'glow':
        return f'<span class="gl">{html.escape(txt)}</span>'
    return f'<span style="color:{c}">{html.escape(txt)}</span>'


def card_html(sc, si, bh=''):
    inner = ''
    if sc['head']:
        inner += '<div class="hd">'
        if sc['icon']:
            inner += (f'<div class="ic" id="i{si}"><svg width="52" height="52" viewBox="0 0 52 52" fill="none" stroke="#fff" '
                      f'stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">{ICONS[sc["icon"]]}</svg></div>')
        if sc['label']:
            inner += f'<div class="chip" id="c{si}">{html.escape(sc["label"])}</div>'
        inner += '<div class="dots"><i></i><i></i><i></i></div></div>'
    for li, l in enumerate(sc['lines']):
        if l['hl']:
            i = l['text'].lower().index(l['hl'].lower())
            a, h, b = l['text'][:i], l['text'][i:i + len(l['hl'])], l['text'][i + len(l['hl']):]
            t = (span(a, l['c']) if a else '') + span(h, l['hc']) + (span(b, l['c']) if b else '')
        else:
            t = span(l['text'], l['c'])
        mb = sc['gap'] if li < len(sc['lines']) - 1 else 0
        inner += (f'<div class="ln" id="l{si}_{li}" style="font-size:{l["px"]}px;line-height:{round(l["px"] * 1.2)}px;'
                  f'margin-bottom:{mb}px">{t}</div>')
    return (f'<div class="card" id="k{si}" style="top:{sc["card_y"]}px;height:{sc["card_h"]}px">'
            f'<div class="shine"></div>{inner}{bh}</div>')


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, bcss = '', [], ''
    start = 0.0
    n = len(scenes)
    dock_w = n * 22 + 30 + 18
    dots = ''.join(f'<i id="d{i}"></i>' for i in range(n))
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        bh = ''
        if sc['broll']:
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, THEME, (PAD, sc['btop'], BW, BH))
            js.append(bjs)
        body += f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="2">{card_html(sc, si, bh)}</div>\n'
        js.append(f'tl.fromTo("#k{si}",{{y:140,rotationX:22,scale:.9,opacity:0}},{{y:0,rotationX:0,scale:1,opacity:1,duration:.8,ease:"power3.out",immediateRender:false}},{s:.2f});')
        js.append(f'tl.fromTo("#k{si} .shine",{{x:-900}},{{x:900,duration:1.2,ease:"power2.inOut",immediateRender:false}},{s + .35:.2f});')
        js.append(f'tl.to("#k{si}",{{y:-14,duration:{max(.5, d - 1.3):.2f},ease:"sine.inOut"}},{s + .8:.2f});')
        if sc['icon']:
            js.append(f'tl.fromTo("#i{si}",{{scale:0,rotation:-30}},{{scale:1,rotation:0,duration:.5,ease:"back.out(2)",immediateRender:false}},{s + .35:.2f});')
        if sc['label']:
            js.append(f'tl.fromTo("#c{si}",{{x:-24,opacity:0}},{{x:0,opacity:1,duration:.45,ease:"power2.out",immediateRender:false}},{s + .45:.2f});')
        for li, l in enumerate(sc['lines']):
            js.append(f'tl.fromTo("#l{si}_{li}",{{opacity:0,y:34,filter:"blur(14px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.65,ease:"power3.out",immediateRender:false}},{s + l["at"]:.2f});')
        js.append(f'tl.to("#k{si}",{{y:-170,rotationX:-16,scale:.94,opacity:0,duration:.45,ease:"power2.in"}},{s + d - .45:.2f});')
        # dock: the active scene's dot stretches into a pill
        js.append(f'tl.to("#d{si}",{{width:30,backgroundColor:"#ffffff",duration:.35,ease:"power2.out"}},{s:.2f});')
        if si < n - 1:
            js.append(f'tl.to("#d{si}",{{width:10,backgroundColor:"rgba(255,255,255,.35)",duration:.35,ease:"power2.out"}},{s + d:.2f});')
        start += d
    # parallax: far orbs drift slowly, mid chips drift faster, both across the whole video
    js.append(f'tl.fromTo("#far",{{x:40,y:0}},{{x:-60,y:-30,duration:{total},ease:"sine.inOut",immediateRender:false}},0);')
    js.append(f'tl.fromTo("#mid",{{x:120,y:20}},{{x:-160,y:-40,duration:{total},ease:"sine.inOut",immediateRender:false}},0);')
    for k, (dur, dy) in enumerate([(3.0, 26), (3.6, -22), (2.7, 18), (4.1, -28), (3.3, 20)]):
        js.append(f'tl.fromTo("#m{k}",{{y:0}},{{y:{dy},duration:{dur},repeat:{int(total / dur)},yoyo:true,ease:"sine.inOut",immediateRender:false}},0);')
    for k, (dur, sc_) in enumerate([(5.0, 1.18), (6.2, .85), (4.4, 1.12)]):
        js.append(f'tl.fromTo("#o{k}",{{scale:1}},{{scale:{sc_},duration:{dur},repeat:{int(total / dur)},yoyo:true,ease:"sine.inOut",immediateRender:false}},0);')
    js.append('tl.fromTo("#mid .mchip",{opacity:0,scale:.7},{opacity:1,scale:1,duration:.7,stagger:.12,ease:"back.out(1.6)",immediateRender:false},.1);')
    js.append('tl.fromTo("#dock",{y:80,opacity:0},{y:0,opacity:1,duration:.6,ease:"power3.out",immediateRender:false},.2);')
    chips = (
        '<div class="mchip" id="m0" style="left:40px;top:118px;width:200px;height:74px"><div class="tg"><i></i></div><div class="bars"><b style="width:70px"></b><b style="width:46px"></b></div></div>'
        '<div class="mchip" id="m1" style="left:860px;top:70px;width:170px;height:120px"><svg width="130" height="70" viewBox="0 0 130 70"><path d="M4 60 L30 44 L54 52 L82 22 L106 30 L126 8" fill="none" stroke="#c9a8ff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
        '<div class="mchip" id="m2" style="left:900px;top:880px;width:140px;height:80px"><div class="ring"></div><div class="bars"><b style="width:40px"></b><b style="width:26px"></b></div></div>'
        '<div class="mchip" id="m3" style="left:30px;top:850px;width:150px;height:150px;border-radius:40px"><svg width="90" height="90" viewBox="0 0 90 90"><circle cx="45" cy="45" r="34" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="10"/><circle cx="45" cy="45" r="34" fill="none" stroke="#ff8ad8" stroke-width="10" stroke-dasharray="150 214" stroke-linecap="round" transform="rotate(-90 45 45)"/></svg></div>'
        '<div class="mchip" id="m4" style="left:-40px;top:470px;width:120px;height:56px;border-radius:28px"></div>')
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#0b0616}}
#bg{{position:absolute;inset:0;overflow:hidden;background:radial-gradient(circle at 50% 45%,#1f0f3d 0%,#0b0616 75%)}}
#far,#mid{{position:absolute;inset:0}}
.orb{{position:absolute;border-radius:50%}}
.mchip{{position:absolute;display:flex;align-items:center;justify-content:center;gap:12px;border-radius:24px;background:rgba(255,255,255,.07);
  border:1.5px solid rgba(255,255,255,.16);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 20px 40px rgba(0,0,0,.35);backdrop-filter:blur(14px)}}
.tg{{width:56px;height:30px;border-radius:15px;background:linear-gradient(90deg,#8e5bff,#ff6fcf);position:relative}}
.tg i{{position:absolute;right:4px;top:4px;width:22px;height:22px;border-radius:50%;background:#fff}}
.bars{{display:flex;flex-direction:column;gap:8px}} .bars b{{display:block;height:9px;border-radius:5px;background:rgba(255,255,255,.35)}}
.ring{{width:30px;height:30px;border-radius:50%;border:5px solid #86e6ff}}
.scene{{position:absolute;inset:0;perspective:1100px}}
.card{{position:absolute;left:100px;width:880px;padding:{PAD}px;border-radius:44px;overflow:hidden;opacity:0;
  background:linear-gradient(160deg,rgba(255,255,255,.16),rgba(255,255,255,.05) 55%,rgba(170,120,255,.08));
  border:1.5px solid rgba(255,255,255,.24);backdrop-filter:blur(26px) saturate(150%);
  box-shadow:inset 0 1.5px 0 rgba(255,255,255,.35),inset 0 -30px 60px rgba(120,60,220,.12),0 50px 90px rgba(5,0,20,.55)}}
.shine{{position:absolute;top:-100px;left:0;width:260px;height:1100px;transform:translateX(-900px) rotate(20deg);
  background:linear-gradient(90deg,rgba(255,255,255,0),rgba(255,255,255,.14),rgba(255,255,255,0));pointer-events:none}}
.hd{{display:flex;align-items:center;gap:20px;height:72px;margin-bottom:32px}}
.ic{{transform:scale(0);width:72px;height:72px;border-radius:22px;display:flex;align-items:center;justify-content:center;
  background:linear-gradient(135deg,#8e5bff,#ff6fcf);box-shadow:0 10px 26px rgba(160,80,255,.45),inset 0 1px 0 rgba(255,255,255,.4)}}
.chip{{opacity:0;height:48px;padding:0 22px;border-radius:24px;display:flex;align-items:center;font-family:"Outfit",sans-serif;font-weight:600;font-size:26px;
  color:#e9ddff;background:rgba(255,255,255,.1);border:1.5px solid rgba(255,255,255,.2);white-space:nowrap}}
.dots{{margin-left:auto;display:flex;gap:9px}} .dots i{{width:12px;height:12px;border-radius:50%;background:rgba(255,255,255,.3)}}
.ln{{opacity:0;font-family:"Outfit",sans-serif;font-weight:600;color:#fff;white-space:nowrap;letter-spacing:-.005em;text-shadow:0 4px 30px rgba(140,80,255,.35)}}
.gl{{background:{GLOW};-webkit-background-clip:text;background-clip:text;color:transparent;text-shadow:none}}
#dock{{position:absolute;top:986px;left:{540 - dock_w // 2}px;width:{dock_w}px;height:44px;border-radius:22px;display:flex;align-items:center;justify-content:center;gap:12px;
  background:rgba(255,255,255,.08);border:1.5px solid rgba(255,255,255,.18);backdrop-filter:blur(14px)}}
#dock i{{display:block;width:10px;height:10px;border-radius:5px;background:rgba(255,255,255,.35)}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="far">
<div class="orb" id="o0" style="left:-180px;top:-160px;width:760px;height:760px;background:radial-gradient(circle,rgba(130,70,255,.75),rgba(130,70,255,0) 66%)"></div>
<div class="orb" id="o1" style="left:520px;top:420px;width:760px;height:760px;background:radial-gradient(circle,rgba(220,60,200,.6),rgba(220,60,200,0) 66%)"></div>
<div class="orb" id="o2" style="left:560px;top:-240px;width:600px;height:600px;background:radial-gradient(circle,rgba(70,90,255,.5),rgba(70,90,255,0) 66%)"></div>
</div>
<div id="mid">{chips}</div>
<div id="dock">{dots}</div>
</div>
{body}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 12 Glass Ungu Gelap motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm12.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
