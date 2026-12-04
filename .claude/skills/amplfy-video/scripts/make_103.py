#!/usr/bin/env python3
"""Style 103: pop-art / comic book. Full-frame speaker (never split), with comic panels that cut in at a tilt
in two clear zones: the TOP strip (above the head) and the BOTTOM zone (below the captions). Starbursts,
halftone dots, speech bubbles, screen-shake and a pop-art flash-cut. Captions: Bangers lettering in a white
speech box with an offset coloured block, one coloured keyword per phrase.

Usage (from the project root):
  python3 scripts/make_103.py --words assets/words.json --content content/103.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e103.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word", ...) are 0-based indexes into words.json "words".
Colours: a name (pink, cyan, yellow, red, green, white, grey, black) or a hex like "#ff2e88".
{
  "accent": "pink",                         # caption-box shadow + flash-cut border (default pink)
  "keywords": {"tutup": "red", "wow": "pink", "company": "cyan"},
        # words to colour in the captions. Order matters: if a phrase has two keywords, the one
        # listed FIRST wins (put generic words last). Case/punctuation ignored.
  "hits": [{"at_word": 8}, {"at_word": 45, "flash": true}, {"at_word": 46, "flash": true, "shake": false}],
        # speaker frame shakes on the word (shake default true); flash=true also gives a pop-art colour flash.
  "beats": [                                # comic panels; see types below. Each beat lives in one zone
    {"type": "narrator", "from_word": 0, "to_word": 2, "text": "SEKARANG NI..."}   # (top or bottom).
  ]
}
Common beat fields: type (required), from_word, to_word (required; the beat shows from the start of from_word
until the start of word to_word+1, or the end of the clip). Must last at least 0.8 s. Beats in the SAME zone
must not overlap (from_word > previous to_word in that zone); a top beat and a bottom beat may run together.
Inner "*_at_word" fields must lie between from_word and to_word.

TOP-zone types (above the head):
  narrator  yellow caption box, top-left.        "text": "TAPI..."
  shutters  three shopfronts whose shutters slam down, then a starburst.
            "at_word": word of the slam (default 60% in), "burst": "TUTUP!" (optional)
  peek      peeking emoji + speech bubble.       "bubble": "HMM... COMPANY NI?", "emoji": "👀" (default)
  burst     a single starburst or speech bubble that pops and pulses.
            "text": "WOW!", "shape": "star" | "bubble" (default star), "fill": "yellow", "text_color": "pink"
  shout     huge comic lettering with bouncing marks.   "text": "KENAPA?!", "marks": "?" (default)
BOTTOM-zone types (below the captions):
  wobble    a tower (or an emoji) wobbling + bubble.    "bubble": "GOYANG!", "at_word": bubble pop,
            "emoji": optional, replaces the tower
  rise      bars growing next to a tower (or an emoji) + starburst.
            "burst": "HEBAT!" (optional), "at_word": burst time (default near the end), "emoji": optional
  story     2-3 comic frames telling a mini story, optional CRASH burst at the end.
            "frames": [{"picture": "grow" | "clock" | "shutter" | <an emoji>, "text": "2-3 TAHUN",
                        "label": "KEMUDIAN...", "at_word": 35}],   (at_word optional: frames spread evenly)
            "crash": "CRASH!", "crash_at_word": 45
  versus    two cards: shiny tower vs cracked tower (or two emojis), each with an optional burst.
            "left_label": "LUARAN", "left_burst": "GAH!", "left_burst_at_word": 57, "left_emoji": optional,
            "right_label": "DALAM", "right_burst": "KOSONG?", "right_at_word": 59, "right_emoji": optional
  flyaway   a purse (or emoji) with money flying out, then a slammed burst.
            "emoji": "👛", "flying": "💸", "burst": "KOS!", "at_word": slam time (default near the end)
Text rules: every text shrinks to fit its box (one line); below a minimum size it is cut with "…".
Captions are always one line in a fixed box; long phrases shrink, a single huge word is cut.
"""
import argparse, html, json, math, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
PK, CY, YE, BK, WH, RD, GN = '#ff2e88', '#19d3f0', '#ffe03a', '#111', '#fff', '#ff3b30', '#1fae5a'
NAMED = dict(pink=PK, cyan=CY, yellow=YE, red=RD, green=GN, white=WH, grey='#7a7a7a', gray='#7a7a7a', black=BK)
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
HT = 'radial-gradient(circle,rgba(0,0,0,.22) 28%,transparent 31%) 0 0/18px 18px'   # halftone dots
TOP_T = ('narrator', 'shutters', 'peek', 'burst', 'shout')
BOT_T = ('wobble', 'rise', 'story', 'versus', 'flyaway')
EM_B, EM_L = .44, .62          # average glyph width (em) of Bangers / Luckiest Guy, a bit generous


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def fit(text, max_px, width, em, min_px=0, track=0):
    """(font size, text) so that `text` on one line fits `width`; below min_px the text is cut with '…'."""
    text = str(text).upper()
    n = max(len(text), 1)
    fs = min(max_px, int((width / n - track) / em))
    if fs >= min_px: return fs, text
    keep = max(1, int(width / (min_px * em + track)))
    return min_px, (text[:keep - 1] + '…') if len(text) > keep else text


