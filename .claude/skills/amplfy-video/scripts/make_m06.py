#!/usr/bin/env python3
"""Style 06: Gradient Blob Lembut. Silent 1:1 (1080x1080) motion graphic, no footage.
Look: soft pastel background with big blurred blobs that slowly drift and change shape; each scene can
shift to another pastel palette. Plus Jakarta Sans, deep plum text, a soft pill under highlighted words,
optional big quote mark and author line. Motion: words rise gently one by one, blobs morph and drift,
words float up and fade between scenes. Use for: motivational quotes, calm reflections.

Usage: python3 scripts/make_m06.py --content content.json [--out engine/m06.html]
Then: python3 scripts/make_offline.py engine/m06.html
Render from engine/: npx --yes hyperframes@0.9.56 render -c m06.html --start 0 --end <total> -o ../results/motion/06_<name>_v1.mp4
(<total> is printed by this script.)

content.json: {"scenes": [ scene, ... ]} or a bare list of scenes. Each scene:
  lines    1-6 short lines (case kept as written). A line is a string, or an object:   required
             text             the words                                             required
             color            plum | pink | purple | blue | teal | green | orange | red | gold | black | white | grey | "#rrggbb"
                              default plum (deep, readable on pastel)
             highlight        a word/phrase inside text, coloured and underlined with a soft pill   optional
             highlight_color  colour of highlight                         default: the palette's accent colour
  seconds  scene length, 2-15                          optional; default from the amount of text (reading speed)
  palette  peach | lavender | mint | sky | sunset      optional; default: they take turns scene by scene
  quote    true = a big soft quote mark above the lines                    optional; default false
  author   small line under the lines, e.g. "Pepatah Melayu" (a dash is added)   optional
  broll    an animated cutaway of soft pastel tiles (plum, pink, lavender, gentle rise); lines become a compact title  optional
             {"type": "icons", "items": [{"icon": "clove", "label": "Cengkih"}, ...], "link": "arrow"|"plus"|"none"}
             {"type": "timeline", "points": [{"year": "1602", "label": "VOC"}, ...]}    {"type": "route", "points": [...], "ship": true}
             (fields and icon names as in scripts/broll_lib.py; 2-4 items, 2-5 points, label required)
Example:
  {"scenes":[
    {"palette":"peach","quote":true,"lines":["Sikit-sikit","lama-lama",{"text":"jadi bukit","highlight":"bukit"}],"author":"Pepatah Melayu"},
    {"palette":"mint","lines":["Mula dulu.",{"text":"Sempurna kemudian.","color":"teal"}]}]}
Rules: total length (sum of scenes) has no limit. Text size shrinks with length so every line stays inside the frame;
below the minimum size a line is cut with "…" (about 40 characters per line at most). Short lines look best.
Any error prints one line: content error: <where>: <what to fix>
"""
import sys, json, html, re, argparse, os
from broll_lib import validate_broll, render_broll

# Plus Jakarta Sans 800 advance widths at 100px (measured in Chromium), used to fit text exactly
W = json.loads(r'''{"0":70,"1":41.3,"2":59.6,"3":61.2,"4":66.2,"5":61.4,"6":60.4,"7":56.4,"8":63.3,"9":60.4," ":18,"!":40,"\"":53.2,"#":95.6,"$":64.7,"%":107,"&":81.3,"'":33.3,"(":40.7,")":40.7,"*":56,"+":67.8,",":38.6,"-":63.4,".":40.8,"/":53.2,":":40.8,";":42.8,"=":67.8,"?":61.1,"@":92.6,"A":73.2,"B":69,"C":77.2,"D":73.9,"E":58.9,"F":58.7,"G":80.4,"H":73.2,"I":28.7,"J":39.6,"K":68.7,"L":54.7,"M":91.2,"N":74.2,"O":87.8,"P":64.9,"Q":87.8,"R":66.7,"S":64.7,"T":55.2,"U":72.4,"V":71.2,"W":103.2,"X":68.2,"Y":67.2,"Z":56.7,"[":44.9,"\\":53.2,"]":44.9,"a":58.3,"b":67.3,"c":61.1,"d":67.3,"e":61.1,"f":40.1,"g":64.8,"h":59.9,"i":26,"j":26,"k":58.6,"l":26,"m":92.9,"n":59.9,"o":65.1,"p":67.3,"q":67.3,"r":38.6,"s":51.5,"t":42.1,"u":59.9,"v":58.2,"w":91.2,"x":58.2,"y":60.2,"z":49.2,"…":80.8,"é":61.1,"è":61.1,"à":58.3,"â":58.3,"ê":61.1,"î":40.9,"ô":65.1,"û":59.9,"ç":61.1,"ñ":59.9,"ü":59.9,"ö":65.1,"ä":58.3,"É":58.9,"È":58.9,"À":73.2,"’":38.6,"‘":38.6,"“":60.6,"”":60.6,"–":68.4,"—":101.4}''')
LS = -0.01         # letter-spacing in em
COLORS = {'plum': '#2b2350', 'pink': '#d63f7a', 'purple': '#6b4bd8', 'blue': '#2f6fd6', 'teal': '#138a8a',
          'green': '#1f8f5f', 'orange': '#d9662a', 'red': '#d93a4a', 'gold': '#b8860b', 'yellow': '#b8860b',
          'black': '#15121f', 'white': '#ffffff', 'grey': '#6d6880', 'gray': '#6d6880'}
