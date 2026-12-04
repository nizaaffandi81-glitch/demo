#!/usr/bin/env python3
"""Style 80: cozy podcast. The clip sits in a rounded window inside a cream paper frame, warm-graded (soft sepia,
brown vignette, gentle moving film grain) with a very slow breathing zoom. A cream band on top carries the show
name and episode; soft topic chips fade in above the head; captions sit on a cream card in brown DM Serif Display
with the spoken word in terracotta. Everything fades softly. No audio is generated.

Usage (from the project root):
  python3 scripts/make_80.py --words assets/words.json --content content/80.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e80.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives the frame + captions only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#b5562f",                 # spoken word, episode chip, topic dot and keywords (default terracotta)
  "show": "Sembang Santai",            # show name in the top band (default: none), cut to 26 characters
  "episode": "EP 12",                  # small chip next to the show name (default: none), cut to 10 characters
  "keywords": ["tutup", "kos"],        # caption words shown underlined in the accent colour (case/punctuation ignored)
  "topics": [                          # soft chips above the head, in time order
    {"at_word": 0, "text": "Kenapa company tutup"}
  ]
}
Without show and episode the top band is as thin as the other frame edges. A topic chip shows from the start of
at_word until the next topic starts, at most 4 s (min 0.8 s). Topic text is cut to 34 characters and shrinks to fit.
"""
import argparse, html, json, math, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
CREAM, INK = '#f1e4cf', '#3b2416'
GRAIN = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' seed='7'/>"
         "<feColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 1.4 -.2'/></filter>"
         "<rect width='300' height='300' filter='url(%23n)'/></svg>")


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def jitter(i, k): return math.sin(i * 12.9898 + k * 78.233) * 43758.5453 % 1 * 2 - 1   # deterministic -1..1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e80.html'))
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

    accent = CT.get('accent', '#b5562f')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#b5562f", got {accent!r}')
    for f in ('show', 'episode'):
        if f in CT and not isinstance(CT[f], (str, int, float)): fail(f'"{f}" must be text')
    show, ep = cut(CT.get('show', ''), 26), cut(CT.get('episode', ''), 10).upper()
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    BAND = 190 if (show or ep) else 40                                         # window top edge

    # ---- words -> phrases (max 4 words; raw index kept)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    # ---- soft intro fade, breathing zoom (7 s in / 7 s out), grain jumps every 0.1 s
    js = 'tl.set("#a-roll",{transformOrigin:"50% 35%",scale:1},0);tl.fromTo("#veil",{opacity:1},{opacity:0,duration:.8,ease:"power1.out"},0);\n'
    t, k = 0.0, 0
    while t < DUR:
        d = min(7, DUR - t)
        js += f'tl.to("#a-roll",{{scale:{1.07 if k % 2 == 0 else 1.0},duration:{d:.2f},ease:"sine.inOut"}},{t:.2f});'
        t += 7; k += 1
    js += '\n'
    t, k = 0.0, 0
    while t < DUR:
        js += f'tl.set("#grain",{{x:{jitter(k, 1) * 150:.0f},y:{jitter(k, 2) * 150:.0f}}},{t:.2f});'
        t = round(t + .1, 2); k += 1
    js += '\n'

    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 58, 1600, .5, 34), fit(max((w['w'] for w in p), key=len), 58, 820, .55, 24))
        sp = ''.join(f'<span class="w{" kw" if norm(w["w"]) in kw else ""}" id="w{pi}_{k}">{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{opacity:0,duration:.3,ease:"power1.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            js += f'tl.to("#w{pi}_{k}",{{color:"{accent}",duration:.15}},{max(s, w["start"]):.2f});'
            nxt = p[k + 1]['start'] if k + 1 < len(p) else e
            if nxt < e: js += f'tl.to("#w{pi}_{k}",{{color:"{INK}",duration:.2}},{nxt:.2f});'
        js += '\n'

    # ---- topic chips
    T = CT.get('topics', [])
    if not isinstance(T, list): fail('"topics" must be a list')
    starts, prev = [], -1
    for n, tp in enumerate(T):
        w = f'topic {n}'
        if not isinstance(tp, dict) or not str(tp.get('text', '')).strip(): fail(f'{w}: needs "text"')
        i = widx(tp.get('at_word'), w + ' at_word')
        if i <= prev: fail(f'{w}: at_word must be after the previous topic ({prev})')
        prev = i; starts.append((round(RAW[i]['start'], 2), cut(tp['text'], 34)))
    tops = ''
    for n, (s, txt) in enumerate(starts):
        e = min(s + 4, starts[n + 1][0] if n + 1 < len(starts) else DUR, DUR)
        if e - s < .8: fail(f'topic {n}: shows only {e - s:.1f}s before the next topic; move at_word (min 0.8 s)')
        tops += (f'<div class="clip topic" id="tp{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4" style="top:{BAND + 40}px">'
                 f'<span class="tpin"><span class="dot" style="background:{accent}"></span>'
                 f'<span style="font-size:{fit(txt, 40, 760, .5, 26)}px">{esc(txt)}</span></span></div>\n')
        js += f'tl.from("#tp{n} .tpin",{{opacity:0,y:-14,duration:.6,ease:"power1.out"}},{s:.2f});'
        if e < DUR: js += f'tl.to("#tp{n} .tpin",{{opacity:0,duration:.4}},{max(s + .6, e - .4):.2f});'
        js += '\n'

    band = ''
    if show or ep:
        epc = f'<span class="ep" style="background:{accent}">{esc(ep)}</span>' if ep else ''
        sh = f'<span class="sn" style="font-size:{fit(show, 58, 760, .5, 34)}px">{esc(show)}</span>' if show else ''
        band = f'<div class="band" style="height:{BAND}px">{sh}{epc}</div>'
        js += 'tl.from(".band > *",{opacity:0,y:10,duration:.8,stagger:.15,ease:"power1.out"},.2);\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:{CREAM}}}
#win{{position:absolute;left:40px;top:{BAND}px;width:1000px;height:{1880 - BAND}px;border-radius:46px;overflow:hidden;background:#2a1a10;box-shadow:0 18px 40px rgba(59,36,22,.25)}}
#a-roll{{filter:sepia(.2) saturate(.9) contrast(.95) brightness(1.03)}}
.tint{{position:absolute;left:0;top:0;width:1000px;height:{1880 - BAND}px;background:radial-gradient(ellipse at 50% 38%,rgba(255,214,160,.08) 40%,rgba(70,40,20,.42) 100%)}}
#grain{{position:absolute;left:-200px;top:-200px;width:1400px;height:2300px;background-image:url("{GRAIN}");background-size:300px 300px;opacity:.13;mix-blend-mode:overlay}}
#veil{{position:absolute;left:0;top:0;width:1080px;height:1920px;background:{CREAM}}}
.band{{position:absolute;left:0;top:0;width:1080px;display:flex;align-items:center;justify-content:center;gap:22px;padding-top:6px;white-space:nowrap}}
.sn{{font-family:"DM Serif Display",serif;color:{INK};letter-spacing:.5px}}
.ep{{padding:8px 18px;border-radius:30px;font-family:"DM Serif Display",serif;font-size:28px;color:{CREAM};letter-spacing:2px}}
.topic{{position:absolute;left:0;width:1080px;height:90px;text-align:center}}
.tpin{{display:inline-flex;align-items:center;gap:16px;padding:14px 30px;border-radius:44px;background:rgba(247,238,223,.92);font-family:"DM Serif Display",serif;font-style:italic;color:{INK};white-space:nowrap;box-shadow:0 8px 24px rgba(59,36,22,.25)}}
.dot{{width:16px;height:16px;border-radius:50%}}
.cap{{position:absolute;left:0;top:1520px;width:1080px;height:280px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:900px;padding:20px 36px 24px;border-radius:30px;background:rgba(247,238,223,.95);box-shadow:0 12px 30px rgba(59,36,22,.3);font-family:"DM Serif Display",serif;line-height:1.2;color:{INK}}}
.w{{display:inline-block}}
.kw{{text-decoration:underline;text-decoration-color:{accent};text-decoration-thickness:4px;text-underline-offset:8px}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="win"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1000px;height:{1880 - BAND}px;object-fit:cover;object-position:50% 35%" data-has-audio="true"></video><div class="tint"></div><div id="grain"></div></div>
{band}
{tops}{caps}<div id="veil"></div></div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(starts)} topics, band {"on" if band else "off"}')


if __name__ == '__main__':
    main()
