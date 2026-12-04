#!/usr/bin/env python3
"""Style 102: talking head + light infographic cards. The speaker stays full-frame; white rounded data cards
(bars, gauge, line chart, question, rings, donut) slide in from the side in the lower zone (y 1200-1560, below
the face). A "trend" panel moves the speaker into a bottom split with a light chart on top. Captions: white pill,
dark text, one coloured keyword; below the cards (y 1610), inside the panel during a split.

Usage (from the project root):
  python3 scripts/make_102.py --words assets/words.json --content content/102.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e102.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word", ...) are 0-based indexes into words.json "words".
{
  "accent": "#4f46e5",              # main colour (charts, ordinary keywords). Default indigo.
  "keywords": ["company", "wow"],   # words highlighted in the accent colour (case/punctuation ignored)
  "keyword_colors": {"tutup": "#ef4444"},   # words with their own colour; they win over "keywords"
  "topic": "Kenapa syarikat tutup?",        # small pill at the top at the start (until the first card)
  "cards": [ {"type": "bars", "from_word": 5, "to_word": 14, ...} ],   # lower-zone cards, time order
  "panels": [ {"type": "trend", "from_word": 32, "to_word": 45, ...} ] # split stretches, time order
}
Every card/panel: type (required), from_word, to_word (required; shown from the start of from_word until the
start of word to_word+1, or the end of the clip; at least 1.2 s), title, sub (small grey line under the title).
Full-width cards may not overlap anything. Half-width cards (bars, gauge, ring) may overlap ONE other half card;
the later one goes to the right automatically ("side": "left"|"right" to force). Cards may not overlap panels.

Card types:
  bars      (half) 2-6 bars that grow in; from "alert_from" on they turn red at "at_word", with a "tag".
            "bars": [{"label": "2020", "value": 92}, ...], "alert_from": 3, "tag": "▼ 76%", "at_word": 8
  gauge     (half) needle settles on "level" (0 = red/left, 100 = green/right) and wobbles at at_word,
            where the "label" badge pops in. "level": 45, "label": "GOYANG", "at_word": 10
  line      (full) a line chart that draws left to right with a counter.
            "points": [10, 18, 35, 62, 95] (2-12 values 0-100; default rising), "from": 0, "to": 248,
            "prefix": "+", "suffix": "%", "decimals": 0, "pop": "wow!", "pop_at_word": 27,
            "badge": "⭐ Hebat", "badge_at_word": 30
  question  (full) ring with a symbol + a question + up to 3 chips ticking in.
            "question": "Kenapa jadi macam tu?", "chips": ["📈 Jualan", "💰 Kos"], "symbol": "?"
  ring      (half) a progress ring filling to "percent" with a small note top-right.
            "percent": 94, "tone": "good" | "warn" | "bad" (default good), "note": "⭐ Gah"
  donut     (full) donut + legend, 2-4 slices; the first slice is the culprit (red), it pops at at_word.
            "slices": [{"label": "Kos operasi", "percent": 64}, {"label": "Gaji", "percent": 20}], "at_word": 66
Panel types (split: panel on top, speaker below):
  trend     a smooth line drawn over 2-5 axis labels; the chip top-right shows the label the line has reached;
            optional stamp slammed on at stamp_at_word (the line turns the stamp colour).
            "points": [20, 45, 72, 90, 80, 50, 15] (3-12 values 0-100), "labels": ["Mula", "Tahun 1", "Tahun 3"],
            "stamp": "DITUTUP", "stamp_at_word": 45, "stamp_color": "#ef4444"
Text rules: titles, notes, tags, chips, labels shrink to fit their box and are then cut with "…".
"""
import argparse, html, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 860
RED, GRN, AMB, INK, MUT = '#ef4444', '#10b981', '#f59e0b', '#111827', '#6b7280'
TONES = {'good': GRN, 'warn': AMB, 'bad': RED}
HALF, FULL, PANELS = ('bars', 'gauge', 'ring'), ('line', 'question', 'donut'), ('trend',)
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:max(n, 2) - 1] + '…'


def fit(text, max_px, width, em=.58, min_px=0):
    """Font size so one line of `text` fits `width` (em = average glyph width in em)."""
    return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def fitcut(text, max_px, width, min_px, em=.58):
    """(size, text): shrink to min_px, then cut with … so it fits."""
    fs = fit(text, max_px, width, em, min_px)
    return fs, cut(text, int(width / (fs * em)))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ef4444", got {v!r}')
    return v


def mix(hexc, k):
    """blend colour with white (k=0 white, 1 colour)."""
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(int(255 - (255 - c) * k) for c in (r, g, b))


def num(v, where, lo=None, hi=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)): fail(f'{where} must be a number, got {v!r}')
    if lo is not None and not lo <= v <= hi: fail(f'{where} must be between {lo} and {hi}, got {v}')
    return float(v)


def pts_list(v, where, default, lo, hi):
    if v is None: return default
    if not isinstance(v, list) or not lo <= len(v) <= hi: fail(f'{where} must be a list of {lo}-{hi} numbers 0-100')
    return [num(x, where, 0, 100) for x in v]


