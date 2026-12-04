#!/usr/bin/env python3
"""Style 54: overlay b-roll. Talking head with Poppins captions on soft dark pills; for chosen stretches a generated
b-roll plate slides in over the top of the frame (speaker moves to the lower window) and headline text bars slide
across the b-roll: icons / timeline / route cutaways (scripts/broll_lib.py) or a big counting number.

Usage (from the project root):
  python3 scripts/make_54.py --words assets/words.json --content content/54.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e54.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives a full-frame video with captions only.
Word numbers ("from_word", "to_word", "at_word") are 0-based indexes into words.json "words".
{
  "accent": "#4f8cff",                 # plate tint, headline bar edge, keywords (default blue)
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "scenes": [                          # b-roll stretches, in time order, no overlaps
    {"from_word": 4, "to_word": 11, "headline": "Banyak company tutup", "sub": "dan goyang",
     "broll": {"type": "icons", "link": "arrow", "items": [{"icon": "building", "label": "Company", "at_word": 6},
                                                          {"icon": "chart", "label": "Tutup", "at_word": 8}]}},
    {"from_word": 32, "to_word": 45, "headline": "Dalam 2-3 tahun",
     "number": {"from": 0, "to": 3, "suffix": " tahun", "label": "dah tutup", "at_word": 35}}
  ]
}
Scene fields: from_word, to_word (required; shown from the start of from_word until the start of word to_word+1,
or the end of the clip; at least 1.2 s), headline (text bar that slides in, optional), sub (second smaller bar,
optional), and at most ONE of:
  broll   {"type": "icons" | "timeline" | "route", ...} exactly as documented in scripts/broll_lib.py.
          Per item "at_word" (optional, inside the scene, in order): it appears when that word is spoken.
  number  {"from": 0, "to": 321, "prefix": "RM", "suffix": "%", "decimals": 0, "label": "naik", "at_word": 20}
          ("to" required; the count runs from at_word, default just after the scene starts;
          prefix is cut to 6 characters, suffix to 10).
A scene with neither shows just the text bars on the plate.
Text rules: headline/sub/label shrink to fit one line, then are cut with "…".
"""
import argparse, html, json, os, re, subprocess, sys
from broll_lib import validate_broll, render_broll

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
SEAM = 1000                     # plate height; the speaker window starts here


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def line(s): return ' '.join(str(s).split())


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
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e54.html'))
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
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def wt(i): return round(RAW[i]['start'], 2)
    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = color(CT.get('accent'), 'accent', '#4f8cff')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- scenes -> split stretches
    S = CT.get('scenes', [])
    if not isinstance(S, list): fail('"scenes" must be a list')
    prev = -1
    for n, sc in enumerate(S):
        w = f'scene {n}'
        if not isinstance(sc, dict): fail(f'{w}: must be an object {{...}}')
        f, t = widx(sc.get('from_word'), w + ' from_word'), widx(sc.get('to_word'), w + ' to_word')
        if t < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous scene (from_word must be > {prev})')
        if 'broll' in sc and 'number' in sc: fail(f'{w}: use "broll" OR "number", not both')
        prev = t
        sc['s'] = wt(f); sc['e'] = wt(t + 1) if t + 1 < N else DUR
        if sc['e'] - sc['s'] < 1.2: fail(f'{w}: lasts only {sc["e"] - sc["s"]:.1f}s; cover more words (min 1.2s)')
    for n, sc in enumerate(S):
        sc['first'] = n == 0 or S[n - 1]['to_word'] + 1 != sc['from_word']
        sc['last'] = n == len(S) - 1 or sc['to_word'] + 1 != S[n + 1]['from_word']
    SPLITS = []
    for sc in S:
        if sc['first']: SPLITS.append([sc['s'], sc['e']])
        else: SPLITS[-1][1] = sc['e']

    def is_split(t): return any(s <= t < e for s, e in SPLITS)
    BREAKS = sorted({x for s in SPLITS for x in s})

    def at(sc, v, where, default):
        if v is None: return default
        i = widx(v, where + ' at_word')
        if not sc['from_word'] <= i <= sc['to_word']: fail(f'{where}: at_word {i} must be between from_word and to_word')
        return wt(i)

    # ---- words -> phrases (raw index kept; phrases never cross a layout switch)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur:
            cross = any(cur[0]['start'] < b <= w['start'] for b in BREAKS)
            if w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4 or cross: ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        sp = is_split(s)
        fs = fit(text, 64, 940, .56, 36) if sp else min(fit(text, 70, 1760, .56, 44), fit(max((w['w'] for w in p), key=len), 70, 920, .6, 30))
        if sp: text = cut(text, int(940 / (fs * .56)))
        words = text.split(' ') if sp else [w['w'] for w in p]
        spans = ''.join(f'<span class="w" style="color:{accent if norm(x) in kw else "#fff"}">{esc(x)}</span> ' for x in words)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6" '
                 f'style="top:{SEAM - 140 if sp else 1430}px"><div class="box" style="font-size:{fs}px">{spans}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{x:-40,opacity:0,duration:.2,ease:"power3.out"}},{s:.2f});\n'

    # ---- layout switches on the A-roll
    js += 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%"},0);\n'
    for s, e in SPLITS:
        js += f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 35%"}},{s});\n'
        if e < DUR: js += f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});\n'

    # ---- plates
    bcss, plates = '', ''
    theme = dict(font='"Poppins",sans-serif', ink='#ffffff', accent=accent, accent2=tint(accent, .7), card='#141821',
                 card_line='rgba(255,255,255,.22)', line='rgba(255,255,255,.2)', muted='rgba(255,255,255,.55)',
                 radius=.22, shadow='0 18px 40px rgba(0,0,0,.45)', label_weight=700, year_weight=800)
    for n, sc in enumerate(S):
        w, pid, s, e = f'scene {n}', f'p{n}', sc['s'], sc['e']
        d = e - s
        body, j = '', ''
        head, sub = line(sc.get('headline', '')), line(sc.get('sub', ''))
        if head:
            hf = fit(head, 76, 900, .58, 44); head = cut(head, int(900 / (hf * .58)))
            body += f'<div class="hb" id="{pid}h" style="top:70px;font-size:{hf}px;border-left-color:{accent}">{esc(head)}</div>'
            j += f'tl.from("#{pid}h",{{x:-1100,duration:.45,ease:"power4.out"}},{s + .15:.2f});'
        if sub:
            sf = fit(sub, 46, 820, .56, 30); sub = cut(sub, int(820 / (sf * .56)))
            body += f'<div class="sb" id="{pid}u" style="top:{210 if head else 80}px;font-size:{sf}px;background:{accent}">{esc(sub)}</div>'
            j += f'tl.from("#{pid}u",{{x:-1100,duration:.45,ease:"power4.out"}},{s + .3:.2f});'
        if sc.get('broll') is not None:
            br = validate_broll(sc['broll'], f'{w} "broll"')
            raw = [] if br['type'] == 'custom' else sc['broll']['items' if br['type'] == 'icons' else 'points']
            k = len(raw)
            tm = [at(sc, it.get('at_word'), f'{w} item {i + 1}', s + .35 + (.7 * d - .35) * i / (k - 1)) - s for i, it in enumerate(raw)]
            if tm != sorted(tm): fail(f'{w}: items must appear in order (check their at_word)')
            br['times'] = [round(t, 2) for t in tm]
            h, c, bj = render_broll(br, pid, s, d, theme, (60, 290, 960, 540))
            body += h; j += bj; bcss = c
        elif sc.get('number') is not None:
            nb = sc['number']
            if not isinstance(nb, dict): fail(f'{w}: "number" must be an object like {{"to": 100}}')
            try:
                v0, v1, dec = float(nb.get('from', 0)), float(nb['to']), int(nb.get('decimals', 0))
            except (KeyError, TypeError, ValueError):
                fail(f'{w}: "number" needs a number "to" (and optional "from", "decimals")')
            if not 0 <= dec <= 3: fail(f'{w}: "decimals" must be 0-3')
            pre, suf, lab = cut(line(nb.get('prefix', '')), 6), cut(str(nb.get('suffix', '')), 10), line(nb.get('label', ''))
            t0 = at(sc, nb.get('at_word'), w + ' number', round(s + .4, 2))
            dd = round(max(.4, min(1.6, e - t0 - .3)), 2)
            longest = max(len(f'{pre}{v:,.{dec}f}{suf}') for v in (v0, v1))
            fs = fit('x' * longest, 260, 960, .6, 40)
            body += (f'<div class="nm" id="{pid}n" style="top:{530 - fs // 2}px;font-size:{fs}px;color:{accent}">'
                     f'{esc(pre)}{v0:,.{dec}f}{esc(suf)}</div>')
            if lab:
                lf = fit(lab, 56, 900, .56, 32)
                body += f'<div class="nl" style="top:{560 + fs // 2}px;font-size:{lf}px">{esc(cut(lab, int(900 / (lf * .56))))}</div>'
            j += (f'const {pid}v={{v:{v0}}};tl.to({pid}v,{{v:{v1},duration:{dd},ease:"power2.out",onUpdate:()=>{{'
                  f'document.getElementById("{pid}n").textContent={json.dumps(pre)}+{pid}v.v.toLocaleString("en-US",'
                  f'{{minimumFractionDigits:{dec},maximumFractionDigits:{dec}}})+{json.dumps(suf)}}}}},{t0});'
                  f'tl.from("#{pid}n",{{scale:.7,opacity:0,duration:.3,ease:"back.out(1.6)"}},{t0:.2f});')
        plates += (f'<div class="clip pl" id="{pid}" data-start="{s}" data-duration="{d:.2f}" data-track-index="2" '
                   f'style="background:linear-gradient(150deg,{tint(accent, .32)},#0b0d12 75%);border-bottom-color:{accent}">'
                   f'<div class="stripes"></div>{body}</div>\n')
        js += (f'tl.from("#{pid}",{{x:1080,duration:.4,ease:"power3.out"}},{s});\n' if sc['first'] else
               f'tl.from("#{pid}",{{x:1080,duration:.35,ease:"power3.out"}},{s});\n')
        if sc['last'] and e < DUR: js += f'tl.to("#{pid}",{{x:-1080,duration:.3,ease:"power2.in"}},{e - .3:.2f});\n'
        js += j + '\n'

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
.cap{position:absolute;left:0;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:1000px;padding:10px 26px 14px;border-radius:22px;background:rgba(10,12,18,.62);font-family:"Poppins",sans-serif;font-weight:700;line-height:1.22;color:#fff}
.w{display:inline-block;margin:0 5px}
.pl{position:absolute;left:0;top:0;width:1080px;height:1000px;overflow:hidden;border-bottom:8px solid}
.stripes{position:absolute;inset:0;background:repeating-linear-gradient(135deg,rgba(255,255,255,.035) 0 26px,transparent 26px 52px)}
.hb{position:absolute;left:0;padding:14px 40px 16px 50px;background:#fff;color:#0b0d12;font-family:"Poppins",sans-serif;font-weight:800;white-space:nowrap;border-left:14px solid;border-radius:0 18px 18px 0;box-shadow:0 12px 30px rgba(0,0,0,.35)}
.sb{position:absolute;left:0;padding:10px 34px 12px 50px;color:#fff;font-family:"Poppins",sans-serif;font-weight:600;white-space:nowrap;border-radius:0 16px 16px 0}
.nm{position:absolute;left:0;width:1080px;text-align:center;font-family:"Poppins",sans-serif;font-weight:800;line-height:1;white-space:nowrap}
.nl{position:absolute;left:0;width:1080px;text-align:center;font-family:"Poppins",sans-serif;font-weight:600;color:#fff;white-space:nowrap}'''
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
{plates}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(S)} scenes, splits {[(s, round(e, 2)) for s, e in SPLITS]}')


if __name__ == '__main__':
    main()
