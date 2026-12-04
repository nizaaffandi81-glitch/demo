#!/usr/bin/env python3
"""Style 106: news broadcast. Persistent top strip (channel tag + blinking LIVE bug), headline bars that wipe in
above the head, lower-zone infographic cards under the chin (full-frame only), a split where the speaker sits in a
framed 'reporter window' under a market board, red breaking-flash bands (never over the face), scrolling ticker,
captions in a dark box with the keyword lit in red.

Usage (from the project root):
  python3 scripts/make_106.py --words assets/words.json --content content/106.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e106.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives full-frame video + strip + captions only.
Word numbers ("from_word", "to_word", "at_word", ...) are 0-based indexes into words.json "words".
{
  "accent": "#e1192d",                 # broadcast red (strip tag, borders, keyword boxes, flashes)
  "channel_tag": "BERITA TERKINI",     # red tag in the top strip and text on the flash bands
  "live_label": "LANGSUNG",            # boxed bug top-right with blinking dot
  "ticker_label": "TERKINI",           # red label at the left of the bottom ticker
  "ticker": ["HARGA BUAH NAIK", "..."],# scrolling headlines (default: the headline titles; none -> no ticker)
  "keywords": ["goyang", "kos"],       # words whose caption box lights up in the accent (case/punct. ignored);
                                       # max one per phrase: keyword_colors first, then list order decides
  "keyword_colors": {"tutup": "#e1192d"},  # words with their own box colour; they win over "keywords"
  "flash_at_words": [61],              # extra breaking-flash moments (split edges always flash)
  "headlines": [                       # white bar + navy sub-line above the head, in time order.
    {"from_word": 0, "title": "GELOMBANG SYARIKAT TUTUP", "sub": "Banyak syarikat tutup",
     "flash_at_word": 8}               # optional: bar flips to red on that word
  ],                                   # a headline lasts until the next headline, a split, or the end
  "cards": [                           # lower-zone cards under the chin; full-frame only, in time order, no overlap
    {"type": "map", "from_word": 5, "to_word": 11, "title": "PETA · SYARIKAT TUTUP", ...}
  ],
  "splits": [                          # speaker in the reporter window, market board on top
    {"from_word": 24, "to_word": 45, "title": "PASARAN SAHAM", ...}
  ]
}
A card/split lasts from the start of from_word until the start of word to_word+1 (or the end of the clip).
Cards need >= 1.0 s, splits >= 2.0 s. Cards, headlines and callout moments may not start inside a split.

Card types (all take "title": small red label top-left):
  map       dotted land map with pins popping in + 1-2 counting stats on the right.
            "stats": [{"label": "TUTUP", "to": 1284, "from": 0, "prefix": "", "suffix": "", "at_word": 6,
                       "color": "#ff3346"}], "note": "* grafik ilustrasi" (small footnote, optional)
  profile   big emoji icon, name, star rating, a meter counting to a percent, a badge.
            "icon": "🏢", "name": "SYARIKAT A", "stars": 5 (0-5, 0 hides), "meter_label": "POPULARITI",
            "meter_percent": 96, "badge": "▲ TRENDING", "at_word": 14 (when stars/meter start)
  question  huge mark + a short line.  "mark": "?", "text": "APA PUNCANYA?"
  versus    two halves (tower or emoji icon each) with verdicts; the right half comes in later.
            "left_label": "LUARAN", "left_verdict": "GAH ✓", "left_at_word": 57, "left_icon": "" (emoji, optional),
            "right_label": "DALAMAN", "right_verdict": "RAPUH ⚠", "right_at_word": 59, "right_icon": "",
            "right_breaks": true (right tower windows go dark + red crack), "left_color", "right_color"
  bars      2-5 rising bars with labels + a big slammed word.
            "bars": [{"label": "SEWA", "value": 170}, ...] (values are relative), "word": "KOS",
            "sub": "▲ NAIK", "at_word": 65 (when the word slams)
Split fields: "title" (board header), "direction": "rise_fall" (default) | "rise" | "fall",
  "start": 3.2, "peak": 12.9 (rise_fall only), "end": 0, "prefix": "RM ", "suffix": "", "decimals": 2,
  "turn_at_word": 34 (rise_fall: when it turns down), "rows": [{"name": "SYK-A", "up": "+42.1%", "down": "−38.2%"}] (0-3),
  "badge": "2–3 TAHUN KEMUDIAN", "badge_at_word": 35, "stamp": "DITUTUP", "stamp_at_word": 45,
  "window_label": "LAPORAN LANGSUNG" (label over the reporter window).
Text rules: headline titles (about 30 characters fit) shrink from 86px to 52px then are cut with "…"; every other text shrinks to its box
down to a minimum and is then cut with "…". Captions shrink so a phrase stays within 2 lines.
"""
import argparse, html, json, math, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
RED, NAVY, GREEN, GOLD, ORANGE = '#e1192d', '#0b1a3d', '#1fd16b', '#ffc93c', '#ff8a1f'
WIN = dict(left=150, top=1010, width=780, height=620)      # reporter window (face sits inside it)
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
CARD_TYPES = ('map', 'profile', 'question', 'versus', 'bars')


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def cut(s, n):
    s = str(s)
    return s if len(s) <= n else s[:max(n - 1, 1)] + '…'


def fit(text, max_px, width, em=0.5, min_px=0):
    """Font size so that `text` (one line) fits `width`; em = average glyph width in em."""
    return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def fitcut(text, max_px, width, em, min_px):
    """(size, text): shrink to fit, below min_px cut with '…'."""
    fs = fit(text, max_px, width, em, min_px)
    return fs, cut(text, max(int(width / (fs * em)), 2))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#e1192d", got {v!r}')
    return v


