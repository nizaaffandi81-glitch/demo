#!/usr/bin/env python3
"""Style 104: cinematic line-art on glass. Talking head with thin white/gold line drawings that draw themselves
(clip-path reveals), frosted-glass cards (a slim strip at the top, a band in the lower zone, two side pillars),
and optional split stretches where the speaker drops below a dark panel carrying a large line drawing.
Film grain + vignette over the A-roll. Captions: serif italic, one gold keyword per phrase.

Usage (from the project root):
  python3 scripts/make_104.py --words assets/words.json --content content/104.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e104.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "*_at_word") are 0-based indexes into words.json "words".
{
  "accent": "#e8c987",                  # the gold of the style (lines, keywords, glass edges)
  "keywords": ["tutup", "kos"],         # caption words drawn in the accent colour (case/punctuation ignored;
                                        # one per phrase, earlier in this list wins)
  "scenes": [ {"type": "title", "from_word": 0, "to_word": 11, ...}, ... ]
}
Every scene: type (required), from_word, to_word (required). It is shown from the start of from_word until
the start of word to_word+1 (or the end of the clip), at least 1.2 s. Each type sits in a slot:
  top = "title";  bottom = "icons", "versus", "big_word";  sides = "pillars";  whole frame = "split".
Scenes in the same slot must not overlap; a "split" must not overlap any other scene. Scenes in different
slots (e.g. a title on top and a band at the bottom) may run at the same time.

Scene types:
  title     glass strip at the top: small caps line + one-line serif headline + a drawn gold rule.
            "small": "realiti hari ini", "text": "Ramai yang tumbang", "highlight": "tumbang" (word of text
            shown in gold italic), "big": true (taller strip, huge italic text, for a short question).
  icons     lower glass band: drawing | small label + up to 2 words that appear | drawing.
            "label": "banyak syarikat", "left_icon": "shop", "right_icon": "tower",
            "lines": [{"text": "tutup", "at_word": 8}, {"text": "goyang", "at_word": 10, "gold": true}]
            The left drawing acts on the first line's word, the right one on the last line's word
            (shop: shutter rolls down, bucket: coins leak, others: shake).
  versus    lower glass band split in two: drawing + label + value on each side; the right value pops later.
            "left_label": "luaran", "left_value": "gah", "right_label": "dalaman", "right_value": "?",
            "left_at_word": 57, "right_at_word": 59, "left_icon": "facade", "right_icon": "facade_cracked".
  big_word  lower glass band: drawing + small label + one big italic word.
            "icon": "bucket", "label": "punca utama", "word": "Kos", "at_word": 66.
  pillars   two glass pillars on the side edges, a tower growing floor by floor in each.
            "left_label": "tumbuh", "right_label": "naik".
  split     speaker drops below a dark panel with a big drawing ("drawing": "tower" | "tree").
            "label": "pada satu ketika", "light_at_word": 27 (windows/fruits light up, rays),
            "lines": [{"text": "Power.", "at_word": 30}, {"text": "Hebat.", "at_word": 31, "gold": true}],
            optional second half: "then_at_word": 32, "then_label": "2-3 tahun kemudian",
            "steps": ["tahun 1", "tahun 2", "tahun 3"] (2-4), "steps_at_word": 35,
            "ending": "Tutup.", "ending_at_word": 45 (lights go out, drawing dims and is struck through).
Icons: shop, tower, facade, facade_cracked, bucket, tree, durian.
Text rules: every text shrinks to fit its box down to a minimum size and is then cut with "…";
"lines" keep at most 2 entries, "steps" at most 4.
"""
import argparse, html, json, math, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
SEAM = 860
WH = '#f6f1e7'
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
SLOT = dict(title='top', icons='bottom', versus='bottom', big_word='bottom', pillars='sides', split='split')
ICONS = ('shop', 'tower', 'facade', 'facade_cracked', 'bucket', 'tree', 'durian')


def fail(msg):
    sys.exit('content error: ' + msg)


def esc(s):
    return html.escape(str(s))


