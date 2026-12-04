#!/usr/bin/env python3
"""Style 79: podcast quote card. Full-frame podcast clip with Playfair Display captions; on each chosen line the
layout splits: a dark editorial quote card fills the top (huge accent quote mark, the line in big Playfair italic,
fading in) and a small guest chip (initials badge + name + role) slides in under it, while the speaker stays visible
below with captions under the face. The card fades out and the clip returns to full frame. No audio is generated.

Usage (from the project root):
  python3 scripts/make_79.py --words assets/words.json --content content/79.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e79.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives captions only.
Word numbers ("from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#e8a33d",                 # quote mark, initials badge, card rule and keywords (default amber)
  "show": "Sembang Petang",            # small show label top-left in full frame (default: none), cut to 24 characters
  "guest_name": "Aiman Hakim",         # name on the guest chip of every quote (default: no chip), cut to 28 characters
  "guest_role": "Pengasas startup",    # line under the name (default: none), cut to 40 characters
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "quotes": [                          # in time order, no overlaps
    {"from_word": 46, "to_word": 60, "text": "Kenapa jadi macam tu?"}   # text optional: default = the spoken words
  ]
}
A quote card shows from the start of from_word until 0.8 s after to_word ends (at least 2.5 s, cut short by the next
quote or the end). Quote text shrinks to fit the card (up to 6 lines), then is cut with "…".
"""
import argparse, html, json, math, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
SEAM = 780                                     # split layout: card 0..SEAM, speaker below


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def quote_size(txt):
    """Largest font (72..40 px) whose wrapped text fits 900 x 380 px; else 40 px and the text cut to fit."""
    for fs in range(72, 39, -2):
        cpl = int(900 / (fs * .5))
        if math.ceil(len(txt) / cpl) + (1 if len(txt) > cpl else 0) <= min(6, int(380 / (fs * 1.24))): return fs, txt
    cpl = int(900 / 20); return 40, cut(txt, cpl * 6 - cpl)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e79.html'))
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

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#e8a33d')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#e8a33d", got {accent!r}')
    for f in ('show', 'guest_name', 'guest_role'):
        if f in CT and not isinstance(CT[f], (str, int, float)): fail(f'"{f}" must be text')
    show = cut(CT.get('show', ''), 24)
    gname = cut(CT.get('guest_name', ''), 28)
    grole = cut(CT.get('guest_role', ''), 40)
    initials = ''.join(x[0] for x in re.findall(r'\w+', gname)[:2]).upper()
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- quotes -> split stretches
    Q = CT.get('quotes', [])
    if not isinstance(Q, list): fail('"quotes" must be a list')
    raw_q, prev = [], -1
    for n, q in enumerate(Q):
        w = f'quote {n}'
        if not isinstance(q, dict): fail(f'{w}: must be an object like {{"from_word": 3, "to_word": 12}}')
        f = widx(q.get('from_word'), w + ' from_word')
        to = widx(q.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous quote (from_word must be > {prev})')
        if 'text' in q and not isinstance(q['text'], (str, int, float)): fail(f'{w}: "text" must be text')
        txt = ' '.join(str(q.get('text') or ' '.join(str(x['w']) for x in RAW[f:to + 1])).split())
        if not txt: fail(f'{w}: quote text is empty')
        prev = to; raw_q.append((f, to, txt))
    SPL = []
    for n, (f, to, txt) in enumerate(raw_q):
        s = round(RAW[f]['start'], 2)
        nxt = round(RAW[raw_q[n + 1][0]]['start'], 2) if n + 1 < len(raw_q) else DUR
        e = round(min(max(RAW[to]['end'] + .8, s + 2.5), nxt, DUR), 2)
        if e - s < 1.2: fail(f'quote {n}: shows only {e - s:.1f}s before the next quote; leave more words between them')
        SPL.append((s, e, txt))

    def in_split(t): return any(s <= t < e for s, e, _ in SPL)

    # ---- words -> phrases (max 4 words; phrases also break at split edges)
    edges = {s for s, _, _ in SPL} | {e for _, e, _ in SPL}
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        crosses = cur and any(cur[0]['start'] < x <= w['start'] + .001 for x in edges)
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4 or crosses): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    js = 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%",transformOrigin:"50% 35%",scale:1},0);\n'
    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        sp_ = in_split(s)
        e = min([e] + [x for x in edges if s < x < e])                         # never straddle a layout switch
        text = ' '.join(w['w'] for w in p)
        mx = 48 if sp_ else 60
        fs = min(fit(text, mx, 1900 if not sp_ else 960, .5, 30), fit(max((w['w'] for w in p), key=len), mx, 900, .55, 24))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}"{" style=" + chr(34) + "color:" + accent + chr(34) if norm(w["w"]) in kw else ""}>'
                     f'{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6" style="top:{1716 if sp_ else 1480}px">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{opacity:0,y:12,duration:.2,ease:"power1.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            js += f'tl.set("#w{pi}_{k}",{{opacity:1}},{max(s, w["start"]):.2f});'
        js += '\n'

    # ---- quote cards
    cards = ''
    for n, (s, e, txt) in enumerate(SPL):
        fs, txt = quote_size(txt)
        chip = ''
        if gname:
            role = f'<div class="gr">{esc(grole)}</div>' if grole else ''
            chip = (f'<div class="chip" id="gc{n}"><div class="ini" style="background:{accent}">{esc(initials)}</div>'
                    f'<div><div class="gn">{esc(gname)}</div>{role}</div></div>')
        cards += (f'<div class="clip card" id="qc{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                  f'<div class="mark" style="color:{accent}">&#8220;</div><div class="rule" style="background:{accent}"></div>'
                  f'<div class="qt"><div class="qtx" style="font-size:{fs}px">{esc(txt)}</div></div>{chip}</div>\n')
        js += (f'tl.set("#a-roll",{{top:{SEAM},height:{1920 - SEAM},objectPosition:"50% 35%"}},{s});'
               f'tl.from("#qc{n}",{{opacity:0,duration:.35,ease:"power1.out"}},{s});'
               f'tl.from("#qc{n} .mark",{{opacity:0,scale:.6,duration:.6,ease:"power2.out"}},{s + .1:.2f});'
               f'tl.from("#qc{n} .rule",{{scaleX:0,duration:.6,ease:"power2.out"}},{s + .2:.2f});'
               f'tl.from("#qc{n} .qtx",{{opacity:0,y:24,duration:.8,ease:"power2.out"}},{s + .25:.2f});')
        if gname: js += f'tl.from("#gc{n}",{{x:-520,opacity:0,duration:.55,ease:"power3.out"}},{s + .6:.2f});'
        if e < DUR:
            js += (f'tl.to("#qc{n}",{{opacity:0,duration:.25}},{e - .25:.2f});'
                   f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});')
        js += '\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#0f0d0c}}