# palette: background, four blob colours, accent
PALETTES = {
    'peach':    ('#fff0e8', ['#ffb59e', '#ffd6a5', '#f7a1c4', '#ffc9b5'], '#e2557a'),
    'lavender': ('#f2eeff', ['#c7b8ff', '#f5b8e8', '#a8d8ff', '#ddc9ff'], '#6b4bd8'),
    'mint':     ('#eafaf2', ['#9ee6c9', '#d4f2a8', '#8fd3f0', '#bff0dc'], '#138a6a'),
    'sky':      ('#ecf4ff', ['#9cc8ff', '#c7b8ff', '#a8f0ea', '#bcdcff'], '#2f6fd6'),
    'sunset':   ('#fff2e4', ['#ffb38a', '#ff9fb5', '#ffe08a', '#ffc6a0'], '#d9662a'),
}
ORDER = ['peach', 'lavender', 'mint', 'sky', 'sunset']
BASE = {1: 150, 2: 118, 3: 98, 4: 84, 5: 72, 6: 62}
MAXW, MINPX, STAGE_H = 900, 36, 800
WORD = 0.08        # stagger between words (s)
BR_H = 440         # b-roll box height under the lines
# b-roll look: soft white-pink tiles, big round corners, plum ink, pastel icon fills, gentle power3 rise, Plus Jakarta Sans
THEME = dict(font='"Plus Jakarta Sans",sans-serif', ink='#2b2350', accent='#d63f7a', accent2='#b9a6ff', warm='#ffb38a',
             gold='#ffd98a', ok='#7fd8b6', card='#fffafc', card_line='#ffffff', line='#eadff5', muted='#c7b8ff',
             paper='#fff6f8', paper_dot='#f3d9e6', paper_line='#ffffff', shadow='0 18px 40px rgba(80,40,120,.14)',
             drop='drop-shadow(0 8px 12px rgba(80,40,120,.18))', radius=.34, ease_in='power3.out', tracking='-.01em',
             measure=lambda t, px, wt: width(t, px))


def die(msg):
    sys.exit('content error: ' + msg)


def color(v, where):
    if v is None: return None
    v = str(v).strip().lower()
    if v in COLORS: return COLORS[v]
    if re.fullmatch(r'#[0-9a-f]{6}', v): return v
    if re.fullmatch(r'#[0-9a-f]{3}', v): return '#' + ''.join(c * 2 for c in v[1:])
    die(f"{where}: color '{v}' must be one of {', '.join(k for k in COLORS if k not in ('gray', 'yellow'))} or a hex like #2b2350")


def width(text, px):
    return sum(W.get(c, 75) for c in text) * px / 100 + LS * px * len(text)


def fit(text, px):
    """Shrink px until text fits MAXW; below MINPX cut the text with an ellipsis."""
    w = width(text, px)
    if w > MAXW: px = px * MAXW / w
    if px >= MINPX: return text, int(px)
    while len(text) > 1 and width(text + '…', MINPX) > MAXW: text = text[:-1]
    return text.rstrip() + '…', MINPX