def fit(text, max_px, width, em, min_px):
    """(font size, text) so that one line of `text` fits `width`; below min_px the text is cut with '…'."""
    text = str(text)
    fs = int(width / (max(len(text), 1) * em))
    if fs >= min_px: return min(max_px, fs), text
    n = max(1, int(width / (min_px * em)))
    return min_px, text if len(text) <= n else text[:n - 1].rstrip() + '…'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e104.html'))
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

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower().replace('–', '-'))

    G = CT.get('accent', '#e8c987')
    if not isinstance(G, str) or not HEX.match(G): fail(f'accent: colour must look like "#e8c987", got {G!r}')
    GR = ','.join(str(int(G[i:i + 2], 16)) for i in (1, 3, 5))
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kws = [norm(k) for k in kws]

    # ---- scenes: validate, timing, slots
    SC = CT.get('scenes', [])
    if not isinstance(SC, list): fail('"scenes" must be a list')
    for n, p in enumerate(SC):
        w = f'scene {n}'
        if not isinstance(p, dict) or p.get('type') not in SLOT: fail(f'{w}: "type" must be one of {", ".join(SLOT)}')
        f, t = widx(p.get('from_word'), w + ' from_word'), widx(p.get('to_word'), w + ' to_word')
        if t < f: fail(f'{w}: to_word must be >= from_word')
        p['s'] = wt(f); p['e'] = wt(t + 1) if t + 1 < N else DUR
        if p['e'] - p['s'] < 1.2: fail(f'{w}: lasts only {p["e"] - p["s"]:.1f}s; cover more words (min 1.2s)')
        p['slot'] = SLOT[p['type']]; p['n'] = n
    for i, p in enumerate(SC):
        for q in SC[:i]:
            if p['s'] < q['e'] and q['s'] < p['e'] and (p['slot'] == q['slot'] or 'split' in (p['slot'], q['slot'])):
                fail(f'scene {i}: overlaps scene {q["n"]} ({q["type"]}); ' +
                     ('a split cannot share time with any scene' if 'split' in (p['slot'], q['slot']) else 'same slot'))
    SPLITS = sorted((p['s'], p['e']) for p in SC if p['type'] == 'split')

    def is_split(t): return any(s <= t < e for s, e in SPLITS)

    def at(p, key, where, default):
        v = p.get(key)
        if v is None: return round(default, 2)
        i = widx(v, f'{where} {key}')
        if not p['from_word'] <= i <= p['to_word']: fail(f'{where}: {key} {i} must be between from_word and to_word')
        return wt(i)

    # ---- words -> phrases
    ws = []
    for w in RAW:
        t = re.sub(r'[.,?!…]+$', '', w['w']).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + '–' + t[1:], end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', w['w']))))
    BREAKS = sorted({x for s in SPLITS for x in s})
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
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .35) if pi + 1 < len(ph) else DUR
        top = 700 if is_split(s) else 1610
        txt = ' '.join(w['w'] for w in p)
        fs = max(46, min(80, int((940 - 16 * len(p)) / (len(txt) * .44))))
        lw = [norm(w['w']) for w in p]
        hk = next((k for k in kws if k in lw), None)
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="9" '
                 f'style="top:{top}px"><div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{opacity:0,y:16,duration:.22,ease:"power2.out"}},{s:.2f});\n'
        if hk:
            k = lw.index(hk)
            js += f'tl.to("#w{pi}_{k}",{{color:"{G}",duration:.12}},{p[k]["start"]:.2f});\n'

    # ---- A-roll: slow camera drift per full-frame stretch (cut again at scene starts), split layout switch
    js += 'tl.set("#a-roll",{transformOrigin:"50% 32%",scale:1,top:0,height:1920,objectPosition:"50% 50%"},0);\n'
    edges = sorted({0, DUR} | set(BREAKS))
    segs = []
    for a0, b0 in zip(edges, edges[1:]):
        if is_split(a0): continue
        cuts = [a0] + sorted({p['s'] for p in SC if a0 + 2 <= p['s'] <= b0 - 2}) + [b0]
        segs += list(zip(cuts, cuts[1:]))
    for k, (a0, b0) in enumerate(segs):
        z0, z1 = (1.0, 1.06) if k % 2 == 0 else (1.07, 1.02)
        js += f'tl.set("#a-roll",{{scale:{z0}}},{a0});tl.to("#a-roll",{{scale:{z1},duration:{b0 - a0:.2f},ease:"sine.inOut"}},{a0});\n'
    for s, e in SPLITS:
        js += (f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 30%",scale:1}},{s});'
               f'tl.to("#a-roll",{{scale:1.04,duration:{e - s:.2f},ease:"sine.inOut"}},{s});\n')
        if e < DUR: js += f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});\n'

    S = f'fill="none" stroke="{WH}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
    SG = f'fill="none" stroke="{G}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
    TREE = (f'<path {S} d="M30 285 H230 M118 285 C120 240 118 205 112 172 M142 285 C140 240 142 205 148 172 M126 215 L96 182 M136 204 L170 174"/>'
            f'<path {S} d="M62 176 C22 172 20 112 60 106 C54 60 104 36 130 62 C156 32 212 56 202 102 C246 108 244 172 200 176 Z"/>')
    FRUIT = [(70, 140), (96, 118), (122, 92), (152, 86), (178, 110), (202, 136), (86, 158), (160, 146), (132, 124), (190, 158)]

    def icon(name, uid):
        """-> (width, height, svg, extra html beside the svg, reveal clip-path start, action js at time t)"""
        if name == 'shop':
            svg = (f'<svg width="300" height="300" viewBox="0 0 300 300"><path {S} d="M20 290 H280 M40 290 V120 M260 290 V120"/>'
                   f'<path {SG} d="M25 120 H275 L255 70 H45 Z M45 70 L70 120 M95 70 L110 120 M150 70 V120 M205 70 L190 120 M255 70 L230 120"/>'
                   f'<path {S} d="M70 290 V150 H230 V290"/><path {S} stroke-width="2" d="M110 40 H190 V62 H110 Z"/></svg>')
            return 300, 300, svg, f'<div class="shut" id="{uid}x"></div>', 'inset(0 100% 0 0)', \
                lambda t: f'tl.to("#{uid}x",{{height:166,duration:.55,ease:"power2.inOut"}},{t});'
        if name == 'bucket':
            svg = (f'<svg width="260" height="290" viewBox="0 0 260 290"><path {S} d="M40 70 L65 260 H195 L220 70 Z"/><path {S} d="M40 70 Q130 0 220 70"/>'
                   f'<path {SG} stroke-width="2" d="M48 90 H212"/><circle cx="130" cy="262" r="5" fill="{G}"/></svg>')
            coins = ''.join(f'<div class="coin" id="{uid}c{i}"></div>' for i in range(5))
            return 260, 290, svg, f'<div style="position:absolute;left:118px;top:262px">{coins}</div>', 'inset(0 0 100% 0)', \
                lambda t: ''.join(f'tl.set("#{uid}c{i}",{{opacity:0,y:0}},0);tl.to("#{uid}c{i}",{{keyframes:[{{opacity:1,y:4,duration:.08}},'
                                  f'{{y:80,opacity:0,duration:.55,ease:"power2.in"}}]}},{t + i * .22:.2f});' for i in range(5))
        shake = lambda t: f'tl.to("#{uid}",{{rotation:4,duration:.16,ease:"sine.inOut",yoyo:true,repeat:5}},{t});'
        if name == 'tower':
            svg = (f'<svg width="200" height="300" viewBox="0 0 200 300"><path {S} d="M40 295 V60 L100 20 L160 60 V295 M20 295 H180"/>'
                   + ''.join(f'<path {S} stroke-width="2" d="M58 {y} H142"/>' for y in range(90, 290, 28)) + f'<path {SG} d="M100 20 V2"/></svg>')
            return 200, 300, svg, '', 'inset(100% 0 0 0)', shake
        if name in ('facade', 'facade_cracked'):
            c = ''.join(f'<path {S} d="M{x} 120 V250"/>' for x in (50, 90, 130, 170, 210))
            k = (f'<path {SG} stroke-width="2.5" d="M120 60 L108 95 L126 128 L104 170 L118 205 M150 135 L170 160 L160 190 M70 150 L88 175"/>'
                 if name == 'facade_cracked' else '')
            svg = (f'<svg width="260" height="270" viewBox="0 0 260 270"><path {S} d="M20 110 L130 40 L240 110 Z M30 120 H230 M20 255 H240 M10 265 H250"/>{c}'
                   f'<path {SG} stroke-width="2" d="M130 60 V95"/>{k}</svg>')
            return 260, 270, svg, '', 'inset(0 0 100% 0)', shake
        if name == 'tree':
            fr = ''.join(f'<circle cx="{x}" cy="{y}" r="6" fill="{G}"/>' for x, y in FRUIT[::2])
            return 260, 290, f'<svg width="260" height="290" viewBox="0 0 260 290">{TREE}{fr}</svg>', '', 'inset(100% 0 0 0)', shake
        # durian: spiky oval + gold stem
        sp = ' '.join(f'M{130 + 80 * math.cos(r):.0f} {170 + 95 * math.sin(r):.0f} L{130 + 98 * math.cos(r + .09):.0f} {170 + 113 * math.sin(r + .09):.0f} '
                      f'L{130 + 80 * math.cos(r + .18):.0f} {170 + 95 * math.sin(r + .18):.0f}' for r in [i * math.pi / 9 for i in range(18)])
        svg = (f'<svg width="260" height="290" viewBox="0 0 260 290"><ellipse cx="130" cy="170" rx="80" ry="95" {S}/><path {S} stroke-width="2" d="{sp}"/>'
               f'<path {SG} stroke-width="2" d="M100 140 l12 -14 l12 14 M140 120 l12 -14 l12 14 M118 190 l12 -14 l12 14 M150 170 l12 -14 l12 14"/>'
               f'<path {SG} d="M130 75 V45 Q136 30 152 32"/></svg>')
        return 260, 290, svg, '', 'inset(0 100% 0 0)', shake

    def get_icon(p, key, where, default):
        v = p.get(key, default)
        if v not in ICONS: fail(f'{where}: "{key}" must be one of {", ".join(ICONS)}')
        return v

    el = ''

    def clip(cid, s, e, cls, body, track=3, style=''):
        nonlocal el
        el += f'<div class="clip {cls}" id="{cid}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="{track}" style="{style}">{body}</div>\n'

    def enter_exit(cid, s, e, dy=30):
        j = f'tl.from("#{cid}",{{opacity:0,y:{dy},duration:.5,ease:"power3.out"}},{s});\n'
        if e < DUR - .05: j += f'tl.to("#{cid}",{{opacity:0,y:{-dy // 2},duration:.35,ease:"power2.in"}},{e - .35:.2f});\n'
        return j

    def draw(sel, t, d=1.0, frm='inset(0 100% 0 0)', ease='power2.inOut'):
        return f'tl.set("{sel}",{{clipPath:"{frm}"}},0);tl.to("{sel}",{{clipPath:"inset(0% 0% 0% 0%)",duration:{d},ease:"{ease}"}},{t:.2f});\n'

    def place(name, uid, x, y, bw, bh, t_draw):
        """Icon centred (bottom-aligned) in a bw x bh box at x,y. -> (html, js, action)"""
        w, h, svg, extra, frm, act = icon(name, uid)
        sc = min(1, bw / w, bh / h)
        hx = (f'<div class="ib" style="left:{x + (bw - w * sc) / 2:.0f}px;top:{y + bh - h * sc:.0f}px;width:{w}px;height:{h}px;'
              f'transform:scale({sc:.3f});transform-origin:0 0"><div class="dr" id="{uid}" style="transform-origin:50% 100%">{svg}</div>{extra}</div>')
        return hx, draw(f'#{uid}', t_draw, .9, frm), act

    def lines_of(p, where, width, max_px, min_px):
        L = p.get('lines', [])
        if not isinstance(L, list): fail(f'{where}: "lines" must be a list of {{"text", "at_word"}}')
        out = []
        for i, ln in enumerate(L[:2]):
            if not isinstance(ln, dict) or not ln.get('text'): fail(f'{where} line {i}: needs "text"')
            t = at({**p, 'at_word': ln.get('at_word')}, 'at_word', f'{where} line {i}', p['s'] + .6 + i * .7)
            fs, txt = fit(ln['text'], max_px, width, .58, min_px)
            out.append((fs, txt, bool(ln.get('gold')), t))
        return out

    for p in SC:
        n, s, e = p['n'], p['s'], p['e']
        cid, w = f's{n}', f'scene {n} ({p["type"]})'
        ty = p['type']
        if ty == 'title':
            big = bool(p.get('big'))
            small = fit(p.get('small', ''), 38, 900, .78, 24)
            text = str(p.get('text', ''))
            if not text: fail(f'{w}: needs "text"')
            fs, text = fit(text, 150 if big else 86, 900, .52, 48)
            hl = str(p.get('highlight', '')).strip()
            hx = esc(text)
            if hl:
                m = re.search(re.escape(esc(hl)), hx, re.I)
                if m: hx = hx[:m.start()] + f'<i style="color:{G}">{m.group(0)}</i>' + hx[m.end():]
            if big: hx = f'<i>{hx}</i>'
            ht = 70 if big else 78
            clip(cid, s, e, 'strip glass' + (' tall' if big else ''),
                 f'<div class="sc" style="font-size:{small[0]}px">{esc(small[1])}</div>'
                 f'<div class="hd" style="font-size:{fs}px;top:{ht + ((150 if big else 86) - fs) // 2}px">{hx}</div>'
                 f'<div class="rule" id="{cid}r" style="top:{270 if big else 200}px"></div>', 4)
            js += enter_exit(cid, s, e, -30) + draw(f'#{cid}r', s + .4, 1.0)
            if big: js += f'tl.from("#{cid} .hd",{{opacity:0,scale:1.12,duration:.6,ease:"power3.out"}},{s + .05:.2f});\n'
        elif ty == 'icons':
            L = lines_of(p, w, 340, 84, 40)
            hl_, jl, al = place(get_icon(p, 'left_icon', w, 'shop'), cid + 'L', 30, 30, 300, 300, s + .2)
            hr_, jr, ar = place(get_icon(p, 'right_icon', w, 'tower'), cid + 'R', 670, 30, 300, 300, s + .5)
            lab = fit(p.get('label', ''), 38, 340, .78, 22)
            mid = '<br>'.join(f'<span id="{cid}l{i}" style="font-size:{fs}px;{"color:" + G if gold else ""}">{esc(t)}</span>' for i, (fs, t, gold, _) in enumerate(L))
            clip(cid, s, e, 'band glass', f'{hl_}<div class="mid"><div class="sc" style="font-size:{lab[0]}px">{esc(lab[1])}</div>'
                                          f'<div class="hd2">{mid}</div></div>{hr_}')
            js += enter_exit(cid, s, e) + jl + jr
            js += ''.join(f'tl.from("#{cid}l{i}",{{opacity:0,duration:.3}},{t});' for i, (_, _, _, t) in enumerate(L))
            if L: js += al(L[0][3]) + ar(L[-1][3]) + '\n'
        elif ty == 'versus':
            for k in ('left_value', 'right_value'):
                if not p.get(k): fail(f'{w}: needs "{k}"')
            tL = at(p, 'left_at_word', w, s + .9)
            tR = max(tL + .3, at(p, 'right_at_word', w, s + (e - s) * .6))
            body = ''
            for i, side in enumerate(('left', 'right')):
                ic, jd, _ = place(get_icon(p, side + '_icon', w, 'facade' if i == 0 else 'facade_cracked'), f'{cid}f{i}', 15, 40, 270, 280, s + .3 + i * .8)
                lab = fit(p.get(side + '_label', ''), 38, 190, .78, 20)
                fs, val = fit(p[side + '_value'], 84, 190, .58, 36)
                body += (f'<div class="half" style="left:{i * 500}px">{ic}<div class="sc" style="left:290px;top:90px;width:200px;text-align:left;font-size:{lab[0]}px">{esc(lab[1])}</div>'
                         f'<div class="hd2" id="{cid}g{i}" style="left:290px;top:{130 + (84 - fs) // 2}px;width:200px;text-align:left;font-size:{fs}px;{"color:" + G if i == 0 else ""}">{esc(val)}</div></div>')
                js += jd
                if i == 0: body += '<div class="sep"></div>'
            clip(cid, s, e, 'band glass', body)
            js += enter_exit(cid, s, e)
            js += f'tl.from("#{cid}g0",{{opacity:0,y:20,duration:.4}},{tL});tl.from("#{cid}g1",{{opacity:0,scale:1.6,duration:.4,ease:"power3.out"}},{tR});\n'
        elif ty == 'big_word':
            if not p.get('word'): fail(f'{w}: needs "word"')
            ic, jd, act = place(get_icon(p, 'icon', w, 'bucket'), cid + 'i', 50, 15, 300, 300, s + .2)
            lab = fit(p.get('label', ''), 38, 560, .78, 22)
            fs, word = fit(p['word'], 190, 580, .56, 60)
            t = at(p, 'at_word', w, s + .6)
            clip(cid, s, e, 'band glass', f'{ic}<div class="sc" style="left:380px;top:70px;width:580px;text-align:left;font-size:{lab[0]}px">{esc(lab[1])}</div>'
                                          f'<div class="hd2" id="{cid}k" style="left:380px;top:{100 + (190 - fs) // 2}px;width:600px;text-align:left;font-size:{fs}px;color:{G}"><i>{esc(word)}</i></div>')
            js += enter_exit(cid, s, e) + jd + act(round(s + .5, 2)) + f'\ntl.from("#{cid}k",{{opacity:0,x:-30,duration:.5,ease:"power3.out"}},{t});\n'
        elif ty == 'pillars':
            for i, (x, h) in enumerate([(40, 520), (860, 440)]):
                pid = f'{cid}p{i}'
                lab = fit(p.get(('left' if i == 0 else 'right') + '_label', ''), 30, 160, .72, 16)
                fl = (h - 34) // 10
                svg = (f'<svg width="150" height="{h}" viewBox="0 0 150 {h}"><path {S} d="M25 {h - 4} V30 H125 V{h - 4} M10 {h - 4} H140"/>'
                       + ''.join(f'<path {S} stroke-width="1.6" d="M25 {y} H125"/>' for y in range(30 + fl, h - 4, fl))
                       + ''.join(f'<path {S} stroke-width="1.6" d="M{x2} 30 V{h - 4}"/>' for x2 in (58, 92)) + f'<path {SG} d="M75 30 V6"/></svg>')
                clip(pid, s, e, 'pillar glass', f'<div class="sc" style="font-size:{lab[0]}px;letter-spacing:4px;top:18px">{esc(lab[1])}</div>'
                                                f'<div class="dr" id="{pid}d" style="left:15px;top:{560 - h}px">{svg}</div>', 3, f'left:{x}px;top:580px')
                js += enter_exit(pid, s, e, 0) + f'tl.from("#{pid}",{{x:{-60 if i == 0 else 60},duration:.6,ease:"power3.out"}},{s});\n'
                js += draw(f'#{pid}d', s + .1 + i * .4, min(1.6, max(.6, e - s - 1)), 'inset(100% 0 0 0)', 'steps(10)')
        else:   # split
            dw = p.get('drawing', 'tower')
            if dw not in ('tower', 'tree'): fail(f'{w}: "drawing" must be tower or tree')
            if dw == 'tower':
                win = ''.join(f'<rect class="win" x="{x}" y="{y}" width="22" height="30" fill="{G}" opacity="0"/>' for y in range(150, 560, 52) for x in (122, 170, 218))
                big = (f'<svg width="380" height="640" viewBox="0 0 380 640"><path {S} stroke-width="3.5" d="M100 630 V110 L190 40 L280 110 V630 M30 630 H350"/>'
                       + ''.join(f'<path {S} stroke-width="1.6" d="M100 {y} H280"/>' for y in range(140, 630, 52))
                       + f'<path {SG} d="M190 40 V4 M175 630 V580 H205 V630"/>{win}</svg>')
            else:
                win = ''.join(f'<circle class="win" cx="{x}" cy="{y}" r="6" fill="{G}" opacity="0"/>' for x, y in FRUIT)
                big = f'<svg width="380" height="640" viewBox="0 0 380 640"><g transform="translate(0,218) scale(1.45)">{TREE}{win}</g></svg>'
            L = lines_of(p, w, 480, 120, 50)
            tA = round(s + .4, 2)
            tLight = at(p, 'light_at_word', w, s + .8)
            then = p.get('then_at_word') is not None or bool(p.get('steps')) or bool(p.get('ending'))
            tB = at(p, 'then_at_word', w, s + (e - s) * .5) if then else e
            lab = fit(p.get('label', ''), 40, 440, .75, 24)
            pan = (f'<div class="sc" style="left:60px;top:50px;text-align:left;width:auto;font-size:{lab[0]}px">{esc(lab[1])}</div>'
                   f'<div id="{cid}ry" style="position:absolute;left:300px;top:360px;width:0;height:0">'
                   + ''.join(f'<div class="ray" style="transform:rotate({r}deg)"></div>' for r in range(-80, 81, 20)) + '</div>'
                   f'<div class="dr" id="{cid}t" style="left:110px;top:40px"><div id="{cid}w">{big}</div></div>'
                   f'<div id="{cid}A" class="col"><div class="hd3">'
                   + '<br>'.join(f'<span id="{cid}a{i}" style="font-size:{fs}px">{f"<i style=color:{G}>{esc(t)}</i>" if gold else esc(t)}</span>' for i, (fs, t, gold, _) in enumerate(L))
                   + '</div></div>')
            jj = draw(f'#{cid}t', s + .2, 1.5, 'inset(100% 0 0 0)', 'steps(12)')
            jj += (f'tl.to("#{cid}t .win",{{opacity:.9,duration:.25,stagger:.03}},{tLight});'
                   f'tl.set("#{cid}ry",{{opacity:0,scale:.4}},0);tl.to("#{cid}ry",{{opacity:1,scale:1,duration:.6,ease:"power2.out"}},{tLight});'
                   f'tl.to("#{cid}ry",{{rotation:12,duration:1.8,ease:"none"}},{tLight});'
                   f'tl.from("#{cid}A",{{opacity:0,x:40,duration:.5,ease:"power3.out"}},{tA});'
                   + ''.join(f'tl.from("#{cid}a{i}",{{opacity:0,y:20,duration:.35}},{t});' for i, (_, _, _, t) in enumerate(L)) + '\n')
            if then:
                steps = p.get('steps', [])
                if not isinstance(steps, list) or len(steps) == 1 or len(steps) > 4: fail(f'{w}: "steps" must be a list of 2-4 short labels')
                end = str(p.get('ending', ''))
                tE = at(p, 'ending_at_word', w, e - .7) if end else e - .3
                tS = at(p, 'steps_at_word', w, tB + .3)
                if tS < tB: fail(f'{w}: steps_at_word must not come before then_at_word')
                tE = max(tE, tS + .6)
                tl_lab = fit(p.get('then_label', ''), 40, 500, .75, 22)
                sb = f'<div class="sc2" style="font-size:{tl_lab[0]}px">{esc(tl_lab[1])}</div>'
                if steps:
                    k = len(steps); xs = [round(400 * i / (k - 1)) for i in range(k)]; lw = min(160, 400 // (k - 1) - 16)
                    sb += f'<div class="tlx"><div class="tlb"></div><div class="tlf" id="{cid}f"></div>'
                    for i, (x, st) in enumerate(zip(xs, steps)):
                        fs, st = fit(st, 34, lw, .62, 18)
                        sb += (f'<div class="tln" id="{cid}n{i}" style="left:{x}px"></div>'
                               f'<div class="tlt" style="left:{x - lw // 2}px;width:{lw}px;font-size:{fs}px">{esc(st)}</div>')
                    sb += '</div>'
                    fd = round(max(.4, tE - .24 - tS), 2)
                    jj += f'tl.set("#{cid}f",{{width:0}},0);tl.to("#{cid}f",{{width:400,duration:{fd},ease:"none"}},{tS});'
                    jj += ''.join(f'tl.to("#{cid}n{i}",{{backgroundColor:"{G}",duration:.15}},{tS + fd * i / (k - 1):.2f});' for i in range(k))
                if end:
                    fs, end = fit(end, 120, 480, .6, 50)
                    sb += f'<div class="hd3" id="{cid}h" style="top:330px;font-size:{fs}px"><i>{esc(end)}</i></div>'
                    jj += (f'tl.set("#{cid}h",{{opacity:0}},0);tl.fromTo("#{cid}h",{{opacity:0,scale:1.15}},{{opacity:1,scale:1,duration:.5,ease:"power3.out",immediateRender:false}},{tE});'
                           f'tl.to("#{cid}w",{{opacity:.35,duration:.6}},{tE});'
                           f'tl.set("#{cid}x",{{opacity:0,scaleX:0}},0);tl.to("#{cid}x",{{opacity:1,scaleX:1,duration:.45,ease:"power3.out"}},{tE + .06:.2f});')
                    pan += f'<div id="{cid}x" style="position:absolute;left:150px;top:350px;width:300px;height:3px;background:{G};transform:rotate(-58deg);transform-origin:50% 50%"></div>'
                pan += f'<div id="{cid}B" class="col">{sb}</div>'
                jj += (f'tl.to("#{cid}ry",{{opacity:0,duration:.4}},{tB - .04:.2f});tl.to("#{cid}A",{{opacity:0,x:-30,duration:.3}},{tB - .04:.2f});'
                       f'tl.set("#{cid}B",{{opacity:0}},0);tl.to("#{cid}B",{{opacity:1,duration:.4}},{tB + .06:.2f});'
                       f'tl.to("#{cid}t .win",{{opacity:0,duration:.2,stagger:{{each:.05,from:"end"}}}},{tS + .06:.2f});\n')
            clip(cid, s, e, 'panel', pan, 2)
            js += f'tl.from("#{cid}",{{yPercent:-100,duration:.55,ease:"power3.out"}},{s});\n'
            if e < DUR: js += f'tl.to("#{cid}",{{yPercent:-100,duration:.4,ease:"power2.in"}},{e - .4:.2f});\n'
            js += jj

    # ---- grain + vignette (whole video, below the glass)
    grain = ('<svg width="1300" height="2200"><filter id="gn"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" stitchTiles="stitch"/>'
             '<feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 0"/></filter><rect width="1300" height="2200" filter="url(#gn)"/></svg>')
    el = (f'<div class="clip" id="vig" data-start="0" data-duration="{DUR}" data-track-index="1"></div>\n'
          f'<div class="clip" id="grain" data-start="0" data-duration="{DUR}" data-track-index="8">{grain}</div>\n') + el
    js += f'tl.to("#grain",{{x:-90,y:-70,duration:{DUR},ease:"steps({int(DUR * 8)})"}},0);\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#vig{{position:absolute;inset:0;background:radial-gradient(ellipse 85% 60% at 50% 42%,rgba(0,0,0,0) 55%,rgba(0,0,0,.45) 100%),linear-gradient(180deg,rgba(0,0,0,.35) 0,rgba(0,0,0,0) 18%,rgba(0,0,0,0) 72%,rgba(0,0,0,.62) 100%)}}
#grain{{position:absolute;left:0;top:0;width:1300px;height:2200px;opacity:.07;mix-blend-mode:overlay;pointer-events:none}}
.glass{{position:absolute;border-radius:30px;background:linear-gradient(160deg,rgba(34,30,24,.62),rgba(12,11,9,.48));backdrop-filter:blur(16px) saturate(1.1);-webkit-backdrop-filter:blur(16px);border:1.5px solid rgba({GR},.45);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 24px 60px rgba(0,0,0,.35);overflow:hidden}}
.band{{left:40px;top:1200px;width:1000px;height:360px}}
.strip{{left:60px;top:90px;width:960px;height:230px}}
.strip.tall{{top:60px;height:320px}}
.pillar{{width:180px;height:580px}}
.sc{{position:absolute;left:0;width:100%;top:34px;text-align:center;font-family:"Cormorant SC",serif;font-weight:600;font-size:38px;letter-spacing:8px;color:{G};text-transform:lowercase;white-space:nowrap}}
.sc2{{font-family:"Cormorant SC",serif;font-weight:600;font-size:40px;letter-spacing:7px;color:{G};text-transform:lowercase;white-space:nowrap}}
.hd{{position:absolute;left:0;width:100%;top:78px;text-align:center;font-family:"Playfair Display",serif;font-weight:500;font-size:86px;line-height:1.1;color:{WH};white-space:nowrap}}
.hd2{{position:absolute;font-family:"Playfair Display",serif;font-style:italic;font-weight:500;font-size:84px;line-height:1.05;color:{WH};white-space:nowrap}}
.mid .hd2{{left:0;width:100%;top:80px;text-align:center}}
.mid{{position:absolute;left:330px;top:40px;width:340px;height:300px}}
.mid .sc{{top:20px}}
.rule{{position:absolute;left:330px;top:200px;width:300px;height:2px;background:linear-gradient(90deg,transparent,{G},transparent)}}
.dr{{position:absolute}}
.ib{{position:absolute}}.ib .dr{{left:0;top:0}}
.shut{{position:absolute;left:112px;top:150px;width:156px;height:0;overflow:hidden;background:repeating-linear-gradient(180deg,rgba({GR},.95) 0 2px,rgba(20,18,14,.85) 2px 14px);border-bottom:3px solid {G}}}
.panel{{position:absolute;left:0;top:0;width:1080px;height:{SEAM}px;overflow:hidden;background:radial-gradient(ellipse 70% 60% at 30% 40%,#1d1a14 0,#0a0908 70%);border-bottom:2px solid {G}}}
.ray{{position:absolute;left:-1px;top:-380px;width:2px;height:380px;transform-origin:50% 100%;background:linear-gradient(0deg,rgba({GR},0),rgba({GR},.6))}}
.col{{position:absolute;left:530px;top:150px;width:500px;height:520px}}
.hd3{{position:absolute;left:0;top:70px;font-family:"Playfair Display",serif;font-weight:500;font-size:120px;line-height:1.08;color:{WH};white-space:nowrap}}
.tlx{{position:absolute;left:20px;top:150px;width:400px;height:120px}}
.tlb,.tlf{{position:absolute;left:0;top:14px;width:400px;height:2px;background:rgba(246,241,231,.3)}}
.tlf{{background:{G};width:0}}
.tln{{position:absolute;top:4px;width:22px;height:22px;margin-left:-11px;border-radius:50%;border:2px solid {WH};background:#0a0908}}
.tlt{{position:absolute;top:44px;text-align:center;font-family:"Cormorant SC",serif;font-weight:600;font-size:34px;letter-spacing:3px;color:{WH};white-space:nowrap;text-transform:lowercase}}
.half{{position:absolute;top:0;width:500px;height:360px}}
.sep{{position:absolute;left:499px;top:40px;width:1.5px;height:280px;background:linear-gradient(180deg,transparent,{G},transparent)}}
.coin{{position:absolute;left:0;top:0;width:24px;height:24px;border-radius:50%;border:2.5px solid {G};background:rgba({GR},.25)}}
.cap{{position:absolute;left:0;width:1080px;display:flex;justify-content:center;text-align:center}}
.box{{max-width:960px;font-family:"Cormorant Garamond",serif;font-style:italic;font-weight:700;font-size:80px;line-height:1.05;color:#fff;text-shadow:0 2px 4px rgba(0,0,0,.9),0 4px 22px rgba(0,0,0,.85),0 0 40px rgba(0,0,0,.6)}}
.w{{display:inline-block;margin:0 8px}}'''

    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clipf)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{el}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(SC)} scenes, splits {SPLITS}')


if __name__ == '__main__':
    main()
