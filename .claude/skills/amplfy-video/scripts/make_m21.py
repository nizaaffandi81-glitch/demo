#!/usr/bin/env python3
"""Style 21: Top 5 countdown motion graphic (no footage, silent), 1:1 1080x1080. Made for "Top 5" lists.
Dark stage. Each ranked scene slams a giant Archivo Black number (5, 4, 3, 2, 1) in from the camera with a long
3D shadow and a flash, while its item slides in from the right on slabs: the first line is the item name on a
colour slab, the other lines describe it. Every rank has its own colour; number 1 gets gold rays. A row of rank
chips at the top tracks the countdown. Optional title cards (intro / outro) without a number.

Usage: python3 scripts/make_m21.py --content content.json [--out engine/m21.html]
Then from engine/: npx --yes hyperframes@0.9.56 render -c m21.html --start 0 --end <total> -o out.mp4 (total is printed).

content.json: {"scenes": [...]} or a bare list of scenes. Each scene:
  lines       1-6 short lines; on a ranked scene line 1 is the item name          required
              (shown in capitals), the rest describe it
  seconds     scene length, 2-15                                                  optional; default from text
  title_card  true = an intro/outro card with no number, e.g. the list title      optional, default false
  rank        the number to show, 1-99                                            optional; by default the ranked
              scenes count down to 1 in order (5 ranked scenes -> 5,4,3,2,1)
  broll       an animated cutaway in the rank colour, slab-hard shadows; on a ranked scene the number shrinks
              to the top left with the item beside it, on a title card the lines become a small title; optional
              First element ~0.35 s in, the rest land by ~72% of the scene.
              {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
               "link": "arrow" | "plus" | "none"}                                        default "none"
                 icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                        clock globe cart phone idea
              {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
              {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
               "ship": true}                       a small ship sails along the route   default true
A line is a string, or an object:
  text             the words                                                      required
  color            white | yellow | orange | red | green | blue | pink | grey | "#rrggbb"
                   default: white (line 1 sits on a slab in the rank colour; a colour here recolours the slab)
  highlight        a word/phrase inside text, drawn in highlight_color            optional
  highlight_color  colour for highlight                                           default: the rank colour
  at          (on a line) seconds from the scene start when this line slides in; (scene) num_at = when the giant number slams in.
              Use them to sync a voice-over: take each word's start from scripts/sync_words.py. Optional.
  free        INSTEAD of lines: you design the WHOLE scene (1080x1080) yourself: {"free": {"html","css","steps"}, "seconds": 2-15,
              "in": "slam"|"slide"|"wipe"}. Same fields/rules as a "custom" cutaway (scripts/broll_lib.py "CUSTOM CUTAWAYS" incl. repeat /
              yoyo / origin, blur, strokeDashoffset drawing). Use it after a ranked scene to show that item properly (diagram, size
              comparison, process, map). It takes the colour of the rank before it (rank chips and the TOP tag stay on top, keep the top
              left corner (TOP tag) and the top right (chips) clear, y < 110). Look to inherit: dark #121214 stage with a faint grid,
              Archivo Black, flat bright colours, solid slabs with a hard 10px black shadow (box-shadow:10px 10px 0 rgba(0,0,0,.5)), slabs
              sliding in from the right with a skew; vars var(--accent) rank colour, var(--ink) white, var(--font). Vary the composition
              of every free scene; real info + idle motion; text inside the frame.
Example:
  {"scenes": [
    {"lines": ["Top 5", "punca petrol naik"], "title_card": true},
    {"lines": ["Ringgit lemah", {"text": "import jadi mahal", "highlight": "mahal"}]},
    {"lines": ["Harga minyak dunia", "OPEC kurangkan keluaran"]}]}
Rules: any total length (no limit). Text size is computed from the measured width of every line so it stays in the frame;
below the minimum size a line is cut with "…". Malay by default; any Latin-script language works.
"""
import sys, json, html, re, argparse, os, math
from broll_lib import validate_broll, render_broll

COLORS = {'white': '#ffffff', 'yellow': '#ffd23a', 'orange': '#ff8a2a', 'red': '#ff4a3d', 'green': '#22d39a',
          'blue': '#3ea8ff', 'pink': '#ff5fa8', 'grey': '#a9a9b3', 'gray': '#a9a9b3', 'black': '#121214'}
