#!/usr/bin/env python3
"""Style 107: phone-UI talking head. iOS-style notification banners / year ticker / search bar in the top strip,
toggle + stock cards / a group chat in the lower zone, and splits where a big phone mock-up sits on top (a light
feed post with likes and floating reactions, or a dark company profile whose second tab reveals costs) with the
speaker below. Captions: Inter bold, white on a dark translucent pill, one coloured keyword per phrase.

Usage (from the project root):
  python3 scripts/make_107.py --words assets/words.json --content content/107.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e107.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word") are 0-based indexes into words.json "words".
A block is shown from the start of from_word until the start of word to_word+1 (or the end of the clip).
Colours: a tone name (red, orange, yellow, green, blue, purple, pink) or a hex like "#ff3b30".
{
  "keywords": {"tutup": "red", "kenapa": "blue", "wow": "green"},   # highlighted caption words; one per
                                    # caption, the earliest listed wins (case/punctuation ignored)
  "blocks": [ {"type": "banner", "from_word": 0, "to_word": 11, "title": "...", ...}, ... ]
}
Block types (where they sit -> their own fields; * = required):
 TOP STRIP (full-frame only; one at a time, except up to 2 banners stacked)
  banner   notification that drops in; a second one pushes the first down under it.
           "title"*, "body", "app" (small caps label), "when" ("now"), "icon" (emoji), "color" (icon tint),
           "shake": true (wobble at "at_word", default mid-way)
  years    a big rolling number/word ticker: "label" (small line on top), "steps"* 2-5 short items
           e.g. ["2023","2024","2025"]; steps roll evenly over the block.
  search   a search bar that types "query"*, then shows up to 2 "suggestions".
 LOWER ZONE (full-frame only, below the face; toggle and stock may share it, chat needs it alone)
  toggle   app-style card with a switch that flips off at "at_word": "name"*, "icon", "on_label"*, "off_label"*
  stock    ticker card with a sparkline: "label"*, "value"* ("1,284.50"), "change" ("4.82% today"),
           "direction": "down" | "up" (default down), "at_word" (card shakes there; optional)
  chat     group chat stacking upwards, 3 visible: "messages"* list (1-8) of
           {"text"*, "side": "left"|"right" (default left), "name": "AM" (2-letter avatar, left only),
            "at_word" (default: spread over the block), "typing": true (dots "..." before it)}
 SPLIT (phone panel on top, speaker below; nothing else shows during a split)
  post     light social feed post: "account"*, "initials" ("GC"), "subtitle" ("Sponsored · 2h"),
           "header" ("Home"), "image_emoji" ("🏢"), "image_text", "likes_from" (1204), "likes_to" (48200), "likes_label" ("likes"),
           "like_at_word" (heart fills + likes climb + reactions float), "comments" up to 3
           [{"name": "aina_", "text": "wow 🔥", "at_word": 27}]
  profile  dark company profile: "account"*, "initials", "subtitle", "tabs" (["Outside","Inside"]),
           "tiles" up to 3 [{"value": "⭐ 4.9", "label": "Rating"}], "highlight" (glowing line),
           "switch_at_word" (second tab opens), "rows" up to 4 [{"icon": "🏢", "label": "Rent", "amount": "-RM85,000"}],
           "total" {"label": "...", "amount": "..."}, "warning" {"app", "title"*, "body", "at_word"}
Rules: blocks in the same place must not overlap in time; top/lower blocks may not start inside a split and are
cut where a split begins. A split lasts at least 1.2 s, other blocks 0.5 s. Long texts shrink to a minimum size and
are then cut with "…". In a split, captions are always one line, placed between the phone and the speaker.
"""
import argparse, html, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 900                                   # phone panel height in a split; speaker window starts here
BLUE, GREEN, RED, GREY = '#0A84FF', '#34C759', '#FF3B30', '#8E8E93'
TONES = {'red': ('#FF6B61', 'linear-gradient(140deg,#FF3B30,#C9182B)'),
         'orange': ('#FF9F0A', 'linear-gradient(140deg,#FF453A,#FF9F0A)'),
         'yellow': ('#FFD60A', 'linear-gradient(140deg,#FFD60A,#FF9F0A)'),
         'green': ('#5EE07A', 'linear-gradient(140deg,#34C759,#248A3D)'),
         'blue': ('#64B5FF', 'linear-gradient(140deg,#5E5CE6,#0A84FF)'),
         'purple': ('#BF5AF2', 'linear-gradient(140deg,#AF52DE,#5E5CE6)'),
         'pink': ('#FF6FAE', 'linear-gradient(140deg,#FF375F,#AF52DE)')}
AVC = ['#FF9F0A', '#AF52DE', '#34C759', '#FF375F', '#0A84FF', '#5E5CE6']
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
PLACE = {'banner': 'top', 'years': 'top', 'search': 'top', 'toggle': 'lowA', 'stock': 'lowB', 'chat': 'low',
         'post': 'split', 'profile': 'split'}


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def fitcut(text, max_px, width, em=.58, min_px=20):
    """(font size, text) so `text` fits one line of `width` px; below min_px the text is cut with '…'."""
    text = str(text)
    fs = min(max_px, int(width / (max(len(text), 1) * em)))
    if fs >= min_px: return fs, text
    n = max(2, int(width / (min_px * em)))
    return min_px, text[:n - 1] + '…'


def tone(v, where, default):
    if v is None: return default
    if isinstance(v, str) and v.lower() in TONES: return v.lower()
    if isinstance(v, str) and HEX.match(v): return v
    fail(f'{where}: colour must be one of {", ".join(TONES)} or like "#ff3b30", got {v!r}')


