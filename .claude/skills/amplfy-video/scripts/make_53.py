#!/usr/bin/env python3
"""Style 53: clean talking head. Full-frame A-roll, jump cuts between phrases (the framing changes a little at
every new phrase), zoom punches to 110% on chosen words, clean Montserrat captions at the bottom (words light up
as they are spoken, keywords stay in the accent colour) and optional clean title text above the head.

Usage (from the project root):
  python3 scripts/make_53.py --words assets/words.json --content content/53.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e53.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives jump cuts + captions only.
Word numbers ("from_word", "to_word", "punch_words") are 0-based indexes into words.json "words".
{
  "accent": "#ffcc00",                 # colour of keywords and title labels (default yellow)
  "keywords": ["tutup", "kos"],        # caption words shown in the accent colour (case/punctuation ignored)
  "punch_words": [27, 45],             # the frame punches in to 110% on these words (until the next phrase)
  "titles": [                          # clean text above the head, in time order, no overlaps
    {"from_word": 0, "to_word": 11, "text": "Banyak company tutup", "small": "realiti"}   # "small" optional
  ]
}
A title shows from the start of from_word until the start of word to_word+1 (or the end), at least 1 s.
Text rules: title text shrinks to fit one line, then is cut with "…"; "small" is cut to 30 characters.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
FRAMES = [(1.0, 0), (1.06, -18), (1.03, 16)]     # jump-cut framings (scale, x px), cycled per phrase


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3b30", got {v!r}')
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e53.html'))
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

    accent = color(CT.get('accent'), 'accent', '#ffcc00')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    punch = CT.get('punch_words', [])
    if not isinstance(punch, list): fail('"punch_words" must be a list of word numbers')
    punch = sorted({widx(v, 'punch_words entry') for v in punch})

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

    caps, js = '', 'tl.set("#a-roll",{transformOrigin:"50% 38%",scale:1,x:0},0);\n'
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 72, 1800, .6, 44), fit(max((w['w'] for w in p), key=len), 72, 960, .66, 30))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:24,opacity:0,duration:.16,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            col = accent if norm(w['w']) in kw else '#ffffff'
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{col}",duration:.06}},{max(s, w["start"]):.2f});\n'
        sc, x = FRAMES[pi % len(FRAMES)]                                       # jump cut
        js += f'tl.set("#a-roll",{{scale:{sc},x:{x}}},{s:.2f});\n'
    for i in punch:                                                            # zoom punch 110%
        t = RAW[i]['start']
        js += f'tl.to("#a-roll",{{scale:1.1,x:0,duration:.12,ease:"power3.out"}},{t:.2f});\n'

    # ---- titles above the head
    T = CT.get('titles', [])
    if not isinstance(T, list): fail('"titles" must be a list')
    tit, prev = '', -1
    for n, ti in enumerate(T):
        w = f'title {n}'
        if not isinstance(ti, dict) or not str(ti.get('text', '')).strip(): fail(f'{w}: needs "text"')
        f, to = widx(ti.get('from_word'), w + ' from_word'), widx(ti.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous title (from_word must be > {prev})')
        prev = to
        s = round(RAW[f]['start'], 2); e = round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR
        if e - s < 1: fail(f'{w}: lasts only {e - s:.1f}s; cover more words (min 1 s)')
        txt = ' '.join(str(ti['text']).split())
        fs = fit(txt, 96, 960, .62, 54)
        txt = cut(txt, int(960 / (fs * .62)))
        sm = cut(' '.join(str(ti.get('small', '')).split()), 30).upper()
        tit += (f'<div class="clip tt" id="tt{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                + (f'<div class="sm" style="color:{accent}">{esc(sm)}</div>' if sm else '')
                + f'<div class="tx" style="font-size:{fs}px">{esc(txt)}</div><div class="rule" id="tr{n}" style="background:{accent}"></div></div>\n')
        js += (f'tl.from("#tt{n} .tx",{{y:30,opacity:0,duration:.3,ease:"power3.out"}},{s + .05:.2f});'
               f'tl.from("#tt{n} .sm",{{opacity:0,duration:.25}},{s:.2f});'
               f'tl.fromTo("#tr{n}",{{width:0}},{{width:160,duration:.4,ease:"power2.out",immediateRender:false}},{s + .15:.2f});'
               + (f'tl.to("#tt{n}",{{opacity:0,duration:.2}},{e - .2:.2f});' if e < DUR else '') + '\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
.cap{position:absolute;left:0;top:1440px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.box{max-width:960px;font-family:"Montserrat",sans-serif;font-weight:800;line-height:1.14;color:#fff;text-shadow:0 4px 18px rgba(0,0,0,.6),0 2px 4px rgba(0,0,0,.5)}
.w{display:inline-block;margin:0 7px;opacity:.55}
.tt{position:absolute;left:0;top:170px;width:1080px;height:260px;text-align:center;font-family:"Montserrat",sans-serif;font-weight:800}
.sm{font-size:30px;letter-spacing:8px;margin-bottom:14px;white-space:nowrap;text-shadow:0 2px 10px rgba(0,0,0,.5)}
.tx{color:#fff;white-space:nowrap;line-height:1.1;text-shadow:0 4px 20px rgba(0,0,0,.55)}
.rule{height:8px;border-radius:4px;margin:22px auto 0;width:160px}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
<div id="shade" style="position:absolute;left:0;top:1280px;width:1080px;height:640px;background:linear-gradient(transparent,rgba(0,0,0,.45))"></div>
{tit}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(punch)} punches, {len(T)} titles')


if __name__ == '__main__':
    main()