def parse(data):
    scenes = data.get('scenes') if isinstance(data, dict) else data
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
        pal = sc.get('palette')
        if pal is None: pal = ORDER[(i - 1) % len(ORDER)]
        pal = str(pal).strip().lower()
        if pal not in PALETTES: die(f'{w}: "palette" must be one of {", ".join(ORDER)}')
        items = []
        for j, ln in enumerate(lines, 1):
            lw = f'{w} line {j}'
            if isinstance(ln, str): ln = {'text': ln}
            if not isinstance(ln, dict) or not str(ln.get('text', '')).strip(): die(f'{lw}: must be a non-empty string or an object with "text"')
            text = ' '.join(str(ln['text']).split())
            hl = ' '.join(str(ln['highlight']).split()) if ln.get('highlight') else None
            if hl and hl.lower() not in text.lower(): die(f'{lw}: highlight "{hl}" is not part of the text "{text}"')
            items.append({'text': text, 'color': color(ln.get('color'), lw) or COLORS['plum'], 'hl': hl,
                          'hlc': color(ln.get('highlight_color'), lw) or PALETTES[pal][2]})
        q = sc.get('quote', False)
        if not isinstance(q, bool): die(f'{w}: "quote" must be true or false')
        au = sc.get('author')
        if au is not None and (not isinstance(au, str) or not au.strip()): die(f'{w}: "author" must be a short text like "Pepatah Melayu"')
        au = ' '.join(au.split()).lstrip('-—– ') if au else None
        if au and len(au) > 40: au = au[:39].rstrip() + '…'
        broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
        out.append({'lines': items, 'seconds': secs, 'palette': pal, 'quote': q, 'author': au, 'broll': broll})
    return out


def plan(sc):
    n = len(sc['lines'])
    for l in sc['lines']:
        l['text'], l['px'] = fit(l['text'], min(BASE[n], 84) if sc['broll'] else BASE[n])
        if l['hl'] and l['hl'].lower() not in l['text'].lower(): l['hl'] = None
    extra = (150 if sc['quote'] else 0) + (80 if sc['author'] else 0) + (BR_H + 20 if sc['broll'] else 0)
    tot = sum(l['px'] * 1.16 for l in sc['lines']) + extra
    if tot > STAGE_H:
        k = (STAGE_H - extra) / (tot - extra)
        for l in sc['lines']: l['px'] = max(28, int(l['px'] * k))
    t = 0.45 if sc['quote'] else 0.3
    for l in sc['lines']:
        l['at'] = t
        t += len(l['text'].split()) * WORD + 0.3 + 0.025 * len(l['text'])
    lastw = len(sc['lines'][-1]['text'].split()) * WORD
    chars = sum(len(l['text']) for l in sc['lines'])
    auto = sc['lines'][-1]['at'] + lastw + 0.8 + max(1.5, chars / 13) + (0.6 if sc['author'] else 0) + (2.4 if sc['broll'] else 0)
    d = sc['seconds'] or round(min(12, max(3.0, auto)), 1)
    last = sc['lines'][-1]['at'] + lastw
    if last > d - 1.6:  # explicit seconds too short: squeeze the delays
        k = max(0.2, d - 1.6) / last
        for l in sc['lines']: l['at'] = round(l['at'] * k, 3)
        sc['word'] = WORD * k
    else:
        sc['word'] = WORD
    sc['dur'] = d


def tight(word):
    """Plus Jakarta's heavy punctuation has wide side bearings: pull it in a little."""
    word = html.escape(word)
    word = re.sub(r'(?<=\w)([,.!?;:…])', r'<span class="p">\1</span>', word)
    return re.sub(r'(?<=\w)-(?=\w)', '<span class="h">-</span>', word)


def words_html(l):
    """Each word in its own span (so words can rise one by one); the highlight phrase is wrapped with a pill."""
    t = l['text']
    if l['hl']:
        i = t.lower().index(l['hl'].lower())
        segs = [(t[:i], False), (t[i:i + len(l['hl'])], True), (t[i + len(l['hl']):], False)]
    else:
        segs = [(t, False)]
    out = []
    for seg, hl in segs:
        if not seg: continue
        lead = ' ' if seg[0] == ' ' and out else ''
        trail = ' ' if seg[-1] == ' ' else ''
        ws = ''.join(f'<span class="w">{tight(x)}</span>' for x in seg.split()).replace('</span><span', '</span> <span')
        if hl: ws = f'<span class="hl" style="color:{l["hlc"]}"><i class="pill" style="background:{l["hlc"]}"></i>{ws}</span>'
        out.append(lead + ws + trail)
    return ''.join(out)


