#!/usr/bin/env python3
"""Style 100: A-roll + split mix. Full-frame talking head that switches, per stretch, to a split layout
(motion-graphic panel on top, speaker below). Captions: white caps, one coloured keyword per phrase, at the seam.

Usage (from the project root):
  python3 scripts/make_100.py --words assets/words.json --content content/100.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e100.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word") are 0-based indexes into words.json "words".
{
  "accent": "#ffd23f",              # colour of ordinary highlighted keywords (default yellow)
  "keywords": ["goyang", "kos"],    # words to highlight in the accent colour (case/punctuation ignored)
  "keyword_colors": {"tutup": "#ff3b30"},   # words with their own colour; they win over "keywords"
  "callouts": [                     # big word above the head, only while the layout is full-frame
    {"text": "KENAPA?", "at_word": 46, "color": "#22d3ee"}   # shown ~1.4 s (shorter if a panel comes)
  ],
  "panels": [                       # in time order, no overlaps. Panels whose ranges touch
                                    # (to_word + 1 == next from_word) share one split stretch.
    {"type": "cards", "from_word": 4, "to_word": 11, "title": "PANTAU SYARIKAT", "color": "#ff4d6d", ...}
  ]
}
Common panel fields: type (required), from_word, to_word (required; the split lasts from the start of
from_word until the start of word to_word+1, or the end of the clip), title (small label, top-left),
color (accent of the panel; the background is a dark tint of it). A panel must last at least 1.2 s.

Panel types and their own fields:
  cards     2-6 status cards in a 2-column grid that change state as the speaker says something.
            "status": "AKTIF" (start status of every card, green),
            "cards": [{"label": "CO_01", "becomes": "TUTUP", "at_word": 8, "tone": "bad"}, {"label": "CO_03"}]
            tone: "bad" (red, bar empties) | "warn" (orange, bar low) | "good" (green, bar full). Default "bad".
  counter   a big number counting up with an optional line chart under it.
            "from": 0, "to": 321, "prefix": "+", "suffix": "%", "decimals": 0,
            "chart": "up" | "down" | "none" (default "up"), "at_word": optional start of the count.
  timeline  headline + 2-4 steps on a line that lights up, optionally ending in a slammed word.
            "headline": "2-3 TAHUN LEPAS", "steps": ["TAHUN 1", "TAHUN 2", "TAHUN 3"],
            "ending": "TUTUP ✕", "ending_at_word": 45, "ending_color": "#ff3b30" (ending is optional).
  versus    two tall cards side by side; the right one comes in later and pulses.
            "left_label": "LUARAN", "left_value": "GAH", "right_label": "DALAMAN", "right_value": "???",
            "right_at_word": 59, "check": true (tick under the left value),
            "left_color" (default green), "right_color" (default the accent).
  stamp     one huge word slammed in, with an optional emoji/second line under it.
            "word": "KOS", "sub": "💸", "at_word": 62.
  broll     style-native b-roll cutaway (icons / timeline / route, see scripts/broll_lib.py) timed to the words.
            "broll": {"type": "icons", "link": "arrow", "items": [{"icon": "coin", "label": "Untung", "at_word": 27},
                      {"icon": "chart", "label": "Naik"}]}   (timeline/route: "points" with label, year; route: "ship")
            Per item "at_word": it appears when that word is spoken (in order, inside the panel). Items without
            it are spread evenly: first at from_word, last at ~70% of the panel.
Text rules: long texts shrink to fit their box; card labels/statuses are cut to 12 characters,
callouts/stamps/headlines shrink down to a minimum size and are then cut with "…".
"""
import argparse, html, json, os, re, subprocess, sys
from broll_lib import validate_broll, render_broll

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 860                      # panel height; the speaker window starts here
Y, R, C, G, O = '#ffd23f', '#ff3b30', '#22d3ee', '#35e08a', '#ffa62b'
TONES = {'bad': (R, 0), 'warn': (O, 18), 'good': (G, 100)}
TYPES = ('cards', 'counter', 'timeline', 'versus', 'stamp', 'broll')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def cut(s, n):
    s = str(s)
    return s if len(s) <= n else s[:n - 1] + '…'


