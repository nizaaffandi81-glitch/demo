#!/usr/bin/env python3
"""Style 04: aggressive tech. Pure black, neon green (or alarm red), Bebas Neue in huge stacked capitals. Every line
smashes in with a fast zoom, an RGB-split glitch and a camera shake; scenes change with a glitch cut (skew, slice bars,
flash). Optional slot-machine number counter. HUD corner brackets, scene counter and segmented progress bar.
Made for tech content and hard-sell. 1:1 1080x1080, silent, no footage.

Usage: python3 scripts/make_m04.py --content content.json [--out engine/m04.html]
Render from engine/: npx --yes hyperframes@0.9.56 render -c m04.html --start 0 --end <total> -o <out>.mp4
(total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines    1-6 lines (required), shown in CAPITALS; short lines (1-4 words) hit hardest
  seconds  scene length, 2-15 (optional; default from the amount of text)
  alert    true = red alarm scene (red accent, hazard stripes) instead of green (optional; default false)
  number   a big number that rolls into place above the lines, e.g. "RM3.87", "47%", "-30%", 1000000
           (optional; at most 12 characters; digits roll, other characters stay still)
  broll    an animated cutaway in black HUD tiles with neon-green outline icons; lines become a compact title:  optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
           (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required; not with "number")
A line is a string or an object:
  text             the words                                                         required
  color            white | green | red | yellow | cyan | orange | pink | grey | "#rrggbb"   default white
  highlight        a word/phrase inside text, drawn in black on a neon box          optional
  highlight_color  colour of that box                                               default green (red in alert scenes)
Example:
  {"scenes": [
    {"lines": ["BERHENTI", {"text": "BUANG MASA", "highlight": "MASA"}]},
    {"alert": true, "number": "-30%", "lines": ["PRODUKTIVITI", "JATUH"]},
    {"lines": ["GUNA AI", {"text": "SEKARANG", "color": "green"}]}
  ]}
Rules: any total length (no limit). Text size shrinks with length and line count; a too-long line wraps onto 2 rows, then is
cut with "…" (about 60 characters). Errors print one line: content error: <where>: <what to fix>.
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#ffffff', 'green': '#39ff6a', 'red': '#ff2a3d', 'yellow': '#f5ff3d', 'cyan': '#2ef2ff',
          'orange': '#ff8a1a', 'pink': '#ff3df0', 'grey': '#8a8f8c', 'gray': '#8a8f8c', 'black': '#000000'}
GREEN, RED = COLORS['green'], COLORS['red']
AUTO = {1: 290, 2: 230, 3: 180, 4: 145, 5: 120, 6: 104}
MIN_PX = 64
REGION_W, REGION_H = 900, 800
TOTAL_MIN, TOTAL_MAX = 0.5, 1e9   # no length limit
BR_H = 440                     # b-roll box height under the lines
# b-roll look: black HUD tiles with a neon-green edge, outline icons that glow, Bebas Neue, hard power4 smash-in
THEME = dict(font='"Bebas Neue",sans-serif', ink='#ffffff', accent=GREEN, accent2='#2ef2ff', warm='#ff8a1a', gold='#f5ff3d',
             ok=GREEN, card='#0b0b0b', card_line=GREEN, line='#2a2a2a', muted=GREEN, paper='#050805', paper_dot='#143a1c',
             paper_line='#1d5a2a', shadow='0 0 26px rgba(57,255,106,.28)', glow='rgba(57,255,106,.6)', radius=.04,
             stroke=1.2, icon_mode='outline', ease_in='power4.out', label_weight=400, year_weight=400, tracking='2px')


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #39ff6a")


def text_w(s):
    """Rough width of s in em for Bebas Neue (all capitals) with the 2px letter-spacing at large sizes."""
    w = 0.0
    for ch in s:
        if ch == ' ': w += .22
        elif ch in 'I1.,:;\'!|': w += .24
        elif ch in 'MW': w += .58
        elif ch in '()-"/': w += .3
        else: w += .43
    return w * 1.06 + .04


def split2(s):
    sp = [i for i, c in enumerate(s) if c == ' ']
    if not sp: return None
    i = min(sp, key=lambda k: abs(text_w(s[:k]) - text_w(s[k + 1:])))
    return [s[:i], s[i + 1:]]


def fit(text, width, mx, mn):
    """(rows, px): one row if it fits at >= mn, else two rows, else cut with … until two rows fit at mn."""
    px = min(mx, width / text_w(text))
    if px >= mn: return [text], int(px)
    t = text
    while True:
        rows = split2(t)
        if rows:
            px = min(mx, width / max(text_w(r) for r in rows))
            if px >= mn: return rows, int(px)
        elif width / text_w(t) >= mn:
            return [t], int(min(mx, width / text_w(t)))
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
        alert = sc.get('alert', False)
        if not isinstance(alert, bool): die(f'{w}: "alert" must be true or false')
        num = sc.get('number')
        if num is not None:
            if isinstance(num, bool): die(f'{w}: "number" must be text like "RM3.87" or a number')
            num = str(num).strip().upper()
            if not num or not re.search(r'\d', num) or len(num) > 12:
                die(f'{w}: "number" must contain a digit and be at most 12 characters, e.g. "RM3.87" or "47%"')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip():
                die(f'{lw}: must be a non-empty string or an object with "text"')
            hl = ln.get('highlight')
            items.append({'text': ' '.join(str(ln['text']).split()).upper(), 'color': color(ln.get('color'), lw),
                          'hl': ' '.join(str(hl).split()).upper() if hl else None,
                          'hlc': color(ln.get('highlight_color'), lw)})
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        if broll and num: die(f'{w}: use only one of "broll" or "number"')
        out.append({'lines': items, 'seconds': secs, 'alert': alert, 'number': num, 'broll': broll})
    return out


def rich(ln, accent):
    """HTML of each row; the highlight phrase becomes black text on a neon box (split over rows if wrapped)."""
    c = ln['color'] or '#ffffff'
    box = ln['hlc'] or accent
    lo = ln['text'].find(ln['hl']) if ln['hl'] else -1
    hi = lo + len(ln['hl']) if lo >= 0 else -1
    out, off = [], 0
    for r in ln['rows']:
        parts, cur, buf = [], None, ''
        for k, ch in enumerate(r):
            on = lo <= off + k < hi
            if on != cur and buf: parts.append((cur, buf)); buf = ''
            cur = on; buf += ch
        if buf: parts.append((cur, buf))
        out.append(''.join(f'<span class="hl" style="background:{box}">{html.escape(t)}</span>' if on
                           else f'<span style="color:{c}">{html.escape(t)}</span>' for on, t in parts))
        off += len(r) + 1
    return out


def plain(ln):
    return '<br>'.join(html.escape(r) for r in ln['rows'])


def plan(sc):
    lines = sc['lines']
    n = len(lines)
    auto = AUTO[n] if not sc['number'] else AUTO[min(6, n + 1)]
    if sc['broll']: auto = min(auto, 120)
    for ln in lines: ln['rows'], ln['px'] = fit(ln['text'], REGION_W, auto, MIN_PX)
    sc['npx'] = int(min(300, REGION_W / text_w(sc['number']))) if sc['number'] else 0

    def height():
        return sc['npx'] * .95 + sum(len(l['rows']) * l['px'] * .98 for l in lines) + 8 * (n - 1)
    h, rh = height(), REGION_H - (BR_H + 8 if sc['broll'] else 0)
    if h > rh:
        k = rh / h
        for ln in lines: ln['px'] = int(ln['px'] * k)
        sc['npx'] = int(sc['npx'] * k)
    t = 0.12 + (0.9 if sc['number'] else 0)
    for ln in lines:
        ln['at'] = t
        t += min(0.85, max(0.38, 0.045 * len(ln['text'])))
    chars = sum(len(l['text']) for l in lines)
    auto_d = max(3.0, lines[-1]['at'] + 1.8, 1.2 + chars / 13) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(15, auto_d), 1)
    if lines[-1]['at'] > d - 0.9:
        k = max(0.1, d - 0.9) / lines[-1]['at']
        for ln in lines: ln['at'] *= k
    sc['dur'] = d


def lcg(seed):
    s = [seed]

    def r():
        s[0] = (s[0] * 1103515245 + 12345) & 0x7fffffff
        return s[0] / 0x7fffffff
    return r


def odometer(num, px, sid):
    """Digits as vertical strips that roll into place; other characters stay still."""
    h, js_cols = '', []
    for ci, ch in enumerate(num):
        if ch.isdigit():
            turns = 2 + ci % 2
            strip = ''.join(f'<span>{k % 10}</span>' for k in range(turns * 10 + int(ch) + 1))
            h += f'<span class="dg" style="height:{px * .95:.0f}px"><span class="strip" id="d{sid}_{ci}">{strip}</span></span>'
            js_cols.append((ci, turns * 10 + int(ch)))
        else:
            h += f'<span class="st">{"&nbsp;" if ch == " " else html.escape(ch)}</span>'
    return h, js_cols


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if not TOTAL_MIN <= total <= TOTAL_MAX:
        die(f'total length is {total:.1f} s; add at least one scene')
    n = len(scenes)
    rnd = lcg(404)
    body = js = bcss = ''
    start = 0.0
    segs = ''.join(f'<i class="seg" id="sg{i}"></i>' for i in range(n)) if n <= 12 else ''
    for si, sc in enumerate(scenes):
        s, d = round(start, 2), sc['dur']
        acc = RED if sc['alert'] else GREEN
        inner = ''
        if sc['number']:
            oh, cols = odometer(sc['number'], sc['npx'], si)
            inner += f'<div class="num" id="nm{si}" style="font-size:{sc["npx"]}px;color:{acc};text-shadow:0 0 30px {acc}66">{oh}</div>'
        for li, ln in enumerate(sc['lines']):
            pl = plain(ln)
            inner += (f'<div class="lw" id="l{si}_{li}" style="font-size:{ln["px"]}px">'
                      f'<div class="gr" style="color:{RED if not sc["alert"] else COLORS["cyan"]}">{pl}</div>'
                      f'<div class="gc" style="color:{acc}">{pl}</div>'
                      f'<div class="ln">{"<br>".join(rich(ln, acc))}</div></div>')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, REGION_W, BR_H))
            inner += f'<div style="position:relative;width:{REGION_W}px;height:{BR_H}px;flex:none">{bh}</div>'
            js += bj
        hazard = '<i class="hz t"></i><i class="hz b"></i>' if sc['alert'] else ''
        body += (f'<div class="clip scene{" alert" if sc["alert"] else ""}" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'{hazard}<div class="col" id="cl{si}">{inner}</div>'
                 f'<div class="hud" style="color:{acc}">{si + 1:02d}<small>/{n:02d}</small></div>'
                 f'<div class="tag" style="color:{acc}">{"!! ALERT" if sc["alert"] else "SYS.ON"}</div></div>\n')
        # glitch cut in: skew + slide + slice bars + flash, then slow push-in
        js += (f'tl.fromTo("#cl{si}",{{skewX:{-24 if si % 2 else 24},x:{-60 if si % 2 else 60},scale:1.25}},{{skewX:0,x:0,scale:1,duration:.22,ease:"power4.out",immediateRender:false}},{s:.2f});'
               f'tl.fromTo("#cl{si}",{{scale:1}},{{scale:1.05,duration:{max(.3, d - .3):.2f},ease:"none",immediateRender:false}},{s + .25:.2f});'
               f'tl.fromTo("#flash",{{opacity:.55,backgroundColor:"{acc}"}},{{opacity:0,duration:.18,ease:"power2.out",immediateRender:false}},{s:.2f});\n')
        for b in range(3):
            y, hh = rnd() * 980, 14 + rnd() * 70
            js += (f'tl.set("#gb{b}",{{y:{y:.0f},height:{hh:.0f},backgroundColor:"{acc if b != 1 else "#ffffff"}",x:{(rnd() - .5) * 300:.0f},opacity:.85}},{s + .01 * b:.2f});'
                   f'tl.set("#gb{b}",{{opacity:0}},{s + .09 + .03 * b:.2f});')
        if segs:
            js += f'tl.set("#sg{si}",{{backgroundColor:"{acc}",opacity:1}},{s:.2f});'
        js += '\n'
        if sc['number']:
            js += f'tl.fromTo("#nm{si}",{{scale:1.5,opacity:0}},{{scale:1,opacity:1,duration:.2,ease:"power4.out",immediateRender:false}},{s + .1:.2f});'
            for ci, steps in cols:
                js += (f'tl.fromTo("#d{si}_{ci}",{{yPercent:0}},{{yPercent:{-100 * steps / (steps + 1):.4f},duration:.85,ease:"power3.out",immediateRender:false}},{s + .12 + .05 * ci:.2f});')
            js += '\n'
        for li, ln in enumerate(sc['lines']):
            at = s + ln['at']
            lid = f'#l{si}_{li}'
            js += (f'tl.fromTo("{lid}",{{scale:2.2,opacity:0}},{{scale:1,opacity:1,duration:.13,ease:"power4.out",immediateRender:false}},{at:.2f});'
                   f'tl.fromTo("#cam",{{x:{(rnd() - .5) * 40:.0f},y:{(rnd() - .5) * 30:.0f},rotation:{(rnd() - .5) * 2.4:.2f}}},{{x:0,y:0,rotation:0,duration:.3,ease:"elastic.out(1,.35)",immediateRender:false}},{at + .1:.2f});')
            # RGB split: three jitter steps, then snap shut
            for k in range(3):
                jx = (rnd() - .5) * 46
                js += (f'tl.set("{lid} .gr",{{x:{jx:.0f},y:{(rnd() - .5) * 10:.0f},opacity:.9}},{at + .06 + k * .05:.2f});'
                       f'tl.set("{lid} .gc",{{x:{-jx * .8:.0f},y:{(rnd() - .5) * 10:.0f},opacity:.9}},{at + .06 + k * .05:.2f});')
            js += f'tl.set("{lid} .gr, {lid} .gc",{{x:0,y:0,opacity:0}},{at + .23:.2f});\n'
        # a small aftershock glitch mid-scene keeps it nervous
        mid = s + max(sc['lines'][-1]['at'] + .5, d * .7)
        if mid < s + d - .2:
            jx = 10 + rnd() * 18
            js += (f'tl.set("#s{si} .gr",{{x:{jx:.0f},opacity:.8}},{mid:.2f});tl.set("#s{si} .gc",{{x:{-jx:.0f},opacity:.8}},{mid:.2f});'
                   f'tl.set("#s{si} .gr, #s{si} .gc",{{x:0,opacity:0}},{mid + .07:.2f});\n')
        start += d
    return total, f'''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#030303}}
#cam{{position:absolute;inset:0}}
.scene{{position:absolute;inset:0;background:#030303;display:flex;justify-content:center;align-items:center;overflow:hidden}}
.scene.alert{{background:radial-gradient(ellipse at 50% 50%,#2a0508 0%,#0a0203 70%)}}
.col{{width:{REGION_W}px;display:flex;flex-direction:column;align-items:center;gap:8px}}
.lw{{position:relative;font-family:"Bebas Neue",sans-serif;line-height:.98;text-align:center;white-space:nowrap;letter-spacing:2px}}
.lw .gr,.lw .gc{{position:absolute;left:0;top:0;width:100%;opacity:0;mix-blend-mode:screen}}
.lw .ln{{position:relative}}
.hl{{color:#000;padding:0 .12em;margin:0 .02em;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.num{{font-family:"Bebas Neue",sans-serif;line-height:.95;display:flex;align-items:flex-start;white-space:nowrap;letter-spacing:2px}}
.dg{{display:inline-block;overflow:hidden;line-height:.95;clip-path:inset(0)}} .strip{{display:flex;flex-direction:column}} .strip span{{display:block;line-height:.95;height:.95em;flex:0 0 .95em}}
.st{{display:inline-block;line-height:.95}}
.hz{{position:absolute;left:0;width:1080px;height:34px;background:repeating-linear-gradient(-45deg,#ff2a3d 0 26px,#000 26px 52px);opacity:.9}}
.hz.t{{top:0}} .hz.b{{bottom:0}}
.hud{{position:absolute;left:64px;top:62px;font-family:"Bebas Neue",sans-serif;font-size:54px;letter-spacing:3px;line-height:1}}
.hud small{{font-size:30px;opacity:.6;margin-left:4px}}
.tag{{position:absolute;right:64px;top:70px;font-family:"Bebas Neue",sans-serif;font-size:30px;letter-spacing:6px;opacity:.85}}
#frame i{{position:absolute;width:60px;height:60px;border-color:#39ff6a;border-style:solid;opacity:.9}}
#scan{{position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(255,255,255,.035) 0 2px,rgba(0,0,0,0) 2px 5px);pointer-events:none}}
#vig{{position:absolute;inset:0;box-shadow:inset 0 0 220px rgba(0,0,0,.9);pointer-events:none}}
.gb{{position:absolute;left:0;top:0;width:1080px;opacity:0;mix-blend-mode:difference}}
#segs{{position:absolute;left:64px;right:64px;bottom:60px;display:flex;gap:8px}}
.seg{{flex:1;height:8px;background:#2a2a2a;opacity:.8;transform:skewX(-20deg)}}
#flash{{position:absolute;inset:0;opacity:0}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="cam" class="clip" data-start="0" data-duration="{total}" data-track-index="0">{body}</div>
<div id="fx" class="clip" data-start="0" data-duration="{total}" data-track-index="4"><div id="scan"></div><div id="vig"></div>
<div id="frame"><i style="left:36px;top:36px;border-width:4px 0 0 4px"></i><i style="right:36px;top:36px;border-width:4px 4px 0 0"></i>
<i style="left:36px;bottom:36px;border-width:0 0 4px 4px"></i><i style="right:36px;bottom:36px;border-width:0 4px 4px 0"></i></div>
<div id="segs">{segs}</div><i class="gb" id="gb0"></i><i class="gb" id="gb1"></i><i class="gb" id="gb2"></i><div id="flash"></div></div>
</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 04 motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    scenes = parse(data)
    total, out = build(scenes)
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm04.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  scenes={len(scenes)}  total={total}')


if __name__ == '__main__':
    main()