#cam{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}}
.show{{position:absolute;left:56px;top:112px;padding:12px 24px;border:2px solid rgba(255,255,255,.7);border-radius:40px;background:rgba(0,0,0,.35);font-family:"Playfair Display",serif;font-weight:500;font-style:italic;font-size:32px;color:#fff;white-space:nowrap}}
.card{{position:absolute;left:0;top:0;width:1080px;height:{SEAM}px;background:linear-gradient(160deg,#1c1815,#0f0d0c);overflow:hidden}}
.mark{{position:absolute;left:62px;top:40px;font-family:"Playfair Display",serif;font-weight:900;font-size:260px;line-height:1;transform-origin:20% 30%}}
.rule{{position:absolute;left:90px;top:{SEAM - 6}px;width:900px;height:6px;transform-origin:0 50%}}
.qt{{position:absolute;left:90px;top:200px;width:900px;height:400px;display:flex;align-items:center}}
.qtx{{font-family:"Playfair Display",serif;font-weight:500;font-style:italic;line-height:1.22;color:#f5efe6}}
.chip{{position:absolute;left:90px;top:626px;height:100px;padding:0 34px 0 14px;display:flex;align-items:center;gap:20px;background:#f5efe6;border-radius:50px;white-space:nowrap}}
.ini{{width:74px;height:74px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:"Playfair Display",serif;font-weight:900;font-size:32px;color:#14110f}}
.gn{{font-family:"Playfair Display",serif;font-weight:900;font-size:32px;color:#14110f;line-height:1.1}}
.gr{{font-family:"Playfair Display",serif;font-weight:500;font-style:italic;font-size:24px;color:#5a4f46;line-height:1.2}}
.cap{{position:absolute;left:0;width:1080px;height:200px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:960px;font-family:"Playfair Display",serif;font-weight:500;line-height:1.25;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.75),0 1px 3px rgba(0,0,0,.8)}}
.w{{opacity:.72}}'''
    showh = f'<div class="show">{esc(show)}</div>' if show else ''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video></div>
<div style="position:absolute;left:0;top:1300px;width:1080px;height:620px;background:linear-gradient(rgba(0,0,0,0),rgba(0,0,0,.7))"></div>
{showh}
{cards}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, quotes {[(s, e) for s, e, _ in SPL]}')


if __name__ == '__main__':
    main()