def smooth(xy):
    """Catmull-Rom through points -> cubic bezier path."""
    d = f'M{xy[0][0]:.0f} {xy[0][1]:.0f}'
    for i in range(len(xy) - 1):
        p0, p1, p2 = xy[max(i - 1, 0)], xy[i], xy[i + 1]; p3 = xy[min(i + 2, len(xy) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f' C{c1[0]:.0f} {c1[1]:.0f} {c2[0]:.0f} {c2[1]:.0f} {p2[0]:.0f} {p2[1]:.0f}'
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e102.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                               os.path.join(ENGINE, clip)]).decode().strip()), 2)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 2)
    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    AC = color(CT.get('accent'), 'accent', '#4f46e5')
    kw = {norm(k): AC for k in CT.get('keywords', [])}
    hl = {norm(k): color(v, f'keyword_colors.{k}', AC) for k, v in CT.get('keyword_colors', {}).items()}

    # ---- cards + panels: timing and validation
    def items(key, types):
        L = CT.get(key, [])
        if not isinstance(L, list): fail(f'"{key}" must be a list')
        for n, p in enumerate(L):
            w = f'{key[:-1]} {n}'
            if not isinstance(p, dict) or p.get('type') not in types: fail(f'{w}: "type" must be one of {", ".join(types)}')
            f, t = widx(p.get('from_word'), w + ' from_word'), widx(p.get('to_word'), w + ' to_word')
            if t < f: fail(f'{w}: to_word must be >= from_word')
            p['s'] = wt(f); p['e'] = wt(t + 1) if t + 1 < N else DUR
            if p['e'] - p['s'] < 1.2: fail(f'{w}: lasts only {p["e"] - p["s"]:.1f}s; cover more words (min 1.2s)')
            p['w'] = f'{w} ({p["type"]})'
        return L
    CARDS, PANS = items('cards', HALF + FULL), items('panels', PANELS)
    for n in range(1, len(PANS)):
        if PANS[n]['from_word'] <= PANS[n - 1]['to_word']: fail(f'panel {n}: overlaps the previous panel')
    for c in CARDS:
        for p in PANS:
            if c['s'] < p['e'] and p['s'] < c['e']: fail(f'{c["w"]}: overlaps a panel; cards only show outside panels')
    for n, c in enumerate(CARDS):
        if n and c['from_word'] < CARDS[n - 1]['from_word']: fail(f'{c["w"]}: cards must be in time order')
        over = [o for o in CARDS[:n] if o['s'] < c['e'] and c['s'] < o['e']]
        if c['type'] in FULL and over or any(o['type'] in FULL for o in over) or len(over) > 1:
            fail(f'{c["w"]}: overlaps another card in time (only two half cards may share time)')
        side = c.get('side', 'right' if over and over[0]['side'] == 'left' else 'left')
        if side not in ('left', 'right'): fail(f'{c["w"]}: "side" must be left or right')
        if over and over[0]['side'] == side: fail(f'{c["w"]}: overlaps a {side} card; use the other "side"')
        c['side'] = side

    SPLITS = [(p['s'], p['e']) for p in PANS]
    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    BREAKS = sorted({x for s in SPLITS for x in s})

    def at(p, key, default):
        v = p.get(key)
        if v is None: return default
        i = widx(v, f'{p["w"]} {key}')
        if not p['from_word'] <= i <= p['to_word']: fail(f'{p["w"]}: {key} {i} must be between from_word and to_word')
        return wt(i)

    # ---- words -> phrases
    ws = []
    for w in RAW:
        t = re.sub(r'[.,?!…]+$', '', w['w']).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', w['w']))))
    ph, cur = [], []
    for w in ws:
        if cur:
            gap = w['start'] - cur[-1]['end'] > 0.3
            cross = any(cur[0]['start'] < b <= w['start'] for b in BREAKS)
            long = sum(len(x['w']) + 1 for x in cur) + len(w['w']) > 30
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross or long: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .35) if pi + 1 < len(ph) else DUR
        top = 730 if is_split(s) else 1610
        fs = fit(' '.join(w['w'] for w in p), 50, 900, .56, 30)
        h = next((w for w in p if norm(w['w']) in hl), None) or next((w for w in p if norm(w['w']) in kw), None)
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span>' + (' ' if k < len(p) - 1 else '') for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6" '
                 f'style="top:{top}px"><div class="pill" id="pl{pi}" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.fromTo("#pl{pi}",{{y:24,opacity:0}},{{y:0,opacity:1,duration:.2,ease:"power2.out",immediateRender:false}},{s:.2f});\n'
        if h:
            js += f'tl.to("#w{pi}_{p.index(h)}",{{color:"{hl.get(norm(h["w"]), AC)}",duration:.08}},{max(s, h["start"]):.2f});\n'

    # ---- A-roll: slow push-in per full-frame stretch, split stretches
    js += 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%",scale:1,transformOrigin:"50% 35%"},0);\n'
    full, t0 = [], 0
    for s, e in SPLITS:
        if s > t0: full.append((t0, s))
        js += f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 30%",scale:1}},{s});\n'
        t0 = e
    if t0 < DUR: full.append((t0, DUR))
    for k, (s, e) in enumerate(full):
        sc = 1 if k == 0 else 1.02
        js += (f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%",scale:{sc}}},{s});'
               f'tl.to("#a-roll",{{scale:{sc + .06},duration:{e - s:.2f},ease:"none"}},{s});\n')

    # ---- topic chip
    out = ''
    topic = CT.get('topic')
    if topic:
        first = min([c['s'] for c in CARDS] + [p['s'] for p in PANS] + [3.0])
        e = max(first, 1.4)
        tf, tt = fitcut(topic, 44, 620, 28)
        out += (f'<div class="clip chip" id="chip" data-start="0.2" data-duration="{e - .2:.2f}" data-track-index="3" '
                f'style="font-size:{tf}px"><span class="dot"></span>{esc(tt)}</div>\n')
        js += (f'tl.fromTo("#chip",{{y:-40,opacity:0}},{{y:0,opacity:1,duration:.35,ease:"power3.out",immediateRender:false}},0.2);'
               f'tl.to("#chip",{{y:-40,opacity:0,duration:.25}},{e - .25:.2f});\n')

    # ---- card builders: return (body, js); id = cid
    def head(title, sub, width):
        tf, tt = fitcut(title, 34, width, 22, .66)
        b = f'<div class="tt" style="font-size:{tf}px">{esc(tt)}</div>' if title else ''
        if sub:
            sf, st = fitcut(sub, 24, width, 18, .55)
            b += f'<div class="sb" style="font-size:{sf}px">{esc(st)}</div>'
        return b

    def pill_txt(text, max_px, width, min_px):
        return fitcut(text, max_px, width, min_px, .62)

    def b_bars(c, cid):
        bars = c.get('bars')
        if not isinstance(bars, list) or not 2 <= len(bars) <= 6: fail(f'{c["w"]}: "bars" must be a list of 2-6 {{"label","value"}}')
        vals = [num(b.get('value') if isinstance(b, dict) else None, f'{c["w"]} bar {i} value') for i, b in enumerate(bars)]
        top = max(max(vals), 1e-9)
        n = len(bars); step = 400 // n; bw = min(58, step - 18)
        tag = str(c.get('tag', ''))
        tagf, tagt = pill_txt(tag, 28, 150, 18) if tag else (0, '')
        body = head(c.get('title', ''), c.get('sub', ''), 400 - (tagf * .62 * len(tagt) + 50 if tag else 0)) + '<div class="plot">'
        for i, (b, v) in enumerate(zip(bars, vals)):
            lab = cut(b.get('label', ''), 6)
            body += (f'<div class="bw" style="left:{36 + i * step + (step - 18 - bw) // 2}px;width:{bw}px"><div class="br" id="{cid}B{i}" '
                     f'style="width:{bw}px;height:{max(v, 0) / top * 160:.0f}px"></div><div class="bl" style="left:{(bw - 90) // 2}px">{esc(lab)}</div></div>')
        body += '</div>'
        if tag: body += f'<div class="tag" id="{cid}T" style="font-size:{tagf}px;background:#fee2e2;color:{RED}">{esc(tagt)}</div>'
        j = ''.join(f'tl.fromTo("#{cid}B{i}",{{scaleY:0}},{{scaleY:1,duration:.4,ease:"power2.out",immediateRender:false}},{c["s"] + .25 + i * .1:.2f});' for i in range(n))
        t = at(c, 'at_word', round(c['s'] + .25 + n * .1 + .5, 2))
        af = c.get('alert_from')
        if af is not None:
            if not isinstance(af, int) or not 0 <= af < n: fail(f'{c["w"]}: "alert_from" must be a bar number 0..{n - 1}')
            j += f'tl.to([{",".join(json.dumps(f"#{cid}B{i}") for i in range(af, n))}],{{backgroundColor:"{RED}",duration:.2}},{t:.2f});'
        if tag: j += f'tl.fromTo("#{cid}T",{{scale:0}},{{scale:1,duration:.3,ease:"back.out(2)",immediateRender:false}},{t + .04:.2f});'
        return body, j + '\n'

    def b_gauge(c, cid):
        level = num(c.get('level', 45), f'{c["w"]} level', 0, 100)
        lab = str(c.get('label', ''))
        lf, lt = pill_txt(lab.upper(), 26, 150, 16) if lab else (0, '')
        body = head(c.get('title', ''), c.get('sub', ''), 400 - (lf * .62 * len(lt) + 50 if lab else 0))
        body += ('<svg class="gs" width="400" height="230" viewBox="0 0 400 230">'
                 '<path d="M40 210 A160 160 0 0 1 360 210" fill="none" stroke="#eef0f6" stroke-width="34" stroke-linecap="round"/>'
                 f'<path d="M40 210 A160 160 0 0 1 120 71" fill="none" stroke="{RED}" stroke-width="34" stroke-linecap="round"/>'
                 f'<path d="M120 71 A160 160 0 0 1 280 71" fill="none" stroke="{AMB}" stroke-width="34"/>'
                 f'<path d="M280 71 A160 160 0 0 1 360 210" fill="none" stroke="{GRN}" stroke-width="34" stroke-linecap="round"/>'
                 f'<g id="{cid}N"><line x1="200" y1="210" x2="200" y2="80" stroke="{INK}" stroke-width="10" stroke-linecap="round"/></g>'
                 f'<circle cx="200" cy="210" r="18" fill="{INK}"/></svg>')
        if lab: body += f'<div class="gl" id="{cid}L" style="font-size:{lf}px">{esc(lt)}</div>'
        rot = -80 + 160 * level / 100
        t = at(c, 'at_word', round(c['s'] + .6, 2))
        j = (f'tl.set("#{cid}N",{{svgOrigin:"200 210",rotation:60}},0);tl.to("#{cid}N",{{rotation:{rot:.0f},duration:.5,ease:"power2.out"}},{c["s"] + .15:.2f});'
             f'tl.to("#{cid}N",{{rotation:{max(rot - 35, -88):.0f},duration:.18,yoyo:true,repeat:5,ease:"sine.inOut"}},{max(t + .45, c["s"] + .7):.2f});')
        if lab: j += f'tl.fromTo("#{cid}L",{{opacity:0,y:10}},{{opacity:1,y:0,duration:.2,immediateRender:false}},{t:.2f});'
        return body, j + '\n'

    def b_line(c, cid):
        pts = pts_list(c.get('points'), f'{c["w"]} points', [8, 15, 12, 30, 37, 60, 67, 88, 97], 2, 12)
        xy = [(720 * i / (len(pts) - 1), 236 - v * 2.1) for i, v in enumerate(pts)]
        line = ' '.join(f'{"M" if i == 0 else "L"}{x:.0f} {y:.0f}' for i, (x, y) in enumerate(xy))
        body = head(c.get('title', ''), c.get('sub', ''), 370)   # pop sits at x430
        body += (f'<svg class="ls" id="{cid}S" width="720" height="250" viewBox="0 0 720 250">'
                 + ''.join(f'<line x1="0" x2="720" y1="{y}" y2="{y}" stroke="#eef0f6" stroke-width="2"/>' for y in (40, 110, 180, 248))
                 + f'<defs><linearGradient id="{cid}G" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{AC}" stop-opacity=".22"/><stop offset="1" stop-color="{AC}" stop-opacity="0"/></linearGradient></defs>'
                 f'<path d="{line} L720 250 L0 250 Z" fill="url(#{cid}G)"/><path d="{line}" fill="none" stroke="{AC}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>'
                 f'<circle id="{cid}D" cx="{xy[-1][0]:.0f}" cy="{xy[-1][1]:.0f}" r="13" fill="#fff" stroke="{AC}" stroke-width="7"/></svg>')
        t0 = round(c['s'] + .3, 2); d = round(max(.5, min(2.2, c['e'] - t0 - .6)), 2)
        j = (f'tl.fromTo("#{cid}S",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{d},ease:"power1.inOut",immediateRender:false}},{t0});'
             f'tl.fromTo("#{cid}D",{{opacity:0}},{{opacity:1,duration:.15,immediateRender:false}},{t0 + d - .1:.2f});')
        if 'to' in c:
            v0, v1 = num(c.get('from', 0), c['w'] + ' from'), num(c['to'], c['w'] + ' to')
            dec = int(num(c.get('decimals', 0), c['w'] + ' decimals', 0, 3))
            pre, suf = str(c.get('prefix', '')), str(c.get('suffix', ''))
            longest = max(len(f'{pre}{v:.{dec}f}{suf}') for v in (v0, v1))
            nf = fit('x' * longest, 64, 330, .6, 30)
            body += f'<div class="num" id="{cid}N" style="font-size:{nf}px;top:{22 + (64 - nf) // 2}px;color:{AC}">{esc(pre)}{v0:.{dec}f}{esc(suf)}</div>'
            j += (f'const {cid}v={{v:{v0}}};tl.to({cid}v,{{v:{v1},duration:{d},ease:"power1.inOut",onUpdate:()=>{{'
                  f'document.getElementById("{cid}N").textContent={json.dumps(pre)}+{cid}v.v.toFixed({dec})+{json.dumps(suf)}}}}},{t0});')
        if c.get('pop'):
            pf, pt = fitcut(c['pop'], 48, 200, 28, .62)
            body += f'<div class="wow" id="{cid}W" style="font-size:{pf}px;background:{AC}">{esc(pt)}</div>'
            j += (f'tl.fromTo("#{cid}W",{{scale:0,rotation:-12}},{{scale:1,rotation:-8,duration:.3,ease:"back.out(2.5)",immediateRender:false}},'
                  f'{at(c, "pop_at_word", round(t0 + d * .8, 2)):.2f});')
        if c.get('badge'):
            bf, bt = pill_txt(c['badge'], 28, 280, 18)
            body += f'<div class="badge" id="{cid}Bd" style="font-size:{bf}px;background:{mix(AC, .1)};color:{AC}">{esc(bt)}</div>'
            j += (f'tl.fromTo("#{cid}Bd",{{scale:0}},{{scale:1,duration:.3,ease:"back.out(2)",immediateRender:false}},'
                  f'{at(c, "badge_at_word", round(t0 + d + .2, 2)):.2f});')
        return body, j + '\n'

    def b_question(c, cid):
        q = str(c.get('question', ''))
        if not q: fail(f'{c["w"]}: needs "question"')
        chips = c.get('chips', [])
        if not isinstance(chips, list) or len(chips) > 3: fail(f'{c["w"]}: "chips" must be a list of up to 3 short texts')
        # question: up to two lines in 620px, split near the middle at a space
        words = q.split(); best = (q, '')
        if len(q) > 16 and len(words) > 1:
            k = min(range(1, len(words)), key=lambda k: abs(len(' '.join(words[:k])) - len(q) / 2))
            best = (' '.join(words[:k]), ' '.join(words[k:]))
        qf = fit(max(best, key=len), 56, 620, .58, 32)
        ql = [cut(x, int(620 / (qf * .58))) for x in best if x]
        sym = cut(c.get('symbol', '?'), 2)
        body = ('<div class="qr"><svg width="210" height="210" viewBox="0 0 210 210"><circle cx="105" cy="105" r="88" fill="none" stroke="#eef0f6" stroke-width="18"/>'
                f'<circle id="{cid}R" cx="105" cy="105" r="88" fill="none" stroke="{AC}" stroke-width="18" stroke-linecap="round" transform="rotate(-90 105 105)" '
                f'stroke-dasharray="553" stroke-dashoffset="553"/></svg><div class="qm" style="color:{AC}">{esc(sym)}</div></div>'
                f'<div class="qt" style="font-size:{qf}px">{"<br/>".join(esc(x) for x in ql)}</div><div class="qi">')
        if chips:
            room = 620 - 16 * (len(chips) - 1) - 44 * len(chips)          # text width left after gaps + padding
            chips = [cut(ch, 14) for ch in chips]
            cf = fit('x' * sum(len(ch) for ch in chips), 28, room, .6, 18)
            body += ''.join(f'<span class="qc" id="{cid}I{i}" style="font-size:{cf}px">{esc(ch)}</span>' for i, ch in enumerate(chips))
        body += '</div>'
        t = round(c['s'] + .25, 2)
        j = f'tl.to("#{cid}R",{{attr:{{"stroke-dashoffset":0}},duration:{min(1.4, c["e"] - t - .4):.2f},ease:"power1.inOut"}},{t});'
        j += ''.join(f'tl.fromTo("#{cid}I{i}",{{y:20,opacity:0}},{{y:0,opacity:1,duration:.25,ease:"back.out(2)",immediateRender:false}},{t + .3 + i * .3:.2f});' for i in range(len(chips)))
        return body, j + '\n'

    def b_ring(c, cid):
        pct = num(c.get('percent'), f'{c["w"]} percent', 0, 100)
        tone = c.get('tone', 'good')
        if tone not in TONES: fail(f'{c["w"]}: "tone" must be good, warn or bad')
        col = TONES[tone]; note = str(c.get('note', ''))
        nf, nt = fitcut(note, 24, 170, 16, .62) if note else (0, '')
        body = head(c.get('title', ''), c.get('sub', ''), 398 - (nf * .62 * len(nt) + 16 if note else 0))
        body += (f'<div class="rg"><svg width="190" height="190" viewBox="0 0 190 190"><circle cx="95" cy="95" r="78" fill="none" stroke="#eef0f6" stroke-width="20"/>'
                 f'<circle id="{cid}R" cx="95" cy="95" r="78" fill="none" stroke="{col}" stroke-width="20" stroke-linecap="round" transform="rotate(-90 95 95)" '
                 f'stroke-dasharray="490" stroke-dashoffset="490"/></svg><div class="rn" id="{cid}P">0%</div></div>')
        if note: body += f'<div class="st2" style="font-size:{nf}px;color:{col}">{esc(nt)}</div>'
        t = round(c['s'] + .35, 2)
        j = (f'tl.to("#{cid}R",{{attr:{{"stroke-dashoffset":{490 * (1 - pct / 100):.1f}}},duration:1.0,ease:"power2.out"}},{t});'
             f'const {cid}v={{v:0}};tl.to({cid}v,{{v:{pct},duration:1.0,ease:"power2.out",onUpdate:()=>{{document.getElementById("{cid}P").textContent=Math.round({cid}v.v)+"%"}}}},{t});')
        return body, j + '\n'

    def b_donut(c, cid):
        sl = c.get('slices')
        if not isinstance(sl, list) or not 2 <= len(sl) <= 4: fail(f'{c["w"]}: "slices" must be a list of 2-4 {{"label","percent"}}')
        vals = [num(s.get('percent') if isinstance(s, dict) else None, f'{c["w"]} slice {i} percent', 0, 100) for i, s in enumerate(sl)]
        tot = sum(vals) or 1
        cols = [RED, AC, mix(AC, .3), '#d1d5db']
        C = 2 * 3.14159 * 90
        body = head(c.get('title', ''), c.get('sub', ''), 900) + '<svg class="dn" width="250" height="250" viewBox="0 0 250 250">'
        off = 0
        for i, v in enumerate(vals):
            f = v / tot
            body += (f'<circle id="{cid}S{i}" cx="125" cy="125" r="90" fill="none" stroke="{cols[i]}" stroke-width="44" '
                     f'stroke-dasharray="{f * C:.1f} {C:.1f}" stroke-dashoffset="{-off * C:.1f}" transform="rotate(-90 125 125)"/>')
            off += f
        rh = 60 if len(sl) <= 3 else 52
        lf = min(34 if len(sl) <= 3 else 28, min(fit(s.get('label', ''), 34, 400, .58, 20) for s in sl))
        body += f'</svg><div class="dc" id="{cid}N" style="color:{RED}">0%</div><div class="lg">'
        for i, (s, v) in enumerate(zip(sl, vals)):
            lab = cut(s.get('label', ''), int(400 / (lf * .58)))
            body += (f'<div class="li" id="{cid}L{i}" style="font-size:{lf}px;height:{rh}px;margin-bottom:{70 - rh}px"><span class="sw" style="background:{cols[i]}"></span>'
                     f'{esc(lab)}<b>{v:.0f}%</b></div>')
        body += '</div>'
        t = round(c['s'] + .25, 2)
        j = (f'tl.fromTo("#{cid} .dn",{{rotation:-90,scale:.6,opacity:0}},{{rotation:0,scale:1,opacity:1,duration:.6,ease:"power3.out",immediateRender:false}},{t});'
             f'const {cid}v={{v:0}};tl.to({cid}v,{{v:{vals[0]:.0f},duration:.9,ease:"power2.out",onUpdate:()=>{{document.getElementById("{cid}N").textContent=Math.round({cid}v.v)+"%"}}}},{t + .15:.2f});'
             + ''.join(f'tl.fromTo("#{cid}L{i}",{{x:40,opacity:0}},{{x:0,opacity:1,duration:.25,immediateRender:false}},{t + .25 + i * .15:.2f});' for i in range(len(sl))))
        tp = max(at(c, 'at_word', round(c['e'] - .5, 2)), t + .25 + len(sl) * .15 + .1)
        j += f'tl.to("#{cid}L0",{{backgroundColor:"#fee2e2",duration:.2}},{tp:.2f});tl.to("#{cid}S0",{{attr:{{"stroke-width":56}},duration:.25,ease:"back.out(3)"}},{tp:.2f});'
        return body, j + '\n'

    B = dict(bars=b_bars, gauge=b_gauge, line=b_line, question=b_question, ring=b_ring, donut=b_donut)
    full_n = 0
    for n, c in enumerate(CARDS):
        cid = f'c{n}'
        body, j = B[c['type']](c, cid)
        if c['type'] in HALF: x, w = (50 if c['side'] == 'left' else 560), 470; frm = c['side']
        else: x, w = 50, 980; frm = c.get('side', 'left' if full_n % 2 == 0 else 'right'); full_n += 1
        s, e = c['s'], c['e']
        out += (f'<div class="clip cd" id="{cid}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="2" '
                f'style="left:{x}px;top:1200px;width:{w}px;height:360px">{body}</div>\n')
        dx = -(x + w + 60) if frm == 'left' else (1080 - x + 60)
        js += f'tl.fromTo("#{cid}",{{x:{dx}}},{{x:0,duration:.45,ease:"power3.out",immediateRender:false}},{s});\n'
        if e < DUR: js += f'tl.to("#{cid}",{{x:{dx},duration:.3,ease:"power2.in"}},{e - .3:.2f});\n'
        js += j

    # ---- trend panels (split)
    for n, p in enumerate(PANS):
        pid = f'p{n}'
        pts = pts_list(p.get('points'), f'{p["w"]} points', [20, 45, 72, 88, 92, 80, 50, 15], 3, 12)
        labels = p.get('labels', [])
        if not isinstance(labels, list) or not (len(labels) == 0 or 2 <= len(labels) <= 5): fail(f'{p["w"]}: "labels" must be a list of 2-5 short texts')
        labels = [str(x) for x in labels]
        X0, X1 = 70, 1010
        xy = [(X0 + (X1 - X0) * i / (len(pts) - 1), 470 - v * 4.3) for i, v in enumerate(pts)]   # svg y 40..470
        lx = [X0 + (X1 - X0) * i / (len(labels) - 1) for i in range(len(labels))]
        af = min([fit(l, 30, (X1 - X0) / max(len(labels) - 1, 1) - 20, .55, 18) for l in labels] or [30])
        ltxt = [cut(l, int(((X1 - X0) / max(len(labels) - 1, 1) - 20) / (af * .55))) for l in labels]
        chipl = [cut(l, 12) for l in labels]
        chw = max([len(l) for l in chipl] or [0]) * 40 * .6 + 60
        tf, tt = fitcut(p.get('title', ''), 46, 940 - (chw + 30 if labels else 0), 26, .58)
        stamp = str(p.get('stamp', ''))
        sc = color(p.get('stamp_color'), p['w'] + ' stamp_color', RED)
        body = (f'<div class="ph" style="font-size:{tf}px">{esc(tt)}</div>'
                f'<svg id="{pid}S" style="position:absolute;left:0;top:150px" width="1080" height="560" viewBox="0 0 1080 560">'
                + ''.join(f'<line x1="70" x2="1010" y1="{y}" y2="{y}" stroke="#e5e7f0" stroke-width="2"/>' for y in (100, 200, 300, 400, 500))
                + ''.join(f'<text x="{x:.0f}" y="546" font-family="Inter" font-size="{af}" font-weight="500" fill="{MUT}" text-anchor="{"start" if i == 0 else "end" if i == len(lx) - 1 else "middle"}">{esc(t)}</text>'
                          for i, (x, t) in enumerate(zip(lx, ltxt)))
                + f'<g id="{pid}C"><path id="{pid}L" d="{smooth(xy)}" fill="none" stroke="{AC}" stroke-width="9" stroke-linecap="round"/></g></svg>')
        if labels: body += f'<div class="yr" id="{pid}Y" style="background:{mix(AC, .1)};color:{AC}">{esc(chipl[0])}</div>'
        s, e = p['s'], p['e']
        t0 = round(s + .45, 2)
        tS = at(p, 'stamp_at_word', round(e - .7, 2)) if stamp else round(e - .5, 2)
        tS = max(tS, t0 + .6)
        d = round(tS - .05 - t0, 2)
        j = (f'tl.fromTo("#{pid}",{{yPercent:-100}},{{yPercent:0,duration:.4,ease:"power3.out",immediateRender:false}},{s});'
             f'tl.fromTo("#{pid}C",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{d},ease:"none",immediateRender:false}},{t0});')
        if labels:   # chip follows the drawn line: same duration + linear ease as the reveal
            j += (f'const {pid}v={{v:0}};const {pid}l={json.dumps(chipl, ensure_ascii=False)};tl.to({pid}v,{{v:1,duration:{d},ease:"none",onUpdate:()=>{{'
                  f'document.getElementById("{pid}Y").textContent={pid}l[Math.min({len(labels) - 1},Math.floor({pid}v.v*{len(labels) - 1}+1e-6))]}}}},{t0});')
        if stamp:
            sf, st = fitcut(stamp.upper(), 84, 420, 40, .66)
            body += f'<div class="stamp" id="{pid}X" style="font-size:{sf}px;border-color:{sc};color:{sc}">{esc(st)}</div>'
            j += (f'tl.to("#{pid}L",{{stroke:"{sc}",duration:.3}},{tS - .3:.2f});'
                  f'tl.fromTo("#{pid}X",{{scale:2.4,opacity:0,rotation:-14}},{{scale:1,opacity:1,rotation:-8,duration:.22,ease:"power4.out",immediateRender:false}},{tS});'
                  f'tl.fromTo("#{pid}",{{x:-12}},{{x:0,duration:.4,ease:"elastic.out(1,.3)",immediateRender:false}},{tS});')
        if e < DUR: j += f'tl.to("#{pid}",{{yPercent:-100,duration:.3,ease:"power2.in"}},{e - .3:.2f});'
        out += (f'<div class="clip pn" id="{pid}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="2" '
                f'style="border-bottom-color:{AC}">{body}</div>\n')
        js += j + '\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#f5f6fb}}