def build(scenes):
    for s in scenes: plan(s)
    total = round(sum(s['dur'] for s in scenes), 2)
    if total <= 0: die('total length is 0 s; add at least one scene')
    body, js, start, bcss = '', [], 0.0, ''
    first = PALETTES[scenes[0]['palette']]
    for si, sc in enumerate(scenes):
        s, d = round(start, 3), sc['dur']
        bgc, blobs, acc = PALETTES[sc['palette']]
        if si:  # palette crossfade
            js.append(f'tl.to("#bg",{{backgroundColor:"{bgc}",duration:1.4,ease:"sine.inOut"}},{max(0, s - .5):.3f});')
            for bi, c in enumerate(blobs):
                js.append(f'tl.to("#b{bi}",{{backgroundColor:"{c}",duration:1.6,ease:"sine.inOut"}},{max(0, s - .5) + bi * .1:.3f});')
        parts = ''
        if sc['quote']:
            parts += f'<div class="qm" id="q{si}" style="color:{acc}">&ldquo;</div>'
            js.append(f'tl.fromTo("#q{si}",{{opacity:0,scale:.6,y:30}},{{opacity:.9,scale:1,y:0,duration:.9,ease:"back.out(1.6)",immediateRender:false}},{s + .1:.3f});')
        for li, l in enumerate(sc['lines']):
            idx = f'l{si}_{li}'
            parts += f'<div class="ln" id="{idx}" style="font-size:{l["px"]}px;color:{l["color"]}">{words_html(l)}</div>'
            at = round(s + l['at'], 3)
            js.append(f'tl.fromTo("#{idx} .w",{{opacity:0,y:{int(l["px"] * .55)},rotation:4}},{{opacity:1,y:0,rotation:0,duration:.9,ease:"power3.out",stagger:{sc["word"]:.3f},immediateRender:false}},{at});')
            if l['hl']:
                js.append(f'tl.fromTo("#{idx} .pill",{{scaleX:0}},{{scaleX:1,duration:.7,ease:"power2.inOut",immediateRender:false}},{at + .45 + sc["word"] * len(l["text"].split()):.3f});')
        if sc['author']:
            parts += f'<div class="au" id="a{si}" style="color:{acc}">— {html.escape(sc["author"])}</div>'
            at = s + sc['lines'][-1]['at'] + sc['word'] * len(sc['lines'][-1]['text'].split()) + .5
            js.append(f'tl.fromTo("#a{si}",{{opacity:0,y:16}},{{opacity:1,y:0,duration:1.0,ease:"power2.out",immediateRender:false}},{at:.3f});')
        if sc['broll']:
            bh, bcss, bj = render_broll(sc['broll'], si, s, d, THEME, (0, 0, MAXW, BR_H))
            parts += f'<div style="position:relative;width:{MAXW}px;height:{BR_H}px;margin-top:20px;flex:none">{bh}</div>'
            js.append(bj)
            if si < len(scenes) - 1: js.append(f'tl.to("#br{si}_",{{opacity:0,y:"-=34",duration:.5,ease:"power2.in"}},{s + d - .62:.3f});')
        js.append(f'tl.fromTo("#g{si}",{{y:12}},{{y:-12,duration:{d},ease:"none",immediateRender:false}},{s});')
        if si < len(scenes) - 1:  # float up and fade before the next scene
            js.append(f'tl.to("#g{si} .w, #g{si} .qm, #g{si} .au, #g{si} .pill",{{opacity:0,y:"-=34",duration:.5,ease:"power2.in",stagger:.012}},{s + d - .62:.3f});')
        body += (f'<div class="clip scene" id="s{si}" data-start="{s}" data-duration="{d}" data-track-index="1">'
                 f'<div class="grp" id="g{si}">{parts}</div></div>\n')
        start += d
    # blobs: slow drift + shape morph across the whole video (deterministic, seeded by index)
    shapes = ['58% 42% 63% 37% / 45% 55% 45% 55%', '40% 60% 35% 65% / 60% 38% 62% 40%',
              '65% 35% 48% 52% / 38% 62% 38% 62%', '45% 55% 60% 40% / 55% 45% 58% 42%']
    seg = 3.2
    for bi in range(4):
        k = 0
        t = 0.0
        while t < total:
            dur = min(seg + bi * .4, total - t)
            if dur < .3: break
            dx = [60, -80, 50, -40][(bi + k) % 4]; dy = [-50, 40, 70, -60][(bi * 3 + k) % 4]
            js.append(f'tl.to("#b{bi}",{{borderRadius:"{shapes[(bi + k + 1) % 4]}",x:{dx},y:{dy},rotation:{(k % 3 - 1) * 14 + bi * 5},'
                      f'scale:{1 + ((bi + k) % 3) * .06:.2f},duration:{dur:.2f},ease:"sine.inOut"}},{t:.2f});')
            t += dur; k += 1
    blobs_html = ''.join(f'<div class="blob" id="b{bi}" style="background-color:{c};border-radius:{shapes[bi]}"></div>' for bi, c in enumerate(first[1]))
    return total, (PAGE.replace('{TOTAL}', str(total)).replace('{BODY}', body).replace('{BG}', first[0])
                   .replace('{BLOBS}', blobs_html).replace('{JS}', '\n'.join(js)).replace('{BCSS}', bcss))