def fit(text, max_px, width, em=0.5, min_px=0):
    """Font size so that `text` (one line) fits `width`. em = average glyph width in em (Anton ~0.5)."""
    return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def tint(hexc, k):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % (int(r * k), int(g * k), int(b * k))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3b30", got {v!r}')
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e100.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    DUR = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                         os.path.join(ENGINE, clip)]).decode().strip())
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return RAW[i]['start']

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = color(CT.get('accent'), 'accent', Y)
    kw = {norm(k): accent for k in CT.get('keywords', [])}
    hl = {norm(k): color(v, f'keyword_colors.{k}', accent) for k, v in CT.get('keyword_colors', {}).items()}

    # ---- panels -> split stretches
    P = CT.get('panels', [])
    if not isinstance(P, list): fail('"panels" must be a list')
    prev_to = -1
    for n, p in enumerate(P):
        w = f'panel {n}'
        if p.get('type') not in TYPES: fail(f'{w}: "type" must be one of {", ".join(TYPES)}')
        f, t = widx(p.get('from_word'), w + ' from_word'), widx(p.get('to_word'), w + ' to_word')
        if t < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev_to: fail(f'{w}: overlaps the previous panel (from_word must be > {prev_to})')
        prev_to = t
        p['s'] = round(wt(f), 2)
        p['e'] = round(wt(t + 1), 2) if t + 1 < N else DUR
        if p['e'] - p['s'] < 1.2: fail(f'{w}: lasts only {p["e"] - p["s"]:.1f}s; cover more words (min 1.2s)')
        p['acc'] = color(p.get('color'), w + ' color', accent)
    for n, p in enumerate(P):
        p['first'] = n == 0 or P[n - 1]['to_word'] + 1 != p['from_word']
        p['last'] = n == len(P) - 1 or p['to_word'] + 1 != P[n + 1]['from_word']
        if not p['first']: P[n - 1]['e'] = p['s']          # touching panels hand over exactly
    SPLITS = []
    for p in P:
        if p['first']: SPLITS.append([p['s'], p['e']])
        else: SPLITS[-1][1] = p['e']

    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    BREAKS = sorted({x for s in SPLITS for x in s})

    # ---- words -> phrases (raw index kept so at_word refs stay valid)
    ws = []
    for i, w in enumerate(RAW):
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
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .3) if pi + 1 < len(ph) else DUR
        top = 790 if is_split(s) else 1400
        longest = max(len(w['w']) for w in p)
        fs = fit('x' * longest, 76, 1000, .78, 40)            # one very long word shrinks the phrase
        h = next((w for w in p if norm(w['w']) in hl), None) or next((w for w in p if norm(w['w']) in kw), None)
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6" '
                 f'style="top:{top}px"><div class="box" id="box{pi}" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.8,opacity:0,duration:.18,ease:"back.out(2)"}},{s:.2f});\n'
        if h:
            js += f'tl.to("#w{pi}_{p.index(h)}",{{color:"{hl.get(norm(h["w"]), accent)}",duration:.05}},{h["start"]:.2f});\n'

    # ---- zoom punches + layout switches on the A-roll
    js += 'tl.set("#a-roll",{transformOrigin:"50% 35%",scale:1},0);\n'
    for k, p in enumerate(ph):
        js += f'tl.set("#a-roll",{{scale:{1.08 if k % 2 else 1}}},{p[0]["start"]:.2f});\n'
    js += 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%"},0);\n'
    for s, e in SPLITS:
        js += f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 35%"}},{s});\n'
        if e < DUR: js += f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});\n'

    # ---- panel builders: each returns (body_html, js) for panel p with id pid
    def at(p, key, where, default):
        v = p.get(key)
        if v is None: return default
        i = widx(v, where + ' ' + key)
        if not p['from_word'] <= i <= p['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
        return round(wt(i), 2)

    def b_cards(p, pid, w):
        cards = p.get('cards')
        if not isinstance(cards, list) or not 1 <= len(cards) <= 6: fail(f'{w}: "cards" must be a list of 1-6 cards')
        status = cut(p.get('status', 'AKTIF'), 12).upper()
        body, j, hits = '', '', {}
        for i, c in enumerate(cards):
            if not isinstance(c, dict) or 'label' not in c: fail(f'{w} card {i}: needs a "label"')
            x = 50 + (i % 2) * 520; y = 140 + (i // 2) * 184
            lab = cut(c['label'], 12)
            s2 = ''
            if c.get('becomes'):
                tone = c.get('tone', 'bad')
                if tone not in TONES: fail(f'{w} card {i}: "tone" must be bad, warn or good')
                col, bar = TONES[tone]
                t = at({**p, 'at_word': c.get('at_word')}, 'at_word', f'{w} card {i}', round(p['s'] + .8, 2))
                n = hits.get(t, 0); hits[t] = n + 1; t = round(t + n * .1, 2)    # same word: small stagger
                txt = cut(c['becomes'], 12).upper()
                s2 = f'<span class="s2" id="{pid}c{i}s2" style="color:{col}">{esc(txt)}</span>'
                j += (f'tl.to("#{pid}c{i}",{{borderColor:"{col}",duration:.15}},{t});tl.to("#{pid}c{i}s1",{{opacity:0,duration:.1}},{t});'
                      f'tl.to("#{pid}c{i}s2",{{opacity:1,duration:.1}},{t});'
                      f'tl.to("#{pid}c{i}f",{{width:"{bar}%",backgroundColor:"{col}",duration:.3}},{t});'
                      f'tl.fromTo("#{pid}c{i}",{{x:-10}},{{x:0,duration:.3,ease:"elastic.out(1,.3)",immediateRender:false}},{t});\n')
            fs = fit(lab, 38, 400, .72)
            body += (f'<div class="cd" id="{pid}c{i}" style="left:{x}px;top:{y}px"><div class="cn" style="font-size:{fs}px">{esc(lab)}</div>'
                     f'<div class="st"><span class="s1" id="{pid}c{i}s1">{esc(status)}</span>{s2}</div>'
                     f'<div class="bar"><div class="fl" id="{pid}c{i}f"></div></div></div>')
            j += f'tl.from("#{pid}c{i}",{{scale:.6,opacity:0,duration:.25,ease:"back.out(1.8)"}},{p["s"] + .2 + i * .08:.2f});\n'
        return body, j

    UP = [(0, 370), (140, 340), (260, 352), (380, 270), (500, 248), (620, 170), (760, 124), (880, 62), (980, 18)]

    def b_counter(p, pid, w):
        try:
            v0, v1, dec = float(p.get('from', 0)), float(p['to']), int(p.get('decimals', 0))
        except (KeyError, TypeError, ValueError):
            fail(f'{w}: needs numbers "to" (and optional "from", "decimals")')
        pre, suf = str(p.get('prefix', '')), str(p.get('suffix', ''))
        chart = p.get('chart', 'up')
        if chart not in ('up', 'down', 'none'): fail(f'{w}: "chart" must be up, down or none')
        t0 = at(p, 'at_word', w, round(p['s'] + .3, 2))
        d = round(max(.4, min(1.7, p['e'] - t0 - .4)), 2)
        acc = p['acc']
        longest = max(len(f'{pre}{v:.{dec}f}{suf}') for v in (v0, v1))
        fs = fit('x' * longest, 230 if chart != 'none' else 300, 980, .5)
        top = 90 + (230 - fs) // 2 if chart != 'none' else 300 - fs // 2
        body = f'<div class="big" id="{pid}n" style="top:{top}px;font-size:{fs}px;color:{acc}">{esc(pre)}{v0:.{dec}f}{esc(suf)}</div>'
        j = (f'const {pid}v={{v:{v0}}};tl.to({pid}v,{{v:{v1},duration:{d},ease:"power1.inOut",onUpdate:()=>{{'
             f'document.getElementById("{pid}n").textContent={json.dumps(pre)}+{pid}v.v.toFixed({dec})+{json.dumps(suf)}}}}},{t0});\n')
        if chart != 'none':
            pts = UP if chart == 'up' else [(x, 388 - y) for x, y in UP]
            line = ' '.join(f'{"M" if k == 0 else "L"}{x} {y}' for k, (x, y) in enumerate(pts))
            body += (f'<svg id="{pid}s" style="position:absolute;left:50px;top:400px" width="980" height="380" viewBox="0 0 980 380">'
                     f'<defs><linearGradient id="{pid}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{acc}" stop-opacity=".35"/>'
                     f'<stop offset="1" stop-color="{acc}" stop-opacity="0"/></linearGradient></defs>'
                     f'<path d="{line} L980 380 L0 380 Z" fill="url(#{pid}g)"/>'
                     f'<path d="{line}" fill="none" stroke="{acc}" stroke-width="12" stroke-linejoin="round" stroke-linecap="round"/></svg>')
            j += f'tl.fromTo("#{pid}s",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{d},ease:"power1.inOut"}},{t0});\n'
        return body, j

    def b_timeline(p, pid, w):
        steps = p.get('steps')
        if not isinstance(steps, list) or not 2 <= len(steps) <= 4: fail(f'{w}: "steps" must be a list of 2-4 short labels')
        acc = p['acc']; head = str(p.get('headline', ''))
        body = ''
        if head:
            hf = fit(head, 130, 980, .5, 70)
            body += f'<div class="big" style="top:{165 - hf // 2}px;font-size:{hf}px;color:{acc}">{esc(cut(head, int(980 / (hf * .5))))}</div>'
        body += ('<div style="position:absolute;left:120px;top:425px;width:840px;height:12px;border-radius:6px;background:rgba(255,255,255,.18)"></div>'
                 f'<div id="{pid}f" style="position:absolute;left:120px;top:425px;width:0;height:12px;border-radius:6px;background:{acc}"></div>')
        n = len(steps); xs = [120 + round(840 * k / (n - 1)) for k in range(n)]; sw = min(260, 840 // (n - 1))
        for i, (x, t) in enumerate(zip(xs, steps)):
            lab = cut(t, 12).upper()
            body += (f'<div id="{pid}n{i}" style="position:absolute;left:{x - 24}px;top:407px;width:48px;height:48px;border-radius:50%;'
                     f'background:{tint(acc, .2)};border:6px solid rgba(255,255,255,.3)"></div>'
                     f'<div class="big" style="top:480px;left:{x - sw // 2}px;width:{sw}px;font-size:{fit(lab, 56, sw, .5)}px;color:#fff">{esc(lab)}</div>')
        end = p.get('ending')
        t0 = round(p['s'] + .5, 2)
        tE = at(p, 'ending_at_word', w, round(p['e'] - .6, 2)) if end else round(p['e'] - .3, 2)
        tE = max(tE, t0 + .4)
        j = f'tl.to("#{pid}f",{{width:840,duration:{tE - .1 - t0:.2f},ease:"none"}},{t0});'
        j += ''.join(f'tl.to("#{pid}n{i}",{{backgroundColor:"{acc}",borderColor:"#fff",duration:.15}},{t0 + (tE - .1 - t0) * i / (n - 1):.2f});' for i in range(n))
        if end:
            ec = color(p.get('ending_color'), w + ' ending_color', R)
            ef = fit(end, 170, 980, .5, 80)
            body += (f'<div class="big" id="{pid}x" style="top:{645 - ef // 2}px;font-size:{ef}px;color:{ec}">{esc(cut(end, int(980 / (ef * .5))))}</div>'
                     f'<div id="{pid}fl" style="position:absolute;inset:0;background:{ec};opacity:0"></div>')
            j += (f'tl.to(["#{pid}f","#{pid}n{n - 1}"],{{backgroundColor:"{ec}",duration:.1}},{tE});tl.set("#{pid}x",{{opacity:0}},0);'
                  f'tl.fromTo("#{pid}x",{{scale:2.6,opacity:0}},{{scale:1,opacity:1,duration:.18,ease:"power4.out"}},{tE});'
                  f'tl.fromTo("#{pid}fl",{{opacity:.55}},{{opacity:0,duration:.35,immediateRender:false}},{tE});'
                  f'tl.fromTo("#{pid}",{{x:-14}},{{x:0,duration:.4,ease:"elastic.out(1,.25)",immediateRender:false}},{tE});')
        return body, j + '\n'

    def b_versus(p, pid, w):
        for k in ('left_label', 'left_value', 'right_label', 'right_value'):
            if not p.get(k): fail(f'{w}: needs "{k}"')
        lc = color(p.get('left_color'), w + ' left_color', G); rc = color(p.get('right_color'), w + ' right_color', p['acc'])
        tL = round(p['s'] + .35, 2)
        tR = at(p, 'right_at_word', w, round(p['s'] + (p['e'] - p['s']) * .6, 2))
        tR = max(tR, tL + .3)
        body, j = '', ''
        for i, (x, lab, big, col, t) in enumerate([(50, p['left_label'], p['left_value'], lc, tL), (560, p['right_label'], p['right_value'], rc, tR)]):
            lab, big = cut(lab, 14).upper(), cut(big, 8).upper()
            body += (f'<div class="cd2" id="{pid}c{i}" style="left:{x}px"><div class="cl" style="font-size:{fit(lab, 46, 430, .78)}px">{esc(lab)}</div>'
                     f'<div class="bg2" id="{pid}b{i}" style="color:{col};font-size:{fit(big, 230, 430, .5)}px">{esc(big)}</div>'
                     + (f'<div class="ck" id="{pid}k">✓</div>' if i == 0 and p.get('check') else '') + '</div>')
            j += f'tl.from("#{pid}c{i}",{{y:90,opacity:0,scale:.9,duration:.3,ease:"back.out(1.6)"}},{t});\n'
        if p.get('check'): j += f'tl.from("#{pid}k",{{scale:2.5,opacity:0,duration:.2,ease:"power4.out"}},{min(tL + 1, tR - .1):.2f});'
        j += f'tl.to("#{pid}b1",{{scale:1.08,duration:.35,yoyo:true,repeat:3,ease:"sine.inOut",transformOrigin:"50% 50%"}},{tR + .1:.2f});\n'
        return body, j

    def b_stamp(p, pid, w):
        word = str(p.get('word', ''))
        if not word: fail(f'{w}: needs "word"')
        fs = fit(word, 420, 980, .5, 120)
        word = cut(word, int(980 / (fs * .5)))
        sub = str(p.get('sub', ''))
        t = at(p, 'at_word', w, round(p['s'] + .45, 2))
        body = f'<div class="big" id="{pid}k" style="top:{(340 if sub else 400) - fs // 2}px;font-size:{fs}px;color:{p["acc"]}">{esc(word)}</div>'
        j = f'tl.from("#{pid}k",{{scale:2.4,opacity:0,duration:.2,ease:"power4.out"}},{t});'
        if sub:
            body += f'<div class="big" id="{pid}m" style="top:630px;font-size:{fit(sub, 110, 980, .55, 50)}px">{esc(cut(sub, 30))}</div>'
            j += f'tl.from("#{pid}m",{{scale:0,duration:.3,ease:"back.out(2)"}},{t + .25:.2f});'
        return body, j + '\n'

    bcss = ''

    def b_broll(p, pid, w):
        nonlocal bcss
        br = validate_broll(p.get('broll'), f'{w} "broll"')
        raw = [] if br['type'] == 'custom' else p['broll']['items' if br['type'] == 'icons' else 'points']
        d, n = p['e'] - p['s'], len(raw)
        tm = [at({**p, 'at_word': it.get('at_word')}, 'at_word', f'{w} item {i + 1}', p['s'] + .7 * d * i / (n - 1)) - p['s']
              for i, it in enumerate(raw)]
        if tm != sorted(tm): fail(f'{w}: items must appear in order (check their at_word)')
        br['times'] = [round(t, 2) for t in tm]
        acc = p['acc']
        theme = dict(font='"Montserrat",sans-serif', ink='#ffffff', accent=acc, accent2=tint(acc, .7), card=tint(acc, .16),
                     card_line='rgba(255,255,255,.28)', line='rgba(255,255,255,.18)', muted='rgba(255,255,255,.5)',
                     paper_line='rgba(255,255,255,.25)', radius=.14, shadow='0 14px 34px rgba(0,0,0,.35)')
        h, c, j = render_broll(br, pid, p['s'], d, theme, (40, 100, 1000, 660))   # below the title, clear of the seam captions
        bcss += re.sub(r'(^|[},\n])(\s*)\.br', rf'\1\2#{pid} .br', c)             # per-panel accent: scope the css
        return h, j

    B = dict(cards=b_cards, counter=b_counter, timeline=b_timeline, versus=b_versus, stamp=b_stamp, broll=b_broll)
    panels = ''
    for n, p in enumerate(P):
        pid = f'p{n}'
        body, j = B[p['type']](p, pid, f'panel {n} ({p["type"]})')
        s, e, acc = p['s'], p['e'], p['acc']
        title = cut(p.get('title', ''), 40).upper()
        panels += (f'<div class="clip pn" id="{pid}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="2" '
                   f'style="background:linear-gradient(160deg,{tint(acc, .23)},{tint(acc, .07)});border-bottom-color:{acc}">'
                   f'<div class="lb" style="color:{acc}">{esc(title)}</div>{body}</div>\n')
        js += (f'tl.from("#{pid}",{{yPercent:-100,duration:.35,ease:"power3.out"}},{s});\n' if p['first'] else
               f'tl.from("#{pid}",{{x:120,opacity:0,duration:.3,ease:"power3.out"}},{s});\n')
        if p['last'] and e < DUR: js += f'tl.to("#{pid}",{{yPercent:-100,duration:.25,ease:"power2.in"}},{e - .25:.2f});\n'
        js += j

    # ---- callouts (full-frame only)
    calls = ''
    for n, c in enumerate(CT.get('callouts', [])):
        w = f'callout {n}'
        if not isinstance(c, dict) or not c.get('text'): fail(f'{w}: needs "text"')
        t = round(wt(widx(c.get('at_word'), w + ' at_word')), 2)
        if is_split(t): fail(f'{w}: word {c["at_word"]} is inside a panel; callouts only show in full-frame')
        e = min([t + 1.4, DUR] + [s for s, _ in SPLITS if s > t])
        fs = fit(c['text'], 240, 1000, .5, 110)
        txt = cut(c['text'], int(1000 / (fs * .5))).upper()
        calls += (f'<div class="clip kn" id="kn{n}" data-start="{t}" data-duration="{e - t:.2f}" data-track-index="4" '
                  f'style="font-size:{fs}px;color:{color(c.get("color"), w + " color", accent)}">{esc(txt)}</div>\n')
        js += f'tl.from("#kn{n}",{{scale:2.6,opacity:0,duration:.2,ease:"power4.out"}},{t});\n'

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
.cap{position:absolute;left:0;width:1080px;min-height:190px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:1000px;font-family:"Montserrat",sans-serif;font-weight:800;font-size:76px;line-height:1.08;color:#fff;text-transform:uppercase;-webkit-text-stroke:9px #000;paint-order:stroke fill}
.w{display:inline-block;margin:0 9px}
.pn{position:absolute;left:0;top:0;width:1080px;height:860px;overflow:hidden;border-bottom:10px solid}
.lb{position:absolute;left:50px;top:46px;font-family:"Montserrat",sans-serif;font-weight:800;font-size:28px;letter-spacing:6px;white-space:nowrap}
.big{position:absolute;left:0;width:1080px;text-align:center;font-family:"Anton",sans-serif;text-transform:uppercase;white-space:nowrap;line-height:1.05;letter-spacing:2px}
.cd{position:absolute;width:460px;height:160px;border-radius:22px;border:4px solid rgba(255,255,255,.28);background:rgba(255,255,255,.07)}
.cn{position:absolute;left:28px;top:22px;font-family:"Montserrat",sans-serif;font-weight:800;font-size:38px;color:#fff;white-space:nowrap}
.st{position:absolute;left:28px;bottom:20px;font-family:"Montserrat",sans-serif;font-weight:800;font-size:28px;letter-spacing:3px;width:240px;height:34px}
.st span{position:absolute;left:0;top:0;white-space:nowrap}.s1{color:#35e08a}.s2{opacity:0}
.bar{position:absolute;right:28px;bottom:30px;width:150px;height:14px;border-radius:7px;background:rgba(255,255,255,.15);overflow:hidden}
.fl{width:78%;height:100%;background:#35e08a;border-radius:7px}
.cd2{position:absolute;top:140px;width:470px;height:560px;border-radius:30px;background:rgba(255,255,255,.07);border:4px solid rgba(255,255,255,.25)}
.cl{position:absolute;left:0;width:100%;top:40px;text-align:center;font-family:"Montserrat",sans-serif;font-weight:800;font-size:46px;letter-spacing:4px;color:#fff;white-space:nowrap}
.bg2{position:absolute;left:0;width:100%;top:150px;height:240px;display:flex;align-items:center;justify-content:center;font-family:"Anton",sans-serif;font-size:230px;line-height:1;white-space:nowrap}
.ck{position:absolute;left:0;width:100%;top:400px;text-align:center;font-size:130px;color:#35e08a;font-family:"Montserrat",sans-serif;font-weight:800}
.kn{position:absolute;left:0;top:80px;width:1080px;text-align:center;font-family:"Anton",sans-serif;font-size:240px;white-space:nowrap;-webkit-text-stroke:10px #000;paint-order:stroke fill;letter-spacing:2px}'''

    css += '\n' + bcss if bcss else ''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{panels}{calls}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(P)} panels, splits {[(s, round(e, 2)) for s, e in SPLITS]}')


if __name__ == '__main__':
    main()
