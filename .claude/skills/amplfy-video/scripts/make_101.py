#!/usr/bin/env python3
"""Style 101: paper collage / scrapbook. Torn-paper cut-outs, tape, red marker circles, emoji stickers and stepped
"stop-motion" pops (12 fps). Full frame with paper inserts in the clear zones around the face (top strip, left edge,
lower zone), plus split stretches where the speaker drops below a torn kraft-paper panel. Captions: dark marker text
on a torn cream strip with a highlighter swipe on the keyword.

Usage (from the project root):
  python3 scripts/make_101.py --words assets/words.json --content content/101.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e101.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word", ...) are 0-based indexes into words.json "words". A block runs
from the start of from_word until the start of word to_word+1 (or the end of the clip).
{
  "keywords": ["goyang", "kos"],              # caption words with a yellow highlighter swipe (case/punctuation ignored)
  "keyword_colors": {"tutup": "#ff9a85"},     # caption words with their own highlighter colour; they win over "keywords"
  "inserts": [ {"type": "clipping", "from_word": 5, "to_word": 10, ...} ],   # full-frame paper cut-outs
  "panels":  [ {"type": "versus", "from_word": 53, "to_word": 60, ...} ]     # split layout: panel on top, speaker below
}

INSERTS (full frame only; must not overlap a panel's words). Each type lives in a zone; two inserts in the SAME zone
must not overlap in time, inserts in different zones may. Minimum length 1.0 s.
  hop       (top)    an emoji sticker hopping across the top strip.        "emoji": "🔍"
  clipping  (top)    newspaper clipping, a word circled in red marker.     "kicker": "BERITA EKONOMI · HARI INI",
                     "headline": "BANYAK SYARIKAT", "word": "TUTUP", "at_word": 8 (when the circle is drawn)
  calendar  (top)    tear-off calendar, pages fly off, then a stamp.        "pages": ["TAHUN 1", "TAHUN 2", "TAHUN 3"] (2-4),
                     "stamp": "TUTUP" (optional), "stamp_at_word": 45, "note": "tapi…" (small yellow note, optional)
  note      (top)    a big marker word written on torn paper + stickers.   "word": "KENAPA?", "stickers": ["❓", "🤔"] (0-3,
                     placed at the sides of the face)
  shaky     (left)   a paper picture on the left edge that wobbles.        "picture": "office", "label": "goyang!"
  polaroid  (bottom) a polaroid in the lower right, a sticker pops on it.  "picture": "shop", "caption": "yang ini pula…",
                     "emoji": "👀", "emoji_at_word": 18

PANELS (split layout), in time order, no overlaps. Panels whose ranges touch (to_word + 1 == next from_word) share
one split stretch (the second one replaces the first without a new slide-in). A panel must last at least 1.2 s.
  hype      something impressive: a growing arrow, a picture with stars, then three words popping in.
            "intro": "company ni…", "picture": "building", "burst": "WOW!", "burst_at_word": 27,
            "tag": "POWER", "tag_at_word": 30, "word": "HEBAT", "word_at_word": 31   (burst/tag/word optional)
  versus    two paper cards: left now, right later with a big "???"-style value.
            "title": "luar vs dalam", "left_label": "LUARAN", "left_picture": "facade", "left_word": "GAH!",
            "left_word_at_word": 57, "right_label": "DALAMAN", "right_picture": "cracked", "right_value": "???",
            "right_at_word": 59   (left_label and right_label required)
  receipt   a receipt listing items, then a hanging price tag with a circled word and money stickers.
            "intro": "antara sebab…", "title": "RESIT", "items": ["sewa", "gaji"] (1-4), "item_mark": "−",
            "total": "−−−", "receipt_at_word": 62, "word": "KOS", "word_at_word": 64, "sticker": "💸"
Pictures: one of "building", "office", "shop", "facade", "cracked" (hand-drawn paper art) or any emoji (drawn big).
Times not given default to a fixed share of the block. Text rules: every text shrinks to fit its paper down to a
minimum size and is then cut with "…"; emoji fields keep their first 8 characters.
"""
import argparse, html, json, math, os, random, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 830                       # split: speaker video starts here; panel (0..890) overlaps it with a torn edge
INK, CREAM, KRAFT, RED, YEL, TEAL = '#2b2118', '#f6eedb', '#c9a273', '#d9462b', '#ffd54a', '#2a9d8f'
F = 1 / 12                       # stop-motion frame step
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
EM_PM, EM_HW, EM_NS = .68, .42, .72      # average glyph width (em): Permanent Marker caps, Caveat, Playfair 900 caps
ZONES = dict(hop='top', clipping='top', calendar='top', note='top', shaky='left', polaroid='bottom')
PANELS = ('hype', 'versus', 'receipt')