GRAIN = "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/></filter><rect width='220' height='220' filter='url(%23n)' opacity='.8'/></svg>\")"

PAGE = '''<!doctype html>
<html lang="ms" data-resolution="square"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1080"/>
<script src="gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;800&display=block" rel="stylesheet"/>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1080px;overflow:hidden;background:{BG}}
#bg{position:absolute;inset:0;overflow:hidden;background-color:{BG}}
.blob{position:absolute;opacity:.95;background-image:radial-gradient(circle at 32% 28%,rgba(255,255,255,.6) 0%,rgba(255,255,255,0) 58%),radial-gradient(circle at 75% 80%,rgba(80,40,120,.10) 0%,rgba(80,40,120,0) 55%)}
#b0{left:-150px;top:-140px;width:600px;height:560px;filter:blur(14px)}
#b1{left:640px;top:-90px;width:520px;height:500px;filter:blur(22px)}
#b2{left:-110px;top:640px;width:540px;height:520px;filter:blur(22px)}
#b3{left:600px;top:600px;width:620px;height:600px;filter:blur(14px)}
#soft{position:absolute;inset:0;background:radial-gradient(ellipse 58% 44% at 50% 50%,rgba(255,255,255,.6) 0%,rgba(255,255,255,.25) 60%,rgba(255,255,255,0) 100%)}
#grain{position:absolute;inset:0;background-image:''' + GRAIN + ''';opacity:.07;mix-blend-mode:multiply}
.scene{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}
.grp{display:flex;flex-direction:column;align-items:center;gap:4px;text-align:center}
.ln{font-family:"Plus Jakarta Sans",sans-serif;font-weight:800;line-height:1.16;letter-spacing:-.01em;white-space:nowrap}
.w{display:inline-block;opacity:0;position:relative}
.hl{position:relative;display:inline-block}
.p{margin-left:-.07em} .h{margin:0 -.05em}
.pill{position:absolute;left:-.12em;right:-.12em;bottom:.08em;height:.36em;border-radius:999px;opacity:.22;transform-origin:left center;transform:scaleX(0)}
.qm{font-family:"Plus Jakarta Sans",sans-serif;font-weight:800;font-size:240px;line-height:.62;height:150px;opacity:0}
.au{font-family:"Plus Jakarta Sans",sans-serif;font-weight:500;font-size:30px;letter-spacing:.18em;text-transform:uppercase;margin-top:34px;opacity:0;white-space:nowrap}
{BCSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1080" data-height="1080">
<div id="bg" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="0">{BLOBS}<div id="soft"></div><div id="grain"></div></div>
{BODY}</div>
<script>
const tl=gsap.timeline({paused:true});
{JS}
window.__timelines["main"]=tl;
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(description='Style 06 Gradient Blob Lembut motion graphic from a content file (see docstring).')
    ap.add_argument('--content', required=True); ap.add_argument('--out')
    a = ap.parse_args()
    try: data = json.load(open(a.content, encoding='utf-8'))
    except (OSError, ValueError) as e: die(f'cannot read {a.content}: {e}')
    total, out = build(parse(data))
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'm06.html')
    open(path, 'w', encoding='utf-8').write(out)
    print(f'{os.path.normpath(path)}  total={total}')


if __name__ == '__main__':
    main()
