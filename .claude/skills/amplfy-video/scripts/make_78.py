#!/usr/bin/env python3
"""Style 78: podcast split top / bottom (9:16). Speaker A fills the top half and speaker B the bottom half, divided by
a thin dark seam. Whoever is speaking is highlighted: their half gets a coloured border and the "speaking" bars on its
name tag bounce, the other half dims. Inter captions sit in a dark pill on the seam between the two people, words light
up as they are spoken in the speaker's colour. No audio is generated.

Usage (from the project root):
  python3 scripts/make_78.py --words assets/words.json --content content/78.sample.json \
      --clip talk-clip-sdr.mp4 [--clip2 cam2.mp4] [--out engine/e78.html]
--clip  a video inside engine/. Its ffprobe duration is the video length and ITS audio is the sound of the video;
        words.json belongs to that audio.
--clip2 optional second camera inside engine/ (same length as --clip; its audio is not used). With --clip2, the top
        half shows --clip and the bottom half --clip2, each filling its half. Without --clip2, both halves come from
        --clip: with "split_crop": true (default) the top shows the LEFT half of the picture and the bottom the RIGHT
        half (one wide camera with both people); with "split_crop": false both halves show the whole picture.
Who speaks when comes ONLY from content "turns" (no audio diarization).

CONTENT FILE (content.json). Every field is optional; {} gives both halves + captions, everything speaker A.
Word numbers ("from_word") are 0-based indexes into words.json "words".
{
  "split_crop": true,                  # single --clip only: true = left half / right half (default), false = whole picture
  "speakers": {                        # name tags (default: no tag) and highlight colours
    "A": {"name": "Aiman", "role": "Host", "color": "#3b82f6"},      # name cut to 22 chars, role to 30
    "B": {"name": "Dr. Sarah", "role": "Pakar bisnes", "color": "#f97316"}   # color default A blue, B orange
  },
  "turns": [                           # who is speaking; each turn lasts until the next one starts
    {"from_word": 0, "speaker": "A"},  # speaker is "A" or "B"; from_word strictly increasing
    {"from_word": 19, "speaker": "B"}
  ]
}
Words before the first turn (or all words when "turns" is missing) belong to speaker A. A turn switches at the start
of its from_word. Captions hold up to 4 words, never mix two speakers, and shrink to stay on one line where possible.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
DEFCOL = {'A': '#3b82f6', 'B': '#f97316'}
HH, SEAM = 948, 24                              # half height, seam between halves
TOP = {'A': 0, 'B': HH + SEAM}


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def dur_of(p): return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--clip2')
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e78.html'))
    a = ap.parse_args()
    clip = os.path.basename(a.clip)
    if not os.path.exists(os.path.join(ENGINE, clip)): sys.exit(f'clip {clip} must be in engine/')
    clip2 = os.path.basename(a.clip2) if a.clip2 else None
    if clip2 and not os.path.exists(os.path.join(ENGINE, clip2)): sys.exit(f'clip2 {clip2} must be in engine/')
    DUR = dur_of(os.path.join(ENGINE, clip))
    if clip2 and abs(dur_of(os.path.join(ENGINE, clip2)) - DUR) > .5:
        print('note: --clip2 length differs from --clip; the video follows --clip', file=sys.stderr)
    RAW = json.load(open(a.words, encoding='utf-8'))['words']
    CT = json.load(open(a.content, encoding='utf-8'))
    if not isinstance(CT, dict): fail('the file must be a JSON object {...}')
    N = len(RAW)

    split_crop = CT.get('split_crop', True)
    if not isinstance(split_crop, bool): fail('"split_crop" must be true or false')

    # ---- speakers + turns
    SPK = CT.get('speakers', {})
    if not isinstance(SPK, dict): fail('"speakers" must be an object like {"A": {"name": "..."}, "B": {...}}')
    for k in SPK:
        if k not in ('A', 'B'): fail(f'speakers: only "A" and "B" are allowed, got {k!r}')
    name, role, col = {}, {}, {}
    for k in ('A', 'B'):
        s = SPK.get(k, {})
        if not isinstance(s, dict): fail(f'speakers.{k} must be an object like {{"name": "Aiman", "role": "Host"}}')
        for f in ('name', 'role'):
            if f in s and not isinstance(s[f], (str, int, float)): fail(f'speakers.{k}.{f} must be text')
        name[k] = cut(s.get('name', ''), 22); role[k] = cut(s.get('role', ''), 30)
        c = s.get('color', DEFCOL[k])
        if not isinstance(c, str) or not HEX.match(c): fail(f'speakers.{k}.color must look like "#3b82f6", got {c!r}')
        col[k] = c
    TR = CT.get('turns', [])
    if not isinstance(TR, list): fail('"turns" must be a list like [{"from_word": 0, "speaker": "A"}]')
    spk, prev = ['A'] * N, -1
    for n, t in enumerate(TR):
        if not isinstance(t, dict): fail(f'turn {n}: must be an object like {{"from_word": 0, "speaker": "A"}}')
        f = t.get('from_word')
        if not isinstance(f, int) or isinstance(f, bool) or not 0 <= f < N: fail(f'turn {n}: from_word must be a word number 0..{N - 1}, got {f!r}')
        if f <= prev: fail(f'turn {n}: from_word must be greater than the previous turn\'s ({prev})')
        if t.get('speaker') not in ('A', 'B'): fail(f'turn {n}: speaker must be "A" or "B", got {t.get("speaker")!r}')
        for i in range(f, N): spk[i] = t['speaker']
        prev = f
    SEG = []                                         # (start_s, speaker), merged, first at 0
    for i in range(N):
        if RAW[i]['start'] >= DUR - .05: break
        if not SEG: SEG.append((0.0, spk[i]))
        elif spk[i] != SEG[-1][1]: SEG.append((round(RAW[i]['start'], 2), spk[i]))
    if not SEG: SEG = [(0.0, 'A')]

    # ---- words -> phrases (max 4 words; break at turn changes)
    ws = []
    for i, w in enumerate(RAW):
        if w['start'] >= DUR - .05: break
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t) and ws[-1]['spk'] == spk[i]:   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, spk=spk[i], start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4 or w['spk'] != cur[-1]['spk']): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        c = col[p[0]['spk']]
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 58, 880, .58, 34), fit(max((w['w'] for w in p), key=len), 58, 880, .62, 24))
        sp = ''.join(f'<span class="w" id="w{pi}_{j}">{esc(w["w"])}</span> ' for j, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px;border-color:{c}">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.85,opacity:0,duration:.16,ease:"back.out(2)"}},{s:.2f});\n'
        for j, w in enumerate(p):
            on = max(s, w['start'])
            js += f'tl.set("#w{pi}_{j}",{{opacity:1,color:"{c}"}},{on:.2f});'
            if j + 1 < len(p): js += f'tl.set("#w{pi}_{j}",{{color:"#ffffff"}},{max(on + .05, p[j + 1]["start"]):.2f});'
        js += '\n'

    # ---- speaker highlight: border + speaking bars on, other half dimmed
    for n, (t, k) in enumerate(SEG):
        o = 'B' if k == 'A' else 'A'
        d = 0 if n == 0 else .25
        js += (f'tl.fromTo("#ring{k}",{{opacity:0}},{{opacity:1,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#dim{k}",{{opacity:.5}},{{opacity:0,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#ring{o}",{{opacity:1}},{{opacity:0,duration:{d},immediateRender:false}},{t});'
               f'tl.fromTo("#dim{o}",{{opacity:0}},{{opacity:.5,duration:{d},immediateRender:false}},{t});'
               f'tl.set("#eq{k}",{{opacity:1}},{t});tl.set("#eq{o}",{{opacity:.25}},{t});\n')
    # speaking bars bounce for the whole video (the inactive tag's bars are faded); finite repeat = seekable
    for k in ('A', 'B'):
        for b, per in enumerate((.36, .28, .44)):
            js += (f'tl.fromTo("#eq{k} i:nth-child({b + 1})",{{scaleY:.3}},{{scaleY:1,duration:{per},ease:"sine.inOut",'
                   f'yoyo:true,repeat:{max(1, int(DUR / per))}}},0);')
        js += '\n'

    halves = ''
    for k in ('A', 'B'):
        if clip2:
            src, vl, vw = (clip if k == 'A' else clip2), 0, 1080
        elif split_crop:
            src, vl, vw = clip, (0 if k == 'A' else -1080), 2160
        else:
            src, vl, vw = clip, 0, 1080
        audio = 'data-has-audio="true"' if k == 'A' else 'muted data-has-audio="false"'
        ty = 56 if k == 'A' else 140           # A tag near the top edge; B tag below the caption pill (clear of the app UI at the bottom)
        tag = ''
        if name[k] or role[k]:
            tag = (f'<div class="tag" style="top:{ty}px"><span class="eq" id="eq{k}" style="opacity:.25">'
                   + ''.join(f'<i style="background:{col[k]}"></i>' for _ in range(3)) + '</span>'
                   f'<span class="nm">{esc(name[k])}</span>' + (f'<span class="rl">{esc(role[k])}</span>' if role[k] else '') + '</div>')
        else:
            tag = f'<span id="eq{k}" style="display:none"><i></i><i></i><i></i></span>'
        halves += (f'<div class="half" style="top:{TOP[k]}px">'
                   f'<video id="v{k}" class="clip" src="{esc(src)}" playsinline data-start="0" data-duration="{DUR}" '
                   f'data-track-index="{0 if k == "A" else 1}" {audio} style="position:absolute;left:{vl}px;top:0;width:{vw}px;'
                   f'height:{HH}px;object-fit:cover;object-position:50% 35%"></video>'
                   f'<div class="dim" id="dim{k}"></div>{tag}'
                   f'<div class="ring" id="ring{k}" style="border-color:{col[k]}"></div></div>\n')

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#0a0a0c}}
.half{{position:absolute;left:0;width:1080px;height:{HH}px;overflow:hidden;background:#000}}
.dim{{position:absolute;inset:0;background:#000;opacity:.5}}
.ring{{position:absolute;inset:0;border:8px solid;opacity:0}}
.tag{{position:absolute;left:44px;max-width:990px;height:70px;padding:0 28px 0 22px;display:flex;align-items:center;gap:16px;background:rgba(255,255,255,.94);border-radius:35px;font-family:"Inter",sans-serif;white-space:nowrap;overflow:hidden}}
.nm{{font-weight:800;font-size:32px;color:#111}}
.rl{{font-weight:500;font-size:24px;color:#555}}
.eq{{display:flex;align-items:center;gap:4px;height:30px}}
.eq i{{display:block;width:6px;height:30px;border-radius:3px;transform-origin:50% 50%}}
.cap{{position:absolute;left:0;top:{HH + SEAM // 2 - 130}px;width:1080px;height:260px;display:flex;justify-content:center;align-items:center;text-align:center}}
.box{{max-width:960px;padding:14px 34px;border-radius:26px;border:4px solid;background:rgba(10,10,12,.88);font-family:"Inter",sans-serif;font-weight:800;line-height:1.2;color:#fff}}
.w{{opacity:.35}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
{halves}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, turns {[(t, k) for t, k in SEG]}, '
          f'halves from {"--clip + --clip2" if clip2 else ("--clip halves" if split_crop else "--clip whole")}')


if __name__ == '__main__':
    main()