# ---- hand-drawn paper art: name -> (viewBox w, h, svg body)
DRAW = {
    'office': (290, 420, '<rect x="40" y="60" width="200" height="300" fill="#e9dcc0" stroke="#2b2118" stroke-width="6"/>'
               + ''.join(f'<rect x="{70 + c * 60}" y="{90 + r * 60}" width="36" height="36" fill="#7fb7d9" stroke="#2b2118" stroke-width="4"/>' for r in range(4) for c in range(3))
               + '<rect x="115" y="300" width="50" height="60" fill="#8a5a3c" stroke="#2b2118" stroke-width="4"/>'),
    'shop': (330, 240, '<rect x="60" y="30" width="150" height="190" fill="#f3e3c3" stroke="#2b2118" stroke-width="5"/>'
             + ''.join(f'<rect x="{80 + c * 44}" y="{50 + r * 44}" width="26" height="26" fill="#ffd54a" stroke="#2b2118" stroke-width="3"/>' for r in range(3) for c in range(3))
             + '<rect x="215" y="100" width="80" height="120" fill="#e9dcc0" stroke="#2b2118" stroke-width="5"/>'),
    'building': (300, 480, '<rect x="0" y="40" width="300" height="440" fill="#f3e3c3" stroke="#2b2118" stroke-width="7"/>'
                 '<polygon points="-20,40 150,-30 320,40" fill="#d9462b" stroke="#2b2118" stroke-width="7"/>'
                 + ''.join(f'<rect x="{30 + c * 90}" y="{80 + r * 80}" width="56" height="50" fill="#ffd54a" stroke="#2b2118" stroke-width="5"/>' for r in range(4) for c in range(3))
                 + '<rect x="115" y="400" width="70" height="80" fill="#8a5a3c" stroke="#2b2118" stroke-width="5"/>'),
    'facade': (340, 400, '<rect x="10" y="90" width="320" height="300" fill="#fff3d6" stroke="#2b2118" stroke-width="6"/>'
               '<polygon points="0,90 170,10 340,90" fill="#ffd54a" stroke="#2b2118" stroke-width="6"/>'
               + ''.join(f'<rect x="{38 + c * 70}" y="120" width="30" height="250" fill="#f6eedb" stroke="#2b2118" stroke-width="5"/>' for c in range(4))),
    'cracked': (340, 400, '<rect x="10" y="90" width="320" height="300" fill="#e3d6bd" stroke="#2b2118" stroke-width="6" stroke-dasharray="14 10"/>'
                '<path d="M170 92 L150 160 L190 210 L140 280 L175 388" fill="none" stroke="#2b2118" stroke-width="7"/>'
                '<path d="M150 160 L90 180 M190 210 L260 200 M140 280 L70 310" fill="none" stroke="#2b2118" stroke-width="5"/>'),
}


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def cut(s, n):
    s = str(s)
    return s if len(s) <= n else s[:max(n - 1, 1)] + '…'


def fit(text, max_px, width, em, min_px):
    """(font size, text) so that one line of `text` fits `width`; below min_px the text is cut with '…'."""
    text = str(text)
    fs = max(min_px, min(max_px, int(width / (max(len(text), 1) * em))))
    return fs, cut(text, max(int(width / (fs * em)), 2))


def emo(s):
    return cut(s, 8) if len(str(s)) > 8 else str(s)


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3b30", got {v!r}')
    return v


def torn(w, h, seed, amp=8, step=28):
    """Jagged polygon (px) around a w x h box: torn paper edge."""
    r = random.Random(seed); p = []
    for x in range(0, w, step): p.append((x, r.uniform(0, amp)))
    for y in range(0, h, step): p.append((w - r.uniform(0, amp * .6), y))
    for x in range(w, 0, -step): p.append((x, h - r.uniform(0, amp)))
    for y in range(h, 0, -step): p.append((r.uniform(0, amp * .6), y))
    return 'polygon(' + ','.join(f'{x:.0f}px {y:.0f}px' for x, y in p) + ')'


def torn_pct(seed, n=34, amp=9):
    """Torn top/bottom edges in % x / px y, for boxes whose width is not known (captions)."""
    r = random.Random(seed)
    top = [(i * 100 / n, r.uniform(0, amp)) for i in range(n + 1)]
    bot = [(100 - i * 100 / n, r.uniform(0, amp)) for i in range(n + 1)]
    return 'polygon(' + ','.join(f'{x:.1f}% {y:.0f}px' for x, y in top) + ',' + ','.join(f'{x:.1f}% calc(100% - {y:.0f}px)' for x, y in bot) + ')'


def paper(pid, x, y, w, h, bg, inner, seed, extra=''):
    return (f'<div class="pa" id="{pid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{extra}">'
            f'<div class="pp" style="clip-path:{torn(w, h, seed)};background:{bg}"></div>{inner}</div>')


def tape(x, y, w=150, rot=-8):
    return f'<div class="tp" style="left:{x}px;top:{y}px;width:{w}px;transform:rotate({rot}deg)"></div>'


def scribble(cx, cy, rx, ry, seed, turns=1.18):
    """Hand-drawn marker loop as an SVG path."""
    r = random.Random(seed); pts = []
    n = 46
    for i in range(n + 1):
        a = -2.2 + i / n * turns * 2 * math.pi
        k = 1 + r.uniform(-.04, .04) + .06 * i / n
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    return 'M' + ' L'.join(f'{x:.0f} {y:.0f}' for x, y in pts)


def svg(inner, w=1080, h=860, x=0, y=0, vb=None, sid=''):
    vw, vh = vb or (w, h)
    i = f' id="{sid}"' if sid else ''
    return (f'<svg{i} style="position:absolute;left:{x}px;top:{y}px;overflow:visible" width="{w}" height="{h}" '
            f'viewBox="0 0 {vw} {vh}">{inner}</svg>')


def marker(sid, d, w, h, col=RED, wdt=9, tag='path'):
    """Marker stroke in its own <svg> so it can be revealed with a clip-path wipe."""
    attr = f'd="{d}"' if tag == 'path' else f'points="{d}"'
    return svg(f'<{tag} class="mk" {attr} stroke="{col}" stroke-width="{wdt}"/>', w, h, sid=sid)