def num(v, where, default=None):
    if v is None and default is not None: return default
    if isinstance(v, bool) or not isinstance(v, (int, float)): fail(f'{where} must be a number, got {v!r}')
    return float(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e106.html'))
    a = ap.parse_args()
    clipname = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clipname)): sys.exit(f'clip {clipname} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                               os.path.join(ENGINE, clipname)]).decode().strip()), 2)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 2)

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    def lst(key, where=None):
        v = CT.get(key, [])
        if not isinstance(v, list): fail(f'"{key}" must be a list')
        return v

    acc = color(CT.get('accent'), 'accent', RED)
    tag_txt = str(CT.get('channel_tag', 'BERITA TERKINI')).upper()
    live_txt = str(CT.get('live_label', 'LANGSUNG')).upper()
    kw = {norm(k): acc for k in lst('keywords')}
    kc = CT.get('keyword_colors', {})
    if not isinstance(kc, dict): fail('"keyword_colors" must be an object {"word": "#hex"}')
    hl = {norm(k): color(v, f'keyword_colors.{k}', acc) for k, v in kc.items()}

    def span(p, where, minlen):
        f, t = widx(p.get('from_word'), where + ' from_word'), widx(p.get('to_word'), where + ' to_word')
        if t < f: fail(f'{where}: to_word must be >= from_word')
        s, e = wt(f), (wt(t + 1) if t + 1 < N else DUR)
        if e - s < minlen: fail(f'{where}: lasts only {e - s:.1f}s; cover more words (min {minlen}s)')
        return s, e

    def at(p, key, where, s, e, default):
        v = p.get(key)
        if v is None: return round(default, 2)
        i = widx(v, f'{where} {key}')
        if not p['from_word'] <= i <= p['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
        return wt(i)

    # ---- splits
    SPL = lst('splits')
    SPLITS = []
    for n, p in enumerate(SPL):
        if not isinstance(p, dict): fail(f'split {n} must be an object')
        s, e = span(p, f'split {n}', 2.0)
        if SPLITS and s < SPLITS[-1][1]: fail(f'split {n}: overlaps or comes before the previous split')
        SPLITS.append((s, e)); p['s'], p['e'] = s, e

    def in_split(t): return any(s <= t < e for s, e in SPLITS)

    # ---- flash moments: split edges + extra words
    flash = {t for s, e in SPLITS for t in (s, e) if t < DUR}
    for n, i in enumerate(lst('flash_at_words')):
        flash.add(wt(widx(i, f'flash_at_words[{n}]')))
    flash = sorted(flash)

    # ---- headlines
    HD = lst('headlines')
    starts = []
    for n, h in enumerate(HD):
        if not isinstance(h, dict) or not h.get('title'): fail(f'headline {n}: needs "title"')
        s = max(wt(widx(h.get('from_word'), f'headline {n} from_word')), .3)
        if in_split(s): fail(f'headline {n}: word {h["from_word"]} is inside a split; headlines only show in full-frame')
        if starts and s <= starts[-1]: fail(f'headline {n}: must start after the previous headline')
        starts.append(s)
    BREAKS = sorted(set(flash) | set(starts))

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
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js, els = '', '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .35) if pi + 1 < len(ph) else DUR
        chars = sum(len(w['w']) + 1 for w in p)
        longest = max(len(w['w']) for w in p)
        fs = max(36, min(64, int(1800 / (chars * .5)), int(930 / (longest * .55))))   # <= 2 lines, longest word on 1
        h = next((w for k in list(hl) + list(kw) for w in p if norm(w['w']) == k), None)   # list order = priority
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="8">'
                 f'<div class="cbox" style="font-size:{fs}px;border-left-color:{acc}">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .cbox",{{y:24,opacity:0,duration:.14,ease:"power2.out"}},{s:.2f});\n'
        if h:
            js += f'tl.to("#w{pi}_{p.index(h)}",{{backgroundColor:"{hl.get(norm(h["w"]), acc)}",duration:.06}},{h["start"]:.2f});\n'

    # ---- A-roll: subtle punches in full-frame, reporter window in splits
    full = 'top:0,left:0,width:1080,height:1920,objectPosition:"50% 50%"'
    js += f'tl.set("#a-roll",{{transformOrigin:"50% 40%",scale:1,{full}}},0);\n'
    for k, p in enumerate(ph):
        if not in_split(p[0]['start']): js += f'tl.set("#a-roll",{{scale:{1.04 if k % 2 else 1}}},{p[0]["start"]:.2f});\n'
    for s, e in SPLITS:
        js += f'tl.set("#a-roll",{{scale:1,left:{WIN["left"]},top:{WIN["top"]},width:{WIN["width"]},height:{WIN["height"]},objectPosition:"50% 34%"}},{s});'
        if e < DUR: js += f'tl.set("#a-roll",{{{full}}},{e});'
        js += '\n'

    def clip(cid, s, e, track, cls, body, style=''):
        nonlocal els
        els += f'<div class="clip {cls}" id="{cid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="{track}" style="{style}">{body}</div>\n'

    # ---- persistent top strip
    tfs, tag_txt = fitcut(tag_txt, 50, 560, .55, 30)
    lfs, live_txt = fitcut(live_txt, 38, 260, .5, 24)
    clip('strip', 0, DUR, 5, 'strip', f'<div class="tag" id="tag" style="font-size:{tfs}px;background:{acc}">{esc(tag_txt)}</div>'
         f'<div class="live" style="font-size:{lfs}px"><span class="dot" id="dot"></span>{esc(live_txt)}</div>', f'border-bottom-color:{acc}')
    js += (f'tl.from("#tag",{{x:-600,duration:.35,ease:"power3.out"}},0.05);'
           f'tl.to("#dot",{{opacity:.15,duration:.45,repeat:{max(1, int(DUR / .45) - 1)},yoyo:true,ease:"sine.inOut"}},0);\n')

    # ---- ticker (deterministic GSAP x tween at constant speed)
    tick_items = CT.get('ticker')
    if tick_items is None: tick_items = [h['title'] for h in HD]
    if not isinstance(tick_items, list): fail('"ticker" must be a list of short headline strings')
    tick_items = [cut(str(x).upper(), 80) for x in tick_items if str(x).strip()]
    if tick_items:
        one = sum(len(x) * 44 * .5 + 90 for x in tick_items)             # rough width of one pass
        dist = 175 * DUR
        reps = max(1, math.ceil((dist + 1500) / one))
        tick = ''.join(f'<span class="ti">{esc(x)}</span><span class="sep" style="color:{acc}">◆</span>' for x in tick_items * reps)
        tl_txt = cut(str(CT.get('ticker_label', 'TERKINI')).upper(), 12)
        clip('ticker', 0, DUR, 9, 'ticker', f'<div class="trun" id="trun">{tick}</div><div class="tlab" style="background:{acc}">{esc(tl_txt)}</div>',
             f'border-top-color:{acc}')
        js += f'tl.fromTo("#trun",{{x:300}},{{x:{300 - dist:.0f},duration:{DUR},ease:"none",immediateRender:false}},0);tl.set("#trun",{{x:300}},0);\n'

    # ---- headline bars (top, above the face)
    for i, h in enumerate(HD):
        s = starts[i]
        e = min([DUR] + [x for x in starts if x > s] + [x for x, _ in SPLITS if x > s])
        hf, title = fitcut(str(h['title']).upper(), 86, 970, .56, 52)
        sf, sub = fitcut(str(h.get('sub', '')), 38, 950, .52, 26)
        subh = f'<div class="hs" id="hs{i}" style="font-size:{sf}px">{esc(sub)}</div>' if sub else ''
        clip(f'hd{i}', s, e, 4, 'hd', f'<div class="hb" id="hb{i}" style="border-left-color:{acc}"><div class="ht" style="font-size:{hf}px">{esc(title)}</div></div>{subh}')
        js += f'tl.fromTo("#hb{i}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.4,ease:"power3.out"}},{s});'
        if sub: js += f'tl.fromTo("#hs{i}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:.4,ease:"power3.out"}},{s + .15:.2f});'
        if h.get('flash_at_word') is not None:
            tf = wt(widx(h['flash_at_word'], f'headline {i} flash_at_word'))
            if not s <= tf < e: fail(f'headline {i}: flash_at_word must be while the headline is on screen')
            js += (f'tl.to("#hb{i}",{{backgroundColor:"{acc}",duration:.08}},{tf});tl.to("#hb{i} .ht",{{color:"#fff",duration:.08}},{tf});'
                   f'tl.fromTo("#hd{i}",{{x:-12}},{{x:0,duration:.5,ease:"elastic.out(1,.25)",immediateRender:false}},{tf + .1:.2f});')
        js += '\n'

    # ---- lower-zone cards (y 1225-1625, under the chin, above the captions)
    def c_map(p, cid, w, s, e):
        stats = p.get('stats', [])
        if not isinstance(stats, list) or not 1 <= len(stats) <= 2: fail(f'{w}: "stats" must be a list of 1-2 stats')
        PINS = [(150, 120), (300, 210), (215, 300), (390, 110), (95, 250), (340, 320), (450, 230)]
        groups = [list(range(7))] if len(stats) == 1 else [list(range(5)), [5, 6]]
        body, j, pins = '', '', ''
        for k, st in enumerate(stats):
            if not isinstance(st, dict) or not st.get('label'): fail(f'{w} stat {k}: needs "label"')
            v0, v1 = num(st.get('from'), f'{w} stat {k} from', 0.0), num(st.get('to'), f'{w} stat {k} to')
            col = color(st.get('color'), f'{w} stat {k} color', ['#ff3346', ORANGE][k])
            t = at({**p, 'at_word': st.get('at_word')}, 'at_word', f'{w} stat {k}', s, e, s + .4 + k * (e - s) * .4)
            d = round(max(.3, min(1.3, e - .35 - t)), 2)
            pre, suf = str(st.get('prefix', '')), str(st.get('suffix', ''))
            longest = max(len(f'{pre}{int(round(x)):,}{suf}') for x in (v0, v1))
            nf = fit('x' * longest, 110, 380, .52, 50)
            lf, lab = fitcut(str(st['label']).upper(), 40, 380, .64, 24)
            body += (f'<div class="stat" style="top:{70 + k * 150}px"><div class="sl" style="font-size:{lf}px">{esc(lab)}</div>'
                     f'<div class="sn" id="{cid}n{k}" style="color:{col};font-size:{nf}px">{esc(pre)}{int(round(v0)):,}{esc(suf)}</div></div>')
            j += (f'const {cid}v{k}={{v:{v0}}};tl.to({cid}v{k},{{v:{v1},duration:{d},ease:"power1.out",onUpdate:()=>{{document.getElementById("{cid}n{k}").textContent='
                  f'{json.dumps(pre)}+Math.round({cid}v{k}.v).toLocaleString("en-US")+{json.dumps(suf)}}}}},{t});\n')
            for m, pi in enumerate(groups[k]):
                x, y = PINS[pi]; tp = round(min(t + m * .25, e - .5), 2)
                pins += (f'<div class="pr" id="{cid}r{pi}" style="left:{x - 30}px;top:{y - 30}px;border-color:{col}"></div>'
                         f'<div class="pd" id="{cid}d{pi}" style="left:{x - 13}px;top:{y - 13}px;background:{col}"></div>')
                j += (f'tl.from("#{cid}d{pi}",{{scale:0,duration:.25,ease:"back.out(3)"}},{tp});'
                      f'tl.fromTo("#{cid}r{pi}",{{scale:.4,opacity:.9}},{{scale:2.2,opacity:0,duration:.8,repeat:2,ease:"power1.out",immediateRender:false}},{tp});'
                      f'tl.set("#{cid}r{pi}",{{opacity:0}},0);\n')
        land = ('<svg class="land" width="540" height="380" viewBox="0 0 540 380"><defs><pattern id="' + cid + 'dg" width="18" height="18" patternUnits="userSpaceOnUse">'
                '<circle cx="9" cy="9" r="2.6" fill="#4d6aa8"/></pattern></defs><path d="M60 60 C120 20 210 40 260 70 C320 30 420 40 480 90 C520 140 500 200 470 240 '
                'C440 300 380 350 300 340 C250 335 220 360 160 350 C90 340 40 290 45 220 C48 170 20 110 60 60 Z" fill="url(#' + cid + 'dg)" stroke="#6f8cc9" stroke-width="3"/></svg>')
        note = f'<div class="note">{esc(cut(p["note"], 40))}</div>' if p.get('note') else ''
        return f'<div class="map">{land}{pins}</div>{body}{note}', j

    def c_profile(p, cid, w, s, e):
        stars = p.get('stars', 5)
        if isinstance(stars, bool) or not isinstance(stars, int) or not 0 <= stars <= 5: fail(f'{w}: "stars" must be 0-5')
        pct = num(p.get('meter_percent'), f'{w} meter_percent', 100.0)
        if not 0 <= pct <= 100: fail(f'{w}: "meter_percent" must be 0-100')
        t = at(p, 'at_word', w, s, e, s + .7)
        nf, name = fitcut(str(p.get('name', '')).upper(), 92, 660, .5, 50)
        bf, badge = fitcut(str(p.get('badge', '')).upper(), 40, 340, .5, 26)
        ml = cut(str(p.get('meter_label', '')).upper(), 26)
        icon = cut(p.get('icon', '🏢'), 4)
        body = f'<div class="bico">{esc(icon)}</div><div class="cname" style="font-size:{nf}px">{esc(name)}</div>'
        j = ''
        if stars:
            body += '<div class="stars">' + ''.join(f'<span class="star" id="{cid}s{i}">★</span>' for i in range(stars)) + '</div>'
            j += ''.join(f'tl.to("#{cid}s{i}",{{color:"{GOLD}",scale:1.25,duration:.12}},{t + i * .22:.2f});tl.to("#{cid}s{i}",{{scale:1,duration:.15}},{t + .12 + i * .22:.2f});' for i in range(stars))
        body += (f'<div class="plab">{esc(ml)}</div><div class="pbar"><div class="pfill" id="{cid}f"></div></div><div class="pval" id="{cid}v">0%</div>')
        d = round(max(.4, min(1.4, e - .4 - t)), 2)
        j += (f'tl.to("#{cid}f",{{width:"{pct:g}%",duration:{d},ease:"power2.out"}},{t + .1:.2f});const {cid}c={{v:0}};'
              f'tl.to({cid}c,{{v:{pct},duration:{d},ease:"power2.out",onUpdate:()=>{{document.getElementById("{cid}v").textContent=Math.round({cid}c.v)+"%"}}}},{t + .1:.2f});')
        if badge:
            body += f'<div class="trend" id="{cid}b" style="font-size:{bf}px">{esc(badge)}</div>'
            j += f'tl.from("#{cid}b",{{scale:0,duration:.3,ease:"back.out(2.5)"}},{min(t + 1.2, e - .5):.2f});'
        return body, j + '\n'

    def c_question(p, cid, w, s, e):
        mark = cut(p.get('mark', '?'), 2)
        qf, txt = fitcut(str(p.get('text', '')).upper(), 96, 570, .5, 46)
        body = (f'<div class="qm" id="{cid}m" style="color:{acc}">{esc(mark)}</div>'
                f'<div class="qt" id="{cid}t" style="font-size:{qf}px">{esc(txt)}</div>')
        j = (f'tl.from("#{cid}m",{{scale:3,opacity:0,rotation:-25,duration:.3,ease:"power4.out"}},{s + .2:.2f});'
             f'tl.to("#{cid}m",{{rotation:10,duration:.35,yoyo:true,repeat:{max(1, min(3, int((e - s - .9) / .35)))},ease:"sine.inOut"}},{s + .55:.2f});'
             f'tl.from("#{cid}t",{{x:200,opacity:0,duration:.3,ease:"power3.out"}},{s + .9 if e - s > 1.5 else s + .3:.2f});\n')
        return body, j

    def tower(cid, lit):
        win = ''.join(f'<rect id="{cid}w{r}_{c}" x="{28 + c * 38}" y="{30 + r * 40}" width="24" height="26" fill="{lit}"/>' for r in range(6) for c in range(4))
        return f'<svg id="{cid}" width="200" height="300" viewBox="0 0 200 300"><rect x="10" y="10" width="180" height="290" fill="#132a5c" stroke="#8fa8e0" stroke-width="4"/>{win}</svg>'

    def c_versus(p, cid, w, s, e):
        for k in ('left_label', 'left_verdict', 'right_label', 'right_verdict'):
            if not p.get(k): fail(f'{w}: needs "{k}"')
        lc = color(p.get('left_color'), w + ' left_color', GREEN); rc = color(p.get('right_color'), w + ' right_color', '#ff3346')
        tL = at(p, 'left_at_word', w, s, e, s + (e - s) * .35)
        tR = max(at(p, 'right_at_word', w, s, e, s + (e - s) * .7), tL + .3)
        tR = min(tR, e - .5)
        brk = p.get('right_breaks', True)
        body, j = '', ''
        for side, x, col in (('left', 30, lc), ('right', 530, rc)):
            lf, lab = fitcut(str(p[side + '_label']).upper(), 46, 440, .5, 28)
            vf, verd = fitcut(str(p[side + '_verdict']).upper(), 62, 250, .5, 30)
            icon = p.get(side + '_icon')
            art = f'<div class="vico">{esc(cut(icon, 4))}</div>' if icon else tower(f'{cid}{side[0]}T', '#ffe9a8')
            if side == 'right' and brk:
                art += ('<svg class="crk" id="' + cid + 'k" width="200" height="300" viewBox="0 0 200 300"><path d="M100 0 L82 60 L112 110 L76 170 '
                        'L108 230 L90 300" fill="none" stroke="#ff3346" stroke-width="8"/></svg>')
            body += (f'<div class="half" id="{cid}{side[0]}" style="left:{x}px"><div class="hlab" style="font-size:{lf}px">{esc(lab)}</div>'
                     f'<div class="tw">{art}</div><div class="verd" id="{cid}{side[0]}v" style="color:{col};font-size:{vf}px">{esc(verd)}</div></div>')
        j += (f'tl.from("#{cid}lv",{{scale:2.5,opacity:0,duration:.2,ease:"power4.out"}},{tL});'
              f'tl.from("#{cid}r",{{opacity:0,x:80,duration:.3,ease:"power3.out"}},{tR});')
        if brk:
            if not p.get('right_icon'):
                j += ''.join(f'tl.to("#{cid}rTw{r}_{c}",{{fill:"#2a3550",duration:.08}},{tR + .15 + (r * 4 + c) % 7 * .06:.2f});' for r in range(6) for c in range(4) if (r + c) % 3)
            j += f'tl.fromTo("#{cid}k",{{clipPath:"inset(0 0 100% 0)"}},{{clipPath:"inset(0 0 0% 0)",duration:.35,ease:"power2.in"}},{tR + .2:.2f});'
        j += f'tl.from("#{cid}rv",{{scale:2.5,opacity:0,duration:.2,ease:"power4.out"}},{tR + .4:.2f});\n'
        return body, j

    def c_bars(p, cid, w, s, e):
        bars = p.get('bars')
        if not isinstance(bars, list) or not 2 <= len(bars) <= 5: fail(f'{w}: "bars" must be a list of 2-5 bars')
        vals = []
        for k, b in enumerate(bars):
            if not isinstance(b, dict) or not b.get('label'): fail(f'{w} bar {k}: needs "label"')
            vals.append(num(b.get('value'), f'{w} bar {k} value', 1.0))
        top = max(max(vals), 1e-9)
        n = len(bars); step = 480 // n; bw = min(80, step - 30)
        body, j = '', ''
        for k, (b, v) in enumerate(zip(bars, vals)):
            x = 50 + k * step + (step - bw) // 2
            h = max(10, int(250 * max(v, 0) / top))
            lf, lab = fitcut(str(b['label']).upper(), 32, step - 6, .5, 20)
            body += (f'<div class="cb" id="{cid}b{k}" style="left:{x}px;width:{bw}px;height:{h}px"></div>'
                     f'<div class="cbl" style="left:{50 + k * step}px;width:{step}px;font-size:{lf}px">{esc(lab)}</div>')
            j += f'tl.from("#{cid}b{k}",{{height:0,duration:.35,ease:"power2.out"}},{s + .1 + k * min(.2, (e - s) / (2 * n)):.2f});'
        t = at(p, 'at_word', w, s, e, s + (e - s) * .6)
        word = str(p.get('word', ''))
        if word:
            wf, word = fitcut(word.upper(), 230, 420, .5, 80)
            body += f'<div class="kos" id="{cid}w" style="font-size:{wf}px;top:{150 - int(wf * .55)}px">{esc(word)}</div>'
            j += (f'tl.from("#{cid}w",{{scale:2.6,opacity:0,duration:.2,ease:"power4.out"}},{t});'
                  f'tl.fromTo("#{cid}",{{x:-12}},{{x:0,duration:.4,ease:"elastic.out(1,.25)",immediateRender:false}},{t});')
        if p.get('sub'):
            sf, sub = fitcut(str(p['sub']).upper(), 56, 420, .62, 28)
            body += f'<div class="kup" id="{cid}u" style="font-size:{sf}px">{esc(sub)}</div>'
            j += f'tl.from("#{cid}u",{{y:40,opacity:0,duration:.25,ease:"power3.out"}},{t + .17:.2f});'
        return body, j + '\n'

    CB = dict(map=c_map, profile=c_profile, question=c_question, versus=c_versus, bars=c_bars)
    prev_e = -1
    for n, p in enumerate(lst('cards')):
        w = f'card {n}'
        if not isinstance(p, dict) or p.get('type') not in CARD_TYPES: fail(f'{w}: "type" must be one of {", ".join(CARD_TYPES)}')
        w += f' ({p["type"]})'
        s, e = span(p, w, 1.0)
        if s < prev_e: fail(f'{w}: overlaps the previous card (from_word must come after its to_word)')
        if any(s < se and ss < e for ss, se in SPLITS): fail(f'{w}: overlaps a split; cards only show in full-frame')
        prev_e = e
        body, j = CB[p['type']](p, f'k{n}', w, s, e)
        title = cut(str(p.get('title', '')).upper(), 34)
        clip(f'k{n}', s, e, 3, 'card', f'<div class="clb">{esc(title)}</div>{body}', f'border-top-color:{acc}')
        # wipe in/out inside the card's own box (y1225-1625) so it never crosses the caption zone (y>=1652)
        js += f'tl.fromTo("#k{n}",{{clipPath:"inset(100% 0 0 0)"}},{{clipPath:"inset(0% 0 0 0)",duration:.4,ease:"power3.out",immediateRender:false}},{s});'
        if e < DUR: js += f'tl.to("#k{n}",{{clipPath:"inset(100% 0 0 0)",duration:.25,ease:"power2.in"}},{e - .25:.2f});'
        js += '\n' + j

    # ---- splits: backdrop + market board + reporter window frame
    UP = [(0, 330), (70, 300), (130, 312), (200, 250), (260, 262), (330, 190), (390, 205), (460, 120), (520, 135), (600, 40)]
    DN = [(600, 40), (640, 90), (680, 70), (730, 170), (770, 150), (820, 250), (860, 235), (910, 320), (980, 350)]

    def path(pts, x0, x1):
        a0, a1 = pts[0][0], pts[-1][0]
        return ' '.join(f'{"M" if k == 0 else "L"}{x0 + (x - a0) * (x1 - x0) / (a1 - a0):.0f} {y}' for k, (x, y) in enumerate(pts))

    for n, p in enumerate(SPL):
        w = f'split {n}'; s, e = p['s'], p['e']; b = f'b{n}'
        dr = p.get('direction', 'rise_fall')
        if dr not in ('rise_fall', 'rise', 'fall'): fail(f'{w}: "direction" must be rise_fall, rise or fall')
        dec = p.get('decimals', 2)
        if isinstance(dec, bool) or not isinstance(dec, int) or not 0 <= dec <= 3: fail(f'{w}: "decimals" must be 0-3')
        v0 = num(p.get('start'), f'{w} start', 0.0 if dr == 'rise' else 100.0)
        v1 = num(p.get('end'), f'{w} end', 100.0 if dr == 'rise' else 0.0)
        pk = num(p.get('peak'), f'{w} peak', max(v0, v1) * 1.5 if dr == 'rise_fall' else v1) if dr == 'rise_fall' else v1
        pre, suf = str(p.get('prefix', '')), str(p.get('suffix', ''))
        t0 = round(s + .2, 2)
        tT = at(p, 'turn_at_word', w, s, e, s + (e - s) * .5) if dr == 'rise_fall' else None
        if tT is not None: tT = max(tT, t0 + .6)
        rows = p.get('rows', [])
        if not isinstance(rows, list) or len(rows) > 3: fail(f'{w}: "rows" must be a list of 0-3 rows')
        badge = str(p.get('badge', '')).upper()
        bfs, badge = fitcut(badge, 46, 380, .48, 28) if badge else (0, '')
        bw = int(len(badge) * bfs * .48) + 52 if badge else 0
        longest = max(len(f'{pre}{x:.{dec}f}{suf}') for x in (v0, v1, pk))
        pfs = fit('x' * longest, 130, 1000 - 40 - bw - 130, .5, 56)
        pcut = int((1000 - 40 - bw - 130) / (pfs * .5))
        tfs2, ttl = fitcut(str(p.get('title', '')).upper(), 44, 640, .6, 30)
        lv = cut(live_txt, 10)
        grid = ''.join(f'<line x1="0" y1="{y}" x2="980" y2="{y}" stroke="rgba(255,255,255,.1)" stroke-width="2"/>' for y in (40, 130, 220, 310))
        def area(pid, d, x0, x1, fill, stroke):
            return (f'<svg class="ch" id="{pid}" width="980" height="370" viewBox="0 0 980 370"><path d="{d} L{x1} 370 L{x0} 370 Z" fill="{fill}"/>'
                    f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="10" stroke-linejoin="round" stroke-linecap="round"/></svg>')
        G_F, R_F = 'rgba(31,209,107,.18)', 'rgba(225,25,45,.2)'
        if dr == 'rise_fall': charts = area(b + 'u', path(UP, 0, 600), 0, 600, G_F, GREEN) + area(b + 'd', path(DN, 600, 980), 600, 980, R_F, '#ff3346')
        elif dr == 'rise': charts = area(b + 'u', path(UP, 0, 980), 0, 980, G_F, GREEN)
        else: charts = area(b + 'd', path(DN, 0, 980), 0, 980, R_F, '#ff3346')
        rowh = ''
        for i, r in enumerate(rows):
            if not isinstance(r, dict) or not r.get('name'): fail(f'{w} row {i}: needs "name"')
            up, dn = cut(r.get('up', ''), 9), cut(r.get('down', ''), 9)
            rowh += (f'<div class="row" style="left:{40 + i * 335}px"><div class="rn">{esc(cut(str(r["name"]).upper(), 14))}</div>'
                     + (f'<div class="rv up" id="{b}ru{i}">▲ {esc(up)}</div>' if up and dr != 'fall' else '')
                     + (f'<div class="rv dn" id="{b}rd{i}">▼ {esc(dn)}</div>' if dn and dr != 'rise' else '') + '</div>')
        stamp = str(p.get('stamp', ''))
        sfs, stamp = fitcut(stamp.upper(), 200, 1000, .5, 90) if stamp else (0, '')
        body = (f'<div class="bh" style="font-size:{tfs2}px"><span class="bt">{esc(ttl)}</span><span class="bl" style="color:{acc}">● {esc(lv)}</span></div>'
                f'<div class="price" style="font-size:{pfs}px"><span id="{b}p">{esc(cut(f"{pre}{v0:.{dec}f}{suf}", pcut))}</span><span class="chg" id="{b}c">▲</span></div>'
                + (f'<div class="yr" id="{b}y" style="font-size:{bfs}px;background:{acc}">{esc(badge)}</div>' if badge else '')
                + f'<svg class="ch" width="980" height="370" viewBox="0 0 980 370">{grid}</svg>{charts}{rowh}'
                + (f'<div class="stamp" id="{b}s" style="font-size:{sfs}px;top:{430 - int(sfs * .6)}px">{esc(stamp)}</div>' if stamp else '')
                + f'<div class="pflash" id="{b}f" style="background:{acc}"></div>')
        clip('bd' + str(n), s, e, 1, 'bd', '')
        clip('board' + str(n), s, e, 2, 'board', body, f'border-bottom-color:{acc}')
        wl = cut(str(p.get('window_label', 'LAPORAN LANGSUNG')).upper(), 28)
        clip('rw' + str(n), s, e, 3, 'rw', f'<div class="rwl" style="background:{acc}">{esc(wl)}</div>',
             f'left:{WIN["left"] - 8}px;top:{WIN["top"] - 8}px;width:{WIN["width"] + 16}px;height:{WIN["height"] + 16}px;box-shadow:0 0 0 6px {acc}')
        upd = lambda var: f'onUpdate:()=>{{document.getElementById("{b}p").textContent={json.dumps(pre)}+{var}.v.toFixed({dec})+{json.dumps(suf)}}}'
        js += (f'tl.from("#board{n}",{{yPercent:-110,duration:.4,ease:"power3.out"}},{s});tl.from("#rw{n}",{{opacity:0,scale:1.05,duration:.3}},{s});')
        if e < DUR: js += f'tl.to("#board{n}",{{yPercent:-110,duration:.28,ease:"power2.in"}},{e - .28:.2f});'
        js += f'const {b}v={{v:{v0}}};'
        if dr == 'rise_fall':
            d1 = round(max(.4, min(1.9, tT - .1 - t0)), 2); d2 = round(max(.4, min(1.9, e - .5 - tT)), 2)
            js += (f'tl.fromTo("#{b}u",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 39% 0 0)",duration:{d1},ease:"power1.inOut"}},{t0});'
                   f'tl.to({b}v,{{v:{pk},duration:{d1},ease:"power1.inOut",{upd(b + "v")}}},{t0});'
                   f'tl.to({b}v,{{v:{v1},duration:{d2},ease:"power2.in",{upd(b + "v")}}},{tT});'
                   f'tl.fromTo("#{b}d",{{clipPath:"inset(0 39% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{d2},ease:"power2.in"}},{tT});'
                   f'tl.set(["#{b}p","#{b}c"],{{color:"{GREEN}"}},{s});tl.set("#{b}c",{{rotation:0}},{s});'
                   f'tl.to(["#{b}p","#{b}c"],{{color:"#ff3346",duration:.1}},{tT});tl.to("#{b}c",{{rotation:180,duration:.2}},{tT});\n')
            for i, r in enumerate(rows):
                if r.get('up'): js += f'tl.from("#{b}ru{i}",{{x:-40,opacity:0,duration:.25}},{min(t0 + .6 + i * .25, tT - .3):.2f});'
                if r.get('up'): js += f'tl.to("#{b}ru{i}",{{opacity:0,duration:.1}},{tT + .1 + i * .2:.2f});'
                if r.get('down'): js += f'tl.to("#{b}rd{i}",{{opacity:1,duration:.1}},{tT + .1 + i * .2:.2f});'
        else:
            d = round(max(.4, min(3.5, e - .5 - t0)), 2)
            cid, col, rot = (b + 'u', GREEN, 0) if dr == 'rise' else (b + 'd', '#ff3346', 180)
            js += (f'tl.fromTo("#{cid}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{d},ease:"power1.inOut"}},{t0});'
                   f'tl.to({b}v,{{v:{v1},duration:{d},ease:"power1.inOut",{upd(b + "v")}}},{t0});'
                   f'tl.set(["#{b}p","#{b}c"],{{color:"{col}"}},{s});tl.set("#{b}c",{{rotation:{rot}}},{s});\n')
            for i, r in enumerate(rows):
                k = 'ru' if dr == 'rise' else 'rd'
                if r.get('up' if dr == 'rise' else 'down'):
                    js += f'tl.fromTo("#{b}{k}{i}",{{x:-40,opacity:0}},{{x:0,opacity:1,duration:.25,immediateRender:false}},{t0 + .6 + i * .25:.2f});tl.set("#{b}{k}{i}",{{opacity:0}},0);'
        if badge:
            js += f'tl.from("#{b}y",{{x:500,duration:.35,ease:"power3.out"}},{at(p, "badge_at_word", w, s, e, s + (e - s) * .6)});'
        if stamp:
            ts = min(at(p, 'stamp_at_word', w, s, e, e - .9), e - .5)
            js += (f'tl.fromTo("#{b}s",{{scale:3,opacity:0}},{{scale:1,opacity:1,duration:.18,ease:"power4.out",immediateRender:false}},{ts:.2f});tl.set("#{b}s",{{opacity:0}},0);'
                   f'tl.fromTo("#{b}f",{{opacity:.6}},{{opacity:0,duration:.4,immediateRender:false}},{ts:.2f});tl.set("#{b}f",{{opacity:0}},0);'
                   f'tl.fromTo("#board{n}",{{x:-16}},{{x:0,duration:.45,ease:"elastic.out(1,.25)",immediateRender:false}},{ts:.2f});')
        js += '\n'

    # ---- breaking flash: red bands through the strip zone and the caption/ticker zone + red frame pulse
    ffs, ftxt = fitcut(tag_txt, 110, 1000, .55, 60)
    for i, t in enumerate(flash):
        s = round(max(0, t - .22), 2)
        clip(f'fx{i}', s, min(round(s + .62, 2), DUR), 7, 'fx',
             f'<div class="fb" id="fa{i}" style="top:0;height:400px;background:{acc}"><span style="font-size:{ffs}px">{esc(ftxt)}</span></div>'
             f'<div class="fb" id="fz{i}" style="top:1640px;height:280px;background:{acc}"></div><div class="fr" id="fr{i}" style="box-shadow:inset 0 0 0 22px {acc}"></div>')
        js += (f'tl.fromTo(["#fa{i}","#fz{i}"],{{x:-1500}},{{x:1500,duration:.55,ease:"power2.inOut",immediateRender:false}},{s});tl.set(["#fa{i}","#fz{i}"],{{x:-1500}},0);'
               f'tl.fromTo("#fr{i}",{{opacity:1}},{{opacity:0,duration:.5,immediateRender:false}},{s + .15:.2f});tl.set("#fr{i}",{{opacity:0}},0);\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#a-roll{z-index:1}
.bd{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:0;background-image:repeating-linear-gradient(0deg,rgba(255,255,255,.05) 0 2px,transparent 2px 60px),repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 2px,transparent 2px 60px),linear-gradient(180deg,#0b1a3d,#050c20)}
.strip{position:absolute;left:0;top:40px;width:1080px;height:84px;z-index:6;background:rgba(11,26,61,.92);border-bottom:4px solid}
.tag{position:absolute;left:0;top:0;height:84px;padding:0 34px 0 40px;color:#fff;font-family:"Oswald",sans-serif;font-weight:700;font-size:50px;line-height:84px;letter-spacing:3px;white-space:nowrap}
.live{position:absolute;right:36px;top:16px;height:52px;padding:0 20px 0 16px;border:3px solid #fff;border-radius:6px;color:#fff;font-family:"Barlow Condensed",sans-serif;font-weight:700;font-size:38px;line-height:46px;letter-spacing:3px;white-space:nowrap}
.dot{display:inline-block;width:20px;height:20px;border-radius:50%;background:#ff2a3d;margin-right:12px;vertical-align:1px}
.hd{position:absolute;left:0;top:146px;width:1080px;z-index:5}
.hb{position:absolute;left:30px;top:0;width:1020px;height:132px;background:#fff;border-left:16px solid}
.ht{position:absolute;left:28px;top:0;line-height:132px;font-family:"Oswald",sans-serif;font-weight:700;font-size:86px;color:#0b1a3d;white-space:nowrap;letter-spacing:1px}
.hs{position:absolute;left:30px;top:132px;width:1020px;height:62px;background:#0b1a3d;color:#fff;padding-left:44px;font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:38px;line-height:62px;white-space:nowrap;overflow:hidden}
.card{position:absolute;left:40px;top:1225px;width:1000px;height:400px;z-index:4;background:linear-gradient(160deg,#10244f,#081431);border:4px solid rgba(255,255,255,.85);border-top:12px solid;overflow:hidden;font-family:"Barlow Condensed",sans-serif;color:#fff}
.clb{position:absolute;left:26px;top:14px;font-weight:700;font-size:34px;letter-spacing:4px;color:#ff6b78;white-space:nowrap;z-index:2}
.map{position:absolute;left:20px;top:20px;width:540px;height:380px}.land{position:absolute;left:0;top:0}
.pd{position:absolute;width:26px;height:26px;border-radius:50%;border:4px solid #fff}
.pr{position:absolute;width:60px;height:60px;border-radius:50%;border:5px solid}
.stat{position:absolute;left:600px;width:380px;white-space:nowrap}.sl{font-weight:700;font-size:40px;letter-spacing:5px;color:#c7d3f0}.sn{font-weight:800;font-size:110px;line-height:1}
.note{position:absolute;right:20px;bottom:10px;font-size:24px;color:#8fa0c8}
.bico{position:absolute;left:40px;top:90px;width:240px;font-size:200px;line-height:1;white-space:nowrap;overflow:hidden}
.cname{position:absolute;left:300px;top:70px;font-weight:800;font-size:92px;white-space:nowrap}
.stars{position:absolute;left:300px;top:175px;font-size:62px;color:#3a4a73;letter-spacing:6px}.star{display:inline-block}
.plab{position:absolute;left:300px;top:262px;font-weight:700;font-size:32px;letter-spacing:4px;color:#c7d3f0;white-space:nowrap}
.pbar{position:absolute;left:300px;top:310px;width:470px;height:34px;background:rgba(255,255,255,.15)}.pfill{width:0;height:100%;background:#1fd16b}
.pval{position:absolute;left:790px;top:290px;font-weight:800;font-size:68px;color:#1fd16b}
.trend{position:absolute;right:30px;top:30px;background:#1fd16b;color:#06210f;font-weight:800;font-size:40px;padding:4px 18px;white-space:nowrap}
.qm{position:absolute;left:80px;top:40px;width:300px;text-align:center;font-family:"Oswald",sans-serif;font-weight:700;font-size:330px;line-height:1}
.qt{position:absolute;left:400px;top:0;height:400px;display:flex;align-items:center;font-family:"Oswald",sans-serif;font-weight:700;font-size:96px;color:#fff;white-space:nowrap}
.half{position:absolute;top:60px;width:440px;height:330px}
.hlab{position:absolute;left:0;top:0;font-weight:800;font-size:46px;letter-spacing:4px;white-space:nowrap}
.tw{position:absolute;left:0;top:60px;width:200px;height:300px;transform:scale(.85);transform-origin:0 0}.crk{position:absolute;left:0;top:0}
.vico{position:absolute;left:0;top:40px;width:200px;text-align:center;font-size:170px;line-height:1}
.verd{position:absolute;left:200px;top:130px;font-family:"Oswald",sans-serif;font-weight:700;font-size:62px;white-space:nowrap}
.cb{position:absolute;bottom:60px;width:80px;background:linear-gradient(0deg,#8f0d1b,#ff3346)}
.cbl{position:absolute;bottom:14px;text-align:center;font-weight:700;font-size:32px;color:#c7d3f0;white-space:nowrap}
.kos{position:absolute;left:560px;top:40px;width:420px;text-align:center;font-family:"Oswald",sans-serif;font-weight:700;font-size:230px;line-height:1.1;color:#ff3346;white-space:nowrap}
.kup{position:absolute;left:560px;top:300px;width:420px;text-align:center;font-weight:800;font-size:56px;letter-spacing:4px;white-space:nowrap}
.board{position:absolute;left:0;top:140px;width:1080px;height:840px;z-index:2;overflow:hidden;background:linear-gradient(180deg,#0e2150,#060f28);border-bottom:10px solid;font-family:"Barlow Condensed",sans-serif;color:#fff}
.bh{position:absolute;left:0;top:0;width:1080px;height:70px;background:#fff;color:#0b1a3d;font-weight:800;font-size:44px;line-height:70px;padding-left:40px;letter-spacing:4px;white-space:nowrap}
.bl{position:absolute;right:30px;top:0}
.price{position:absolute;left:40px;top:90px;font-family:"Oswald",sans-serif;font-weight:700;font-size:130px;line-height:1.1;white-space:nowrap}
.chg{display:inline-block;margin-left:24px;font-size:.7em}
.yr{position:absolute;right:0;top:120px;color:#fff;font-weight:800;font-size:46px;padding:8px 26px;letter-spacing:2px;white-space:nowrap}
.ch{position:absolute;left:50px;top:270px}
.row{position:absolute;top:670px;width:310px;height:130px;background:rgba(255,255,255,.07);border-left:6px solid #fff}
.rn{position:absolute;left:18px;top:8px;font-weight:700;font-size:40px;color:#c7d3f0;letter-spacing:2px;white-space:nowrap}
.rv{position:absolute;left:18px;top:56px;font-weight:800;font-size:56px;white-space:nowrap}.up{color:#1fd16b}.dn{color:#ff3346;opacity:0}
.stamp{position:absolute;left:0;top:330px;width:1080px;text-align:center;font-family:"Oswald",sans-serif;font-weight:700;font-size:200px;color:#fff;opacity:0;text-shadow:0 8px 30px rgba(0,0,0,.6);white-space:nowrap}
.pflash{position:absolute;inset:0;opacity:0}
.rw{position:absolute;z-index:3;border:8px solid #fff}
.rwl{position:absolute;left:-8px;top:-58px;height:50px;padding:0 18px;color:#fff;font-family:"Barlow Condensed",sans-serif;font-weight:800;font-size:34px;line-height:50px;letter-spacing:3px;white-space:nowrap}
.fx{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:7;overflow:hidden}
.fb{position:absolute;left:-200px;width:1480px;transform:skewX(-18deg);display:flex;align-items:center;justify-content:center}
.fb span{font-family:"Oswald",sans-serif;font-weight:700;font-size:110px;color:#fff;letter-spacing:6px;white-space:nowrap}
.fr{position:absolute;inset:0}
.cap{position:absolute;left:0;top:1652px;width:1080px;z-index:8;display:flex;justify-content:center}
.cbox{max-width:1010px;background:rgba(6,14,36,.86);border-left:10px solid;padding:10px 26px 12px;font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:64px;line-height:1.15;color:#fff;text-align:center}
.w{display:inline-block;padding:0 6px;border-radius:4px}
.ticker{position:absolute;left:0;top:1830px;width:1080px;height:90px;z-index:9;background:#0b1a3d;border-top:5px solid;overflow:hidden}
.trun{position:absolute;left:0;top:0;height:85px;white-space:nowrap;font-family:"Roboto Condensed",sans-serif;font-weight:700;font-size:44px;line-height:85px;color:#fff}
.ti{display:inline-block}.sep{display:inline-block;margin:0 30px}
.tlab{position:absolute;left:0;top:0;height:85px;padding:0 26px;color:#fff;font-family:"Oswald",sans-serif;font-weight:700;font-size:44px;line-height:85px;letter-spacing:2px}'''

    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clipname)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{els}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(HD)} headlines, {len(lst("cards"))} cards, splits {SPLITS}, flashes {flash}')


if __name__ == '__main__':
    main()
