#!/usr/bin/env python3
"""Style 66: Q&A question box. Full-frame A-roll; when the speaker answers a follower question, a white question
box (accent header strip + the question in Inter) slides down in at the top, above the head, and slides back out.
Inter captions at the bottom: the spoken word gets an accent pill.

Usage (from the project root):
  python3 scripts/make_66.py --words assets/words.json --content content/66.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e66.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives captions only.
Word numbers ("from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#7c5cff",                 # header strip of the box and the spoken-word pill (default violet)
  "label": "Soalan follower",          # small header text of every box (default "Soalan follower"), cut to 30 characters
  "keywords": ["tutup", "kos"],        # caption words shown in bold accent colour (case/punctuation ignored)
  "questions": [                       # in time order, no overlaps
    {"from_word": 0, "to_word": 20, "text": "Kenapa banyak company tutup sekarang?"}   # to_word optional
  ]
}
A box shows from the start of from_word until the start of word to_word+1. Without to_word it stays until the next
question or the end. Minimum 1 s. Question text shrinks to fit 3 lines, then is cut with "…".
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e66.html'))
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

    accent = CT.get('accent', '#7c5cff')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#7c5cff", got {accent!r}')
    label = cut(CT.get('label', 'Soalan follower'), 30)
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- words -> phrases (max 5 words; raw index kept)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 5): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 64, 1800, .58, 40), fit(max((w['w'] for w in p), key=len), 64, 900, .62, 28))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}"{" style=" + chr(34) + "color:" + accent + chr(34) if norm(w["w"]) in kw else ""}>'
                     f'{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.92,opacity:0,duration:.14,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            ws_ = max(s, w['start'])
            js += f'tl.set("#w{pi}_{k}",{{backgroundColor:"{accent}",color:"#ffffff"}},{ws_:.2f});'
            nxt = p[k + 1]['start'] if k + 1 < len(p) else e
            if nxt < e: js += f'tl.set("#w{pi}_{k}",{{backgroundColor:"rgba(0,0,0,0)",clearProps:"color"}},{nxt:.2f});'
        js += '\n'

    # ---- question boxes at the top
    Q = CT.get('questions', [])
    if not isinstance(Q, list): fail('"questions" must be a list')
    spans, prev = [], -1
    for n, q in enumerate(Q):
        w = f'question {n}'
        if not isinstance(q, dict) or not str(q.get('text', '')).strip(): fail(f'{w}: needs "text"')
        f = widx(q.get('from_word'), w + ' from_word')
        to = widx(q['to_word'], w + ' to_word') if q.get('to_word') is not None else None
        if to is not None and to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous question (from_word must be > {prev})')
        prev = to if to is not None else f
        spans.append([f, to, ' '.join(str(q['text']).split())])
    boxes = ''
    for n, (f, to, txt) in enumerate(spans):
        s = round(RAW[f]['start'], 2)
        if to is None: e = round(RAW[spans[n + 1][0]]['start'], 2) if n + 1 < len(spans) else DUR
        else: e = round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR
        if e - s < 1: fail(f'question {n}: lasts only {e - s:.1f}s; cover more words (min 1 s)')
        fs = 60
        while fs > 40 and len(txt) > 3 * int(840 / (fs * .55)): fs -= 2
        txt = cut(txt, 3 * int(840 / (fs * .55)) - 4)
        boxes += (f'<div class="clip qb" id="qb{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                  f'<div class="card"><div class="hd" style="background:{accent}">{esc(label)}</div>'
                  f'<div class="q" style="font-size:{fs}px">{esc(txt)}</div></div></div>\n')
        js += f'tl.from("#qb{n} .card",{{y:-420,duration:.45,ease:"back.out(1.2)"}},{s:.2f});\n'
        if e < DUR: js += f'tl.to("#qb{n} .card",{{y:-420,duration:.3,ease:"power2.in"}},{e - .3:.2f});\n'

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
.cap{position:absolute;left:0;top:1460px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:960px;font-family:"Inter",sans-serif;font-weight:800;line-height:1.3;color:#fff;text-shadow:0 3px 14px rgba(0,0,0,.55)}
.w{display:inline-block;padding:0 12px;border-radius:14px}
.qb{position:absolute;left:0;top:90px;width:1080px;height:360px;display:flex;justify-content:center;overflow:hidden}
.card{width:920px;max-height:340px;background:#fff;border-radius:34px;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.35);text-align:center;font-family:"Inter",sans-serif}
.hd{padding:16px 24px;color:#fff;font-weight:700;font-size:30px;white-space:nowrap}
.q{padding:22px 40px 28px;color:#111;font-weight:700;line-height:1.18}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
<div id="shade" style="position:absolute;left:0;top:1300px;width:1080px;height:620px;background:linear-gradient(transparent,rgba(0,0,0,.4))"></div>
{boxes}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(spans)} questions')


if __name__ == '__main__':
    main()