def pic(name, w, h, x=0, y=0):
    """Named paper drawing scaled into a w x h box, or an emoji drawn big in the same box."""
    if name in DRAW:
        vw, vh, body = DRAW[name]
        return svg(body, w, h, x, y, (vw, vh))
    return (f'<div class="pe" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;font-size:{int(min(w, h) * .7)}px">'
            f'{esc(emo(name))}</div>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e101.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                               os.path.join(ENGINE, clip)]).decode().strip()), 3)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)
    js = []

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return min(RAW[i]['start'], DUR)

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    def span(b, where, min_s):
        f, t = widx(b.get('from_word'), where + ' from_word'), widx(b.get('to_word'), where + ' to_word')
        if t < f: fail(f'{where}: to_word must be >= from_word')
        b['s'] = round(wt(f), 2)
        b['e'] = round(wt(t + 1), 2) if t + 1 < N else DUR
        if b['e'] - b['s'] < min_s: fail(f'{where}: lasts only {b["e"] - b["s"]:.1f}s; cover more words (min {min_s}s)')

    def at(b, key, where, frac):
        """Time of word b[key] (must be inside the block), else a share `frac` of the block."""
        v = b.get(key)
        if v is None: return round(b['s'] + (b['e'] - b['s']) * frac, 2)
        i = widx(v, f'{where} {key}')
        if not b['from_word'] <= i <= b['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
        return round(min(wt(i), b['e'] - .25), 2)

    def text(b, key, where, required=False, default=''):
        v = b.get(key, default)
        if v is None: v = ''
        if not isinstance(v, (str, int, float)): fail(f'{where}: "{key}" must be a text')
        if required and not str(v).strip(): fail(f'{where}: needs "{key}"')
        return str(v)

    # ---- motion helpers (all tl.set / stepped eases: deterministic when seeked)
    def pop(sel, t, r=0, s=1):
        js.append(f'tl.set("{sel}",{{scale:0,rotation:{r}}},0);' + ''.join(
            f'tl.set("{sel}",{{scale:{k * s:.3f},rotation:{r + dr}}},{t + i * F:.3f});'
            for i, (k, dr) in enumerate([(.25, -12), (1.22, 6), (.9, -3), (1.05, 1.5), (1, 0)])))

    def boil(sel, t, e, r=0):
        n = int((e - t) / .25) - 1
        if n > 0: js.append(f'tl.to("{sel}",{{rotation:{r + 1.3},duration:.25,ease:"steps(1)",repeat:{n},yoyo:true}},{t:.3f});')

    def out_(sel, t):
        js.append(''.join(f'tl.set("{sel}",{{scale:{k}}},{t - (3 - i) * F:.3f});' for i, k in enumerate([1.08, .55, 0])))

    def draw(sel, t, d=.42):
        js.append(f'tl.set("{sel}",{{clipPath:"inset(0 100% 0 0)"}},0);'
                  f'tl.to("{sel}",{{clipPath:"inset(0 0% 0 0)",duration:{d},ease:"steps(7)"}},{t:.3f});')

    def picname(b, key, where, default):
        v = b.get(key, default)
        if not isinstance(v, str) or not v.strip(): fail(f'{where}: "{key}" must be one of {", ".join(DRAW)} or an emoji')
        return v.strip()

    # ---- panels -> split stretches
    P = CT.get('panels', [])
    if not isinstance(P, list): fail('"panels" must be a list')
    prev_to = -1
    for n, p in enumerate(P):
        w = f'panel {n}'
        if not isinstance(p, dict) or p.get('type') not in PANELS: fail(f'{w}: "type" must be one of {", ".join(PANELS)}')
        span(p, w, 1.2)
        if p['from_word'] <= prev_to: fail(f'{w}: overlaps the previous panel (from_word must be > {prev_to})')
        prev_to = p['to_word']
    for n, p in enumerate(P):
        p['first'] = n == 0 or P[n - 1]['to_word'] + 1 != p['from_word']
        if not p['first']: P[n - 1]['e'] = p['s']
    SPLITS = []
    for p in P:
        if p['first']: SPLITS.append([p['s'], p['e']])
        else: SPLITS[-1][1] = p['e']

    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    BREAKS = sorted({x for s in SPLITS for x in s})

    # ---- full-frame inserts
    broll = []

    def clip_div(cid, s, e, inner, track):
        broll.append(f'<div class="clip lay" id="{cid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="{track}">{inner}</div>')

    I = CT.get('inserts', [])
    if not isinstance(I, list): fail('"inserts" must be a list')
    for n, b in enumerate(I):
        w = f'insert {n}'
        if not isinstance(b, dict) or b.get('type') not in ZONES: fail(f'{w}: "type" must be one of {", ".join(ZONES)}')
        span(b, w, 1.0)
        for k, (ss, se) in enumerate(SPLITS):
            if b['s'] < se and b['e'] > ss: fail(f'{w}: words {b["from_word"]}-{b["to_word"]} run into a panel (split {ss:.2f}-{se:.2f}s); inserts are full-frame only')
        for m in range(n):
            o = I[m]
            if ZONES[o['type']] == ZONES[b['type']] and b['s'] < o['e'] and b['e'] > o['s']:
                fail(f'{w}: overlaps insert {m} in the {ZONES[b["type"]]} zone; move one of them')
    TRACK = dict(top=3, left=4, bottom=5)
    for n, b in enumerate(I):
        w, s, e, ty, iid = f'insert {n} ({b["type"]})', b['s'], b['e'], b['type'], f'i{n}'
        tr = TRACK[ZONES[ty]]
        if ty == 'hop':
            em = emo(text(b, 'emoji', w, default='🔍') or '🔍')
            clip_div(iid, s, e, f'<div class="stk" id="{iid}m" style="left:0;top:0">{esc(em)}</div>', tr)
            hops = [(330, 120, 8), (520, 170, -6), (700, 110, 10), (860, 160, -4)]
            js.append(f'tl.set("#{iid}m",{{x:120,y:150}},0);' + ''.join(
                f'tl.set("#{iid}m",{{x:{x},y:{y},rotation:{r}}},{s + (k + 1) * (e - s - .3) / 5:.3f});' for k, (x, y, r) in enumerate(hops)))
            pop(f'#{iid}m', s, -10); out_(f'#{iid}m', e)
        elif ty == 'clipping':
            kf, kick = fit(text(b, 'kicker', w).upper(), 30, 820, .9, 18)
            hf, head = fit(text(b, 'headline', w).upper(), 76, 820, EM_NS, 40)
            wf, word = fit(text(b, 'word', w, required=True).upper(), 110, 820, EM_NS, 50)
            rx = min(430, max(130, len(word) * wf * EM_NS / 2 + 40))
            inner = (paper(iid + 'p', 0, 0, 900, 330, '#efe9dc', '', 11)
                     + f'<div class="ns" style="top:26px;font-size:{kf}px;letter-spacing:8px;color:#6b6152">{esc(kick)}</div>'
                     + '<div style="position:absolute;left:40px;right:40px;top:72px;border-top:4px solid #2b2118;border-bottom:1px solid #2b2118;height:8px"></div>'
                     + f'<div class="ns" style="top:{134 - hf // 2}px;font-size:{hf}px">{esc(head)}</div>'
                     + f'<div class="ns" id="{iid}t" style="top:{233 - wf // 2}px;font-size:{wf}px;color:#2b2118">{esc(word)}</div>'
                     + marker(iid + 'c', scribble(450, 240, rx, 72, 3), 900, 330)
                     + tape(-30, -6, 170, -22) + tape(770, -10, 160, 18))
            clip_div(iid, s, e, f'<div id="{iid}g" class="grp" style="left:90px;top:70px;width:900px;height:330px">{inner}</div>', tr)
            tc = at(b, 'at_word', w, .5)
            pop(f'#{iid}g', s, -3); boil(f'#{iid}g', s + .5, e - .3, -3); draw(f'#{iid}c', tc); out_(f'#{iid}g', e)
            js.append(f'tl.to("#{iid}t",{{color:"{RED}",duration:.01}},{tc + .04:.3f});')
        elif ty == 'calendar':
            pages = b.get('pages')
            if not isinstance(pages, list) or not 2 <= len(pages) <= 4: fail(f'{w}: "pages" must be a list of 2-4 short labels')
            np_ = len(pages); html_p = ''
            for i, lab in enumerate(reversed(pages)):           # last page at the bottom of the pile
                k = np_ - 1 - i
                lf, lab = fit(str(lab).upper(), 120, 520, EM_PM, 50)
                html_p += (f'<div class="pa" id="{iid}p{k}" style="left:0;top:0;width:560px;height:300px;transform-origin:10% 0%">'
                           f'<div class="pp" style="clip-path:{torn(560, 300, 41 + i, amp=6)};background:#fffaf0"></div>'
                           '<div style="position:absolute;left:0;top:0;width:560px;height:70px;background:#d9462b"></div>'
                           f'<div class="pm" style="left:0;width:560px;top:{156 - lf // 2}px;font-size:{lf}px;color:#2b2118">{esc(lab)}</div></div>')
            stamp = text(b, 'stamp', w).upper()
            inner = (html_p + '<div style="position:absolute;left:60px;top:-14px;width:440px;height:30px;'
                     'background:repeating-linear-gradient(90deg,#555 0 14px,transparent 14px 58px)"></div>')
            if stamp:
                sf, stamp = fit(stamp, 130, 400, EM_PM, 48)
                inner += f'<div id="{iid}s" class="stamp" style="font-size:{sf}px;top:{70 + (130 - sf) // 2}px">{esc(stamp)}</div>'
            note = text(b, 'note', w)
            extra = ''
            if note:
                nf, note = fit(note, 62, 300, EM_HW, 30)
                extra = (f'<div class="hw" id="{iid}n" style="left:40px;top:430px;font-size:{nf}px;text-align:left;color:#2b2118;'
                         f'background:#ffd54a;padding:10px 18px;clip-path:polygon(0 4%,100% 0,98% 100%,2% 96%)">{esc(note)}</div>')
            clip_div(iid, s, e, f'<div id="{iid}g" class="grp" style="left:260px;top:80px;width:560px;height:300px">{inner}</div>' + extra, tr)
            pop(f'#{iid}g', s, 2)
            if note:
                pop(f'#{iid}n', s + .04, -6); out_(f'#{iid}n', min(s + 1.0, e - .1))
            tS = at(b, 'stamp_at_word', w, .75) if stamp else e
            gap = max(.15, min(.4, (tS - s - 1.1) / (np_ - 1)))
            for k in range(np_ - 1):
                t0 = min(s + .9 + k * gap, e - .5)
                js.append(''.join(f'tl.set("#{iid}p{k}",{{rotation:{r},y:{y},opacity:{o}}},{t0 + q * F:.3f});' for q, (r, y, o) in
                                  enumerate([(-8, 10, 1), (-22, 60, 1), (-38, 170, .8), (-55, 320, .4), (-60, 420, 0)])))
            if stamp:
                tS = max(tS, s + .9 + (np_ - 1) * gap)
                js.append(f'tl.set("#{iid}s",{{opacity:0}},0);' + ''.join(f'tl.set("#{iid}s",{{opacity:1,scale:{k},rotation:{r}}},{tS + i * F:.3f});'
                                                                       for i, (k, r) in enumerate([(2.4, -4), (1.5, -10), (.92, -13), (1.03, -11), (1, -12)])))
                js.append(''.join(f'tl.set("#{iid}g",{{x:{x}}},{tS + d:.3f});' for x, d in [(-12, 0), (9, .08), (-4, .16), (0, .25)]))
            out_(f'#{iid}g', e)
        elif ty == 'note':
            wf, word = fit(text(b, 'word', w, required=True).upper(), 150, 760, EM_PM, 60)
            st = b.get('stickers', [])
            if not isinstance(st, list) or len(st) > 3: fail(f'{w}: "stickers" must be a list of 0-3 emoji')
            inner = (paper(iid + 'p', 0, 0, 820, 300, '#fffaf0', f'<div class="pm" id="{iid}t" style="left:0;width:820px;top:{141 - wf // 2}px;font-size:{wf}px;color:{RED}">{esc(word)}</div>', 51)
                     + tape(-24, 20, 150, -30) + tape(690, 230, 150, -25))
            spots = [(60, 600, 150, -12), (880, 520, 120, 10), (120, 880, 110, 8)]
            stk = ''.join(f'<div class="stk" id="{iid}q{i}" style="left:{x}px;top:{y}px;font-size:{fs}px">{esc(emo(q))}</div>'
                          for i, (q, (x, y, fs, _)) in enumerate(zip(st, spots)))
            clip_div(iid, s, e, f'<div id="{iid}g" class="grp" style="left:130px;top:70px;width:820px;height:300px">{inner}</div>' + stk, tr)
            pop(f'#{iid}g', s, -2)
            js.append(f'tl.set("#{iid}t",{{clipPath:"inset(0 100% 0 0)"}},0);tl.to("#{iid}t",{{clipPath:"inset(0 0% 0 0)",duration:.5,ease:"steps(6)"}},{s + .05:.3f});')
            for i in range(len(st)):
                t = min(s + .4 + i * .35, e - .4); pop(f'#{iid}q{i}', t, spots[i][3])
            boil(f'#{iid}g', s + .6, e - .2, -2)
            if st: boil(f'#{iid}q0', s + .8, e - .2, -12)
            out_(f'#{iid}g', e)
        elif ty == 'shaky':
            lf, lab = fit(text(b, 'label', w), 64, 280, EM_HW, 30)
            inner = (paper(iid + 'p', 0, 0, 290, 420, CREAM, '', 21) + pic(picname(b, 'picture', w, 'office'), 290, 420 if lab else 400, 0, 0 if lab else 10)
                     + (f'<div class="hw" style="left:0;width:290px;top:{400 - lf // 2}px;font-size:{lf}px;color:{RED}">{esc(lab)}</div>' if lab else '')
                     + tape(70, -18, 150, -6))
            clip_div(iid, s, e, f'<div id="{iid}g" class="grp" style="left:30px;top:560px;width:290px;height:420px;transform-origin:50% 100%">{inner}</div>', tr)
            pop(f'#{iid}g', s, 4)
            rep = int((e - s - .5) / .17)
            if rep > 0: js.append(f'tl.to("#{iid}g",{{rotation:-7,duration:.17,ease:"steps(2)",repeat:{rep},yoyo:true}},{s + .1:.3f});')
            out_(f'#{iid}g', e)
        elif ty == 'polaroid':
            cf, cap = fit(text(b, 'caption', w), 50, 320, EM_HW, 26)
            em = emo(text(b, 'emoji', w))
            inner = ('<div class="pol"><div class="polin">' + pic(picname(b, 'picture', w, 'shop'), 330, 240)
                     + f'</div><div class="hw" style="left:0;width:340px;top:{287 - cf // 2}px;font-size:{cf}px">{esc(cap)}</div></div>'
                     + (f'<div class="stk" id="{iid}e" style="left:250px;top:-40px;font-size:96px">{esc(em)}</div>' if em else '')
                     + tape(120, -16, 120, 4))
            clip_div(iid, s, e, f'<div id="{iid}g" class="grp" style="left:640px;top:1560px;width:340px;height:330px">{inner}</div>', tr)
            pop(f'#{iid}g', s, 5); boil(f'#{iid}g', s + .5, e - .2, 5)
            if em: pop(f'#{iid}e', at(b, 'emoji_at_word', w, .45), -8)
            out_(f'#{iid}g', e)

    # ---- split panels
    panels = []

    def edge(seed):
        """Flat top, torn bottom edge (y 860..890) for the split panel."""
        r = random.Random(seed)
        return 'polygon(0px 0px,1080px 0px,' + ','.join(f'{x}px {860 + r.uniform(0, 30):.0f}px' for x in range(1080, -1, -30)) + ')'

    burst = 'polygon(' + ','.join(f'{50 + (50 if i % 2 == 0 else 34) * math.cos(i * math.pi / 9):.1f}% {50 + (50 if i % 2 == 0 else 34) * math.sin(i * math.pi / 9):.1f}%' for i in range(18)) + ')'
    for n, p in enumerate(P):
        w, s, e, pid = f'panel {n} ({p["type"]})', p['s'], p['e'], f'p{n}'
        if p['type'] == 'hype':
            inf, intro = fit(text(p, 'intro', w), 58, 940, EM_HW, 30)
            bu, tg, wd = text(p, 'burst', w).upper(), text(p, 'tag', w).upper(), text(p, 'word', w).upper()
            inner = ((f'<div class="hw" style="left:60px;top:40px;font-size:{inf}px;text-align:left">{esc(intro)}</div>' if intro else '')
                     + marker(pid + 'a', '70,600 150,520 210,560 290,420', 1080, 860, TEAL, 12, 'polyline')
                     + marker(pid + 'b', '250,420 290,420 285,462', 1080, 860, TEAL, 12, 'polyline')
                     + paper(pid + 'pic', 390, 130, 330, 540, '#fffaf0', pic(picname(p, 'picture', w, 'building'), 300, 480, 15, 40), 31, 'transform:rotate(-2deg)')
                     + tape(470, 110, 170, -4)
                     + ''.join(f'<div class="stk" id="{pid}s{i}" style="left:{x}px;top:{y}px;font-size:84px">⭐</div>' for i, (x, y) in enumerate([(330, 120), (690, 160), (360, 560), (700, 520)])))
            if bu:
                bf, bu = fit(bu, 92, 250, EM_PM, 36)
                inner += (f'<div id="{pid}w" class="grp" style="left:40px;top:150px;width:300px;height:300px"><div style="position:absolute;inset:0;background:#ffd54a;clip-path:{burst}"></div>'
                          f'<div class="pm" style="left:0;width:300px;top:{142 - bf // 2}px;font-size:{bf}px;color:#d9462b">{esc(bu)}</div></div>')
            if tg:
                tf, tg = fit(tg, 76, 250, EM_PM, 30)
                inner += paper(pid + 't', 760, 210, 280, 130, '#2b2118', f'<div class="pm" style="left:0;width:280px;top:{60 - tf // 2}px;font-size:{tf}px;color:#ffd54a">{esc(tg)}</div>', 33)
            if wd:
                wf, wd = fit(wd, 100, 310, EM_PM, 40)
                inner += (f'<div id="{pid}h" class="grp" style="left:740px;top:400px;width:320px;height:160px"><div class="pm" style="left:0;width:320px;top:{60 - wf // 2}px;font-size:{wf}px;color:#2b2118">{esc(wd)}</div>'
                          + marker(pid + 'u', 'M10 128 C 90 112, 200 140, 310 116', 320, 160, RED, 11) + '</div>')
            d = e - s
            draw(f'#{pid}a', s + .2, .5); draw(f'#{pid}b', s + .7, .2)
            for i, r in enumerate([-10, 12, 8, -14]): pop(f'#{pid}s{i}', s + .2 + i * .1, r, .9)
            if bu:
                tb = at(p, 'burst_at_word', w, .32); pop(f'#{pid}w', tb, -8); boil(f'#{pid}w', tb + .5, e - .05, -8)
            if tg: pop(f'#{pid}t', at(p, 'tag_at_word', w, .6), 6)
            if wd:
                th = at(p, 'word_at_word', w, .78); pop(f'#{pid}h', th, -3); draw(f'#{pid}u', th + .13, .3)
        elif p['type'] == 'versus':
            tf, title = fit(text(p, 'title', w), 60, 1000, EM_HW, 30)
            lf, ll = fit(text(p, 'left_label', w, required=True).upper(), 64, 420, EM_PM, 30)
            rf, rl = fit(text(p, 'right_label', w, required=True).upper(), 64, 420, EM_PM, 30)
            rv = text(p, 'right_value', w).upper()
            lw = text(p, 'left_word', w).upper()
            inner = ((f'<div class="hw" style="left:0;width:1080px;top:30px;font-size:{tf}px">{esc(title)}</div>' if title else '')
                     + f'<div id="{pid}L" class="grp" style="left:50px;top:110px;width:460px;height:560px">'
                     + paper(pid + 'Lp', 0, 0, 460, 560, '#fffaf0', f'<div class="pm" style="left:0;width:460px;top:{58 - lf // 2}px;font-size:{lf}px;color:{TEAL}">{esc(ll)}</div>'
                             + pic(picname(p, 'left_picture', w, 'facade'), 340, 400, 60, 120), 61)
                     + tape(150, -18, 160, -3) + '</div>'
                     + f'<div id="{pid}R" class="grp" style="left:570px;top:110px;width:460px;height:560px">'
                     + paper(pid + 'Rp', 0, 0, 460, 560, '#efe2c8', f'<div class="pm" style="left:0;width:460px;top:{58 - rf // 2}px;font-size:{rf}px;color:{RED}">{esc(rl)}</div>'
                             + pic(picname(p, 'right_picture', w, 'cracked'), 340, 400, 60, 120), 62)
                     + tape(150, -18, 160, 4))
            if rv:
                vf, rv = fit(rv, 150, 420, EM_PM, 50)
                inner += f'<div class="pm" id="{pid}Q" style="left:0;width:460px;top:{375 - vf // 2}px;font-size:{vf}px;color:{RED}">{esc(rv)}</div>'
            inner += ('</div>' + ''.join(f'<div class="stk" id="{pid}s{i}" style="left:{x}px;top:{y}px;font-size:76px">✨</div>' for i, (x, y) in enumerate([(30, 180), (400, 120), (430, 520)])))
            if lw:
                gf, lw = fit(lw, 90, 400, EM_PM, 36)
                gw = max(260, int(len(lw) * gf * EM_PM) + 40)
                inner += (f'<div id="{pid}G" class="grp" style="left:{280 - gw // 2}px;top:560px;width:{gw}px;height:110px"><div class="pm" style="left:0;width:{gw}px;top:{45 - gf // 2}px;font-size:{gf}px;color:#2b2118">{esc(lw)}</div>'
                          + marker(pid + 'C', scribble(gw / 2, 52, gw / 2 + 5, 52, 7), gw, 110, RED, 8) + '</div>')
            tR = at(p, 'right_at_word', w, .78)
            pop(f'#{pid}L', s + .15, -3); boil(f'#{pid}L', s + .7, e - .15, -3)
            ts = min(s + 1.1, tR - .5)
            for i, r in enumerate([10, -12, 6]): pop(f'#{pid}s{i}', max(s + .3, ts) + i * .15, r, .9)
            if lw:
                tg = at(p, 'left_word_at_word', w, .52); pop(f'#{pid}G', tg, -4); draw(f'#{pid}C', tg + .38, .35)
            pop(f'#{pid}R', tR, 3)
            if rv: pop(f'#{pid}Q', min(tR + .2, e - .1), -5)
        else:  # receipt
            inf, intro = fit(text(p, 'intro', w), 62, 640, EM_HW, 30)
            tf, title = fit(text(p, 'title', w, default='RESIT').upper(), 48, 310, EM_PM, 24)
            items = p.get('items', [])
            if not isinstance(items, list) or not 1 <= len(items) <= 4: fail(f'{w}: "items" must be a list of 1-4 short texts')
            mf, mark = fit(text(p, 'item_mark', w, default='−'), 46, 110, EM_HW, 24)
            ttf, total = fit(text(p, 'total', w, default='−−−').upper(), 64, 310, EM_PM, 28)
            rows = ''
            for i, it in enumerate(items):
                if not isinstance(it, (str, int, float)): fail(f'{w}: item {i} must be a text')
                f2, it = fit(it, 46, 170, EM_HW, 26)
                rows += (f'<div class="hw" style="left:30px;width:180px;top:{90 + i * 64 + (46 - f2) // 2}px;font-size:{f2}px;text-align:left">{esc(it)}</div>'
                         f'<div class="hw" style="left:200px;width:120px;top:{90 + i * 64 + (46 - mf) // 2}px;font-size:{mf}px;text-align:right">{esc(mark)}</div>')
            wd = text(p, 'word', w).upper()
            st = emo(text(p, 'sticker', w, default='💸'))
            inner = ((f'<div class="hw" id="{pid}N" style="left:60px;top:40px;font-size:{inf}px;text-align:left">{esc(intro)}</div>' if intro else '')
                     + paper(pid + 'R', 80, 150, 350, 520, '#ffffff', f'<div class="pm" style="left:0;width:350px;top:{48 - tf // 2}px;font-size:{tf}px;color:#2b2118">{esc(title)}</div>' + rows
                             + '<div style="position:absolute;left:30px;right:30px;top:360px;border-top:4px dashed #2b2118"></div>'
                             + f'<div class="pm" style="left:0;width:350px;top:{417 - ttf // 2}px;font-size:{ttf}px;color:#d9462b">{esc(total)}</div>', 71, 'transform:rotate(-5deg)')
                     + tape(170, 130, 150, -10))
            if wd:
                wf, wd = fit(wd, 190, 420, EM_PM, 60)
                cw = min(215, len(wd) * wf * EM_PM / 2 + 40)
                inner += ('<div style="position:absolute;left:740px;top:0;width:6px;height:240px;background:#2b2118"></div>'
                          f'<div id="{pid}T" class="grp" style="left:520px;top:220px;width:460px;height:400px;transform-origin:50% 0%">'
                          '<div style="position:absolute;inset:0;background:#ffd54a;clip-path:polygon(50% 0,100% 22%,100% 100%,0 100%,0 22%);border-radius:20px"></div>'
                          '<div style="position:absolute;left:204px;top:44px;width:52px;height:52px;border-radius:50%;background:#c9a273;border:6px solid #2b2118"></div>'
                          f'<div class="pm" style="left:0;width:460px;top:{240 - wf // 2}px;font-size:{wf}px;color:#2b2118">{esc(wd)}</div>'
                          + marker(pid + 'C', scribble(230, 245, cw, 95, 9), 460, 400, RED, 10) + '</div>')
            if st: inner += ''.join(f'<div class="stk" id="{pid}s{i}" style="left:{x}px;top:{y}px;font-size:90px">{esc(st)}</div>' for i, (x, y) in enumerate([(430, 120), (930, 560), (450, 600)]))
            if intro: pop(f'#{pid}N', s + .05, -3)
            pop(f'#{pid}R', at(p, 'receipt_at_word', w, .25), -5)
            tT = at(p, 'word_at_word', w, .6)
            if wd:
                js.append(f'tl.set("#{pid}T",{{rotation:0,scale:0}},0);' + ''.join(f'tl.set("#{pid}T",{{scale:1,y:{y},rotation:{r}}},{tT + i * F:.3f});' for i, (y, r) in
                                                                                    enumerate([(-200, 0), (-60, 9), (10, -7), (0, 5), (0, -3), (0, 2), (0, 0)])))
                draw(f'#{pid}C', min(tT + .45, e - .3), .25)
            if st:
                for i, r in enumerate([-10, 14, -6]): pop(f'#{pid}s{i}', min(tT + .18 + i * .12, e - .2), r, .9)
        panels.append(f'<div class="clip pn" id="{pid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="2">'
                      f'<div class="pnbg" style="clip-path:{edge(17 * n + 5)}"></div>{inner}</div>')
        if p['first']:
            js.append(''.join(f'tl.set("#{pid}",{{yPercent:{v}}},{s + i * F:.3f});' for i, v in enumerate([-100, -62, -24, 4, 0])))

    # ---- captions
    ws = []
    for w in RAW:
        t = re.sub(r'[.,?!…]+$', '', w['w']).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=min(w['start'], DUR), end=min(w['end'], DUR), brk=bool(re.search(r'[,.?!…]$', w['w']))))
    ph, cur = [], []
    for w in ws:
        if cur:
            gap = w['start'] - cur[-1]['end'] > 0.3
            cross = any(cur[0]['start'] < b <= w['start'] for b in BREAKS)
            cap = w['w'][0].isupper()                     # a capital starts a new sentence
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross or cap: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)
    hl = {norm(k): YEL for k in CT.get('keywords', [])}
    hl.update({norm(k): color(v, f'keyword_colors.{k}', YEL) for k, v in CT.get('keyword_colors', {}).items()})
    own = {norm(k) for k in CT.get('keyword_colors', {})}

    def line_w(p, fs): return sum(len(w['w']) * fs * .6 + 24 + fs * .25 for w in p) + 68

    caps = []
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .3) if pi + 1 < len(ph) else DUR
        split = is_split(s)
        longest = max(len(w['w']) for w in p)
        fs = max(36, min(64, int((1000 - 92) / (longest * .6 + .25))))     # one long word must fit one line
        if split:                                                           # keep one line above the head
            while fs > 40 and line_w(p, fs) > 1000: fs -= 2
        h = next((w for w in p if norm(w['w']) in own), None) or next((w for w in p if norm(w['w']) in hl), None)
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        rot = (-1.6, 1.2, -.6, 1.8)[pi % 4]
        caps.append(f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .1):.2f}" data-track-index="6" style="top:{712 if split else 1330}px">'
                    f'<div class="cw" id="cw{pi}"><div class="box" style="font-size:{fs}px;clip-path:{torn_pct(pi)}">{sp}</div></div></div>')
        js.append(''.join(f'tl.set("#cw{pi}",{{scale:{k},rotation:{rot + d}}},{s + i * F:.3f});' for i, (k, d) in enumerate([(.7, -4), (1.07, 2), (1, 0)])))
        if h:
            k, col = p.index(h), hl[norm(h['w'])]
            js.append(f'tl.set("#w{pi}_{k}",{{backgroundImage:"linear-gradient({col},{col})"}},0);'
                      f'tl.to("#w{pi}_{k}",{{backgroundSize:"100% 46%",duration:.2,ease:"steps(4)"}},{h["start"]:.2f});')

    # ---- layout switches
    js.append('tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%"},0);')
    for s, e in SPLITS:
        js.append(f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 35%"}},{s});')
        if e < DUR: js.append(f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});')

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#1a140e}}
.lay{{position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none}}
.grp{{position:absolute}}
.pa{{position:absolute;filter:drop-shadow(0 10px 10px rgba(0,0,0,.35))}}
.pp{{position:absolute;inset:0;background-image:radial-gradient(rgba(120,90,50,.08) 1px,transparent 1.5px);background-size:9px 9px}}
.tp{{position:absolute;height:46px;background:rgba(246,232,190,.82);clip-path:polygon(0 8%,4% 0,8% 10%,12% 0,88% 0,92% 9%,96% 0,100% 10%,100% 90%,96% 100%,92% 91%,88% 100%,12% 100%,8% 92%,4% 100%,0 90%);box-shadow:0 2px 4px rgba(0,0,0,.15)}}
.stk{{position:absolute;font-size:130px;line-height:1;white-space:nowrap;filter:drop-shadow(0 0 0 #fff) drop-shadow(4px 0 0 #fff) drop-shadow(-4px 0 0 #fff) drop-shadow(0 4px 0 #fff) drop-shadow(0 -4px 0 #fff) drop-shadow(0 8px 8px rgba(0,0,0,.35))}}
.pe{{position:absolute;display:flex;align-items:center;justify-content:center;line-height:1;white-space:nowrap;overflow:hidden}}
.ns{{position:absolute;left:0;width:100%;text-align:center;font-family:"Playfair Display",serif;font-weight:900;color:{INK};line-height:1;white-space:nowrap}}
.hw{{position:absolute;text-align:center;font-family:"Caveat",cursive;font-weight:700;color:{INK};line-height:1;white-space:nowrap}}
.pm{{position:absolute;text-align:center;font-family:"Permanent Marker",cursive;line-height:1;white-space:nowrap}}
.mk{{fill:none;stroke-linecap:round;stroke-linejoin:round}}
.pol{{position:absolute;inset:0;background:#fffdf7;box-shadow:0 12px 20px rgba(0,0,0,.4)}}
.polin{{position:absolute;left:18px;top:18px;width:304px;height:236px;background:#cfe3ec;overflow:hidden}}
.pn{{position:absolute;left:0;top:0;width:1080px;height:890px}}
.pnbg{{position:absolute;inset:0;background:{KRAFT};background-image:radial-gradient(rgba(70,45,20,.16) 1.2px,transparent 1.8px),radial-gradient(rgba(255,240,210,.22) 1px,transparent 1.6px);background-size:13px 13px,19px 19px;background-position:0 0,6px 9px;filter:drop-shadow(0 8px 6px rgba(0,0,0,.4))}}
.stamp{{position:absolute;left:60px;top:70px;width:440px;text-align:center;font-family:"Permanent Marker",cursive;font-size:130px;line-height:1.1;color:{RED};background:rgba(255,250,240,.9);border:12px solid {RED};border-radius:18px;white-space:nowrap;overflow:hidden}}
.cap{{position:absolute;left:0;width:1080px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.cw{{filter:drop-shadow(0 8px 8px rgba(0,0,0,.45))}}
.box{{max-width:1000px;background:{CREAM};padding:26px 34px 22px;font-family:"Permanent Marker",cursive;font-size:64px;line-height:1.15;color:{INK};overflow-wrap:anywhere}}
.w{{display:inline-block;margin:0 6px;padding:0 6px;background-repeat:no-repeat;background-position:0 82%;background-size:0% 46%}}'''

    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{chr(10).join(panels + broll + caps)}
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(I)} inserts, {len(P)} panels, splits {[(s, round(e, 2)) for s, e in SPLITS]}')


if __name__ == '__main__':
    main()