def color(v, where, default):
    if v is None: return default
    if isinstance(v, str) and v.lower() in NAMED: return NAMED[v.lower()]
    if not isinstance(v, str) or not HEX.match(v):
        fail(f'{where}: colour must be one of {", ".join(NAMED)} or a hex like "#ff2e88", got {v!r}')
    return v


def star_pts(n=14, r1=50, r2=34, seed=0):
    pts = []
    for i in range(n * 2):
        a = math.pi * i / n + seed
        r = r1 if i % 2 == 0 else r2 + (6 if (i // 2) % 3 == 0 else 0)
        pts.append(f'{50 + r * math.cos(a):.1f}% {50 + r * math.sin(a):.1f}%')
    return 'polygon(' + ','.join(pts) + ')'


def burst(bid, text, fill, w, h, x, y, size, col=BK, seed=0):
    """starburst: black star behind a slightly smaller coloured star, Luckiest Guy text, offset drop shadow."""
    fs, t = fit(text, size, w * .62, EM_L, 30)
    cp = star_pts(seed=seed)
    return (f'<div id="{bid}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;filter:drop-shadow(10px 10px 0 {BK})">'
            f'<div style="position:absolute;inset:0;background:{BK};clip-path:{cp}"></div>'
            f'<div style="position:absolute;inset:9px;background:{fill};clip-path:{cp}"></div>'
            f'<div style="position:absolute;inset:9px;background:{HT};clip-path:{cp};opacity:.6"></div>'
            f'<div class="bt" style="font-size:{fs}px;color:{col}">{esc(t)}</div></div>')


def bubble(bid, text, x, y, w, h, fill=WH, col=BK, size=70):
    fs, t = fit(text, size, w * .76, EM_B, 34, 3)
    return (f'<div class="bub" id="{bid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};'
            f'font-size:{fs}px"><span style="color:{col}">{esc(t)}</span></div>')


def building(x, y, w, h, col, win=YE):
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{col};border:6px solid {BK}">'
            f'<div style="position:absolute;left:14px;right:14px;top:16px;bottom:16px;background:repeating-linear-gradient(90deg,{win} 0 26px,transparent 26px 42px),{col};'
            f'-webkit-mask:repeating-linear-gradient(0deg,#000 0 26px,transparent 26px 42px)"></div></div>')


def emoji(e, x, y, size, eid=''):
    return (f'<div{f" id={chr(34)}{eid}{chr(34)}" if eid else ""} style="position:absolute;left:{x}px;top:{y}px;'
            f'font-size:{size}px;line-height:1">{esc(str(e)[:8])}</div>')


PANEL = f'border:8px solid {BK};box-shadow:14px 14px 0 {BK};overflow:hidden;'
SHUT = 'background:repeating-linear-gradient(0deg,#555 0 10px,#999 10px 22px)'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e103.html'))
    a = ap.parse_args()
    video = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, video)): sys.exit(f'clip {video} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                               os.path.join(ENGINE, video)]).decode().strip()), 2)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 2)

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = color(CT.get('accent'), 'accent', PK)
    KW = CT.get('keywords', {})
    if not isinstance(KW, dict): fail('"keywords" must be an object like {"tutup": "red"}')
    KW = {norm(k): (n, color(v, f'keywords.{k}', PK)) for n, (k, v) in enumerate(KW.items())}

    # ---------------- words -> phrases (max 4 words, break on punctuation / pauses / capitalised word)
    ws = []
    for w in RAW:
        t = re.sub(r'[.,?!…]+$', '', w['w']).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', w['w']))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > 0.3 or cur[-1]['brk'] or len(cur) >= 4 or w['w'][:1].isupper()): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)
    caps = ''; js = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        # box content width 918px; each word adds 12px margin; Bangers + 3px tracking
        chars = sum(len(w['w']) for w in p) + len(p) - 1
        fs = max(44, min(84, int(((918 - 12 * len(p)) / chars - 3) / EM_B)))
        room = int((918 - 12 * len(p)) / (fs * EM_B + 3)) - (chars - max(len(w['w']) for w in p))   # chars left for the longest word
        words = [w['w'] if len(w['w']) <= room else w['w'][:max(1, room - 1)] + '…' for w in p]
        hits = [(KW[norm(w['w'])][0], k) for k, w in enumerate(p) if norm(w['w']) in KW]
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(t)}</span>' + (' ' if k < len(p) - 1 else '') for k, t in enumerate(words))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" id="box{pi}" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'gsap.set("#box{pi}",{{rotation:{(-2, 1.5, -1, 2)[pi % 4]}}});tl.from("#box{pi}",{{scale:.55,duration:.2,ease:"back.out(3)"}},{s:.2f});\n'
        if hits:
            k = min(hits)[1]
            js += f'tl.to("#w{pi}_{k}",{{color:"{KW[norm(p[k]["w"])][1]}",scale:1.08,duration:.08}},{p[k]["start"]:.2f});\n'

    # ---------------- A-roll: gentle punches, hits (shake / pop-art flash-cut)
    js += 'tl.set("#a-roll",{transformOrigin:"50% 42%",scale:1,filter:"none"},0);\n'
    for k, p in enumerate(ph):
        js += f'tl.set("#a-roll",{{scale:{1.035 if k % 2 else 1}}},{p[0]["start"]:.2f});\n'

    def shake(sel, t, amp=16):
        return f'tl.fromTo("{sel}",{{x:{amp},y:{-amp // 2}}},{{x:0,y:0,duration:.45,ease:"elastic.out(1.2,.18)",immediateRender:false}},{t:.2f});\n'
    POP = 'contrast(1.9) saturate(2.6) hue-rotate(-25deg)'
    H = CT.get('hits', [])
    if not isinstance(H, list): fail('"hits" must be a list like [{"at_word": 8}]')
    for n, h in enumerate(H):
        if not isinstance(h, dict): fail(f'hit {n}: must be an object like {{"at_word": 8}}')
        t = wt(widx(h.get('at_word'), f'hit {n} at_word'))
        if h.get('shake', True): js += shake('#a-roll', t)
        if h.get('flash'):
            d = round(min(.28, DUR - t), 2)
            js += (f'tl.set("#a-roll",{{filter:"{POP}"}},{t});tl.set("#a-roll",{{filter:"none"}},{t + d:.2f});'
                   f'tl.set("#frame",{{borderColor:"{accent}"}},{t});tl.set("#frame",{{borderColor:"{BK}"}},{t + d:.2f});\n')

    # ---------------- beats
    BEATS = CT.get('beats', [])
    if not isinstance(BEATS, list): fail('"beats" must be a list')
    last = {'top': -1, 'bottom': -1}
    for n, b in enumerate(BEATS):
        w = f'beat {n}'
        if not isinstance(b, dict) or b.get('type') not in TOP_T + BOT_T:
            fail(f'{w}: "type" must be one of {", ".join(TOP_T + BOT_T)}')
        f, t = widx(b.get('from_word'), w + ' from_word'), widx(b.get('to_word'), w + ' to_word')
        if t < f: fail(f'{w}: to_word must be >= from_word')
        z = 'top' if b['type'] in TOP_T else 'bottom'
        if f <= last[z]: fail(f'{w}: overlaps the previous {z}-zone beat (from_word must be > {last[z]})')
        last[z] = t
        b['s'] = wt(f); b['e'] = wt(t + 1) if t + 1 < N else DUR
        if b['e'] - b['s'] < .8: fail(f'{w}: lasts only {b["e"] - b["s"]:.1f}s; cover more words (min 0.8s)')

    broll = ''

    def at(b, key, w, default):
        v = b.get(key)
        if v is None: return round(default, 2)
        i = widx(v, f'{w} {key}')
        if not b['from_word'] <= i <= b['to_word']: fail(f'{w}: {key} {i} must be between from_word and to_word')
        return wt(i)

    def need(b, key, w):
        v = b.get(key)
        if not v or not isinstance(v, str): fail(f'{w}: needs "{key}" (text)')
        return v

    def cut_in(cid, s, e, rot, frm='top'):
        """panel snaps in at an angled tilt, overshoots, then flies out (unless it lasts to the end)."""
        dy = -500 if frm == 'top' else 600
        j = f'gsap.set("#{cid}",{{rotation:{rot}}});tl.from("#{cid}",{{y:{dy},rotation:{rot * -4},scale:.7,duration:.32,ease:"back.out(1.7)"}},{s});\n'
        if e < DUR: j += f'tl.to("#{cid}",{{y:{dy},rotation:{rot * 3},duration:.22,ease:"power2.in"}},{e - .22:.2f});\n'
        return j

    def clip(cid, s, e, inner, style, track=2):
        return f'<div class="clip pa" id="{cid}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="{track}" style="{style}">{inner}</div>\n'

    tilt = {'top': (-3, 2, -2, 3, -2.5), 'bottom': (-2.5, 2, -2, 2.5, 2)}
    count = {'top': 0, 'bottom': 0}
    for n, b in enumerate(BEATS):
        ty, s, e, c = b['type'], b['s'], b['e'], f'b{n}'
        w = f'beat {n} ({ty})'
        z = 'top' if ty in TOP_T else 'bottom'
        rot = tilt[z][count[z] % 5]; count[z] += 1
        j = ''
        if ty == 'narrator':
            fs, t = fit(need(b, 'text', w), 68, 880, EM_B, 40, 4)
            bw = max(380, min(1000, int(len(t) * (fs * EM_B + 4)) + 110))
            broll += clip(c, s, e, f'<div class="nt" style="font-size:{fs}px">{esc(t)}</div>',
                          f'left:40px;top:60px;width:{bw}px;height:120px;background:{YE};{PANEL}', 3)
            j += cut_in(c, s, e, rot)
        elif ty == 'shutters':
            ts = at(b, 'at_word', w, s + (e - s) * .6)
            inner = f'<div style="position:absolute;inset:0;background:{HT},{CY}"></div>'
            for i, (x, col) in enumerate([(40, PK), (360, YE), (680, WH)]):
                inner += building(x, 60, 260, 200, col, BK if col != PK else YE)
                inner += f'<div id="{c}s{i}" style="position:absolute;left:{x}px;top:60px;width:272px;height:0;{SHUT};border:6px solid {BK};border-top:0"></div>'
                j += f'tl.to("#{c}s{i}",{{height:212,duration:.18,ease:"bounce.out"}},{ts + i * .12:.2f});\n'
            if b.get('burst'):
                inner += burst(f'{c}x', b['burst'], RD, 360, 230, 640, 70, 78, YE)
                j += f'tl.from("#{c}x",{{scale:0,rotation:-40,duration:.25,ease:"back.out(3)"}},{ts + .19:.2f});\n'
            broll += clip(c, s, e, inner, f'left:30px;top:40px;width:1020px;height:300px;{PANEL}')
            j += cut_in(c, s, e, rot) + shake('#' + c, ts + .04, 22)
        elif ty == 'peek':
            inner = (f'<div style="position:absolute;inset:0;background:{HT},{PK}"></div>{emoji(b.get("emoji", "👀"), 40, 40, 170, c + "e")}'
                     + bubble(c + 'b', need(b, 'bubble', w), 300, 40, 580, 200))
            j += (f'tl.fromTo("#{c}e",{{x:-30}},{{x:30,duration:.5,repeat:3,yoyo:true,ease:"sine.inOut",immediateRender:false}},{s + .2:.2f});'
                  f'tl.from("#{c}b",{{scale:0,duration:.22,ease:"back.out(3)"}},{s + .3:.2f});\n')
            broll += clip(c, s, e, inner, f'left:60px;top:50px;width:940px;height:280px;{PANEL}')
            j += cut_in(c, s, e, rot)
        elif ty == 'burst':
            shape = b.get('shape', 'star')
            if shape not in ('star', 'bubble'): fail(f'{w}: "shape" must be star or bubble')
            text = need(b, 'text', w)
            fill = color(b.get('fill'), w + ' fill', YE)
            if shape == 'star':
                inner = burst(c + 'x', text, fill, 560, 320, 0, 0, 140, color(b.get('text_color'), w + ' text_color', PK), .2)
                broll += clip(c, s, e, inner, 'left:260px;top:30px;width:560px;height:320px', 3)
                j += (f'tl.from("#{c}",{{scale:0,rotation:-30,duration:.28,ease:"back.out(2.6)"}},{s});'
                      f'tl.to("#{c}",{{scale:1.08,duration:.3,repeat:3,yoyo:true,ease:"sine.inOut"}},{s + .35:.2f});\n')
            else:
                inner = bubble(c + 'x', text, 0, 0, 620, 230, fill, color(b.get('text_color'), w + ' text_color', BK))
                broll += clip(c, s, e, inner, 'left:230px;top:70px;width:620px;height:260px', 3)
                j += f'tl.from("#{c}",{{scale:0,rotation:-15,duration:.25,ease:"back.out(3)"}},{s});\n'
            if e < DUR: j += f'tl.to("#{c}",{{scale:0,duration:.18,ease:"power2.in"}},{e - .18:.2f});\n'
        elif ty == 'shout':
            fs, t = fit(need(b, 'text', w), 190, 820, EM_L, 70)
            mk = esc(str(b.get('marks', '?'))[:2])
            inner = (f'<div style="position:absolute;inset:0;background:{HT},{CY}"></div>'
                     f'<div class="bt" id="{c}k" style="font-size:{fs}px;color:{YE};-webkit-text-stroke:8px {BK};text-shadow:10px 10px 0 {PK}">{esc(t)}</div>'
                     + ''.join(f'<div class="qm" id="{c}q{i}" style="left:{x}px;top:{y}px">{mk}</div>' for i, (x, y) in enumerate(((20, 10), (880, 140), (40, 170), (900, -10)))))
            broll += clip(c, s, e, inner, f'left:40px;top:40px;width:1000px;height:300px;{PANEL}')
            j += cut_in(c, s, e, rot) + f'tl.from("#{c}k",{{scale:2.2,duration:.2,ease:"power4.out"}},{s});' + ''.join(
                f'tl.fromTo("#{c}q{i}",{{y:0}},{{y:-30,duration:.25,repeat:5,yoyo:true,ease:"sine.inOut",immediateRender:false}},{s + .2 + i * .1:.2f});' for i in range(4)) + '\n'
        elif ty == 'wobble':
            tb = at(b, 'at_word', w, s + .22)
            pic = emoji(b['emoji'], 130, 60, 260) if b.get('emoji') else building(0, 0, 260, 330, PK, YE)
            inner = f'<div style="position:absolute;inset:0;background:{HT},{YE}"></div>'
            inner += f'<div id="{c}t" style="position:absolute;left:150px;top:40px;width:260px;height:330px">{pic}</div>'
            inner += ''.join(f'<div style="position:absolute;left:{x}px;top:{y}px;width:{l}px;height:8px;background:{BK};border-radius:4px"></div>'
                             for x, y, l in ((90, 110, 40), (70, 170, 60), (90, 230, 40), (430, 110, 40), (430, 170, 60), (430, 230, 40)))
            inner += bubble(c + 'b', need(b, 'bubble', w), 540, 80, 420, 200, WH, color(b.get('bubble_color'), w + ' bubble_color', PK))
            j += (f'tl.fromTo("#{c}t",{{rotation:-7}},{{rotation:7,duration:.16,repeat:7,yoyo:true,ease:"sine.inOut",transformOrigin:"50% 100%",immediateRender:false}},{s + .12:.2f});'
                  f'tl.from("#{c}b",{{scale:0,duration:.22,ease:"back.out(3)"}},{tb});\n')
            broll += clip(c, s, e, inner, f'left:40px;top:1440px;width:1000px;height:420px;{PANEL}')
            j += cut_in(c, s, e, rot, 'bot')
        elif ty == 'rise':
            inner = f'<div style="position:absolute;inset:0;background:{HT},{CY}"></div>'
            for i, hgt in enumerate([90, 150, 220, 300]):
                inner += f'<div id="{c}h{i}" style="position:absolute;left:{70 + i * 110}px;bottom:30px;width:80px;height:{hgt}px;background:{YE};border:6px solid {BK};box-shadow:6px 6px 0 {BK}"></div>'
                j += f'tl.from("#{c}h{i}",{{height:0,duration:.3,ease:"back.out(2)"}},{s + .2 + i * .15:.2f});\n'
            inner += (emoji(b['emoji'], 510, 90, 220) if b.get('emoji') else
                      f'<div style="position:absolute;left:520px;top:30px;width:200px;height:350px">{building(0, 0, 200, 350, PK, YE)}</div>')
            inner += emoji('✨', 640, 10, 90, c + 'p')
            j += f'tl.fromTo("#{c}p",{{scale:.6}},{{scale:1.3,duration:.25,repeat:7,yoyo:true,immediateRender:false}},{s + .3:.2f});\n'
            if b.get('burst'):
                inner += burst(c + 'x', b['burst'], YE, 300, 220, 690, 150, 64, PK, .5)
                j += f'tl.from("#{c}x",{{scale:0,rotation:30,duration:.25,ease:"back.out(3)"}},{at(b, "at_word", w, max(s + .9, e - .6))});\n'
            broll += clip(c, s, e, inner, f'left:40px;top:1440px;width:1000px;height:420px;{PANEL}')
            j += cut_in(c, s, e, rot, 'bot')
        elif ty == 'story':
            fr = b.get('frames')
            if not isinstance(fr, list) or not 2 <= len(fr) <= 3: fail(f'{w}: "frames" must be a list of 2-3 frames')
            tc = at(b, 'crash_at_word', w, e - .5) if b.get('crash') else None
            x0 = (1080 - (len(fr) * 320 + (len(fr) - 1) * 24)) // 2
            strip = ''
            for i, m in enumerate(fr):
                if not isinstance(m, dict): fail(f'{w} frame {i}: must be an object')
                pic, txt, lab = m.get('picture', 'grow'), str(m.get('text', '')), str(m.get('label', ''))
                t = at({**b, 'at_word': m.get('at_word')}, 'at_word', f'{w} frame {i}', s + .06 + (e - s) * .3 * i)
                mid = f'{c}m{i}'
                lf, lt = fit(lab, 46, 290, EM_B, 26, 3)
                if pic == 'grow':
                    tf, tt = fit(txt, 96, 270, EM_L, 40)
                    body = (f'<div style="position:absolute;inset:0;background:{HT},{YE}"></div>{building(90, 140, 140, 220, PK, YE)}'
                            f'<div id="{mid}a" class="mt" style="left:30px;top:40px;font-size:{tf}px;color:{GN}">{esc(tt)}</div>')
                    j += f'tl.from("#{mid}a",{{y:60,opacity:0,duration:.4,ease:"back.out(2)"}},{t + .2:.2f});'
                elif pic == 'clock':
                    tf, tt = fit(txt, 50, 280, EM_L, 26)
                    body = (f'<div style="position:absolute;inset:0;background:{HT},{CY}"></div>'
                            f'<div style="position:absolute;left:70px;top:60px;width:180px;height:180px;border-radius:50%;background:{WH};border:8px solid {BK}">'
                            f'<div id="{mid}h" style="position:absolute;left:79px;top:20px;width:8px;height:70px;background:{BK};transform-origin:50% 100%"></div></div>'
                            f'<div class="bt" style="top:250px;height:auto;font-size:{tf}px;color:{PK};-webkit-text-stroke:3px {BK}">{esc(tt)}</div>')
                    j += f'tl.to("#{mid}h",{{rotation:1080,duration:1.0,ease:"power1.inOut"}},{t + .06:.2f});'
                elif pic == 'shutter':
                    tf, tt = fit(txt, 70, 280, EM_L, 30)
                    ts = tc if tc is not None else t + .5
                    body = (f'<div style="position:absolute;inset:0;background:{HT},{PK}"></div>{building(70, 120, 180, 230, YE, BK)}'
                            f'<div id="{mid}s" style="position:absolute;left:70px;top:120px;width:192px;height:0;{SHUT};border:6px solid {BK};border-top:0"></div>'
                            f'<div id="{mid}x" class="bt" style="top:40px;height:auto;font-size:{tf}px;color:{RD};-webkit-text-stroke:3px {BK}">{esc(tt)}</div>')
                    j += (f'tl.to("#{mid}s",{{height:242,duration:.28,ease:"bounce.out"}},{ts:.2f});'
                          f'tl.from("#{mid}x",{{scale:3,opacity:0,duration:.18,ease:"power4.out"}},{ts + .06:.2f});')
                else:
                    tf, tt = fit(txt, 54, 280, EM_L, 26)
                    body = (f'<div style="position:absolute;inset:0;background:{HT},{(YE, CY, PK)[i]}"></div>'
                            f'{emoji(pic, 80, 50, 150, mid + "e")}'
                            f'<div class="bt" style="top:240px;height:auto;font-size:{tf}px;color:{(PK, PK, YE)[i]};-webkit-text-stroke:3px {BK}">{esc(tt)}</div>')
                    j += f'tl.from("#{mid}e",{{scale:0,rotation:-20,duration:.3,ease:"back.out(2.5)"}},{t + .15:.2f});'
                body += f'<div class="ml" style="font-size:{lf}px">{esc(lt)}</div>'
                strip += f'<div class="mp" id="{mid}" style="left:{x0 + i * 344}px;height:390px">{body}</div>'
                j += f'gsap.set("#{mid}",{{rotation:{(-2, 1.5, -1.5)[i]}}});tl.from("#{mid}",{{y:520,scale:.6,duration:.3,ease:"back.out(1.8)"}},{t});\n'
            if tc is not None:
                strip += burst(c + 'x', b['crash'], YE, 420, 260, 560, -30, 86, RD, .1)
                j += (f'tl.set("#{c}x",{{opacity:0}},0);tl.fromTo("#{c}x",{{opacity:0,scale:0,rotation:-25}},'
                      f'{{opacity:1,scale:1,rotation:-8,duration:.22,ease:"back.out(3)",immediateRender:false}},{tc + .02:.2f});\n'
                      + shake('#' + c, tc + .02, 26))
            broll += clip(c, s, e, strip, 'left:0;top:1405px;width:1080px;height:470px')
            if e < DUR: j += f'tl.to("#{c}",{{y:600,duration:.22,ease:"power2.in"}},{e - .22:.2f});\n'
        elif ty == 'versus':
            ll, rl = need(b, 'left_label', w), need(b, 'right_label', w)
            tr = at(b, 'right_at_word', w, s + (e - s) * .6)
            tr = max(tr, s + .4)
            tg = at(b, 'left_burst_at_word', w, s + .5)
            lf, lt = fit(ll, 46, 440, EM_B, 26, 3); rf, rt = fit(rl, 46, 440, EM_B, 26, 3)
            lu = f'<div style="position:absolute;inset:0;background:{HT},{YE}"></div><div class="ml" style="top:16px;bottom:auto;font-size:{lf}px">{esc(lt)}</div>'
            lu += (emoji(b['left_emoji'], 160, 120, 200) if b.get('left_emoji') else
                   f'{building(150, 90, 190, 290, PK, YE)}<div style="position:absolute;left:330px;top:90px;font-size:80px">✨</div>')
            da = f'<div style="position:absolute;inset:0;background:{HT},#7a7a7a"></div><div class="ml" style="top:16px;bottom:auto;font-size:{rf}px">{esc(rt)}</div>'
            da += (emoji(b['right_emoji'], 160, 120, 200) if b.get('right_emoji') else
                   f'<svg style="position:absolute;left:60px;top:90px" width="360" height="290" viewBox="0 0 360 290"><rect x="80" y="4" width="190" height="282" fill="#bbb" stroke="{BK}" stroke-width="7"/>'
                   f'<path d="M175 4 L150 70 L195 110 L140 180 L185 230 L160 286" fill="none" stroke="{BK}" stroke-width="7"/>'
                   f'<path d="M85 120 L130 140 M270 70 L230 95 L250 120" fill="none" stroke="{BK}" stroke-width="5"/></svg>'
                   f'<div style="position:absolute;left:20px;top:110px;font-size:80px">🕸️</div><div style="position:absolute;left:330px;top:250px;font-size:100px">🫥</div>')
            j += (f'gsap.set("#{c}l",{{rotation:-1.5}});gsap.set("#{c}r",{{rotation:1.5}});'
                  f'tl.from("#{c}l",{{x:-700,duration:.3,ease:"back.out(1.6)"}},{s});tl.from("#{c}r",{{x:700,rotation:20,duration:.3,ease:"back.out(1.6)"}},{tr});\n')
            if b.get('left_burst'):
                lu += burst(c + 'g', b['left_burst'], CY, 230, 170, 10, 200, 62, BK, .3)
                j += f'tl.from("#{c}g",{{scale:0,duration:.22,ease:"back.out(3)"}},{max(tg, s + .3):.2f});\n'
            if b.get('right_burst'):
                da += burst(c + 'q', b['right_burst'], WH, 280, 170, 200, 40, 48, RD, .6)
                j += f'tl.from("#{c}q",{{scale:0,duration:.22,ease:"back.out(3)"}},{tr + .2:.2f});\n'
            inner = f'<div class="mp" id="{c}l" style="left:20px;width:490px">{lu}</div><div class="mp" id="{c}r" style="left:550px;width:490px">{da}</div>'
            broll += clip(c, s, e, inner, 'left:0;top:1420px;width:1080px;height:470px')
            if e < DUR: j += f'tl.to("#{c}",{{y:600,duration:.22,ease:"power2.in"}},{e - .22:.2f});\n'
        elif ty == 'flyaway':
            inner = f'<div style="position:absolute;inset:0;background:{HT},{PK}"></div>{emoji(b.get("emoji", "👛"), 90, 120, 200)}'
            for i, (x, y) in enumerate(((260, 60), (360, 160), (220, 230), (420, 40), (330, 300))):
                inner += emoji(b.get('flying', '💸'), x, y, 90, f'{c}f{i}')
                j += f'tl.from("#{c}f{i}",{{x:-160,y:60,scale:0,rotation:-40,duration:.5,ease:"power2.out"}},{s + .2 + i * .2:.2f});\n'
            if b.get('burst'):
                tk = at(b, 'at_word', w, max(s + .5, e - .3))
                inner += burst(c + 'x', b['burst'], YE, 420, 330, 540, 30, 150, RD, .25)
                j += (f'tl.set("#{c}x",{{opacity:0}},0);tl.fromTo("#{c}x",{{opacity:0,scale:2.5,rotation:20}},'
                      f'{{opacity:1,scale:1,rotation:-6,duration:.14,ease:"power4.out",immediateRender:false}},{tk - .05:.2f});\n' + shake('#' + c, tk - .05, 20))
            broll += clip(c, s, e, inner, f'left:40px;top:1440px;width:1000px;height:420px;{PANEL}')
            j += cut_in(c, s, e, rot, 'bot')
        js += j

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#frame{{position:absolute;inset:0;border:14px solid {BK};outline:6px solid {WH};outline-offset:-20px;pointer-events:none}}
.pa{{position:absolute}}
.cap{{position:absolute;left:0;top:1215px;width:1080px;display:flex;justify-content:center;text-align:center}}
.box{{max-width:1000px;padding:8px 34px 4px;background:{WH};border:7px solid {BK};box-shadow:12px 12px 0 {accent};font-family:"Bangers",cursive;font-size:84px;line-height:1.05;letter-spacing:3px;color:{BK};text-transform:uppercase;white-space:nowrap;overflow:hidden}}
.w{{display:inline-block;margin:0 6px}}
.nt{{position:absolute;inset:0;display:flex;align-items:center;padding-left:30px;font-family:"Bangers",cursive;font-size:68px;letter-spacing:4px;color:{BK};white-space:nowrap}}
.bt{{position:absolute;left:0;top:0;width:100%;height:100%;display:flex;align-items:center;justify-content:center;text-align:center;font-family:"Luckiest Guy",cursive;line-height:1;white-space:nowrap;-webkit-text-stroke:3px {BK};paint-order:stroke fill}}
.mt{{position:absolute;font-family:"Luckiest Guy",cursive;white-space:nowrap;line-height:1;-webkit-text-stroke:4px {BK};paint-order:stroke fill}}
.bub{{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;white-space:nowrap;border:7px solid {BK};border-radius:50%;box-shadow:10px 10px 0 {BK};font-family:"Bangers",cursive;font-size:70px;letter-spacing:3px;color:{BK};line-height:1}}
.mp{{position:absolute;top:20px;width:320px;height:420px;border:8px solid {BK};box-shadow:12px 12px 0 {BK};overflow:hidden;background:{WH}}}
.ml{{position:absolute;left:0;bottom:22px;width:100%;text-align:center;font-family:"Bangers",cursive;font-size:46px;letter-spacing:3px;color:{BK};white-space:nowrap}}
.qm{{position:absolute;font-family:"Luckiest Guy",cursive;font-size:110px;color:{PK};-webkit-text-stroke:5px {BK};line-height:1}}'''

    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(video)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{broll}{caps}<div class="clip" id="frame" data-start="0" data-duration="{DUR}" data-track-index="8"></div>
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(BEATS)} beats')


if __name__ == '__main__':
    main()
