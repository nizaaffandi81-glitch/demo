#!/usr/bin/env python3
"""Style 105: neon night / glitch talking-head edit.
Full-frame speaker with glowing neon signs: a top strip (above the head) and a lower card (below the chin).
Optional synthwave splits (scene on top, speaker below) with RGB-split glitch transitions in and out.
Neon-glow captions with one coloured keyword per phrase. All flicker is explicit tl.set (seek-safe).

Usage (from the project root):
  python3 scripts/make_105.py --words assets/words.json --content content/105.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e105.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word", ...) are 0-based indexes into words.json "words".
A sign/split lasts from the start of from_word until the start of word to_word+1 (or the end of the clip).
Colours look like "#ff2bd6". Neon palette: pink #ff2bd6, cyan #2de2ff, lime #b6ff2e, red #ff3355, amber #ffc53d.
{
  "accent": "#b6ff2e",                     # colour of words listed in "keywords" (default lime)
  "keywords": ["wow", "hebat"],            # highlighted in the accent colour (case/punctuation ignored)
  "keyword_colors": {"tutup": "#ff3355"},  # words with their own colour. One keyword per caption phrase:
                                           # keyword_colors win (in the order written), then "keywords".
  "splits": [ {...} ],                     # synthwave scenes, speaker drops to the bottom half
  "signs":  [ {...} ]                      # neon signs over the full-frame speaker
}

SPLIT fields (all optional except from_word/to_word; min 2 s; no overlap with each other or with signs):
  {"from_word": 12, "to_word": 31,
   "sign": "COMPANY", "sign_at_word": 14,     # neon tower rises with this sign on it (default: early)
   "chart": "up" | "down" | "none",           # neon bar chart on the right (default "up")
   "chart_at_word": 24,
   "big_word": "WOW", "big_at_word": 27,      # huge flickering word at the top (optional)
   "hit_at_words": [30, 31]}                  # RGB glitch hits on the big word; arrow at the first, stars at the last

SIGN fields: "place": "top" (strip y60-360, above the head) or "bottom" (card y1200-1560, under the chin),
"type", "from_word", "to_word", "color" (frame colour; each type has a default). Min 1 s.
Signs on the same place must not overlap; a top and a bottom sign may run at the same time.
Sign types and their own fields:
  trend     label + a wobbly line drawing across.  "label": "SITUASI SEMASA", "direction": "down"|"up",
            "line_color" (default red for down, lime for up).
  headline  one big glowing word with glitch hits. "word": "KENAPA?", "hit_at_words": [46, 48],
            optional "label" (small line above), optional "before": "PUNCA #1" (shown first; then "word"
            replaces it at "at_word" and the frame turns "word_color").
  steps     2-4 labels shown one after another over a segment bar. "label": "MASA BERLALU",
            "steps": ["+1 TAHUN", "+2 TAHUN"], "at_words": [35, 37] (default: evenly spread),
            optional "end_at_word": 45 (everything turns "end_color", default red).
  skyline   six neon buildings. "label": "BANYAK COMPANY", "die_at_word": 8 (three lights die, ✕ marks),
            "shake_at_word": 10 (two buildings wobble). Both optional.
  switch    neon sign that buzzes and dies into another word. "from_text": "OPEN", "to_text": "CLOSED",
            "at_word": 45, "to_color" (default red).
  versus    two boxes. "left_label", "left_value", "left_note" (optional, e.g. "★★★★★"), "left_at_word",
            "right_label", "right_value", "right_note", "right_at_word" (right box appears then),
            "left_color" (default lime), "right_color" (default pink).
  counter   big number counting up with dropping coins. "label": "KOS BULANAN", "from": 0, "to": 1850000,
            "prefix": "RM ", "suffix": "", "decimals": 0, "at_word" (count start), "hit_at_word" (glitch hit),
            "coin": "RM" (text on the coins, default the prefix or "$").
Text rules: big texts shrink to fit their box down to a minimum size, then are cut with "…".
Labels are cut to 30 characters, versus values to 8, steps to 12. Captions are max 4 words; in a split
they shrink to stay on one line.
"""
import argparse, html, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 1000                     # split: neon scene 0-1000, speaker 1000-1920
M, B, L, RED, AMB = '#ff2bd6', '#2de2ff', '#b6ff2e', '#ff3355', '#ffc53d'
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
SIGN_TYPES = ('trend', 'headline', 'steps', 'skyline', 'switch', 'versus', 'counter')
DEFAULT_COLOR = dict(trend=B, headline=M, steps=B, skyline=M, switch=L, versus=None, counter=RED)


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0):
    """One-line font size for `text` in `width` px (em = average glyph width; Orbitron/Bungee ~0.8)."""
    return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def fitcut(text, max_px, width, em, min_px):
    fs = fit(text, max_px, width, em, min_px)
    return fs, cut(text, max(2, int(width / (fs * em))))
def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3355", got {v!r}')
    return v
def tg(c, s=1.0):   # neon text glow: white-ish core + coloured halo
    return f'0 0 {3*s:.0f}px #fff,0 0 {10*s:.0f}px {c},0 0 {24*s:.0f}px {c},0 0 {48*s:.0f}px {c}'
def bg(c):          # neon tube box glow
    return f'0 0 8px {c},0 0 22px {c},inset 0 0 12px {c}'