FREE_IN = ('slam', 'slide', 'wipe')
RANK_COL = {1: '#ffd23a', 2: '#3ea8ff', 3: '#22d39a', 4: '#ff8a2a', 5: '#ff4a3d'}
EXTRA_COL = ['#ff5fa8', '#a77bff', '#22c7d3', '#c6e83a', '#ff8a2a']

_C = ''.join(chr(i) for i in range(32, 127))
_T = {'archivo': '33 33 50 66 67 100 89 28 39 39 56 66 33 33 33 28 67 67 67 67 67 67 67 67 67 67 33 33 66 66 66 61 74 78 78 78 78 72 67 83 83 39 67 83 67 94 83 83 72 83 78 72 72 83 78 100 78 78 72 39 28 39 66 50 33 67 67 67 67 67 39 67 67 33 33 67 33 100 67 67 67 67 44 61 44 67 61 94 67 61 56 39 28 39 66'}
W = {k: dict(zip(_C, map(int, v.split()))) for k, v in _T.items()}


# b-roll look (scripts/broll_lib.py): Archivo Black, dark chips, hard slab shadows, a slam ease; accent = the rank colour
THEME = dict(font='"Archivo Black",sans-serif', ink='#ffffff', accent='#ffd23a', accent2='#3ea8ff', warm='#ff8a2a', gold='#ffd23a',
             ok='#22d39a', card='#1d1d22', card_line='#2a2a30', line='#2a2a30', muted='#6b6b75', paper='#16161a', paper_dot='#2a2a30',
             paper_line='#2a2a30', wave='#34343c', shadow='10px 10px 0 rgba(0,0,0,.5)', drop='drop-shadow(6px 6px 0 rgba(0,0,0,.5))',
             radius=.08, stroke=1.2, ease_in='power4.out', label_weight=400, year_weight=400, tracking='-.01em',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def width(text, px):
    return sum(W['archivo'].get(c, 70) for c in text) * px / 100 * 1.03


def fit(text, maxw, best, minimum):
    px = min(best, int(maxw / max(width(text, 1), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and width(text + '…', minimum) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', v): return v
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k != 'gray')} or a hex like #ffd23a")


def shade(hexc, f):
    h = hexc.lstrip('#')
    if len(h) == 3: h = ''.join(c * 2 for c in h)
    return '#' + ''.join(f'{int(int(h[i:i + 2], 16) * f):02x}' for i in (0, 2, 4))


def ink(hexc):
    h = hexc.lstrip('#')
    if len(h) == 3: h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return '#121214' if (0.299 * r + 0.587 * g + 0.114 * b) > 140 else '#ffffff'


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
    if not isinstance(scenes, list) or not scenes: die('content must be a list of scenes (or {"scenes": [...]}) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        if sc.get('free') is not None:
            secs = sc.get('seconds', 6)
            if isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15: die(f'{w}: "seconds" must be a number from 2 to 15')
            tin = sc.get('in', 'slam')
            if tin not in FREE_IN: die(f'{w}: "in" must be one of {", ".join(FREE_IN)}')
            out.append({'free': validate_broll({**sc['free'], 'type': 'custom'}, f'{w} "free"'), 'seconds': secs, 'lines': [], 'title': False, 'rank': None, 'broll': None, 'tin': tin})
            continue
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
            at = ln.get('at')
            if at is not None and (isinstance(at, bool) or not isinstance(at, (int, float)) or at < 0): die(f'{lw}: "at" must be a number of seconds from the scene start')
            items.append({'at': at, 'text': ' '.join(str(ln['text']).split()), 'color': color(ln.get('color'), lw),
                          'hl': ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None,
                          'hlc': color(ln.get('highlight_color'), lw)})
        tc = sc.get('title_card', False)
        if not isinstance(tc, bool): die(f'{w}: "title_card" must be true or false')
        rank = sc.get('rank')
        if rank is not None:
            if tc: die(f'{w}: a title card has no "rank"; remove one of them')
            if isinstance(rank, bool) or not isinstance(rank, int) or not 1 <= rank <= 99: die(f'{w}: "rank" must be a whole number from 1 to 99')
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        na = sc.get('num_at')
        if na is not None and (isinstance(na, bool) or not isinstance(na, (int, float)) or na < 0): die(f'{w}: "num_at" must be a number of seconds from the scene start')
        out.append({'lines': items, 'seconds': secs, 'title': tc, 'rank': rank, 'broll': broll, 'num_at': na})
    ranked = [sc for sc in out if not sc['title'] and not sc.get('free')]
    if not ranked: die('at least one scene must be a ranked item (not a title card)')
    for k, sc in enumerate(ranked):
        if sc['rank'] is None: sc['rank'] = len(ranked) - k
    return out


def text_html(t, l, base_col, hl_col):
    hl = l['hl']
    k = t.lower().find(hl.lower()) if hl else -1
    if k < 0: return html.escape(t)
    return (html.escape(t[:k]) + f'<span style="color:{l["hlc"] or hl_col}">' + html.escape(t[k:k + len(hl)]) + '</span>'
            + html.escape(t[k + len(hl):]))


LA = lambda l, d: l['at'] if l['at'] is not None else d
NA = lambda sc: sc['num_at'] if sc['num_at'] is not None else .05


def build(scenes):
    N = len(scenes)
    ranks = sorted({sc['rank'] for sc in scenes if not sc['title'] and not sc.get('free')}, reverse=True)
    top = max(ranks)
    last = None
    for sc in scenes:
        if sc.get('free'):
            sc['dur'] = sc['seconds']; sc['frank'] = last
            sc['acc'] = RANK_COL.get(last) or EXTRA_COL[(last or 0) % len(EXTRA_COL)] if last else '#ffd23a'
            continue
        if not sc['title']: last = sc['rank']
        chars = sum(len(l['text']) for l in sc['lines'])
        sc['dur'] = sc['seconds'] or round(min(12.0, max(3.5, 2.0 + chars / 13 + (2.4 if sc['broll'] else 0))), 1)
        r = sc['rank']
        sc['acc'] = RANK_COL.get(r) or EXTRA_COL[(r or 0) % len(EXTRA_COL)] if r else '#ffd23a'
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    show_chips = len(ranks) <= 10
    chips_html = ''
    if show_chips:
        x = 1030 - len(ranks) * 70
        for r in ranks:
            chips_html += f'<div class="chip" id="c{r}" style="left:{x}px">{r}</div>'
            x += 70

    body, js, start, bcss = '', '', 0.0, ''
    for si, sc in enumerate(scenes):
        s, d, p, acc = round(start, 2), sc['dur'], f's{si}', sc['acc']
        if sc.get('free'):   # whole scene designed by the video's Opus on a 1080x1080 canvas; only the look (dark stage, Archivo Black, rank colour, hard slabs) is inherited
            fh, fc, fjs = render_broll(sc['free'], si, s, d, {**THEME, 'accent': acc}, (0, 0, 1080, 1080), (1080, 1080))
            bcss = bcss or fc
            body += f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">{fh}<div class="flash" id="{p}f"></div></div>\n'
            js += fjs
            if sc['tin'] == 'slide': js += f'tl.fromTo("#{p}",{{x:1100,skewX:-18,opacity:1}},{{x:0,skewX:0,opacity:1,duration:.55,ease:"power4.out",immediateRender:false}},{s:.2f});\n'
            elif sc['tin'] == 'wipe': js += f'tl.fromTo("#{p}",{{opacity:1,clipPath:"inset(0% 100% 0% 0%)"}},{{opacity:1,clipPath:"inset(0% 0% 0% 0%)",duration:.6,ease:"power3.inOut",immediateRender:false}},{s:.2f});\n'
            else:
                js += f'tl.fromTo("#{p}",{{scale:1.5,opacity:0}},{{scale:1,opacity:1,duration:.4,ease:"power4.out",immediateRender:false}},{s:.2f});\n'
                js += f'tl.fromTo("#{p}f",{{opacity:.6}},{{opacity:0,duration:.35,ease:"power2.out",immediateRender:false}},{s + .05:.2f});\n'
            if show_chips and sc['frank']:
                js += f'tl.to("#c{sc["frank"]}",{{backgroundColor:"{acc}",color:"{ink(acc)}",scale:1.18,duration:.3,ease:"back.out(3)"}},{s + .3:.2f});\n'
                js += f'tl.to("#c{sc["frank"]}",{{scale:1,backgroundColor:"#2a2a30",color:"#6b6b75",duration:.25}},{s + d - .1:.2f});\n'
            if si < N - 1: js += f'tl.to("#{p}",{{opacity:0,scale:.96,duration:.25,ease:"power2.in"}},{s + d - .28:.2f});\n'
            start += d
            continue
        lines, n = sc['lines'], len(sc['lines'])
        bh = ''
        if sc['broll']:     # cutaway fills the lower part; title / number + item sit above it
            bh, bcss, bjs = render_broll(sc['broll'], si, s, d, {**THEME, 'accent': acc}, (90, 440, 900, 590))
            js += bjs
            if si < N - 1: js += f'tl.to("#br{si}_",{{x:-1100,duration:.32,ease:"power2.in"}},{s + d - .34:.2f});\n'
        BS = lambda st: f' style="{st}"' if bh else ''
        k = min(1.0, (d - .8) / (1.0 + .22 * n + .9))
        if sc['title']:
            # centred card: line 1 on a slab, rest white; giant faint TOP number behind
            auto = ({1: 96, 2: 80, 3: 64, 4: 54, 5: 46, 6: 40} if bh else {1: 150, 2: 120, 3: 100, 4: 84, 5: 72, 6: 62})[n]
            head = lines[0]['text'].upper()
            hp = fit(head, 840, auto, 40)[1]
            rest = min([fit(l['text'], 900, int(auto * .7), 32 if not bh else 24)[1] for l in lines[1:]] or [0])
            if n > 1:
                scale = min(1.0, (240 if bh else 700) / (hp * 1.45 + (n - 1) * rest * 1.3 + 30))
                hp, rest = int(hp * scale), max(24 if bh else 32, int(rest * scale))
            else: hp = min(hp, 300)
            ht = fit(head, 840, hp, hp)[0]
            slab_c = lines[0]['color'] or acc
            rows = (f'<div class="tslab" id="{p}t0" style="font-size:{hp}px;background:{slab_c};color:{ink(slab_c)}">'
                    f'{text_html(ht, lines[0], ink(slab_c), "#ffffff" if ink(slab_c) == "#121214" else "#121214")}</div>')
            for j, l in enumerate(lines[1:], 1):
                t = fit(l['text'], 900, rest, rest)[0]
                rows += f'<div class="tline" id="{p}t{j}" style="font-size:{rest}px;color:{l["color"] or "#ffffff"}">{text_html(t, l, "", acc)}</div>'
            body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                     f'<div class="ghost" id="{p}g">{top}</div><div class="tblk" id="{p}b"{BS("top:130px;height:290px")}>{rows}</div>{bh}</div>\n')
            js += f'tl.fromTo("#{p}g",{{scale:1.6,opacity:0}},{{scale:1,opacity:1,duration:{1.0 * k:.2f},ease:"power3.out",immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{p}g",{{rotate:-4}},{{rotate:4,duration:{d:.2f},ease:"none",immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{p}t0",{{scaleX:0,opacity:0}},{{scaleX:1,opacity:1,duration:{.45 * k:.2f},ease:"power4.out",immediateRender:false}},{s + LA(lines[0], .25 * k):.2f});\n'
            for j in range(1, n):
                js += f'tl.fromTo("#{p}t{j}",{{y:60,opacity:0}},{{y:0,opacity:1,duration:{.45 * k:.2f},ease:"power3.out",immediateRender:false}},{s + LA(lines[j], (.5 + .18 * j) * k):.2f});\n'
            if si < N - 1:
                js += f'tl.to("#{p}b",{{scale:1.5,opacity:0,duration:.3,ease:"power2.in"}},{s + d - .32:.2f});\n'
                js += f'tl.to("#{p}g",{{opacity:0,duration:.3}},{s + d - .32:.2f});\n'
        else:
            r = sc['rank']
            digits = str(r)
            npx = (300 if len(digits) == 1 else 210) if bh else 600 if len(digits) == 1 else 420
            steps = ','.join(f'{q}px {q}px 0 {shade(acc, .42)}' for q in range(1, 17))
            rays = ''
            if r == 1:
                rays = (f'<div class="rays" id="{p}y">' + ''.join(f'<i style="transform:rotate({a}deg)"></i>' for a in range(0, 360, 20)) + '</div>')
            # item panel: line 1 = name on a slab, the rest describe it
            name = lines[0]['text'].upper()
            NW, DW = (660, 680) if bh else (880, 920)      # with b-roll the item sits right of a smaller number
            npx1 = fit(name, NW, (72 if n > 1 else 88) if bh else 104 if n > 1 else 120, 30 if bh else 40)[1]
            dpx = min([fit(l['text'], DW, 44 if bh else 56, 24 if bh else 30)[1] for l in lines[1:]] or [0])
            if n > 1:
                scale = min(1.0, (280 if bh else 400) / (npx1 * 1.4 + (n - 1) * dpx * 1.28 + 10))
                npx1, dpx = max(30 if bh else 40, int(npx1 * scale)), max(24 if bh else 30, int(dpx * scale))
            nt = fit(name, NW, npx1, npx1)[0]
            slab_c = lines[0]['color'] or acc
            rows = (f'<div class="slab" id="{p}t0" style="font-size:{npx1}px;background:{slab_c};color:{ink(slab_c)}">'
                    f'{text_html(nt, lines[0], "", "#ffffff" if ink(slab_c) == "#121214" else "#121214")}</div>')
            for j, l in enumerate(lines[1:], 1):
                t = fit(l['text'], DW, dpx, dpx)[0]
                rows += f'<div class="desc" id="{p}t{j}" style="font-size:{dpx}px;color:{l["color"] or "#ffffff"}">{text_html(t, l, "", acc)}</div>'
            if bh: rays = rays.replace('class="rays"', 'class="rays" style="left:190px;top:270px"')
            body += (f'<div class="clip scene" id="{p}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                     f'<div class="band" id="{p}k" style="background:repeating-linear-gradient(90deg,{acc} 0 18px,rgba(0,0,0,0) 18px 46px)'
                     + (';left:330px;top:120px;width:710px;height:290px' if bh else '') + '"></div>'
                     f'{rays}<div class="ring" id="{p}r" style="border-color:{acc}' + (';left:30px;top:100px;width:320px;height:320px' if bh else '') + '"></div>'
                     f'<div class="num" id="{p}n" style="font-size:{npx}px;color:{acc};text-shadow:{steps},24px 30px 40px rgba(0,0,0,.6)'
                     + (';left:40px;width:300px;top:110px;height:300px' if bh else '') + f'">{digits}</div>'
                     f'<div class="flash" id="{p}f"></div><div class="panel" id="{p}b"{BS("left:350px;width:690px;top:120px;height:290px")}>{rows}</div>{bh}</div>\n')
            js += f'tl.fromTo("#{p}n",{{scale:3.4,opacity:0,rotate:-12}},{{scale:1,opacity:1,rotate:0,duration:{.55 * k:.2f},ease:"power4.out",immediateRender:false}},{s + NA(sc):.2f});\n'
            js += f'tl.fromTo("#{p}n",{{y:0}},{{y:-14,duration:1.2,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(d / 1.2))},immediateRender:false}},{s + .6:.2f});\n'
            js += f'tl.fromTo("#{p}f",{{opacity:.6}},{{opacity:0,duration:.35,ease:"power2.out",immediateRender:false}},{s + .1 + .3 * k:.2f});\n'
            js += f'tl.fromTo("#{p}k",{{x:-900}},{{x:0,duration:{.6 * k:.2f},ease:"power3.out",immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{p}k",{{backgroundPosition:"0px 0px"}},{{backgroundPosition:"{int(d * 40)}px 0px",duration:{d:.2f},ease:"none",immediateRender:false}},{s:.2f});\n'
            js += f'tl.fromTo("#{p}r",{{scale:0,rotate:0}},{{scale:1,rotate:{int(d * 30)},duration:{d:.2f},ease:"power1.out",immediateRender:false}},{s:.2f});\n'
            if rays:
                js += f'tl.fromTo("#{p}y",{{scale:0,rotate:0,opacity:0}},{{scale:1,rotate:{int(d * 18)},opacity:1,duration:{d:.2f},ease:"power2.out",immediateRender:false}},{s:.2f});\n'
            t = s + .45 * k
            for j in range(n):
                if lines[j]['at'] is not None: t = s + lines[j]['at']
                js += f'tl.fromTo("#{p}t{j}",{{x:1100,skewX:-18}},{{x:0,skewX:0,duration:{.5 * k:.2f},ease:"power4.out",immediateRender:false}},{t:.2f});\n'
                t += (.22 if j else .3) * k
            if show_chips:
                js += f'tl.to("#c{r}",{{backgroundColor:"{acc}",color:"{ink(acc)}",scale:1.18,duration:.3,ease:"back.out(3)"}},{s + .3:.2f});\n'
                js += f'tl.to("#c{r}",{{scale:1,backgroundColor:"#2a2a30",color:"#6b6b75",duration:.25}},{s + d - .1:.2f});\n'
            if si < N - 1:
                js += f'tl.to("#{p}n",{{scale:4,opacity:0,duration:.32,ease:"power2.in"}},{s + d - .34:.2f});\n'
                js += f'tl.to("#{p}b",{{x:-1100,duration:.32,ease:"power2.in"}},{s + d - .34:.2f});\n'
                js += f'tl.to("#{p}k",{{x:900,opacity:0,duration:.32,ease:"power2.in"}},{s + d - .34:.2f});\n'
        start += d

    sets = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("#s[^"]+"),(\{[^{}]*\})', js))
    js = sets + '\n' + js
    if show_chips: js += 'tl.fromTo(".chip",{y:-120},{y:0,duration:.5,stagger:.06,ease:"back.out(2)",immediateRender:false},0.1);\n'
    return total, PAGE.format(total=total, body=body, js=js, chips=chips_html, toptag=f'TOP {top}', bcss=bcss)


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden;background:#121214}}
#bg{{position:absolute;inset:0;background:linear-gradient(160deg,#1d1d22 0%,#121214 55%,#0b0b0d 100%)}}
#grid{{position:absolute;inset:0;opacity:.06;background:repeating-linear-gradient(0deg,#fff 0 1px,rgba(0,0,0,0) 1px 90px),repeating-linear-gradient(90deg,#fff 0 1px,rgba(0,0,0,0) 1px 90px)}}
#tag{{position:absolute;left:50px;top:44px;padding:8px 18px 6px;border:4px solid #fff;font-family:"Archivo Black",sans-serif;font-size:30px;color:#fff;letter-spacing:.04em}}
.chip{{position:absolute;top:40px;width:58px;height:58px;border-radius:8px;background:#2a2a30;color:#6b6b75;font-family:"Archivo Black",sans-serif;font-size:32px;display:flex;align-items:center;justify-content:center}}
.scene{{position:absolute;inset:0}}
.band{{position:absolute;left:190px;top:150px;width:700px;height:400px;opacity:.16;transform-origin:0 50%}}
.ring{{position:absolute;left:320px;top:110px;width:440px;height:440px;border-radius:50%;border:5px dashed;opacity:.5}}
.rays{{position:absolute;left:540px;top:330px;width:0;height:0}}
.rays i{{position:absolute;left:-14px;top:-700px;width:28px;height:700px;transform-origin:14px 700px;background:linear-gradient(0deg,rgba(255,210,58,.0),rgba(255,210,58,.28) 60%,rgba(255,210,58,0))}}
.num{{position:absolute;left:0;width:1080px;top:70px;height:560px;text-align:center;font-family:"Archivo Black",sans-serif;line-height:1;letter-spacing:-.04em;
  display:flex;align-items:center;justify-content:center;-webkit-text-stroke:6px #121214;paint-order:stroke fill}}
.flash{{position:absolute;inset:0;background:#fff;opacity:0}}
.panel{{position:absolute;left:50px;width:980px;top:640px;height:400px;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:10px}}
.slab{{font-family:"Archivo Black",sans-serif;line-height:1.12;padding:.08em .3em .04em;white-space:nowrap;transform-origin:0 50%;box-shadow:10px 10px 0 rgba(0,0,0,.5)}}
.desc{{font-family:"Archivo Black",sans-serif;line-height:1.2;white-space:nowrap;padding-left:.15em}}
.ghost{{position:absolute;left:0;top:90px;width:1080px;height:900px;text-align:center;font-family:"Archivo Black",sans-serif;font-size:820px;line-height:900px;color:rgba(0,0,0,0);-webkit-text-stroke:4px rgba(255,255,255,.12)}}
.tblk{{position:absolute;left:0;width:1080px;top:160px;height:820px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;text-align:center}}
.tslab{{font-family:"Archivo Black",sans-serif;line-height:1.1;padding:.06em .28em .02em;white-space:nowrap;box-shadow:12px 12px 0 rgba(0,0,0,.5)}}
.tline{{font-family:"Archivo Black",sans-serif;line-height:1.2;white-space:nowrap}}
{bcss}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1080">
<div id="stage" class="clip" data-start="0" data-duration="{total}" data-track-index="0">
<div id="bg"></div><div id="grid"></div>
{body}<div id="tag">{toptag}</div>{chips}</div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 21 Top 5 countdown motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm21.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{path}  total={total}')


if __name__ == '__main__':
    main()