body{{font-family:"Inter",sans-serif;color:{INK}}}
.cap{{position:absolute;left:0;width:1080px;display:flex;justify-content:center;text-align:center}}
.pill{{max-width:1000px;background:#fff;border-radius:999px;padding:14px 34px 16px;font-family:"Poppins",sans-serif;font-weight:600;font-size:50px;line-height:1.15;color:{INK};box-shadow:0 12px 34px rgba(17,24,39,.22);white-space:nowrap;overflow:hidden}}
.w{{display:inline-block}}
.cd{{position:absolute;background:#fff;border-radius:36px;box-shadow:0 22px 60px rgba(17,24,39,.28);overflow:hidden}}
.tt{{position:absolute;left:36px;top:28px;font-family:"Poppins",sans-serif;font-weight:600;font-size:34px;color:{INK};white-space:nowrap}}
.sb{{position:absolute;left:36px;top:76px;font-weight:400;font-size:24px;color:{MUT};white-space:nowrap}}
.chip{{position:absolute;left:140px;top:200px;width:800px;display:flex;justify-content:center;align-items:center;gap:18px;font-family:"Poppins",sans-serif;font-weight:500;font-size:44px;color:{INK};background:#fff;border-radius:999px;padding:18px 0;box-shadow:0 12px 34px rgba(17,24,39,.2);white-space:nowrap}}
.dot{{width:18px;height:18px;border-radius:50%;background:{AC};display:inline-block;flex:none}}
.plot{{position:absolute;left:0;top:118px;width:470px;height:215px}}
.bw{{position:absolute;bottom:0;height:215px}}
.br{{position:absolute;bottom:38px;left:0;border-radius:12px 12px 6px 6px;background:{AC};transform-origin:50% 100%}}
.bl{{position:absolute;bottom:0;width:90px;text-align:center;font-size:22px;font-weight:500;color:{MUT};white-space:nowrap}}
.tag{{position:absolute;right:28px;top:30px;padding:8px 18px;border-radius:999px;font-weight:700;font-size:28px;white-space:nowrap}}
.gs{{position:absolute;left:35px;top:92px}}
.gl{{position:absolute;right:28px;top:30px;padding:8px 18px;border-radius:999px;background:#fef3c7;color:#b45309;font-weight:700;font-size:26px;letter-spacing:1px;white-space:nowrap}}
.ls{{position:absolute;left:36px;top:96px}}
.num{{position:absolute;right:40px;top:22px;font-weight:700;font-size:64px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.badge{{position:absolute;right:40px;top:104px;padding:8px 20px;border-radius:999px;font-weight:700;font-size:28px;white-space:nowrap}}
.wow{{position:absolute;left:430px;top:30px;font-family:"Poppins",sans-serif;font-weight:700;font-size:48px;color:#fff;padding:2px 24px 6px;border-radius:20px;white-space:nowrap}}
.pn{{position:absolute;left:0;top:0;width:1080px;height:{SEAM}px;background:linear-gradient(180deg,#ffffff,#eef1fb);border-bottom:6px solid;overflow:hidden}}
.ph{{position:absolute;left:70px;top:70px;font-family:"Poppins",sans-serif;font-weight:600;font-size:46px;color:{INK};white-space:nowrap}}
.yr{{position:absolute;right:70px;top:64px;padding:8px 26px;border-radius:999px;font-weight:700;font-size:40px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.stamp{{position:absolute;left:540px;top:250px;padding:14px 34px;border:8px solid;border-radius:24px;background:rgba(255,255,255,.92);font-family:"Poppins",sans-serif;font-weight:700;font-size:84px;letter-spacing:4px;white-space:nowrap}}
.qr{{position:absolute;left:50px;top:75px;width:210px;height:210px}}
.qr svg{{position:absolute;left:0;top:0}}
.qm{{position:absolute;left:0;top:0;width:210px;height:210px;line-height:210px;text-align:center;font-family:"Poppins",sans-serif;font-weight:700;font-size:120px}}
.qt{{position:absolute;left:310px;top:62px;font-family:"Poppins",sans-serif;font-weight:600;font-size:56px;line-height:1.15;color:{INK};white-space:nowrap}}
.qi{{position:absolute;left:310px;top:232px;display:flex;gap:16px}}
.qc{{padding:10px 22px;border-radius:999px;background:#f1f3fa;font-weight:600;font-size:28px;color:{INK};white-space:nowrap}}
.rg{{position:absolute;left:140px;top:118px;width:190px;height:190px}}
.rg svg{{position:absolute;left:0;top:0}}
.rn{{position:absolute;left:0;top:0;width:190px;height:190px;line-height:190px;text-align:center;font-weight:700;font-size:48px;color:{INK};font-variant-numeric:tabular-nums}}
.st2{{position:absolute;right:28px;top:32px;font-weight:700;font-size:24px;white-space:nowrap}}
.dn{{position:absolute;left:50px;top:100px}}
.dc{{position:absolute;left:50px;top:100px;width:250px;height:250px;line-height:250px;text-align:center;font-weight:700;font-size:52px;font-variant-numeric:tabular-nums}}
.lg{{position:absolute;left:360px;top:110px;width:580px}}
.li{{display:flex;align-items:center;gap:18px;padding:0 20px;border-radius:18px;font-weight:500;color:{INK};white-space:nowrap}}
.li b{{margin-left:auto;font-weight:700}}
.sw{{width:26px;height:26px;border-radius:8px;display:inline-block;flex:none}}'''

    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{out}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    # hold every delayed fromTo in its FROM state until it fires (immediateRender:false alone shows the end state early)
    pre = ''.join(f'tl.set({m.group(1)},{m.group(2)},0);' for m in re.finditer(r'tl\.fromTo\(("[^"]+"),(\{[^}]*\}),\{[^}]*immediateRender:false[^}]*\}', js)
                  if 'elastic' not in m.group(0))
    doc = doc.replace('const tl=gsap.timeline({paused:true});', 'const tl=gsap.timeline({paused:true});' + pre, 1)
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(CARDS)} cards, {len(PANS)} panels, splits {SPLITS}')


if __name__ == '__main__':
    main()