def rgb(c):         # chromatic split for a glitch hit
    return f'-9px 0 0 {M},9px 0 0 {B},0 0 20px {c}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e105.html'))
    a = ap.parse_args()
    clip_name = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip_name)): sys.exit(f'clip {clip_name} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                               'csv=p=0', os.path.join(ENGINE, clip_name)]).decode().strip()), 3)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N:
            fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 3)
    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = color(CT.get('accent'), 'accent', L)
    kc = CT.get('keyword_colors', {})
    if not isinstance(kc, dict): fail('"keyword_colors" must be an object like {"tutup": "#ff3355"}')
    kwl = CT.get('keywords', [])
    if not isinstance(kwl, list): fail('"keywords" must be a list of words')
    PRI = [(norm(k), color(v, f'keyword_colors.{k}', accent)) for k, v in kc.items()] + [(norm(k), accent) for k in kwl]

    J = []
    def S(sel, props, t): J.append(f'tl.set("{sel}",{{{props}}},{max(0, t):.3f});')
    def flick_on(sel, t, pat=((0, 1), (.04, .15), (.08, 1), (.13, .3), (.18, 1)), init=0):
        S(sel, f'opacity:{init}', 0)
        for dt, o in pat: S(sel, f'opacity:{o}', t + dt)
    def flick_out(sel, t): [S(sel, f'opacity:{o}', t + dt) for dt, o in ((0, .3), (.04, 1), (.08, .1), (.12, 0))]
    def hit(sel, t, c, base):
        S(sel, f'textShadow:"{rgb(c)}",x:-6', t); S(sel, 'x:5', t + .05); S(sel, f'textShadow:"{base}",x:0', t + .11)
    def card_in(sel, t):
        flick_on(sel, t)
        for dt, x in ((0, -24), (.05, 16), (.1, -8), (.16, 0)): S(sel, f'x:{x}', t + dt)

    def span(p, where, min_s):
        f, t = widx(p.get('from_word'), where + ' from_word'), widx(p.get('to_word'), where + ' to_word')
        if t < f: fail(f'{where}: to_word must be >= from_word')
        s = max(.15, wt(f)) if f == 0 else wt(f)
        e = wt(t + 1) if t + 1 < N else DUR
        if e - s < min_s: fail(f'{where}: lasts only {e - s:.1f}s; cover more words (min {min_s}s)')
        return s, e

    def at(p, key, where, s, e, default):
        v = p.get(key)
        if v is None: return round(default, 3)
        i = widx(v, f'{where} {key}')
        if not p['from_word'] <= i <= p['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
        return wt(i)

    def at_list(p, key, where, s, e):
        v = p.get(key, [])
        if not isinstance(v, list): fail(f'{where}: "{key}" must be a list of word numbers')
        out = []
        for x in v:
            i = widx(x, f'{where} {key}')
            if not p['from_word'] <= i <= p['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
            out.append(wt(i))
        return out

    # ---------------- splits + signs: validate and time
    SP = CT.get('splits', [])
    SG = CT.get('signs', [])
    if not isinstance(SP, list): fail('"splits" must be a list')
    if not isinstance(SG, list): fail('"signs" must be a list')
    SPLITS = []
    for n, p in enumerate(SP):
        if not isinstance(p, dict): fail(f'split {n}: must be an object {{...}}')
        p['s'], p['e'] = span(p, f'split {n}', 2.0)
        SPLITS.append((p['s'], p['e']))
    SPLITS.sort()
    for (s0, e0), (s1, e1) in zip(SPLITS, SPLITS[1:]):
        if s1 < e0: fail(f'splits overlap around {s1:.1f}s; give each split its own words')
    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    for n, g in enumerate(SG):
        w = f'sign {n}'
        if not isinstance(g, dict): fail(f'{w}: must be an object {{...}}')
        if g.get('place') not in ('top', 'bottom'): fail(f'{w}: "place" must be top or bottom')
        if g.get('type') not in SIGN_TYPES: fail(f'{w}: "type" must be one of {", ".join(SIGN_TYPES)}')
        g['s'], g['e'] = span(g, w, 1.0)
        if any(g['s'] < e and s < g['e'] for s, e in SPLITS): fail(f'{w}: overlaps a split; signs only show in full-frame')
    for place in ('top', 'bottom'):
        ss = sorted((g for g in SG if g['place'] == place), key=lambda g: g['s'])
        for g0, g1 in zip(ss, ss[1:]):
            if g1['s'] < g0['e']: fail(f'two {place} signs overlap (words {g0["from_word"]}-{g0["to_word"]} and {g1["from_word"]}-{g1["to_word"]})')
    BREAKS = sorted({x for s in SPLITS for x in s})

    # ---------------- words -> phrases (<=4 words, pause, punctuation, sentence start, layout break)
    ws = []
    for w in RAW:
        t = re.sub(r'[.,?!…]+$', '', w['w']).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end'], brk=bool(re.search(r'[,.?!…]$', w['w']))); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', w['w']))))
    ph, cur = [], []
    for w in ws:
        if cur:
            gap = w['start'] - cur[-1]['end'] > 0.3
            cross = any(cur[0]['start'] < b <= w['start'] for b in BREAKS)
            sent = w['w'][:1].isupper()
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross or sent: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .35) if pi + 1 < len(ph) else DUR
        nb = [b for b in BREAKS if s < b]
        if nb: e = min(e, nb[0])              # a split-position caption never survives into full-frame (face)
        e = min(e, DUR)
        if e - s < .05: e = s + .05
        sp = is_split(s)
        if sp:   # one line in splits so it never touches the speaker's head
            fs = fit('x' * (sum(len(w['w']) for w in p) + 2 * len(p)), 74, 950, .52, 36)
        else:
            fs = fit('x' * max(len(w['w']) for w in p), 74, 900, .52, 36)
        hl = next(((w, c) for k, c in PRI for w in p if norm(w['w']) == k), None)
        sps = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span>' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="9" '
                 f'style="top:{862 if sp else 1606}px"><div class="box" id="box{pi}" style="font-size:{fs}px{";white-space:nowrap" if sp else ""}">{sps}</div></div>\n')
        J.append(f'tl.from("#box{pi}",{{opacity:0,scale:.9,duration:.12,ease:"power2.out"}},{s:.2f});')
        if hl:
            w, c = hl
            J.append(f'tl.to("#w{pi}_{p.index(w)}",{{color:"{c}",textShadow:"0 0 2px #fff,0 0 14px {c},0 0 30px {c}",duration:.05}},{w["start"]:.2f});')

    # ---------------- A-roll: layout + zoom punches on full-frame phrases
    S('#a-roll', 'transformOrigin:"50% 35%",scale:1,top:0,height:1920,objectPosition:"50% 50%"', 0)
    for k, p in enumerate(ph):
        if not is_split(p[0]['start']): S('#a-roll', f'scale:{1.05 if k % 2 else 1}', p[0]['start'])
    for s, e in SPLITS:
        S('#a-roll', f'top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 35%",scale:1', s)
        if e < DUR: S('#a-roll', 'top:0,height:1920,objectPosition:"50% 50%"', e)

    els = []
    def clip(cid, s, e, cls, inner, style='', track=3):
        els.append(f'<div class="clip {cls}" id="{cid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="{track}" style="{style}">{inner}</div>')

    # ---------------- glitch transitions at every split edge
    BANDS = [(120, 70, M, 60), (330, 40, B, -90), (610, 110, M, 120), (900, 30, L, -60), (1180, 90, B, 80), (1420, 50, M, -130), (1690, 80, B, 50)]
    edges = sorted({x for s, e in SPLITS for x in (s, e) if .15 < x < DUR - .25})
    for gi, t in enumerate(edges):
        s0 = t - .12
        inner = ''.join(f'<div class="bd" id="g{gi}b{i}" style="top:{y}px;height:{h}px;background:{c}"></div>' for i, (y, h, c, _) in enumerate(BANDS))
        inner += f'<div class="scan"></div><div class="fl" id="g{gi}f"></div>'
        clip(f'gl{gi}', s0, t + .2, 'gl', inner, track=8)
        for step, dt in enumerate((0, .05, .1, .15, .22)):
            for i, (_, _, _, x) in enumerate(BANDS):
                sgn = 1 if (i + step) % 2 else -1
                S(f'#g{gi}b{i}', f'x:{x * sgn * (1 - step * .2):.0f},opacity:{.55 if (i + step) % 3 else .25}', s0 + dt)
        S(f'#g{gi}f', 'opacity:.55', s0 + .1); S(f'#g{gi}f', 'opacity:0', s0 + .16)
        S('#a-roll', 'x:28,filter:"hue-rotate(110deg) saturate(2.2)"', s0)
        S('#a-roll', 'x:-18', s0 + .07); S('#a-roll', 'x:10,filter:"hue-rotate(-60deg) saturate(1.6)"', s0 + .15)
        S('#a-roll', 'x:0,filter:"none"', t + .2)

    # ---------------- SPLIT scenes: synthwave sky, scrolling grid floor, neon tower, bar chart, big word
    for n, p in enumerate(sorted(SP, key=lambda p: p['s'])):
        w, s0, s1, q = f'split {n}', p['s'], p['e'], f'x{n}'
        chart = p.get('chart', 'up')
        if chart not in ('up', 'down', 'none'): fail(f'{w}: "chart" must be up, down or none')
        tT = at(p, 'sign_at_word', w, s0, s1, s0 + .6)
        tC = at(p, 'chart_at_word', w, s0, s1, s0 + (s1 - s0) * .45)
        big = str(p.get('big_word', '') or '')
        tB = at(p, 'big_at_word', w, s0, s1, s0 + (s1 - s0) * .6)
        hits = at_list(p, 'hit_at_words', w, s0, s1)
        sign = str(p.get('sign', '') or '')
        fy = int(400 * (s1 - s0) / 5.5 / 100 + 1) * 100      # grid scroll distance (same speed as the original)
        wins = ''.join(f'<div class="wn" id="{q}w{r}_{c}" style="left:{26 + c * 60}px;top:{60 + r * 52}px;width:30px;height:28px;opacity:.12"></div>' for r in range(5) for c in range(4))
        inner = (f'<div class="sky"></div><div class="sun"></div>'
                 f'<div class="flr"><div class="fp"><div class="fg" id="{q}fg" style="top:-{fy}px;height:{2000 + fy}px"></div></div><div class="fz"></div></div><div class="hz"></div>'
                 f'<div class="tw" id="{q}tw">{wins}</div>')
        if sign:
            fs, txt = fitcut(sign.upper(), 44, 300, .8, 20)
            inner += f'<div class="sg" id="{q}ts" style="left:90px;top:{248 - fs // 2}px;width:320px;font-size:{fs}px;color:{B};text-shadow:{tg(B,.6)}">{esc(txt)}</div>'
        if chart != 'none':
            hs = [(40, 180), (60, 250), (50, 310), (80, 380)]
            if chart == 'down': hs = [(h1, h0) for h0, h1 in hs[::-1]]     # start tall, shrink
            inner += ('<div style="position:absolute;left:0;top:0;width:1080px;height:600px;overflow:hidden">' +
                      ''.join(f'<div class="br" id="{q}b{i}" style="left:{605 + i * 100}px;top:{600 - max(h)}px;height:{max(h)}px"></div>' for i, h in enumerate(hs)) + '</div>')
            ac = L if chart == 'up' else RED
            inner += f'<div class="sg" id="{q}ar" style="left:905px;top:150px;width:80px;font-size:70px;color:{ac};text-shadow:{tg(ac,.6)}">{"▲" if chart == "up" else "▼"}</div>'
            for i, (h0, h1) in enumerate(hs):
                S(f'#{q}b{i}', f'y:{max(h0, h1) - h0}', 0)
                J.append(f'tl.to("#{q}b{i}",{{y:{max(h0, h1) - h1},duration:1.2,ease:"power2.out"}},{tC + i * .12:.2f});')
            flick_on(f'#{q}ar', hits[0] if hits else tC + .9)
        if big:
            fs, txt = fitcut(big.upper(), 150, 760, .8, 50)   # narrow: keeps clear of the chart arrow
            inner += f'<div class="sg" id="{q}bw" style="left:0;top:{115 - fs // 2}px;width:1080px;font-family:Bungee;font-size:{fs}px;color:#fff;text-shadow:{tg(M,1.2)}">{esc(txt)}</div>'
            flick_on(f'#{q}bw', tB)
            for t in hits: hit(f'#{q}bw', max(t, tB + .2), M, tg(M, 1.2))
        tS = hits[-1] if hits else (tB + .5 if big else None)
        if tS is not None and tS < s1 - .2:
            inner += ''.join(f'<div class="sg" id="{q}st{i}" style="left:{x}px;top:{y}px;width:80px;font-size:60px;color:{L};text-shadow:{tg(L,.6)}">✦</div>'
                             for i, (x, y) in enumerate([(210, 60), (790, 50), (300, 175), (720, 190)]))
            for i in range(4):
                S(f'#{q}st{i}', 'opacity:0', 0)
                J.append(f'tl.fromTo("#{q}st{i}",{{scale:0,opacity:0}},{{scale:1,opacity:1,duration:.2,ease:"back.out(3)",immediateRender:false}},{tS + i * .06:.2f});')
        clip(f'sp{n}', s0, s1, 'spn', inner, track=2)
        J.append(f'tl.fromTo("#{q}fg",{{y:0}},{{y:{400 * (s1 - s0) / 5.5:.0f},duration:{s1 - s0:.2f},ease:"none",immediateRender:false}},{s0:.2f});')
        J.append(f'tl.from("#{q}tw",{{scaleY:0,transformOrigin:"50% 100%",duration:.45,ease:"power3.out"}},{tT:.2f});')
        if sign: flick_on(f'#{q}ts', tT + .38)
        order = [(r, c) for r in range(4, -1, -1) for c in range(4)]
        step = min(.068, max(.02, (s1 - tT - .9) / 20))
        for k, (r, c) in enumerate(order): S(f'#{q}w{r}_{c}', 'opacity:1', tT + .68 + k * step)

    # ---------------- SIGNS
    def txt_of(g, key, where):
        v = g.get(key)
        if v is None or str(v) == '': fail(f'{where}: needs "{key}"')
        return str(v).upper()

    for n, g in enumerate(SG):
        typ, s, e = g['type'], g['s'], g['e']
        w, q = f'sign {n} ({typ})', f's{n}'
        col = color(g.get('color'), w + ' color', DEFAULT_COLOR[typ])
        top = g['place'] == 'top'
        cls = 'ts' if top else 'lc'
        style = f'border-color:{col};box-shadow:{bg(col)}' if col else ''
        label = cut(str(g.get('label', '') or '').upper(), 30)
        lf, lt = fitcut(label, 40, 860, 1.15, 22)      # centred strip label (Orbitron + 8px letter-spacing)
        cf, ct = fitcut(label, 30, 860, 1.15, 18)      # small corner label (6px letter-spacing)

        if typ == 'trend':
            d = g.get('direction', 'down')
            if d not in ('down', 'up'): fail(f'{w}: "direction" must be down or up')
            lc = color(g.get('line_color'), w + ' line_color', RED if d == 'down' else L)
            pts = [(0, 40), (90, 30), (170, 60), (250, 45), (330, 90), (410, 70), (490, 110), (570, 85), (650, 120), (740, 100), (840, 132)]
            if d == 'up': pts = [(x, 172 - y) for x, y in pts]
            yl = 120 if label else 90
            inner = (f'<div class="tl" style="top:42px;font-size:{lf}px;color:{col};text-shadow:{tg(col,.6)}">{esc(lt)}</div>' if label else '')
            inner += (f'<svg id="{q}l" style="position:absolute;left:60px;top:{yl}px" width="840" height="140" viewBox="0 0 840 140">'
                      f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="{lc}" stroke-width="7" stroke-linejoin="round" '
                      f'style="filter:drop-shadow(0 0 6px {lc}) drop-shadow(0 0 14px {lc})"/></svg>')
            S(f'#{q}l', 'clipPath:"inset(0 100% 0 0)"', 0)
            J.append(f'tl.fromTo("#{q}l",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{max(.4, min(1.3, e - s - .4)):.2f},ease:"power1.inOut",immediateRender:false}},{s + .15:.2f});')

        elif typ == 'headline':
            word = txt_of(g, 'word', w)
            wc = color(g.get('word_color'), w + ' word_color', col)
            before = str(g.get('before', '') or '').upper()
            ymid = 175 if label else 150
            inner = (f'<div class="tl" style="top:30px;font-size:{lf}px;color:{col};text-shadow:{tg(col,.5)}">{esc(lt)}</div>' if label else '')
            fs, wt_ = fitcut(word, 150, 900, .8, 56)
            if before:
                bf, bt = fitcut(before, 112, 900, .82, 50)
                tW = at(g, 'at_word', w, s, e, s + (e - s) * .6)
                inner += f'<div class="tb" id="{q}b" style="top:{ymid - bf * 11 // 20}px;font-size:{bf}px;color:#fff;text-shadow:{tg(col,.9)}">{esc(bt)}</div>'
                S(f'#{q}b', 'opacity:0', tW)
                flick_on(f'#{q}w', tW, ((0, 1), (.04, .3), (.08, 1)))
                hit(f'#{q}w', tW, wc, tg(wc, 1.1))
                S(f'#{q}', f'borderColor:"{wc}",boxShadow:"{bg(wc)}"', tW)
            inner += f'<div class="tb" id="{q}w" style="top:{ymid - fs * 11 // 20}px;font-family:Bungee;font-size:{fs}px;color:#fff;text-shadow:{tg(wc,1.1)}">{esc(wt_)}</div>'
            hl_ = at_list(g, 'hit_at_words', w, s, e) or ([] if before else [s])
            for t in hl_: hit(f'#{q}w', t, wc, tg(wc, 1.1))

        elif typ == 'steps':
            steps = g.get('steps')
            if not isinstance(steps, list) or not 2 <= len(steps) <= 4: fail(f'{w}: "steps" must be a list of 2-4 short labels')
            k = len(steps)
            ts = at_list(g, 'at_words', w, s, e)
            if ts and len(ts) != k: fail(f'{w}: "at_words" needs one word number per step ({k})')
            if not ts: ts = [round(s + .05 + (e - s - .6) * i / k, 3) for i in range(k)]
            ts = [max(t, s + .05) for t in ts]
            for i in range(1, k): ts[i] = max(ts[i], ts[i - 1] + .1)
            ec = color(g.get('end_color'), w + ' end_color', RED)
            inner = f'<div class="tl" style="top:30px;font-size:{lf}px;color:{col};text-shadow:{tg(col,.5)}">{esc(lt)}</div>' if label else ''
            sw = (740 - 40 * (k - 1)) // k
            for i, (t, lab) in enumerate(zip(ts, steps)):
                fs, tx = fitcut(cut(str(lab).upper(), 12), 112, 900, .82, 50)
                inner += f'<div class="tb" id="{q}y{i}" style="top:{152 - fs * 11 // 20}px;font-size:{fs}px;color:#fff;text-shadow:{tg(col,.9)}">{esc(tx)}</div>'
                inner += f'<div class="sgm" id="{q}g{i}" style="left:{110 + i * (sw + 40)}px;width:{sw}px"></div>'
                S(f'#{q}y{i}', 'opacity:0', 0); S(f'#{q}y{i}', 'opacity:1', t); hit(f'#{q}y{i}', t, col, tg(col, .9))
                if i + 1 < k: S(f'#{q}y{i}', 'opacity:0', ts[i + 1])
                S(f'#{q}g{i}', f'background:"{col}",boxShadow:"{bg(col)}"', t)
            if g.get('end_at_word') is not None:
                tE = max(at(g, 'end_at_word', w, s, e, 0), ts[-1])
                for i in range(k): S(f'#{q}g{i}', f'background:"{ec}",boxShadow:"{bg(ec)}"', tE)
                S(f'#{q}y{k - 1}', f'color:"{ec}",textShadow:"{tg(ec,.9)}"', tE)

        elif typ == 'skyline':
            BLD = [(45, 230), (195, 290), (345, 200), (495, 270), (645, 240), (795, 300)]
            inner = f'<div class="ch" style="font-size:{cf}px;color:{B};text-shadow:{tg(B,.5)}">{esc(ct)}</div>' if label else ''
            for i, (x, h) in enumerate(BLD):
                wins = ''.join(f'<div class="wn" style="left:{18 + c * 32}px;top:{22 + r * 36}px"></div>' for r in range((h - 40) // 36) for c in range(3))
                inner += (f'<div class="bl" id="{q}b{i}" style="left:{x}px;top:{335 - h}px;height:{h}px"><div class="bw" id="{q}b{i}w">{wins}</div></div>'
                          f'<div class="xm" id="{q}x{i}" style="left:{x}px;top:{335 - h // 2 - 40}px">✕</div>')
            if g.get('die_at_word') is not None:
                t0 = at(g, 'die_at_word', w, s, e, 0)
                for i, dt in ((1, 0), (5, .04), (3, .1)):
                    t = t0 + dt
                    for d2, o in ((0, .1), (.04, 1), (.09, .05), (.13, .8), (.19, .06)): S(f'#{q}b{i}w', f'opacity:{o}', t + d2)
                    S(f'#{q}b{i}', f'borderColor:"{RED}",boxShadow:"{bg(RED)}"', t + .19)
                    S(f'#{q}x{i}', 'opacity:1', t + .2)
                    J.append(f'tl.from("#{q}x{i}",{{scale:2.2,duration:.15,ease:"power4.out"}},{t + .2:.2f});')
            if g.get('shake_at_word') is not None:
                t0 = at(g, 'shake_at_word', w, s, e, 0)
                for i, dt in ((0, 0), (4, .08)):
                    t = t0 + dt
                    S(f'#{q}b{i}', f'borderColor:"{AMB}",boxShadow:"{bg(AMB)}",transformOrigin:"50% 100%"', t)
                    J.append(f'tl.to("#{q}b{i}",{{rotation:7,duration:.07,yoyo:true,repeat:5,ease:"sine.inOut"}},{t:.2f});')
                    for d2, o in ((0, .3), (.08, 1), (.16, .4), (.24, 1)): S(f'#{q}b{i}w', f'opacity:{o}', t + d2)

        elif typ == 'switch':
            f_, t_ = txt_of(g, 'from_text', w), txt_of(g, 'to_text', w)
            tc = color(g.get('to_color'), w + ' to_color', RED)
            tW = at(g, 'at_word', w, s, e, s + (e - s) * .7)
            f1, f_ = fitcut(f_, 190, 700, .8, 60); f2, t_ = fitcut(t_, 150, 700, .8, 50)
            inner = (f'<div class="sf" id="{q}f" style="border-color:{col};box-shadow:{bg(col)}"></div>'
                     f'<div class="sg" id="{q}o" style="left:0;top:{180 - f1 * 11 // 20}px;width:800px;font-family:Bungee;font-size:{f1}px;color:#f6ffe0;text-shadow:{tg(col,1.1)}">{esc(f_)}</div>'
                     f'<div class="sg" id="{q}c" style="left:0;top:{180 - f2 * 11 // 20}px;width:800px;font-family:Bungee;font-size:{f2}px;color:#ffe0e6;text-shadow:{tg(tc,1.1)};opacity:0">{esc(t_)}</div>')
            style = 'left:140px;width:800px;border:none;box-shadow:none;background:rgba(4,2,10,.86)'
            if tW - .4 > s + .8:
                for dt, o in ((0, .55), (.06, 1)): S(f'#{q}o', f'opacity:{o}', (s + tW - .4) / 2 + dt)     # idle buzz
            tF = max(s + .2, tW - .38)
            for dt, o in ((0, .2), (.04, 1), (.12, .1), (.16, .9), (.24, 0), (.28, .7), (.36, 0)):
                S(f'#{q}o', f'opacity:{o}', min(tF + dt, tW) if dt < .36 else tW)
            S(f'#{q}f', f'borderColor:"{tc}",boxShadow:"{bg(tc)}"', tW)
            for dt, o in ((0, 1), (.04, .2), (.08, 1)): S(f'#{q}c', f'opacity:{o}', tW + dt)
            hit(f'#{q}c', tW, tc, tg(tc, 1.1))
            J.append(f'tl.fromTo("#{q}",{{x:-22}},{{x:0,duration:.45,ease:"elastic.out(1,.25)",immediateRender:false}},{tW + .06:.2f});')

        elif typ == 'versus':
            lc_ = color(g.get('left_color'), w + ' left_color', L); rc_ = color(g.get('right_color'), w + ' right_color', M)
            tL = at(g, 'left_at_word', w, s, e, s + .4)
            tR = max(at(g, 'right_at_word', w, s, e, s + (e - s) * .6), s + .3)
            inner = ''
            for side, x, c, notec, nfs in (('left', 20, lc_, AMB, 52), ('right', 510, rc_, RED, 44)):
                lab = cut(str(g.get(f'{side}_label', '') or '').upper(), 14)
                val = cut(txt_of(g, f'{side}_value', w), 8)
                note = cut(str(g.get(f'{side}_note', '') or ''), 14)
                vf = fit(val, 120, 390, .8, 40)
                inner += (f'<div class="hf" id="{q}{side[0]}" style="left:{x}px;border-color:{c};box-shadow:{bg(c)}">'
                          f'<div class="hh" style="font-size:{fit(lab, 38, 390, 1.15, 20)}px;color:{c};text-shadow:{tg(c,.5)}">{esc(cut(lab, int(390 / (fit(lab, 38, 390, 1.15, 20) * 1.15))))}</div>'
                          f'<div class="sg" id="{q}{side[0]}v" style="left:0;top:{160 - vf * 11 // 20}px;width:420px;font-family:Bungee;font-size:{vf}px;color:#fff;text-shadow:{tg(c,1)}">{esc(val)}</div>'
                          + (f'<div class="sg" id="{q}{side[0]}n" style="left:0;top:{252 if side == "right" else 248}px;width:420px;font-size:{fit(note, nfs, 390, .8, 22)}px;'
                             f'{"letter-spacing:6px;" if side == "left" else ""}color:{notec};text-shadow:{tg(notec,.5)}">{esc(note)}</div>' if note else '') + '</div>')
            style = 'border:none;box-shadow:none;background:rgba(4,2,10,.8)'
            flick_on(f'#{q}lv', tL, ((0, 1), (.04, .3), (.09, 1)), init=.12)
            if g.get('left_note'):
                S(f'#{q}ln', 'opacity:0', 0)
                J.append(f'tl.fromTo("#{q}ln",{{opacity:0,scale:.5}},{{opacity:1,scale:1,duration:.2,ease:"back.out(2.5)",immediateRender:false}},{tL + .38:.2f});')
            S(f'#{q}r', 'opacity:0', 0); card_in(f'#{q}r', tR)
            hit(f'#{q}rv', tR + .15, rc_, tg(rc_, 1)); hit(f'#{q}rv', tR + .35, rc_, tg(rc_, 1))
            if g.get('right_note'): S(f'#{q}rn', 'opacity:0', 0); flick_on(f'#{q}rn', tR + .2)

        elif typ == 'counter':
            try:
                v0, v1, dec = float(g.get('from', 0)), float(g['to']), int(g.get('decimals', 0))
            except (KeyError, TypeError, ValueError):
                fail(f'{w}: needs numbers "to" (and optional "from", "decimals")')
            if not 0 <= dec <= 3: fail(f'{w}: "decimals" must be 0-3')
            pre, suf = str(g.get('prefix', '')), str(g.get('suffix', ''))
            coin = cut(str(g.get('coin') or pre.strip() or '$'), 3)
            t0 = at(g, 'at_word', w, s, e, s + .05)
            d = round(max(.4, min(1.65, e - t0 - .25)), 2)
            longest = max(len(f'{pre}{v:,.{dec}f}{suf}') for v in (v0, v1))
            fs = fit('x' * longest, 104, 900, .82, 40)
            inner = (f'<div class="ch" style="font-size:{cf}px;color:{AMB};text-shadow:{tg(AMB,.5)}">{esc(ct)}</div>' if label else '')
            inner += (f'<div class="sg" id="{q}n" style="left:0;top:{130 - fs * 11 // 20}px;width:960px;font-family:Orbitron;font-weight:900;font-size:{fs}px;color:#fff;text-shadow:{tg(col,1)}">'
                      f'{esc(pre)}{v0:,.{dec}f}{esc(suf)}</div>')
            inner += ''.join(f'<div class="cn" id="{q}c{i}" style="left:{63 + i * 150}px;font-size:{fit(coin, 22, 60, .85, 12)}px">{esc(coin)}</div>' for i in range(6))
            J.append(f'const {q}v={{v:{v0}}};tl.to({q}v,{{v:{v1},duration:{d},ease:"power2.in",onUpdate:()=>{{document.getElementById("{q}n").textContent='
                     f'{json.dumps(pre)}+{q}v.v.toLocaleString("en-US",{{minimumFractionDigits:{dec},maximumFractionDigits:{dec}}})+{json.dumps(suf)}}}}},{t0:.2f});')
            for i in range(6):
                S(f'#{q}c{i}', 'y:-330', 0)
                J.append(f'tl.fromTo("#{q}c{i}",{{y:-330}},{{y:0,duration:.28,ease:"bounce.out",immediateRender:false}},{t0 + .1 + i * min(.22, d / 7):.2f});')
            if g.get('hit_at_word') is not None:
                tH = at(g, 'hit_at_word', w, s, e, 0)
                hit(f'#{q}n', tH, col, tg(col, 1))
                J.append(f'tl.fromTo("#{q}",{{scale:1.06}},{{scale:1,duration:.3,ease:"power2.out",immediateRender:false}},{tH:.2f});')

        clip(q, s, e, cls, inner, style)
        card_in(f'#{q}', s)
        if e < DUR: flick_out(f'#{q}', e - .12)

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
.cap{{position:absolute;left:0;width:1080px;text-align:center}}
.box{{display:inline-block;max-width:1010px;padding:6px 28px 10px;border-radius:18px;background:rgba(6,2,18,.66);border:3px solid rgba(45,226,255,.75);box-shadow:0 0 14px rgba(45,226,255,.55);font-family:"Rajdhani",sans-serif;font-weight:700;font-size:74px;line-height:1.05;color:#fff;text-transform:uppercase;text-shadow:0 0 2px #fff,0 0 12px {B},0 0 26px {B}}}
.w{{display:inline-block;margin:0 10px}}
.ts{{position:absolute;left:60px;top:60px;width:960px;height:300px;border-radius:26px;border:5px solid;background:rgba(4,2,12,.88);overflow:hidden}}
.lc{{position:absolute;left:60px;top:1200px;width:960px;height:360px;border-radius:26px;border:5px solid;background:rgba(4,2,12,.88);overflow:hidden}}
.ts::after,.lc::after,.spn::after{{content:"";position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(255,255,255,.05) 0 2px,transparent 2px 5px);pointer-events:none}}
.tl{{position:absolute;left:0;width:100%;text-align:center;font-family:"Orbitron",sans-serif;font-weight:700;font-size:40px;letter-spacing:8px;white-space:nowrap}}
.tb{{position:absolute;left:0;top:96px;width:100%;text-align:center;font-family:"Orbitron",sans-serif;font-weight:900;font-size:112px;white-space:nowrap;line-height:1.1}}
.sgm{{position:absolute;top:238px;width:220px;height:18px;border-radius:9px;background:rgba(255,255,255,.1)}}
.ch{{position:absolute;left:30px;top:20px;font-family:"Orbitron",sans-serif;font-weight:700;font-size:30px;letter-spacing:6px;white-space:nowrap}}
.sg{{position:absolute;text-align:center;white-space:nowrap;font-family:"Orbitron",sans-serif;font-weight:900;line-height:1.1}}
.bl{{position:absolute;width:120px;border:4px solid {B};border-bottom:none;border-radius:8px 8px 0 0;background:#06030f;box-shadow:{bg(B)}}}
.wn{{position:absolute;width:20px;height:20px;border-radius:3px;background:{L};box-shadow:0 0 8px {L}}}
.xm{{position:absolute;width:120px;text-align:center;font-family:"Orbitron",sans-serif;font-weight:900;font-size:54px;color:{RED};text-shadow:{tg(RED,.6)};opacity:0}}
.spn{{position:absolute;left:0;top:0;width:1080px;height:{SEAM}px;overflow:hidden;border-bottom:6px solid {M};box-shadow:0 0 18px {M},0 0 40px {M}}}
.sky{{position:absolute;left:0;top:0;width:1080px;height:600px;background:linear-gradient(#030008,#14002a 60%,#3a0052)}}
.sun{{position:absolute;left:340px;top:200px;width:400px;height:400px;border-radius:50%;background:linear-gradient(#ffd23f,#ff6a3d 45%,{M} 85%);box-shadow:0 0 60px rgba(255,43,214,.6);-webkit-mask-image:linear-gradient(#000 52%,transparent 52% 57%,#000 57% 66%,transparent 66% 71%,#000 71% 79%,transparent 79% 85%,#000 85% 91%,transparent 91%)}}
.flr{{position:absolute;left:0;top:600px;width:1080px;height:400px;overflow:hidden;background:#07000f;perspective:420px;perspective-origin:50% 0%}}
.fp{{position:absolute;left:-1500px;top:0;width:4080px;height:1800px;transform:rotateX(70deg);transform-origin:50% 0%;overflow:hidden}}
.fg{{position:absolute;left:0;top:-400px;width:100%;height:2400px;background:linear-gradient({M} 4px,transparent 4px) 0 0/100% 100px,linear-gradient(90deg,{M} 4px,transparent 4px) 0 0/120px 100%}}
.fz{{position:absolute;left:0;top:0;width:100%;height:120px;background:linear-gradient(#3a0052,rgba(58,0,82,0))}}
.hz{{position:absolute;left:0;top:597px;width:1080px;height:5px;background:#ffd0f5;box-shadow:0 0 14px {M},0 0 30px {M}}}
.tw{{position:absolute;left:110px;top:300px;width:280px;height:300px;border:5px solid {B};border-bottom:none;border-radius:10px 10px 0 0;background:#06030f;box-shadow:{bg(B)}}}
.br{{position:absolute;width:76px;border:4px solid {L};border-bottom:none;border-radius:6px 6px 0 0;background:rgba(182,255,46,.16);box-shadow:{bg(L)}}}
.sf{{position:absolute;left:40px;top:40px;width:720px;height:280px;border:6px solid;border-radius:40px}}
.hf{{position:absolute;top:20px;width:430px;height:320px;border:5px solid;border-radius:22px;background:#06030f;overflow:hidden}}
.hh{{position:absolute;left:0;top:22px;width:100%;text-align:center;font-family:"Orbitron",sans-serif;font-weight:700;font-size:38px;letter-spacing:8px;white-space:nowrap}}
.cn{{position:absolute;top:262px;width:74px;height:74px;border-radius:50%;border:5px solid {AMB};background:#1a1200;box-shadow:{bg(AMB)};font-family:"Orbitron",sans-serif;font-weight:900;font-size:22px;line-height:64px;text-align:center;color:#fff3c4;white-space:nowrap}}
.gl{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden;pointer-events:none}}
.bd{{position:absolute;left:-60px;width:1200px;mix-blend-mode:screen;opacity:.5}}
.scan{{position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(0,0,0,.45) 0 3px,transparent 3px 7px)}}
.gl .fl{{position:absolute;inset:0;background:#fff;opacity:0}}'''

    nl = '\n'
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip_name)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{nl.join(els)}
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{nl.join(J)}
window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(SPLITS)} splits, {len(SG)} signs')


if __name__ == '__main__':
    main()
