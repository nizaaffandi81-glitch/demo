#!/usr/bin/env python3
"""Style 67: transform before/after. The 'before' clip plays full-frame; at a chosen word a white divider with a round
handle swipes from right to left and reveals the 'after' clip underneath it (optionally stopping half-way for a
side-by-side compare). BEFORE / AFTER chips sit at the top, a big Montserrat result line can pop in once the reveal is
done, and heavy uppercase Montserrat captions run at the bottom.

Usage (from the project root):
  python3 scripts/make_67.py --words assets/words.json --content content/67.sample.json \
      --clip before.mp4 --clip2 after.mp4 [--out engine/e67.html]
--clip  is the BEFORE video, a file inside engine/. Its sound runs the whole video, words.json belongs to it and its
        ffprobe duration is the video length.
--clip2 is the AFTER video, a file inside engine/. It plays muted from its own 0 s at the moment the reveal starts,
        so it must be at least as long as what is left of the video after the reveal word.

CONTENT FILE (content.json). Every field is optional; {} reveals the after clip at the middle word.
Word numbers ("..._word") are 0-based indexes into words.json "words".
{
  "accent": "#ffb400",                 # handle, chip edge, result line and keywords (default amber)
  "reveal_at_word": 32,                # the swipe starts when this word is spoken (default: the middle word)
  "compare_until_word": 40,            # optional: the divider stops half-way (before left, after right) until this
                                       #   word, then finishes the swipe. Must be after reveal_at_word.
  "before_label": "Sebelum",           # top-left chip (default "BEFORE"), cut to 14 characters
  "after_label": "Selepas",            # top-right chip (default "AFTER"), cut to 14 characters
  "result_text": "2-3 tahun kemudian", # big line that pops in after the swipe is complete (default none);
                                       #   shrinks to fit one line, then is cut with "…"
  "keywords": ["tutup", "kos"]         # caption words shown in the accent colour (case/punctuation ignored)
}
The swipe takes 0.9 s (0.6 s to half-way when comparing, 0.5 s to finish). The reveal word must leave at least 1.5 s of
video after it.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                          path]).decode().strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--clip2', required=True)
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e67.html'))
    a = ap.parse_args()
    clips = []
    for c in (a.clip, a.clip2):
        c = os.path.basename(c)
        if not os.path.exists(os.path.join(ENGINE, c)): sys.exit(f'clip {c} must be in engine/')
        clips.append(c)
    DUR, DUR2 = (dur(os.path.join(ENGINE, c)) for c in clips)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    def widx(v, where):
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < N: fail(f'{where} must be a word number 0..{N - 1}, got {v!r}')
        return v

    def norm(t): return re.sub(r'^[^\w]+|[^\w]+$', '', str(t).lower())

    accent = CT.get('accent', '#ffb400')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ffb400", got {accent!r}')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}
    bl = cut(CT.get('before_label', 'BEFORE'), 14).upper() or 'BEFORE'
    al = cut(CT.get('after_label', 'AFTER'), 14).upper() or 'AFTER'
    result = ' '.join(str(CT.get('result_text', '')).split())

    # ---- reveal timing
    ri = widx(CT.get('reveal_at_word', N // 2), 'reveal_at_word')
    R0 = round(RAW[ri]['start'], 2)
    if DUR - R0 < 1.5: fail(f'reveal_at_word {ri} is too close to the end (needs 1.5 s after it); pick an earlier word')
    if DUR2 < DUR - R0 - .05:
        fail(f'reveal_at_word {ri} leaves {DUR - R0:.1f} s but clip2 is only {DUR2:.1f} s; pick a later reveal word')
    cu = CT.get('compare_until_word')
    if cu is not None:
        ci = widx(cu, 'compare_until_word')
        if ci <= ri: fail(f'compare_until_word must be after reveal_at_word ({ri})')
        C1 = round(RAW[ci]['start'], 2)
        if C1 - R0 < .8: fail(f'compare_until_word {ci} comes only {C1 - R0:.1f} s after the reveal; pick a later word (min 0.8 s)')
        C1 = min(C1, DUR - .6)
        sweep = [(R0, 50, .6, 'power3.out'), (C1, 0, .5, 'power2.inOut')]
    else:
        sweep = [(R0, 0, .9, 'power2.inOut')]
    DONE = round(sweep[-1][0] + sweep[-1][2], 2)

    # ---- words -> phrases (max 3 words: big uppercase captions)
    ws = []
    for w in RAW:
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 3): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p).upper()
        fs = min(fit(text, 78, 1900, .7, 40), fit(max((w['w'] for w in p), key=len), 78, 960, .74, 28))
        sp = ''.join(f'<span class="w" style="color:{accent if norm(w["w"]) in kw else "#fff"}">{esc(w["w"].upper())}</span> '
                     for w in p)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.8,opacity:0,duration:.16,ease:"back.out(2)"}},{s:.2f});\n'

    # ---- swipe: one proxy drives the clip-path and the divider together (seek-safe)
    js += ('const sw={p:100};const AF=document.getElementById("after"),DV=document.getElementById("divider");'
           'const draw=()=>{AF.style.clipPath="inset(0 0 0 "+sw.p+"%)";DV.style.left=(sw.p*10.8-4)+"px";'
           'DV.style.opacity=(sw.p>0.2&&sw.p<99.8)?1:0;};\n'
           'tl.set(sw,{p:100,onUpdate:draw},0);\n')
    for t, to, d, ease in sweep:
        js += f'tl.to(sw,{{p:{to},duration:{d},ease:"{ease}",onUpdate:draw}},{t});\n'
    js += (f'tl.fromTo("#chipA",{{y:-30,opacity:0}},{{y:0,opacity:1,duration:.3,ease:"power3.out",immediateRender:false}},{R0});\n'
           f'tl.to("#chipB",{{opacity:0,duration:.25}},{DONE});\n')

    res = ''
    if result and DONE + .3 < DUR:
        rf = fit(result, 96, 960, .66, 44); result = cut(result, int(960 / (rf * .66)))
        res = (f'<div class="clip res" id="res" data-start="{DONE}" data-duration="{DUR - DONE:.2f}" data-track-index="5">'
               f'<span style="font-size:{rf}px;color:{accent}">{esc(result.upper())}</span></div>')
        js += f'tl.from("#res span",{{scale:.6,opacity:0,duration:.35,ease:"back.out(1.8)"}},{DONE});\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
.full{{position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover}}
#after{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden;clip-path:inset(0 0 0 100%)}}
#divider{{position:absolute;top:0;left:1076px;width:8px;height:1920px;background:#fff;box-shadow:0 0 24px rgba(0,0,0,.5);opacity:0}}
#knob{{position:absolute;left:-46px;top:854px;width:100px;height:100px;border-radius:50%;background:#fff;border:8px solid {accent};display:flex;align-items:center;justify-content:center;font-family:"Montserrat",sans-serif;font-weight:900;font-size:52px;color:#111;letter-spacing:-2px}}
.chip{{position:absolute;top:130px;padding:14px 26px;background:rgba(0,0,0,.72);border-bottom:6px solid {accent};font-family:"Montserrat",sans-serif;font-weight:900;font-size:34px;letter-spacing:3px;color:#fff;white-space:nowrap}}
.res{{position:absolute;left:0;top:280px;width:1080px;text-align:center}}
.res span{{display:inline-block;font-family:"Montserrat",sans-serif;font-weight:900;line-height:1.1;white-space:nowrap;text-shadow:0 6px 0 rgba(0,0,0,.55),0 0 30px rgba(0,0,0,.5)}}
.cap{{position:absolute;left:0;top:1450px;width:1080px;height:300px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:980px;font-family:"Montserrat",sans-serif;font-weight:900;line-height:1.15;-webkit-text-stroke:3px #000;paint-order:stroke fill;text-shadow:0 6px 0 #000}}
.w{{display:inline-block;margin:0 8px}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="before" class="clip full" src="{esc(clips[0])}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" data-has-audio="true"></video>
<div id="after"><video id="after-v" class="clip full" src="{esc(clips[1])}" playsinline muted data-start="{R0}" data-duration="{DUR - R0:.3f}" data-track-index="1"></video></div>
<div id="divider"><div id="knob">&lsaquo;&rsaquo;</div></div>
<div class="chip" id="chipB" style="left:60px">{esc(bl)}</div>
<div class="chip" id="chipA" style="right:60px;opacity:0">{esc(al)}</div>
{res}
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, reveal {R0}s -> done {DONE}s')


if __name__ == '__main__':
    main()
