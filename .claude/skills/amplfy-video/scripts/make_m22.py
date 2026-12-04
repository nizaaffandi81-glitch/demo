#!/usr/bin/env python3
"""Style 22: Chat Bubble Story. Silent 1:1 (1080x1080) motion graphic, no footage.
Look: a generic, unbranded chat app filling the frame. White header with an initials avatar, contact name and a
status line; soft grey-blue wallpaper of faint generated shapes; "them" bubbles white on the left, "me" bubbles
an indigo-violet gradient on the right, small time stamps and read ticks; a message bar with a send button.
Motion: the whole video is ONE continuous conversation. Before a "them" message a typing bubble with three
bouncing dots appears and the header says "sedang menaip..."; a "me" message is first typed into the message bar,
the send button pulses and the bubble pops up. Bubbles pop one by one and the thread scrolls up like a real chat.
Use for: customer stories, Q&A explainers, "a friend asks me..." stories.

Usage: python3 scripts/make_m22.py --content content.json [--out engine/m22.html]
Then: python3 scripts/make_offline.py engine/m22.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m22.html --start 0 --end <total> -o ../results/motion/22_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"title": "Aina", "scenes": [ scene, ... ]} or a bare list of scenes.
  title    contact name shown in the header (top level)          optional; default "Rakan"
Each scene:
  lines    1-6 messages; each line is ONE chat bubble. A line is a string, or an object:     required
             text             the message (long text wraps inside the bubble)             required
             from             "them" (left, white) or "me" (right, gradient)              optional (see below)
             color            bubble colour: indigo | violet | blue | green | red | orange | yellow | pink | grey |
                              white | black | "#rrggbb"; text turns dark or white to stay readable
                              default white for "them", indigo-violet gradient for "me"
             highlight        a word/phrase inside text marked with a highlighter           optional
             highlight_color  marker colour                                                 default yellow
  from     who sends the lines of this scene: "them" or "me"      optional; default: the FIRST line of each scene
                              is "them" (the question), the other lines are "me" (the answer). A line's own
                              "from" always wins.
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  label    small centred chip before the scene's messages, like a date divider, e.g. "Punca 1"   optional
  broll    an animated cutaway shared in the chat as a big white card at the start of the scene; the scene's
           bubbles get smaller text so card and messages fit. First element ~0.35 s after the card pops in,
           the rest land by ~72% of the scene.                                                       optional
           {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...],  2-4 items, label required
            "link": "arrow" | "plus" | "none"}                                        default "none"
              icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check
                     clock globe cart phone idea
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}  2-5 points, year optional
           {"type": "route", "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5, year optional
            "ship": true}                       a small ship sails along the route   default true
  free     INSTEAD of lines/broll: an infographic "shared" in the chat that opens over the thread (the header and the message bar
           stay, so it still looks like the chat app): {"free": {"html","css","steps"}, "seconds": 2-15, "in": "rise"|"iris"|"zoom"|"wipe"}.
           You design the whole 1080x806 canvas yourself. Same fields/rules as a "custom" cutaway (scripts/broll_lib.py "CUSTOM CUTAWAYS":
           ids, scoped css, steps incl. repeat/yoyo/origin, blur, strokeDashoffset line drawing). Look to inherit: Inter, white rounded
           cards with a soft shadow, grey-blue #e7eaf2 ground, indigo-violet gradient (#5b5bf7 to #8a3ff0) for accents, orange #ff8a5b,
           pink #ff4f7b, green #22c55e, gold #ffd43b; vars var(--ink) var(--accent) var(--accent2) var(--warm) var(--gold) var(--ok)
           var(--card) var(--muted) var(--shadow) var(--font). Alternate chat scenes and free scenes; vary the composition of every free
           scene (diagram, versus, process, chart); put real info and idle motion in it; text >= 28px and inside the frame.
Example:
  {"title":"Aina","scenes":[
    {"label":"Hari ni","lines":["Weh, kenapa petrol naik lagi?","Sebab minyak dunia mahal."]},
    {"lines":[{"text":"Serius?","from":"them"},{"text":"Ringgit pun lemah.","highlight":"lemah"}]}]}
Rules: total length (sum of scenes) has no limit. Bubble text size shrinks with length and wraps up to 6 rows;
anything longer is cut with "…" (about 170 characters per bubble at most). Short, chatty lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Inter advance widths at 100px (measured in Chromium), used to wrap and fit text exactly
W5 = json.loads(r'''{" ":26.6,"!":30.4,"\"":49.4,"#":63.8,"$":64.6,"%":99.3,"&":65.3,"'":31.3,"(":36.9,")":36.9,"*":52,"+":66.7,",":30.3,"-":46.3,".":30.3,"/":37,"0":64.5,"1":41.5,"2":61.6,"3":62.7,"4":65.6,"5":60.3,"6":63,"7":57.1,"8":62.9,"9":63,":":30.3,";":31.5,"<":66.7,"=":66.7,">":66.7,"?":52.7,"@":98.3,"A":70.9,"B":65.7,"C":73.4,"D":72.2,"E":60.3,"F":58.9,"G":74.8,"H":74.4,"I":27.3,"J":57.5,"K":68.8,"L":56.5,"M":91.3,"N":75.6,"O":76.7,"P":64.2,"Q":76.9,"R":64.8,"S":64.6,"T":65.3,"U":74,"V":70.9,"W":100.3,"X":70.1,"Y":69.6,"Z":64.1,"[":36.9,"\\":37,"]":36.9,"^":47.6,"_":46.3,"`":33.7,"a":56.8,"b":61.8,"c":57.7,"d":61.8,"e":58.7,"f":37.9,"g":61.9,"h":60.2,"i":25.2,"j":25.2,"k":55.9,"l":25.2,"m":88.8,"n":60.1,"o":60.4,"p":61.8,"q":61.8,"r":38.7,"s":53.9,"t":34,"u":60.2,"v":57.5,"w":82.9,"x":55.7,"y":57.5,"z":55.9,"{":44.1,"|":34.6,"}":44.1,"~":66.7,"…":91,"é":58.7,"è":58.7,"à":56.8,"â":56.8,"ê":58.7,"î":25.2,"ô":60.4,"û":60.2,"ç":57.7,"ñ":60.1,"ü":60.2,"ö":60.4,"ä":56.8,"É":60.3,"È":60.3,"À":70.9,"’":27.7,"‘":27.7,"“":47.4,"”":47.1,"–":50,"—":100,"•":53.3}''')
W7 = json.loads(r'''{" ":23.7,"!":33.8,"\"":55.2,"#":64.9,"$":65.5,"%":101.5,"&":67.2,"'":33.9,"(":37.7,")":37.7,"*":55.9,"+":67.9,",":33.4,"-":46.8,".":33.4,"/":38.8,"0":67.4,"1":43.1,"2":63,"3":64.5,"4":67.6,"5":62.2,"6":65,"7":58.1,"8":65.1,"9":65,":":33.4,";":34.3,"<":67.9,"=":67.9,">":67.9,"?":55.9,"@":101.6,"A":74.7,"B":66.2,"C":74,"D":72.2,"E":60.7,"F":58.7,"G":75.1,"H":74.7,"I":28.1,"J":58.4,"K":71.9,"L":56.5,"M":93.2,"N":76.2,"O":77,"P":64.8,"Q":77.7,"R":65.7,"S":65.5,"T":66.8,"U":73.2,"V":74.7,"W":103.8,"X":73.8,"Y":73.1,"Z":66.4,"[":37.7,"\\":38.8,"]":37.7,"^":48.7,"_":47.6,"`":36.5,"a":58.1,"b":63,"c":58.8,"d":63,"e":59.6,"f":39.8,"g":63.2,"h":62.3,"i":27.1,"j":27.1,"k":58,"l":27.1,"m":91.2,"n":62.2,"o":61.3,"p":63,"q":63,"r":40.7,"s":56,"t":36.6,"u":62.3,"v":60,"w":85,"x":58,"y":60.2,"z":57.3,"{":46.9,"|":37.2,"}":46.9,"~":67.9,"…":100.2,"é":59.6,"è":59.6,"à":58.1,"â":58.1,"ê":59.6,"î":27.1,"ô":61.3,"û":62.3,"ç":58.8,"ñ":62.2,"ü":62.3,"ö":61.3,"ä":58.1,"É":60.7,"È":60.7,"À":74.7,"’":31.1,"‘":31.1,"“":54,"”":53.2,"–":50,"—":100,"•":47.4}''')
COLORS = {'indigo': '#4f46e5', 'violet': '#7c3aed', 'purple': '#7c3aed', 'blue': '#2563eb', 'green': '#16a34a',
          'red': '#dc2626', 'orange': '#ea580c', 'yellow': '#facc15', 'pink': '#db2777', 'grey': '#9ca3af',
          'gray': '#9ca3af', 'white': '#ffffff', 'black': '#111827'}
ME_BG = 'linear-gradient(135deg,#5b5bf7 0%,#8a3ff0 100%)'
INK = '#1b1d29'
VIEW_TOP, VIEW_H = 150, 806       # message viewport (between header and message bar)
TEXT_MAX = 720                    # max text width inside a bubble
PADX, PADT, PADB = 30, 20, 14
SIZES = [(60, 1), (52, 2), (47, 3), (42, 4), (38, 5), (34, 6)]  # (px, max wrapped rows at that size)
BR_SIZES = [(40, 1), (36, 2), (32, 3), (30, 4), (28, 5), (26, 6)]  # smaller bubbles in a scene with a b-roll card
FREE_IN = ('rise', 'iris', 'zoom', 'wipe')
CARD_W, CARD_H = 900, 540         # b-roll card in the thread
BCARD = ('.bcard{position:absolute;left:40px;opacity:0;background:#fff;border-radius:34px;border-bottom-left-radius:10px;'
         'box-shadow:0 3px 10px rgba(30,35,70,.10);transform-origin:0% 100%}\n')
# b-roll look (scripts/broll_lib.py): Inter, soft grey tiles inside a white chat card, violet accent, bubble pop
THEME = dict(font='"Inter",sans-serif', ink=INK, accent='#6d4af2', accent2='#5b5bf7', warm='#ff8a5b', gold='#ffd43b', ok='#22c55e',
             card='#f4f5fa', card_line='#e1e5ee', line='#e1e5ee', muted='#9aa1b5', paper='#eef0f7', paper_dot='#d9ddea',
             paper_line='#e1e5ee', wave='#cfd5e3', shadow='0 3px 10px rgba(30,35,70,.10)', drop='drop-shadow(0 4px 6px rgba(30,35,70,.18))',
             radius=.24, ease_in='back.out(1.6)', label_weight=700, year_weight=700, tracking='0',
             measure=lambda t, px, wt: wd(t, px, wt >= 700))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'purple'))} or a hex like #4f46e5")


def dark(hexc):
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.6


def wd(text, px, bold=False):
    t = W7 if bold else W5
    return sum(t.get(c, 70) for c in text) * px / 100 * 1.02


def short(v, n, where, name):
    if v is None: return ''
    if not isinstance(v, (str, int, float)) or isinstance(v, bool): die(f'{where}: "{name}" must be short text')
    v = ' '.join(str(v).split())
    return v if len(v) <= n else v[:n - 1].rstrip() + '…'


def sender(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in ('them', 'me'): return v
    die(f'{where}: "from" must be "them" or "me"')


def parse(data):
    title = 'Rakan'
    if isinstance(data, dict):
        title = short(data.get('title'), 24, 'title', 'title') or 'Rakan'
        scenes = data.get('scenes')
    else:
        scenes = data
    if not isinstance(scenes, list) or not scenes: die('content must be {"scenes": [...]} (or a list of scenes) with at least one scene')
    out = []
    for i, sc in enumerate(scenes, 1):
        w = f'scene {i}'
        if not isinstance(sc, dict): die(f'{w}: must be an object with "lines"')
        if sc.get('free') is not None:
            secs = sc.get('seconds', 6)
            if isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15: die(f'{w}: "seconds" must be a number from 2 to 15')
            tin = sc.get('in', 'rise')
            if tin not in FREE_IN: die(f'{w}: "in" must be one of {", ".join(FREE_IN)}')
            out.append({'free': validate_broll({**sc['free'], 'type': 'custom'}, f'{w} "free"'), 'seconds': secs, 'lines': [], 'label': None, 'broll': None, 'tin': tin})
            continue
        lines = sc.get('lines')
        if isinstance(lines, str): lines = [lines]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 6: die(f'{w}: "lines" must be a list of 1-6 short messages')
        secs = sc.get('seconds')
        if secs is not None and (isinstance(secs, bool) or not isinstance(secs, (int, float)) or not 2 <= secs <= 15):
            die(f'{w}: "seconds" must be a number from 2 to 15')
        sfrom = sender(sc.get('from'), w)
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            who = sender(ln.get('from'), lw) or sfrom or ('them' if j == 1 else 'me')
            items.append({'text': text, 'from': who, 'bg': color(ln.get('color'), lw), 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or '#ffd43b'})
        label = short(sc.get('label'), 30, w, 'label')
        while label and wd(label, 24, True) > 600: label = label[:-2].rstrip() + '…'
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'label': label, 'broll': broll})
    return title, out


def words_of(m):
    """Split text into words, each flagged True if it overlaps the highlight."""
    t = m['text']
    a = b = -1
    if m['hl']:
        a = t.lower().index(m['hl'].lower()); b = a + len(m['hl'])
    out, pos = [], 0
    for wtok in t.split(' '):
        s, e = pos, pos + len(wtok)
        out.append([wtok, a < e and s < b])
        pos = e + 1
    return out


def wrap(words, px):
    rows, cur, cw = [], [], 0
    sp = wd(' ', px)
    for wtok, hl in words:
        ww = wd(wtok, px, hl) + (14 if hl else 0)
        if ww > TEXT_MAX:  # single huge word: cut it
            while len(wtok) > 1 and wd(wtok + '…', px, hl) + (14 if hl else 0) > TEXT_MAX: wtok = wtok[:-1]
            wtok += '…'; ww = wd(wtok, px, hl) + (14 if hl else 0)
        if cur and cw + sp + ww > TEXT_MAX:
            rows.append((cur, cw)); cur, cw = [], 0
        cw += (sp if cur else 0) + ww
        cur.append([wtok, hl])
    if cur: rows.append((cur, cw))
    return rows


def layout(m, sizes=SIZES):
    words = words_of(m)
    for px, maxrows in sizes:
        rows = wrap(words, px)
        if len(rows) <= maxrows: break
    else:  # still too long at the smallest size: keep 6 rows, end with an ellipsis
        rows = rows[:6]
        last, _ = rows[-1]
        while True:
            txt = ' '.join(x[0] for x in last)
            if wd(txt + '…', px, any(x[1] for x in last)) + 14 <= TEXT_MAX or len(last) == 1: break
            last.pop()
        last[-1][0] = last[-1][0].rstrip('.,;:!?') + '…'
        rows[-1] = (last, wd(' '.join(x[0] for x in last), px) + 14)
    m['px'], m['rows'] = px, rows
    tw = max(cw for _, cw in rows)
    m['w'] = int(max(tw, 118 if m['from'] == 'me' else 80) + 2 * PADX + 4)
    m['h'] = int(PADT + len(rows) * px * 1.24 + 26 + PADB)


def bubble_inner(m):
    out = []
    for row, _ in m['rows']:
        parts, run = [], []   # consecutive highlighted words share one marker
        for wtok, hl in row + [['', False]]:
            if hl: run.append(html.escape(wtok)); continue
            if run: parts.append(f'<b class="mk" style="background:{m["hlc"]}">{" ".join(run)}</b>'); run = []
            if wtok: parts.append(html.escape(wtok))
        out.append('<span class="row">' + ' '.join(parts) + '</span>')
    return ''.join(out)


TICKS = ('<svg class="tk" viewBox="0 0 34 20" width="30" height="18"><path d="M2 11l5 5L18 4" fill="none" stroke="currentColor" '
         'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M14 14l2 2L28 4" fill="none" '
         'stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def free_motion(kind, si, s0, d):
    F = lambda a, b, at: f'tl.fromTo("#fs{si}",{{{a}}},{{{b},immediateRender:false}},{at:.2f});'
    e, x = s0 + .05, s0 + d - .5
    if kind == 'iris': return F('opacity:1,clipPath:"circle(0% at 50% 50%)"', 'opacity:1,clipPath:"circle(80% at 50% 50%)",duration:.7,ease:"power2.inOut"', e) + F('clipPath:"circle(80% at 50% 50%)"', 'clipPath:"circle(0% at 50% 50%)",duration:.45,ease:"power2.in"', x) + F('opacity:1', 'opacity:0,duration:.01', s0 + d)
    if kind == 'zoom': return F('opacity:0,scale:.6', 'opacity:1,scale:1,duration:.55,ease:"back.out(1.5)"', e) + F('opacity:1,scale:1', 'opacity:0,scale:1.12,duration:.4,ease:"power2.in"', x)
    if kind == 'wipe': return F('opacity:1,clipPath:"inset(0% 100% 0% 0%)"', 'opacity:1,clipPath:"inset(0% 0% 0% 0%)",duration:.6,ease:"power3.inOut"', e) + F('clipPath:"inset(0% 0% 0% 0%)"', 'clipPath:"inset(0% 0% 0% 100%)",duration:.45,ease:"power3.in"', x) + F('opacity:1', 'opacity:0,duration:.01', s0 + d)
    return F('opacity:1,y:806', 'opacity:1,y:0,duration:.6,ease:"power3.out"', e) + F('y:0', 'y:806,duration:.45,ease:"power3.in"', x) + F('opacity:1', 'opacity:0,duration:.01', s0 + d)


def build(title, scenes):
    # ---------- timing ----------
    for sc in scenes:
        if sc.get('free'): sc['dur'] = sc['seconds']; continue
        for m in sc['lines']: layout(m, BR_SIZES if sc['broll'] else SIZES)
        t = 0.55 if sc['label'] else 0.15
        sc['card_at'] = t
        if sc['broll']: t += .6                                       # the b-roll card pops first
        for m in sc['lines']:
            m['lead'] = 0.95 if m['from'] == 'them' else 0.8          # typing dots / typing into the bar
            m['at'] = t
            t += m['lead'] + 0.35 + max(1.0, len(m['text']) / 15)    # pop + reading time
        if sc['broll']: t += 1.8
        nat = round(min(15, max(2.5, t)), 2)
        d = sc['seconds'] or nat
        if d != nat or t > d:
            k = d / t
            for m in sc['lines']:
                m['at'] *= k; m['lead'] = max(0.25, m['lead'] * min(1, k))
            sc['card_at'] *= k
        sc['dur'] = d
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')

    # ---------- vertical layout of the thread + scroll plan ----------
    y, prev, items, js, off = 28, None, [], [], 0.0
    start, minute, bcss = 0.0, 41, ''

    busy = [0.0]  # end time of the last scroll, so scroll tweens never overlap

    def scroll_to(bottom, t):
        nonlocal off
        need = max(0.0, bottom + 26 - VIEW_H)
        if need > off + 0.5:
            t = max(t, busy[0]); busy[0] = t + .45
            js.append(f'tl.fromTo("#list",{{y:{-off:.1f}}},{{y:{-need:.1f},duration:.45,ease:"power3.out",immediateRender:false}},{t:.3f});')
            off = need

    frees = []
    for si, sc in enumerate(scenes):
        s0 = start
        if sc.get('free'):   # an infographic "opened" over the thread (header and message bar stay): the video's Opus designs it on 1080x806
            fh, fc, fjs = render_broll(sc['free'], si, round(s0, 2), sc['dur'], THEME, (0, 0, 1080, VIEW_H), (1080, VIEW_H))
            bcss = bcss or fc
            frees.append(f'<div class="fs" id="fs{si}">{fh}</div>')
            js.append(fjs + free_motion(sc['tin'], si, s0, sc['dur']))
            start += sc['dur']; minute += 1
            continue
        if sc['label']:
            y += 10 if prev else 0
            items.append(f'<div class="chip" id="c{si}" style="top:{y}px"><span>{html.escape(sc["label"])}</span></div>')
            scroll_to(y + 48, s0 + 0.05)
            js.append(f'tl.fromTo("#c{si}",{{opacity:0,scale:.7}},{{opacity:1,scale:1,duration:.4,ease:"back.out(2)",immediateRender:false}},{s0 + 0.1:.3f});')
            y += 48 + 22; prev = None
        if sc['broll']:     # shared card: the cutaway plays inside it, timed from the moment it pops in
            if prev is not None: y += 26
            tc = s0 + sc['card_at']
            bh, bcss, bjs = render_broll(sc['broll'], si, round(tc, 2), round(s0 + sc['dur'] - tc, 2), THEME, (20, 20, CARD_W - 40, CARD_H - 40))
            items.append(f'<div class="bcard" id="bc{si}" style="top:{y}px;width:{CARD_W}px;height:{CARD_H}px">{bh}</div>')
            scroll_to(y + CARD_H, tc - 0.05)
            js.append(f'tl.fromTo("#bc{si}",{{opacity:0,scale:.4,y:30}},{{opacity:1,scale:1,y:0,duration:.5,ease:"back.out(1.6)",immediateRender:false}},{tc:.3f});' + bjs)
            y += CARD_H; prev = 'card'
        for li, m in enumerate(sc['lines']):
            bid = f'b{si}_{li}'
            if prev is not None: y += 12 if prev == m['from'] else 26
            t_lead, t_pop = s0 + m['at'], s0 + m['at'] + m['lead']
            me = m['from'] == 'me'
            bg = m['bg'] or ('' if me else '#ffffff')
            ink = '#ffffff' if (me and not m['bg']) or (m['bg'] and dark(m['bg'])) else INK
            style = f'top:{y}px;width:{m["w"]}px;height:{m["h"]}px;color:{ink};' + (f'background:{bg};' if bg else '')
            side = 'me' if me else 'them'
            stamp = f'{9 + (minute // 60)}:{minute % 60:02d}'
            meta = f'<span class="tm">{stamp}</span>' + (f'<span class="tks">{TICKS}<span class="rd" id="{bid}r">{TICKS}</span></span>' if me else '')
            items.append(f'<div class="bub {side}" id="{bid}" style="{style}"><div class="txt" style="font-size:{m["px"]}px">'
                         f'{bubble_inner(m)}</div><div class="meta">{meta}</div></div>')
            if me:
                # typed into the message bar, send button pulses, bar clears, bubble pops from the right
                items.append('')
                js.append(f'tl.fromTo("#{bid}i",{{clipPath:"inset(0 100% 0 0)",opacity:1}},{{clipPath:"inset(0 0% 0 0)",duration:{max(.2, m["lead"] * .7):.2f},ease:"none",immediateRender:false}},{t_lead:.3f});'
                          f'tl.fromTo("#ph",{{opacity:1}},{{opacity:0,duration:.08,immediateRender:false}},{t_lead - .1:.3f});'
                          f'tl.fromTo("#send",{{scale:1}},{{scale:1.18,duration:.12,yoyo:true,repeat:1,ease:"power2.out",immediateRender:false}},{t_pop - .2:.3f});'
                          f'tl.to("#{bid}i",{{opacity:0,y:-18,duration:.16,ease:"power2.in"}},{t_pop - .05:.3f});'
                          f'tl.fromTo("#ph",{{opacity:0}},{{opacity:1,duration:.2,immediateRender:false}},{t_pop + .15:.3f});')
                scroll_to(y + m['h'], t_pop - 0.05)
                js.append(f'tl.fromTo("#{bid}",{{opacity:0,scale:.4,y:60}},{{opacity:1,scale:1,y:0,duration:.5,ease:"back.out(1.6)",immediateRender:false}},{t_pop:.3f});'
                          f'tl.fromTo("#{bid}r",{{opacity:0}},{{opacity:1,duration:.25,immediateRender:false}},{t_pop + .9:.3f});')
            else:
                # typing bubble with bouncing dots, header status flips to "sedang menaip..."
                tid = f't{si}_{li}'
                items.append(f'<div class="typing" id="{tid}" style="top:{y}px"><i></i><i></i><i></i></div>')
                scroll_to(y + 80, t_lead)
                lead = m['lead']
                js.append(f'tl.fromTo("#{tid}",{{opacity:0,scale:.5}},{{opacity:1,scale:1,duration:.25,ease:"back.out(2)",immediateRender:false}},{t_lead:.3f});'
                          f'tl.fromTo("#{tid} i",{{y:0}},{{y:-11,duration:.16,ease:"sine.out",yoyo:true,repeat:{max(1, int(lead / .16) - 1) | 1},stagger:.09,immediateRender:false}},{t_lead + .05:.3f});'
                          f'tl.to("#{tid}",{{opacity:0,scale:.6,duration:.12}},{t_pop - .08:.3f});'
                          f'tl.fromTo("#st1",{{opacity:1}},{{opacity:0,duration:.1,immediateRender:false}},{t_lead:.3f});'
                          f'tl.fromTo("#st2",{{opacity:0}},{{opacity:1,duration:.1,immediateRender:false}},{t_lead:.3f});'
                          f'tl.to("#st2",{{opacity:0,duration:.1}},{t_pop:.3f});tl.to("#st1",{{opacity:1,duration:.1}},{t_pop:.3f});')
                scroll_to(y + m['h'], t_pop - 0.05)
                js.append(f'tl.fromTo("#{bid}",{{opacity:0,scale:.4,y:30}},{{opacity:1,scale:1,y:0,duration:.5,ease:"back.out(1.6)",immediateRender:false}},{t_pop:.3f});')
            y += m['h']; prev = m['from']
        start += sc['dur']; minute += 1

    # message-bar texts for "me" bubbles (one element each, revealed in turn)
    bar = ''
    for si, sc in enumerate(scenes):
        for li, m in enumerate(sc['lines']):
            if m['from'] == 'me':
                bar += f'<div class="bt" id="b{si}_{li}i">{html.escape(m["text"])}</div>'
    initials = ''.join(w[0] for w in title.split()[:2]).upper() or 'R'
    page = (PAGE.replace('{TOTAL}', str(total)).replace('{TITLE}', html.escape(title)).replace('{INI}', html.escape(initials))
            .replace('{ITEMS}', '\n'.join(i for i in items if i)).replace('{BAR}', bar).replace('{FREE}', ''.join(frees)).replace('{WALL}', wallpaper())
            .replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss and BCARD + bcss))
    return total, page


def wallpaper():
    """Faint generated doodle shapes (seeded, identical every run)."""
    seed, out = 22, []
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        return seed / 0x7fffffff
    for r in range(9):
        for c in range(9):
            x, y = c * 124 + 30 + rnd() * 50, r * 124 + 20 + rnd() * 50
            k, rot = int(rnd() * 4), int(rnd() * 360)
            if k == 0: sh = f'<circle cx="{x:.0f}" cy="{y:.0f}" r="11" fill="none" stroke="#cfd5e3" stroke-width="3"/>'
            elif k == 1: sh = f'<path d="M{x - 11:.0f} {y:.0f}h22M{x:.0f} {y - 11:.0f}v22" stroke="#cfd5e3" stroke-width="3" stroke-linecap="round"/>'
            elif k == 2: sh = f'<rect x="{x - 9:.0f}" y="{y - 9:.0f}" width="18" height="18" rx="5" fill="none" stroke="#cfd5e3" stroke-width="3" transform="rotate({rot} {x:.0f} {y:.0f})"/>'
            else: sh = f'<path d="M{x - 14:.0f} {y:.0f}q7 -10 14 0t14 0" fill="none" stroke="#cfd5e3" stroke-width="3" stroke-linecap="round" transform="rotate({rot} {x:.0f} {y:.0f})"/>'
            out.append(sh)
    return '<svg id="wall" width="1080" height="1080" viewBox="0 0 1080 1080">' + ''.join(out) + '</svg>'


PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:#e7eaf2;font-family:"Inter",sans-serif}
#app{position:absolute;inset:0;background:#e7eaf2}
#wall{position:absolute;inset:0}
#view{position:absolute;left:0;top:''' + str(VIEW_TOP) + '''px;width:1080px;height:''' + str(VIEW_H) + '''px;overflow:hidden}
#list{position:absolute;left:0;top:0;width:1080px;height:4000px}
.fs{position:absolute;left:0;top:''' + str(VIEW_TOP) + '''px;width:1080px;height:''' + str(VIEW_H) + '''px;overflow:hidden;opacity:0;background:#e7eaf2;z-index:4}
#fade{position:absolute;left:0;top:''' + str(VIEW_TOP) + '''px;width:1080px;height:40px;background:linear-gradient(#e7eaf2,rgba(231,234,242,0))}
.bub{position:absolute;opacity:0;border-radius:34px;box-shadow:0 3px 10px rgba(30,35,70,.10);padding:''' + f'{PADT}px {PADX}px {PADB}px' + '''}
.them{left:40px;border-bottom-left-radius:10px;transform-origin:0% 100%}
.me{right:40px;border-bottom-right-radius:10px;transform-origin:100% 100%;background:''' + ME_BG + '''}
.txt{font-weight:500;line-height:1.24;letter-spacing:0;white-space:nowrap}
.row{display:block}
.mk{font-weight:700;color:''' + INK + ''';border-radius:8px;padding:0 7px;margin:0 -1px;box-decoration-break:clone}
.meta{position:absolute;right:22px;bottom:12px;height:24px;display:flex;align-items:center;gap:6px;font-size:19px;font-weight:500;opacity:.62}
.me .meta{opacity:.9}
.tks{position:relative;width:30px;height:18px;display:inline-block}
.tk{position:absolute;left:0;top:0}
.rd{position:absolute;left:0;top:0;color:#7ff3ff;opacity:0}
.typing{position:absolute;left:40px;width:124px;height:76px;background:#fff;border-radius:34px;border-bottom-left-radius:10px;
 box-shadow:0 3px 10px rgba(30,35,70,.10);display:flex;align-items:center;justify-content:center;gap:11px;opacity:0;transform-origin:0% 100%}
.typing i{display:block;width:15px;height:15px;border-radius:50%;background:#9aa1b5}
.chip{position:absolute;left:0;width:1080px;height:48px;display:flex;justify-content:center;opacity:0}
.chip span{display:block;height:48px;line-height:48px;padding:0 26px;border-radius:24px;background:rgba(255,255,255,.85);
 color:#5b6175;font-size:24px;font-weight:700;letter-spacing:.04em;box-shadow:0 2px 6px rgba(30,35,70,.08)}
#hdr{position:absolute;left:0;top:0;width:1080px;height:150px;background:#fff;box-shadow:0 4px 18px rgba(30,35,70,.10);z-index:5}
#back{position:absolute;left:30px;top:52px}
#av{position:absolute;left:84px;top:33px;width:84px;height:84px;border-radius:50%;background:linear-gradient(135deg,#ff8a5b,#ff4f7b);
 color:#fff;font-weight:700;font-size:34px;display:flex;align-items:center;justify-content:center}
#on{position:absolute;left:146px;top:95px;width:22px;height:22px;border-radius:50%;background:#22c55e;border:4px solid #fff}
#nm{position:absolute;left:192px;top:34px;font-size:38px;font-weight:700;color:''' + INK + ''';white-space:nowrap}
.st{position:absolute;left:192px;top:84px;font-size:25px;font-weight:500;white-space:nowrap}
#st1{color:#8a90a3}#st2{color:#6d4af2;opacity:0}
#ico{position:absolute;right:40px;top:50px;display:flex;gap:34px}
#bar{position:absolute;left:0;top:956px;width:1080px;height:124px;background:#f7f8fb;border-top:1px solid #dde1ea;z-index:5}
#pill{position:absolute;left:36px;top:24px;width:880px;height:76px;border-radius:38px;background:#fff;border:2px solid #e1e5ee;overflow:hidden}
#ph{position:absolute;left:34px;top:0;line-height:72px;font-size:30px;color:#a3a9ba;font-weight:500}
.bt{position:absolute;left:34px;top:0;width:812px;line-height:72px;font-size:30px;color:''' + INK + ''';font-weight:500;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis;opacity:0}
#send{position:absolute;left:940px;top:22px;width:80px;height:80px;border-radius:50%;background:''' + ME_BG + ''';display:flex;align-items:center;justify-content:center}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="app" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">
{WALL}
<div id="view"><div id="list">
{ITEMS}
</div></div><div id="fade"></div>
{FREE}
<div id="hdr">
 <svg id="back" width="40" height="46" viewBox="0 0 40 46"><path d="M28 6L10 23l18 17" fill="none" stroke="#6d4af2" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>
 <div id="av">{INI}</div><div id="on"></div>
 <div id="nm">{TITLE}</div><div class="st" id="st1">dalam talian</div><div class="st" id="st2">sedang menaip…</div>
 <div id="ico">
  <svg width="54" height="50" viewBox="0 0 54 50"><rect x="3" y="11" width="32" height="28" rx="7" fill="none" stroke="#6d4af2" stroke-width="4.5"/><path d="M36 21l14-8v24l-14-8z" fill="none" stroke="#6d4af2" stroke-width="4.5" stroke-linejoin="round"/></svg>
  <svg width="46" height="50" viewBox="0 0 46 50"><path d="M12 5l8 1 4 11-6 4c3 6 7 10 13 13l4-6 11 4 1 8c0 3-3 6-6 6C21 46 4 29 4 11c0-3 3-6 6-6z" fill="none" stroke="#6d4af2" stroke-width="4.5" stroke-linejoin="round"/></svg>
 </div>
</div>
<div id="bar"><div id="pill"><div id="ph">Taip mesej…</div>{BAR}</div>
 <div id="send"><svg width="40" height="40" viewBox="0 0 40 40"><path d="M5 19L35 6 26 35l-6-12z" fill="#fff"/><path d="M20 23l15-17" stroke="#7a52f0" stroke-width="2.4"/></svg></div>
</div>
</div>
</div>
<script>
const tl=gsap.timeline({paused:true});
tl.fromTo("#hdr",{y:-160},{y:0,duration:.5,ease:"power3.out",immediateRender:false},0);
tl.fromTo("#bar",{y:130},{y:0,duration:.5,ease:"power3.out",immediateRender:false},0);
tl.fromTo("#wall",{opacity:0,scale:1.06},{opacity:1,scale:1,duration:.8,ease:"power2.out",immediateRender:false},0);
{JS}
tl.to({},{duration:.01},{TOTAL}-.01);
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 22 Chat Bubble Story motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(*parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm22.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
