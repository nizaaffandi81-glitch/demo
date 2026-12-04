#!/usr/bin/env python3
"""Style 60: 3-second hook. The opening seconds are a rapid flash-cut montage: every spoken word is a hard reframe of
the A-roll with a white flash frame, the caption shows ONE giant Anton word at a time, and an optional hook headline
slams onto a tilted accent slab above the head that strobes on every word. After the hook the edit calms down to
outlined Anton phrase captions with snap reframes per phrase; optional "flashes" slam big text above the head again
later (each with its own flash cut). Sound effects are NOT included (no audio is generated): the cuts are visual only.

Usage (from the project root):
  python3 scripts/make_60.py --words assets/words.json --content content/60.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e60.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives the flash-cut hook (first ~3 s) + captions only.
Word numbers ("at_word", "hook_to_word") are 0-based indexes into words.json "words".
{
  "accent": "#ffe600",                 # hook slab, flash slabs and keywords (default yellow)
  "hook_text": "Durian hilang?",       # big headline above the head during the hook, cut to 36 characters
  "hook_to_word": 6,                   # last word of the hook (default: the last word that starts before 3 s)
  "keywords": ["durian", "naik"],      # caption words shown in the accent colour (case/punctuation ignored)
  "flashes": [                         # big text slams above the head AFTER the hook, in time order
    {"at_word": 25, "text": "RM3 juta"}
  ]
}
A flash shows from the start of at_word until the next flash starts, at most 1.6 s. Flash text is cut to 36 characters.
Headline/flash text is upper-cased, shown on one line if short, otherwise split over two lines, and shrinks to fit.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
HOOK_CUTS = [(1.0, 0, 0), (1.26, 30, -60), (1.12, -24, 20), (1.36, -10, -90)]   # (scale, x, y) per hook word
CALM = [(1.04, 0, 0), (1.12, 0, -30)]                                             # per phrase after the hook


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def slab_html(text):
    """One or two lines of big Anton text; returns (inner html, font size)."""
    t = text.upper()
    if len(t) <= 13 or ' ' not in t:
        return esc(t), fit(t, 200, 900, .46, 60)
    ws = t.split(); best = None
    for k in range(1, len(ws)):
        a, b = ' '.join(ws[:k]), ' '.join(ws[k:])
        if best is None or max(len(a), len(b)) < max(len(best[0]), len(best[1])): best = (a, b)
    return esc(best[0]) + '<br/>' + esc(best[1]), fit(max(best, key=len), 130, 900, .46, 56)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e60.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    DUR = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                         os.path.join(ENGINE, clip)]).decode().strip())
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)
    if not N: fail('words.json has no words')

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#ffe600')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ffe600", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    hook_text = CT.get('hook_text')
    if hook_text is not None and (not isinstance(hook_text, str) or not hook_text.strip()): fail('"hook_text" must be a non-empty text')
    if 'hook_to_word' in CT: hook_to = widx(CT['hook_to_word'], 'hook_to_word')
    else: hook_to = max([i for i, w in enumerate(RAW) if w['start'] < 3.0] or [0])
    hook_end = RAW[hook_to + 1]['start'] if hook_to + 1 < N else DUR

    # ---- words (raw index kept); whisper splits "2-3"
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    hook_ws = [w for w in ws if w['i'] <= hook_to]
    ph, cur = [], []
    for w in ws:
        if w['i'] <= hook_to: continue
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 3): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    js = 'tl.set("#a-roll",{transformOrigin:"50% 36%",scale:1,x:0,y:0},0);\n'
    caps = ''

    def flash(t, k=.9):
        return f'tl.set("#flash",{{opacity:{k}}},{t:.2f});tl.set("#flash",{{opacity:0}},{t + .06:.2f});'

    # ---- hook: one giant word per cut
    for n, w in enumerate(hook_ws):
        s = w['start'] if n else 0.0
        e = hook_ws[n + 1]['start'] if n + 1 < len(hook_ws) else hook_end
        if e - s < .04: continue
        col = accent if norm(w['w']) in kw else '#ffffff'
        fs = fit(w['w'].upper(), 210, 960, .5, 70)
        caps += (f'<div class="clip hw" id="hw{n}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<span class="big" style="font-size:{fs}px;color:{col}">{esc(w["w"].upper())}</span></div>\n')
        sc, x, y = HOOK_CUTS[n % len(HOOK_CUTS)]
        js += f'tl.set("#a-roll",{{scale:{sc},x:{x},y:{y}}},{s:.2f});{flash(s)}'
        js += f'tl.from("#hw{n} .big",{{scale:1.5,duration:.07,ease:"power2.out"}},{s:.2f});\n'
    slab = ''
    if hook_text is not None:
        inner, fs = slab_html(cut(hook_text, 36))
        slab = (f'<div class="clip slabw" id="hook" data-start="0" data-duration="{max(hook_end, .5):.2f}" data-track-index="4">'
                f'<div class="slab" style="font-size:{fs}px;background:{accent}">{inner}</div></div>\n')
        js += 'tl.from("#hook .slab",{scale:1.7,opacity:0,duration:.09,ease:"power3.out"},0);\n'
        for n, w in enumerate(hook_ws[1:], 1):
            bg = '#ffffff' if n % 2 else accent
            js += f'tl.set("#hook .slab",{{backgroundColor:"{bg}",rotation:{-3 if n % 2 else 2}}},{w["start"]:.2f});'
        js += '\n'

    # ---- after the hook: outlined phrase captions
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p).upper()
        fs = min(fit(text, 104, 960, .48, 52), fit(max((w['w'] for w in p), key=len).upper(), 104, 960, .5, 40))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}">{esc(w["w"].upper())}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="line" style="font-size:{fs}px">{sp}</div></div>\n')
        for k, w in enumerate(p):
            col = accent if norm(w['w']) in kw else '#ffffff'
            t = max(s, w['start'])
            js += f'tl.to("#w{pi}_{k}",{{opacity:1,color:"{col}",duration:.01}},{t:.2f});'
            js += f'tl.fromTo("#w{pi}_{k}",{{scale:1.3}},{{scale:1,duration:.08,ease:"power2.out",immediateRender:false}},{t:.2f});\n'
        sc, x, y = CALM[pi % len(CALM)]
        js += f'tl.set("#a-roll",{{scale:{sc},x:{x},y:{y}}},{s:.2f});\n'

    # ---- flashes after the hook
    F = CT.get('flashes', [])
    if not isinstance(F, list): fail('"flashes" must be a list')
    starts, prev = [], hook_to
    for n, fl in enumerate(F):
        wh = f'flash {n}'
        if not isinstance(fl, dict) or not str(fl.get('text', '')).strip(): fail(f'{wh}: needs "text"')
        i = widx(fl.get('at_word'), wh + ' at_word')
        if i <= prev: fail(f'{wh}: at_word must be after ' + (f'the previous flash ({prev})' if n else f'the hook (hook_to_word {hook_to})'))
        prev = i; starts.append((round(RAW[i]['start'], 2), cut(fl['text'], 36)))
    slabs = ''
    for n, (s, txt) in enumerate(starts):
        e = min(s + 1.6, starts[n + 1][0] if n + 1 < len(starts) else DUR, DUR)
        if e - s < .3: continue
        inner, fs = slab_html(txt)
        slabs += (f'<div class="clip slabw" id="fl{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">'
                  f'<div class="slab" style="font-size:{fs}px;background:{"#ffffff" if n % 2 else accent}">{inner}</div></div>\n')
        js += (f'tl.from("#fl{n} .slab",{{scale:1.7,opacity:0,duration:.09,ease:"power3.out"}},{s:.2f});'
               f'tl.set("#a-roll",{{scale:1.2,x:0,y:-50}},{s:.2f});{flash(s, .8)}\n')

    css = '''*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#cam{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}
.hw{position:absolute;left:0;top:1240px;width:1080px;height:300px;display:flex;justify-content:center;align-items:center;text-align:center}
.big{display:inline-block;font-family:"Anton",sans-serif;line-height:1;white-space:nowrap;-webkit-text-stroke:14px #000;paint-order:stroke fill;text-shadow:0 10px 0 #000}
.cap{position:absolute;left:0;top:1320px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}
.line{max-width:980px;font-family:"Anton",sans-serif;line-height:1.15;color:#fff;-webkit-text-stroke:10px #000;paint-order:stroke fill}
.w{display:inline-block;opacity:0;text-shadow:0 7px 0 #000}
.slabw{position:absolute;left:0;top:130px;width:1080px;height:310px;display:flex;justify-content:center;align-items:center;text-align:center}
.slab{display:inline-block;padding:6px 34px 12px;font-family:"Anton",sans-serif;line-height:1.02;color:#000;transform:rotate(-3deg);box-shadow:12px 12px 0 #000;white-space:nowrap}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video></div>
<div id="flash" style="position:absolute;left:0;top:0;width:1080px;height:1920px;background:#fff;opacity:0"></div>
{slab}{slabs}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, hook to word {hook_to} ({hook_end:.2f}s, {len(hook_ws)} cuts), {len(ph)} phrases, {len(starts)} flashes')


if __name__ == '__main__':
    main()