def txt_col(t): return TONES[t][0] if t in TONES else t
def grad(t): return TONES[t][1] if t in TONES else f'linear-gradient(140deg,{t},{t})'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e107.html'))
    a = ap.parse_args()
    clipf = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clipf)): sys.exit(f'clip {clipf} must be in engine/')
    DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                               os.path.join(ENGINE, clipf)]).decode().strip()), 2)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 2)
    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    kwd = CT.get('keywords', {})
    if not isinstance(kwd, dict): fail('"keywords" must be an object like {"word": "red"}')
    KW = {norm(k): txt_col(tone(v, f'keywords.{k}', 'yellow')) for k, v in kwd.items()}
    PRI = list(KW)

    # ---------------- blocks: validate + timing
    B = CT.get('blocks', [])
    if not isinstance(B, list): fail('"blocks" must be a list')
    for n, b in enumerate(B):
        w = f'block {n}'
        if not isinstance(b, dict) or b.get('type') not in PLACE: fail(f'{w}: "type" must be one of {", ".join(PLACE)}')
        w = b['w'] = f'block {n} ({b["type"]})'
        f, t = widx(b.get('from_word'), w + ' from_word'), widx(b.get('to_word'), w + ' to_word')
        if t < f: fail(f'{w}: to_word must be >= from_word')
        b['s'] = wt(f); b['e'] = wt(t + 1) if t + 1 < N else DUR
    SPL = sorted([b for b in B if PLACE[b['type']] == 'split'], key=lambda b: b['s'])
    for k, b in enumerate(SPL):
        if k and b['s'] < SPL[k - 1]['e']: fail(f'{b["w"]}: overlaps {SPL[k - 1]["w"]}; splits must not overlap')
        if b['e'] - b['s'] < 1.2: fail(f'{b["w"]}: lasts only {b["e"] - b["s"]:.1f}s; cover more words (min 1.2s)')
    SPLITS = []
    for b in SPL:
        if SPLITS and abs(SPLITS[-1][1] - b['s']) < .01: SPLITS[-1][1] = b['e']; b['handover'] = True
        else: SPLITS.append([b['s'], b['e']])

    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    for b in B:
        if PLACE[b['type']] == 'split': continue
        if is_split(b['s']): fail(f'{b["w"]}: from_word is inside a split (post/profile); move it outside')
        b['e'] = min([b['e']] + [s for s, _ in SPLITS if s > b['s']])
        if b['e'] - b['s'] < .5: fail(f'{b["w"]}: lasts only {b["e"] - b["s"]:.1f}s before a split/end; cover more words')
    SLOTS = {'top': {'T'}, 'lowA': {'A'}, 'lowB': {'B'}, 'low': {'A', 'B'}}
    FF = [b for b in B if PLACE[b['type']] != 'split']
    for i, x in enumerate(FF):
        for y in FF[i + 1:]:
            if SLOTS[PLACE[x['type']]] & SLOTS[PLACE[y['type']]] and x['s'] < y['e'] and y['s'] < x['e'] \
                    and not (x['type'] == y['type'] == 'banner'):
                fail(f'{y["w"]} overlaps {x["w"]} in the same place on screen; change from_word/to_word')
    BAN = sorted([b for b in B if b['type'] == 'banner'], key=lambda b: b['s'])
    for b in BAN:
        if sum(1 for o in BAN if o['s'] <= b['s'] < o['e']) > 2: fail(f'{b["w"]}: at most 2 banners can be on screen at once')

    def at(b, key, default):
        v = b.get(key)
        if v is None: return round(default, 2)
        i = widx(v, f'{b["w"]} {key}')
        if not b['from_word'] <= i <= b['to_word']: fail(f'{b["w"]}: {key} {i} must be between from_word and to_word')
        return min(wt(i), round(b['e'] - .2, 2))

    def need(b, k):
        if not b.get(k): fail(f'{b["w"]}: needs "{k}"')
        return b[k]

    def lst(b, k, lo, hi, required=False):
        v = b.get(k, [])
        if not isinstance(v, list) or not lo <= len(v) <= hi or (required and not v):
            fail(f'{b["w"]}: "{k}" must be a list of {lo}-{hi} items')
        for i, x in enumerate(v):
            if isinstance(x, dict) and not x: fail(f'{b["w"]}: {k} item {i} is empty')
        return v

    js = ''; parts = {2: [], 3: [], 4: [], 5: [], 9: []}

    def clip(cid, s, e, track, cls, body, style=''):
        parts[track].append(f'<div class="clip {cls}" id="{cid}" data-start="{s:.2f}" data-duration="{e - s:.2f}" '
                            f'data-track-index="{track}" style="{style}">{body}</div>')

    # ---------------- captions: phrases (max 4 words; in a split also max ~24 chars so they stay one line)
    BREAKS = sorted({x for s in SPLITS for x in s})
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
            long = is_split(cur[0]['start']) and len(' '.join(x['w'] for x in cur + [w])) > 24
            if gap or cur[-1]['brk'] or len(cur) >= 4 or cross or long or w['w'][:1].isupper(): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)
    caps_js = ''
    for pi, p in enumerate(ph):
        s = round(p[0]['start'], 2); e = round(ph[pi + 1][0]['start'], 2) if pi + 1 < len(ph) else DUR
        line = ' '.join(w['w'] for w in p)
        if is_split(s):        # one line, between the phone (ends y 760) and the seam (900)
            fs, _ = fitcut(line, 62, 900, .6, 34); top, nowrap = 772 + (62 - fs) // 2, ';white-space:nowrap;overflow:hidden'
        else:
            fs = min(fitcut(line, 62, 1800, .6, 34)[0], fitcut(max((w['w'] for w in p), key=len), 62, 880, .6, 34)[0])
            top, nowrap = 1612, ''
        low = [norm(w['w']) for w in p]
        hk = next((k for k in PRI if k in low), None)
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        clip(f'cap{pi}', s, e, 9, 'cap', f'<div class="pill" id="pl{pi}" style="font-size:{fs}px{nowrap}">{sp.strip()}</div>', f'top:{top}px')
        caps_js += f'tl.from("#pl{pi}",{{scale:.85,opacity:0,duration:.16,ease:"back.out(2)"}},{s:.2f});\n'
        if hk:
            k = low.index(hk)
            caps_js += f'tl.to("#w{pi}_{k}",{{color:"{KW[hk]}",duration:.06}},{p[k]["start"]:.2f});\n'

    # ---------------- A-roll layout switches
    js += 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%"},0);\n'
    for s, e in SPLITS:
        js += f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 40%"}},{s});\n'
        if e < DUR: js += f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});\n'

    # ================= TOP STRIP
    def banner_html(icon, bg, app, when, title, body, wide=830, small=False):
        tf, tt = fitcut(title, 30 if small else 34, wide, .6, 22)
        bf, bt = fitcut(body, 24 if small else 28, wide, .52, 18)
        return (f'<div class="ni" style="background:{bg}">{esc(icon)}</div><div class="nt"><div class="nh"><span>{esc(str(app)[:24].upper())}</span>'
                f'<span>{esc(str(when)[:16])}</span></div><div class="ntl" style="font-size:{tf}px">{esc(tt)}</div>'
                + (f'<div class="nbd" style="font-size:{bf}px">{esc(bt)}</div>' if body else '') + '</div>')

    for k, b in enumerate(BAN):
        bid = f'n{k}'; s, e = b['s'], b['e']
        clip(bid, s, e, 4, 'nb', banner_html(b.get('icon', '🔔'), grad(tone(b.get('color'), b['w'] + ' color', 'red')),
                                             b.get('app', ''), b.get('when', 'now'), need(b, 'title'), b.get('body', '')), 'top:40px')
        js += f'tl.from("#{bid}",{{y:-260,duration:.45,ease:"back.out(1.3)"}},{s:.2f});\n'
        js += f'tl.to("#{bid}",{{y:-260,opacity:0,duration:.25,ease:"power2.in"}},{e - .25:.2f});\n'
        for j, o in enumerate(BAN[:k]):           # an older banner still showing slides down under this one
            if o['s'] < s < o['e'] - .3: js += f'tl.to("#n{j}",{{y:178,scale:.96,duration:.4,ease:"power2.out"}},{s:.2f});\n'
        if b.get('shake'):
            js += f'tl.fromTo("#{bid}",{{x:-16}},{{x:0,duration:.4,ease:"elastic.out(1,.3)",immediateRender:false}},{at(b, "at_word", (s + e) / 2):.2f});\n'

    for k, b in enumerate(x for x in B if x['type'] == 'years'):
        st = lst(b, 'steps', 2, 5, True); s, e = b['s'], b['e']; yid = f'yw{k}'
        fs = min(fitcut(x, 168, 640, .56, 60)[0] for x in st)
        yrs = ''.join(f'<span class="yr" id="{yid}r{i}" style="opacity:{1 if i == 0 else 0};font-size:{fs}px;top:{6 + (168 - fs) // 2}px">'
                      f'{esc(fitcut(y, 168, 640, .56, 60)[1])}</span>' for i, y in enumerate(st))
        lf, lt = fitcut(b.get('label', ''), 34, 620, .55, 22)
        clip(yid, s, e, 4, 'yw', f'<div class="yl" style="font-size:{lf}px">{esc(lt)}</div><div class="yb">{yrs}</div>', 'top:60px')
        js += f'tl.from("#{yid}",{{y:-300,opacity:0,duration:.4,ease:"back.out(1.4)"}},{s + .05:.2f});tl.to("#{yid}",{{opacity:0,y:-60,duration:.2}},{e - .2:.2f});\n'
        t0, t1 = s + .6, max(s + .7, e - .7)
        for i in range(1, len(st)):
            t = t0 + (t1 - t0) * (i - 1) / max(1, len(st) - 2) if len(st) > 2 else (t0 + t1) / 2
            js += f'tl.set("#{yid}r{i - 1}",{{opacity:0}},{t:.2f});tl.fromTo("#{yid}r{i}",{{y:60,opacity:0}},{{y:0,opacity:1,duration:.2,ease:"power2.out",immediateRender:false}},{t:.2f});\n'

    for k, b in enumerate(x for x in B if x['type'] == 'search'):
        s, e = b['s'], b['e']; sid = f'sr{k}'
        qf, q = fitcut(need(b, 'query'), 40, 820, .55, 26)
        sug = lst(b, 'suggestions', 0, 2)
        body = (f'<div class="sbar" style="font-size:{qf}px"><span class="sg">🔍</span><span id="{sid}q"></span><span class="crt" id="{sid}c">|</span></div>'
                + ''.join(f'<div class="sug" id="{sid}g{i}" style="top:{138 + i * 130}px;font-size:{fitcut(x, 32, 860, .55, 22)[0]}px">↗ '
                          f'{esc(fitcut(x, 32, 860, .55, 22)[1])}</div>' for i, x in enumerate(sug)))
        clip(sid, s, e, 4, 'srb', body, 'top:60px')
        td = round(min(1.0, max(.3, (e - s) * .45)), 2)
        js += (f'tl.from("#{sid} .sbar",{{y:-200,opacity:0,duration:.35,ease:"back.out(1.4)"}},{s:.2f});'
               f'const {sid}n={{n:0}};tl.to({sid}n,{{n:{len(q)},duration:{td},ease:"none",onUpdate:()=>{{document.getElementById("{sid}q").textContent={json.dumps(q)}.slice(0,Math.round({sid}n.n))}}}},{s + .15:.2f});'
               + ''.join(f'tl.from("#{sid}g{i}",{{y:-20,opacity:0,duration:.25}},{s + .2 + td + .1 + i * .2:.2f});' for i in range(len(sug)))
               + ''.join(f'tl.set("#{sid}c",{{opacity:{n % 2}}},{s + n * .3:.2f});' for n in range(int((e - s) / .3))) + '\n')

    # ================= LOWER ZONE
    for k, b in enumerate(x for x in B if x['type'] == 'toggle'):
        s, e = b['s'], b['e']; g = f'tg{k}'
        nf, nt = fitcut(need(b, 'name'), 36, 640, .6, 24)
        on, off = fitcut(need(b, 'on_label'), 28, 600, .55, 20)[1], fitcut(need(b, 'off_label'), 28, 600, .55, 20)[1]
        clip(g, s, e, 3, 'card', f'<div class="ci">{esc(b.get("icon", "🏪"))}</div><div class="ct"><div class="cn" style="font-size:{nf}px">{esc(nt)}</div>'
             f'<div class="cs"><span id="{g}on" style="color:{GREEN}">● {esc(on)}</span><span id="{g}off" style="color:{RED};opacity:0">● {esc(off)}</span></div></div>'
             f'<div class="sw" id="{g}sw"><div class="kn" id="{g}kn"></div></div>', 'top:1200px;height:140px')
        t = max(at(b, 'at_word', s + (e - s) * .4), s + .4)
        js += (f'tl.from("#{g}",{{x:-1100,duration:.4,ease:"power3.out"}},{s:.2f});'
               f'tl.to("#{g}kn",{{x:-50,duration:.25,ease:"power2.inOut"}},{t:.2f});tl.to("#{g}sw",{{backgroundColor:"#D1D1D6",duration:.25}},{t:.2f});'
               f'tl.to("#{g}on",{{opacity:0,duration:.1}},{t + .05:.2f});tl.to("#{g}off",{{opacity:1,duration:.1}},{t + .05:.2f});'
               f'tl.to("#{g}",{{x:1100,duration:.25,ease:"power2.in"}},{e - .25:.2f});\n')

    for k, b in enumerate(x for x in B if x['type'] == 'stock'):
        s, e = b['s'], b['e']; g = f'stk{k}'
        up = b.get('direction', 'down')
        if up not in ('up', 'down'): fail(f'{b["w"]}: "direction" must be up or down')
        up = up == 'up'; col = GREEN if up else RED
        pts = [(0, 20), (40, 30), (70, 18), (110, 44), (150, 38), (185, 66), (220, 58), (260, 88), (295, 80), (330, 110)]
        path = ' '.join(f'{"M" if i == 0 else "L"}{x} {130 - y if up else y}' for i, (x, y) in enumerate(pts))
        spark = (f'<svg id="{g}sp" width="330" height="120" viewBox="0 0 330 130" style="position:absolute;right:40px;top:40px">'
                 f'<path d="{path}" fill="none" stroke="{col}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/></svg>')
        lt = fitcut(need(b, 'label'), 24, 520, .7, 18)[1]
        vf, vt = fitcut(need(b, 'value'), 64, 520, .6, 34)
        ch = b.get('change', '')
        chh = f'<div class="sc" style="background:{col}">{"▲" if up else "▼"} {esc(fitcut(ch, 28, 480, .55, 20)[1])}</div>' if ch else ''
        clip(g, s, e, 3, 'card stk', f'<div class="sl">{esc(lt.upper())}</div><div class="sp" style="font-size:{vf}px">{esc(vt)}</div>{chh}{spark}',
             'top:1360px;height:200px')
        js += (f'tl.from("#{g}",{{x:1100,duration:.4,ease:"power3.out"}},{s:.2f});'
               f'tl.fromTo("#{g}sp",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{min(1.0, max(.3, e - s - .8)):.2f},ease:"power1.inOut",immediateRender:false}},{s + .3:.2f});'
               f'tl.set("#{g}sp",{{clipPath:"inset(0 100% 0 0)"}},0);'
               f'tl.to("#{g}",{{x:1100,duration:.25,ease:"power2.in"}},{e - .25:.2f});')
        if b.get('at_word') is not None:
            t = at(b, 'at_word', s)
            js += ''.join(f'tl.to("#{g}",{{rotation:{r},duration:.08,ease:"sine.inOut"}},{t + i * .08:.2f});' for i, r in enumerate([-3, 3, -2.5, 2.5, -1.5, 1.5, 0]))
        js += '\n'

    STEP, BOT = 96, 1560 - 80
    for k, b in enumerate(x for x in B if x['type'] == 'chat'):
        s, e = b['s'], b['e']; M = lst(b, 'messages', 1, 8, True)
        items, last, nr = [], s - .3, 0       # items: (id, time, side, ini, avc, text|None, bg, replaces)
        for i, m in enumerate(M):
            if not isinstance(m, dict) or not m.get('text'): fail(f'{b["w"]} message {i}: needs "text"')
            side = m.get('side', 'left')
            if side not in ('left', 'right'): fail(f'{b["w"]} message {i}: "side" must be left or right')
            t = at({**b, 'at_word': m.get('at_word'), 'w': f'{b["w"]} message {i}'}, 'at_word', s + .2 + (e - s - .6) * i / len(M))
            t = round(max(t, last + .3), 2)
            if t > e - .25: fail(f'{b["w"]}: message {i} comes too late; spread the at_word values or extend to_word')
            ini = str(m.get('name', ''))[:2].upper() if side == 'left' else ''
            avc = AVC[i % len(AVC)]
            bg = '#E9E9EB' if side == 'left' else (BLUE if nr % 2 == 0 else GREEN)
            nr += side == 'right'
            mid = f'c{k}m{i}'
            if m.get('typing'):
                ty = round(max(last + .3, t - .7), 2)
                if t - ty >= .3: items.append((mid + 't', ty, side, ini, avc, None, bg, None)); last = ty
                else: m['typing'] = False
            items.append((mid, t, side, ini, avc, m['text'], bg, mid + 't' if m.get('typing') else None)); last = t
        order = []
        for n, (cid, t, side, ini, avc, text, bg, rep) in enumerate(items):
            fg = '#000' if side == 'left' else '#fff'
            av = f'<div class="av" style="background:{avc};width:60px;height:60px;font-size:22px">{esc(ini)}</div>' if side == 'left' and ini else ''
            if text is None:
                bub = (f'<div class="bub" style="background:{bg};color:{GREY}">' + ''.join(f'<span class="dt" id="{cid}d{d}">●</span>' for d in range(3))
                       + '<span style="font-size:26px;margin-left:12px">…</span></div>')
            else:
                bf, bt = fitcut(text, 36, 860 if av else 940, .55, 22)
                bub = f'<div class="bub" style="background:{bg};color:{fg};font-size:{bf}px">{esc(bt)}</div>'
            pos = 'left:36px' if side == 'left' else 'right:36px;flex-direction:row-reverse'
            end = next((x[1] for x in items if x[7] == cid), e)
            clip(cid, t, end, 5, 'msg', av + bub, f'top:{BOT}px;{pos}')
            js += f'tl.from("#{cid} .bub",{{scale:.3,opacity:0,duration:.3,ease:"back.out(2)",transformOrigin:"{"0% 100%" if side == "left" else "100% 100%"}"}},{t:.2f});\n'
            if rep and rep in order: order[order.index(rep)] = cid; continue
            for j, older in enumerate(reversed(order)):
                js += f'tl.to("#{older}",{{y:{-STEP * (j + 1)},duration:.25,ease:"power2.out"}},{t:.2f});\n'
                if j + 1 >= 3: js += f'tl.to("#{older}",{{opacity:0,duration:.2}},{t:.2f});\n'
            order.append(cid)
            if text is None:
                t1 = end
                for r in range(int((t1 - t - .1) / .13)):
                    for d in range(3):
                        t0 = t + .1 + r * .13 + d * .04
                        if t0 < t1 - .1: js += f'tl.to("#{cid}d{d}",{{y:-8,opacity:1,duration:.06}},{t0:.2f});tl.to("#{cid}d{d}",{{y:0,opacity:.4,duration:.06}},{t0 + .06:.2f});\n'
        js += ''.join(f'tl.to("#{x[0]}",{{opacity:0,duration:.2}},{e - .2:.2f});' for x in items if x[0] in order) + '\n'

    # ================= SPLITS (phone panels)
    def status(c):
        return (f'<div class="isl"></div><div class="stt" style="color:{c}">9:41</div>'
                f'<div class="bat" style="border-color:{c}"><div style="background:{c}"></div></div>')

    def avatar(ini, size, fs, extra=''):
        return f'<div class="av" style="background:linear-gradient(140deg,#0A84FF,#5E5CE6);width:{size}px;height:{size}px;font-size:{fs}px{extra}">{esc(str(ini)[:2].upper())}</div>'

    for k, b in enumerate(SPL):
        s, e = b['s'], b['e']; pid = f'pp{k}'; ph_ = f'phn{k}'
        acc = need(b, 'account'); ini = b.get('initials') or ''.join(x[0] for x in str(acc).split()[:2])
        if b['type'] == 'post':
            af, at_ = fitcut(acc, 28, 480, .6, 20)
            try: l0, l1 = int(b.get('likes_from', 1204)), int(b.get('likes_to', 48200))
            except (TypeError, ValueError): fail(f'{b["w"]}: likes_from/likes_to must be whole numbers')
            if l0 < 0 or l1 < 0: fail(f'{b["w"]}: likes must not be negative')
            tl_ = max(at(b, 'like_at_word', s + (e - s) * .5), s + .7)
            CM = lst(b, 'comments', 0, 3)
            cm = ''
            for i, c in enumerate(CM):
                if not isinstance(c, dict) or not c.get('text'): fail(f'{b["w"]} comment {i}: needs "text"')
                nm = str(c.get('name', 'user'))[:14]
                cf, ctx = fitcut(f'{nm} {c["text"]}', 25, 560, .52, 18)
                ctx = ctx[len(nm) + 1:] if len(ctx) > len(nm) + 1 else '…'
                cm += (f'<div class="cm" id="{pid}c{i}" style="top:{530 + i * 54}px"><div class="av" style="background:{AVC[i]};width:40px;height:40px;font-size:16px">'
                       f'{esc(nm[:2].upper())}</div><div class="cx" style="font-size:{cf}px"><b>{esc(nm)}</b> {esc(ctx)}</div></div>')
            itf, itx = fitcut(b.get('image_text', ''), 36, 640, .6, 22)
            fmt = lambda v: f'{v:,}' if v < 10000 else f'{v / 1000:.1f}K'
            screen = (status('#000') +
                      f'<div class="hd">{esc(fitcut(b.get("header", "Home"), 40, 440, .6, 24)[1])}<span class="hic">＋ ♡ ✈</span></div>'
                      f'<div class="ph">{avatar(ini, 64, 24)}<div><div class="pn" style="font-size:{af}px">{esc(at_)} <span class="vf">✓</span></div>'
                      f'<div class="ps">{esc(fitcut(b.get("subtitle", ""), 22, 480, .55, 16)[1])}</div></div></div>'
                      f'<div class="pimg"><div style="font-size:110px;line-height:1">{esc(str(b.get("image_emoji", "📣"))[:4])}</div>'
                      + (f'<div class="pit" style="font-size:{itf}px">{esc(itx)}</div>' if itx else '') + '</div>'
                      f'<div class="act"><span class="hrt" id="{pid}hO">♡</span><span class="hrt" id="{pid}hF" style="color:#FF3B30;opacity:0">♥</span>'
                      f'<span class="lk"><b id="{pid}lk">{fmt(l0)}</b> {esc(str(b.get("likes_label", "likes"))[:12])}</span><span class="hic2">💬 ↗</span></div>' + cm)
            floats = ''; fj = ''
            for i, (em, x, dx) in enumerate(zip('❤😍🔥❤👏❤🔥😍❤👏', [210, 260, 190, 290, 230, 200, 280, 220, 260, 195], [-40, 50, -20, 70, 10, -60, 40, -10, 60, -30])):
                t = tl_ + .6 + i * .15
                if t > e - 1.0: break
                floats += f'<div class="fl" id="{pid}f{i}" style="left:{x}px">{"❤️" if em == "❤" else em}</div>'
                fj += (f'tl.fromTo("#{pid}f{i}",{{y:0,x:0,opacity:0,scale:.5}},{{y:-430,x:{dx},opacity:1,scale:1.15,duration:1.0,ease:"power1.out",immediateRender:false}},{t:.2f});'
                       f'tl.to("#{pid}f{i}",{{opacity:0,duration:.3}},{t + .7:.2f});\n')
            clip(pid, s, e, 2, 'pnl', f'<div class="phn" id="{ph_}"><div class="scr" style="background:#fff">{screen}</div></div>{floats}',
                 'background:radial-gradient(circle at 50% 30%,#FFFFFF,#E6E9EF 70%)')
            js += f'tl.from("#{pid} .ph, #{pid} .pimg",{{opacity:0,y:30,duration:.3,stagger:.12}},{s + .6:.2f});\n' + fj
            ld = round(max(.3, min(2.3, e - tl_ - .4)), 2)
            js += (f'tl.to("#{pid}hO",{{opacity:0,duration:.05}},{tl_:.2f});tl.fromTo("#{pid}hF",{{opacity:0,scale:.3}},{{opacity:1,scale:1,duration:.3,ease:"back.out(3)",immediateRender:false}},{tl_:.2f});'
                   f'const {pid}v={{v:{l0}}};tl.to({pid}v,{{v:{l1},duration:{ld},ease:"power2.in",onUpdate:()=>{{const v=Math.max(0,Math.round({pid}v.v));'
                   f'document.getElementById("{pid}lk").textContent=v<10000?v.toLocaleString("en-US"):(v/1000).toFixed(1)+"K"}}}},{tl_ + .1:.2f});\n')
            for i, c in enumerate(CM):
                t = at({**b, 'at_word': c.get('at_word'), 'w': f'{b["w"]} comment {i}'}, 'at_word', tl_ + .6 + i * .5)
                js += f'tl.from("#{pid}c{i}",{{x:-60,opacity:0,duration:.3,ease:"power3.out"}},{t:.2f});\n'
        else:  # profile
            af, at_ = fitcut(acc, 34, 640, .6, 22)
            tabs = lst(b, 'tabs', 0, 2) or ['Outside', 'Inside']
            if len(tabs) != 2: fail(f'{b["w"]}: "tabs" must be 2 labels')
            TI = lst(b, 'tiles', 0, 3); RW = lst(b, 'rows', 0, 4)
            tiles = ''
            for i, x in enumerate(TI):
                if not isinstance(x, dict) or not x.get('value'): fail(f'{b["w"]} tile {i}: needs "value"')
                vf, vt = fitcut(x['value'], 38, 190, .6, 20)
                tiles += (f'<div class="tile" id="{pid}t{i}" style="left:{24 + i * 226}px"><div class="tv" style="font-size:{vf}px">{esc(vt)}</div>'
                          f'<div class="tk">{esc(fitcut(x.get("label", ""), 22, 190, .58, 16)[1])}</div></div>')
            hl = b.get('highlight', '')
            hf, ht = fitcut(hl, 30, 620, .6, 20)
            rows = ''
            for i, x in enumerate(RW):
                if not isinstance(x, dict) or not x.get('label'): fail(f'{b["w"]} row {i}: needs "label"')
                amt = fitcut(x.get('amount', ''), 27, 260, .6, 18)[1]
                lf, lt = fitcut(x['label'], 27, 600 - 16 - len(amt) * 16, .55, 18)
                rows += (f'<div class="row" id="{pid}r{i}" style="top:{336 + i * 64}px"><span class="ri">{esc(str(x.get("icon", "•"))[:4])}</span>'
                         f'<span class="rl" style="font-size:{lf}px">{esc(lt)}</span><span class="ra">{esc(amt)}</span></div>')
            tot = b.get('total')
            if tot is not None and (not isinstance(tot, dict) or not tot.get('label')): fail(f'{b["w"]}: "total" needs "label" and "amount"')
            if tot:
                ta = fitcut(tot.get('amount', ''), 30, 280, .6, 20)[1]
                tf, tt = fitcut(tot['label'], 30, 600 - len(ta) * 18, .58, 20)
                rows += (f'<div class="tot" id="{pid}to"><span style="font-size:{tf}px">{esc(tt)}</span><span style="color:#FF453A">{esc(ta)}</span></div>')
            WN = b.get('warning')
            if WN is not None and (not isinstance(WN, dict) or not WN.get('title')): fail(f'{b["w"]}: "warning" needs "title"')
            wn = ''
            if WN:
                wn = (f'<div class="nb dk wn" id="{pid}wn">' + banner_html('⚠️', 'linear-gradient(140deg,#FF9F0A,#FF3B30)', WN.get('app', ''),
                                                                           WN.get('when', 'now'), WN['title'], WN.get('body', ''), 540, True) + '</div>')
            t1, t2 = (fitcut(x, 28, 320, .6, 18)[1] for x in tabs)
            screen = (status('#fff') + f'<div class="pav">{avatar(ini, 116, 42, ";border:4px solid #000")}</div>'
                      f'<div class="pn2" style="font-size:{af}px">{esc(at_)} <span class="vf">✓</span></div>'
                      f'<div class="ps2">{esc(fitcut(b.get("subtitle", ""), 24, 640, .55, 16)[1])}</div>'
                      f'<div class="tabs"><span id="{pid}tA" style="color:#fff">{esc(t1)}</span><span id="{pid}tB" style="color:#636366;left:356px">{esc(t2)}</span><div class="ul" id="{pid}ul"></div></div>'
                      f'<div id="{pid}cA">{tiles}' + (f'<div class="gl" id="{pid}gl" style="font-size:{hf}px">{esc(ht)}</div>' if hl else '') + '</div>'
                      f'<div id="{pid}cB" style="opacity:0">{rows}</div>{wn}')
            clip(pid, s, e, 2, 'pnl', f'<div class="phn" id="{ph_}" style="border-color:#2C2C2E"><div class="scr" style="background:#000">{screen}</div></div>',
                 'background:radial-gradient(circle at 50% 30%,#1C1C2A,#05050A 70%)')
            tS = max(at(b, 'switch_at_word', s + (e - s) * .55), s + .9)
            if TI: js += f'tl.from([{",".join(f"{chr(34)}#{pid}t{i}{chr(34)}" for i in range(len(TI)))}],{{scale:.4,opacity:0,duration:.3,ease:"back.out(2)",stagger:.2}},{s + .5:.2f});'
            if hl: js += (f'tl.from("#{pid}gl",{{y:40,opacity:0,duration:.3,ease:"power3.out"}},{s + .5 + .2 * len(TI) + .1:.2f});'
                          f'tl.to("#{pid}gl",{{boxShadow:"0 0 40px rgba(255,214,10,.55)",duration:.3,yoyo:true,repeat:1}},{min(s + 1.8, tS - .7):.2f});')
            js += (f'tl.to("#{pid}ul",{{x:356,duration:.3,ease:"power2.inOut"}},{tS:.2f});tl.to("#{pid}tA",{{color:"#636366",duration:.2}},{tS:.2f});'
                   f'tl.to("#{pid}tB",{{color:"#ffffff",duration:.2}},{tS:.2f});'
                   f'tl.to("#{pid}cA",{{opacity:0,x:-80,duration:.25}},{tS:.2f});tl.fromTo("#{pid}cB",{{opacity:0,x:80}},{{opacity:1,x:0,duration:.25,immediateRender:false}},{tS + .05:.2f});'
                   + ''.join(f'tl.from("#{pid}r{i}",{{x:120,opacity:0,duration:.25,ease:"power3.out"}},{tS + .1 + i * .17:.2f});' for i in range(len(RW)))
                   + (f'tl.from("#{pid}to",{{scale:.7,opacity:0,duration:.25,ease:"back.out(2)"}},{tS + .2 + .17 * len(RW):.2f});' if tot else '') + '\n')
            if WN:
                tw = at({**b, 'at_word': WN.get('at_word'), 'w': b['w'] + ' warning'}, 'at_word', max(tS + .4, e - .7))
                js += (f'tl.fromTo("#{pid}wn",{{y:-220,opacity:0}},{{y:0,opacity:1,duration:.35,ease:"back.out(1.4)",immediateRender:false}},{tw:.2f});'
                       f'tl.fromTo("#{ph_}",{{x:-12}},{{x:0,duration:.45,ease:"elastic.out(1,.3)",immediateRender:false}},{tw + .35:.2f});\n')
        if b.get('handover'): js += f'tl.from("#{pid}",{{x:1080,duration:.35,ease:"power3.out"}},{s:.2f});\n'
        else: js += f'tl.from("#{ph_}",{{y:900,duration:.5,ease:"power3.out"}},{s:.2f});\n'

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000;font-family:"Inter",sans-serif}
.cap{position:absolute;z-index:20;left:0;width:1080px;display:flex;justify-content:center;text-align:center}
.pill{max-width:980px;padding:16px 34px 18px;border-radius:40px;background:rgba(18,18,22,.78);border:2px solid rgba(255,255,255,.14);font-weight:800;font-size:62px;line-height:1.12;color:#fff;letter-spacing:-.5px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
.w{display:inline-block}
.nb{position:absolute;left:40px;width:1000px;height:156px;border-radius:38px;background:rgba(250,250,252,.96);box-shadow:0 18px 40px rgba(0,0,0,.28);display:flex;align-items:center;padding:0 30px;gap:24px}
.nb.dk{background:rgba(44,44,46,.97);color:#fff}
.ni{flex:none;width:84px;height:84px;border-radius:22px;display:flex;align-items:center;justify-content:center;font-size:48px}
.nt{flex:1;min-width:0}
.nh{display:flex;justify-content:space-between;font-size:22px;font-weight:600;color:#8E8E93;letter-spacing:1px}
.ntl{font-size:34px;font-weight:800;color:#000;margin-top:4px;white-space:nowrap;overflow:hidden}
.dk .ntl{color:#fff}
.nbd{font-size:28px;font-weight:400;color:#3A3A3C;white-space:nowrap;overflow:hidden}
.dk .nbd{color:#AEAEB2}
.card{position:absolute;left:40px;width:1000px;border-radius:34px;background:rgba(255,255,255,.97);box-shadow:0 14px 36px rgba(0,0,0,.3);display:flex;align-items:center;padding:0 34px;gap:24px}
.ci{flex:none;width:80px;height:80px;border-radius:22px;background:#F2F2F7;display:flex;align-items:center;justify-content:center;font-size:46px}
.ct{flex:1;min-width:0}.cn{font-size:36px;font-weight:800;color:#000;white-space:nowrap;overflow:hidden}
.cs{position:relative;height:36px;font-size:28px;font-weight:600}.cs span{position:absolute;left:0;top:2px;white-space:nowrap}
.sw{flex:none;width:130px;height:76px;border-radius:38px;background:#34C759;position:relative}
.kn{position:absolute;left:58px;top:4px;width:68px;height:68px;border-radius:50%;background:#fff;box-shadow:0 3px 8px rgba(0,0,0,.3)}
.stk{display:block;padding:30px 40px}
.sl{font-size:24px;font-weight:700;color:#8E8E93;letter-spacing:2px;white-space:nowrap}
.sp{font-size:64px;font-weight:800;color:#000;letter-spacing:-1px;white-space:nowrap;max-width:560px;overflow:hidden}
.sc{display:inline-block;font-size:28px;font-weight:700;color:#fff;border-radius:12px;padding:4px 14px;white-space:nowrap}
.pnl{position:absolute;left:0;top:0;width:1080px;height:900px;overflow:hidden}
.phn{position:absolute;left:170px;top:40px;width:740px;height:720px;border-radius:72px;border:14px solid #111;overflow:hidden;box-shadow:0 30px 70px rgba(0,0,0,.35)}
.scr{position:absolute;inset:0;overflow:hidden}
.isl{position:absolute;left:266px;top:14px;width:180px;height:46px;border-radius:23px;background:#000}
.stt{position:absolute;left:52px;top:18px;font-size:28px;font-weight:700}
.bat{position:absolute;right:50px;top:24px;width:46px;height:24px;border:3px solid;border-radius:7px;padding:2px}.bat div{width:75%;height:100%;border-radius:3px}
.hd{position:absolute;left:32px;right:32px;top:74px;font-size:40px;font-weight:800;color:#000;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #E5E5EA;padding-bottom:12px;white-space:nowrap}
.hic{font-size:34px;font-weight:400;letter-spacing:10px}
.ph{position:absolute;left:32px;top:148px;display:flex;align-items:center;gap:18px}
.av{border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:800;flex:none}
.pn{font-size:28px;font-weight:700;color:#000;white-space:nowrap}.ps{font-size:22px;color:#8E8E93;white-space:nowrap}
.vf{display:inline-flex;width:28px;height:28px;border-radius:50%;background:#0A84FF;color:#fff;font-size:18px;align-items:center;justify-content:center;vertical-align:2px}
.pimg{position:absolute;left:0;top:226px;width:712px;height:236px;background:linear-gradient(130deg,#FFB340,#FF375F 55%,#5E5CE6);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px}
.pit{font-size:36px;font-weight:800;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.25);white-space:nowrap}
.act{position:absolute;left:32px;right:32px;top:470px;height:52px}
.hrt{position:absolute;left:0;top:-6px;font-size:50px;line-height:1;color:#000}
.lk{position:absolute;left:70px;top:8px;font-size:28px;color:#000}
.hic2{position:absolute;right:0;top:6px;font-size:30px}
.cm{position:absolute;left:32px;right:32px;height:48px;display:flex;align-items:center;gap:14px}
.cx{font-size:25px;color:#1C1C1E;white-space:nowrap;overflow:hidden}
.fl{position:absolute;top:500px;font-size:64px;opacity:0}
.yw{position:absolute;left:190px;width:700px;height:300px;border-radius:44px;background:rgba(20,20,24,.62);border:2px solid rgba(255,255,255,.18);text-align:center;color:#fff}
.yl{margin-top:30px;height:42px;font-size:34px;font-weight:600;letter-spacing:.5px;color:#E5E5EA;white-space:nowrap}
.yb{position:relative;height:200px;overflow:hidden}
.yr{position:absolute;left:0;width:100%;top:6px;font-size:168px;font-weight:300;letter-spacing:-4px;line-height:1.1;white-space:nowrap}
.srb{position:absolute;left:40px;width:1000px;height:400px}
.sbar{position:absolute;left:0;top:0;width:1000px;height:110px;border-radius:55px;background:#fff;box-shadow:0 14px 34px rgba(0,0,0,.3);display:flex;align-items:center;padding:0 40px;font-size:40px;font-weight:600;color:#000;white-space:nowrap;overflow:hidden}
.sg{margin-right:22px;font-size:38px}.crt{color:#0A84FF;font-weight:400;margin-left:2px}
.sug{position:absolute;left:30px;top:138px;width:940px;height:110px;border-radius:30px;background:rgba(255,255,255,.94);font-size:32px;font-weight:600;color:#3A3A3C;display:flex;align-items:center;padding:0 34px;box-shadow:0 10px 26px rgba(0,0,0,.22);white-space:nowrap;overflow:hidden}
.msg{position:absolute;height:80px;display:flex;align-items:flex-end;gap:14px}
.bub{height:80px;border-radius:40px;padding:0 32px;display:flex;align-items:center;font-size:36px;font-weight:600;white-space:nowrap;box-shadow:0 8px 22px rgba(0,0,0,.25)}
.dt{display:inline-block;font-size:26px;margin:0 3px;opacity:.4}
.pav{position:absolute;left:298px;top:74px}
.pn2{position:absolute;left:0;width:712px;top:200px;text-align:center;font-size:34px;font-weight:800;color:#fff;white-space:nowrap}
.ps2{position:absolute;left:0;width:712px;top:246px;text-align:center;font-size:24px;color:#8E8E93;white-space:nowrap}
.tabs{position:absolute;left:0;top:284px;width:712px;height:40px;border-bottom:1px solid #2C2C2E;font-size:28px;font-weight:700}
.tabs span{position:absolute;top:0;width:356px;text-align:center;white-space:nowrap}
.ul{position:absolute;left:78px;bottom:-2px;width:200px;height:4px;border-radius:2px;background:#fff}
.tile{position:absolute;top:350px;width:212px;height:150px;border-radius:28px;background:#1C1C1E;text-align:center;padding-top:30px;overflow:hidden}
.tv{font-size:38px;font-weight:800;color:#fff;white-space:nowrap}.tk{margin-top:12px;font-size:22px;color:#8E8E93;font-weight:600;white-space:nowrap}
.gl{position:absolute;left:24px;top:524px;width:664px;height:120px;border-radius:28px;background:linear-gradient(130deg,#3A2E05,#1C1C1E);border:2px solid #FFD60A;color:#FFD60A;font-size:30px;font-weight:700;display:flex;align-items:center;justify-content:center;white-space:nowrap;overflow:hidden}
.row{position:absolute;left:24px;width:664px;height:56px;display:flex;align-items:center;gap:16px;font-size:27px;color:#fff;border-bottom:1px solid #1C1C1E;white-space:nowrap}
.ri{width:46px;font-size:30px;flex:none}.rl{flex:1;font-weight:600;overflow:hidden}.ra{color:#FF453A;font-weight:700;flex:none}
.tot{position:absolute;left:24px;top:600px;width:664px;height:70px;border-radius:22px;background:#2A0E0E;display:flex;justify-content:space-between;align-items:center;padding:0 26px;font-size:30px;font-weight:800;color:#fff;white-space:nowrap;gap:16px}
.wn{opacity:0;left:16px;top:14px;width:680px;height:130px;border-radius:32px;padding:0 22px;gap:18px}
.wn .ni{width:70px;height:70px;font-size:38px}.wn .nh{font-size:19px}'''

    order = [x for t in (2, 3, 4, 5, 9) for x in parts[t]]   # captions last in the DOM so nothing covers them
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clipf)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{chr(10).join(order)}
</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}{caps_js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(B)} blocks, splits {[(s, round(e, 2)) for s, e in SPLITS]}')


if __name__ == '__main__':
    main()
