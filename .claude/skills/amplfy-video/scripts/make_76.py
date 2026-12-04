#!/usr/bin/env python3
"""Style 76: dark podcast studio. A near-black studio with neon tubes and soft coloured glows, an "ON AIR" sign, one
big camera frame with a neon border that always shows whoever is speaking (it cuts and zooms in on the speaker at
every turn, then keeps pushing in slowly), a neon microphone drawing at the frame corner, the speaker's name tag, and
Montserrat Bold karaoke captions (the whole line is shown, the spoken word glows in the speaker's colour).
No audio is generated.

Usage (from the project root):
  python3 scripts/make_76.py --words assets/words.json --content content/76.sample.json \
      --clip talk-clip-sdr.mp4 [--clip2 cam2.mp4] [--out engine/e76.html]
--clip  a video inside engine/. Its ffprobe duration is the video length and ITS audio is the sound of the video;
        words.json belongs to that audio.
--clip2 optional second camera inside engine/ (same length as --clip; its audio is not used). With --clip2, turns of
        speaker A show --clip and turns of B show --clip2. Without --clip2, everything comes from --clip:
        with "split_crop": true (default) A is the LEFT half of the picture and B the RIGHT half (one wide camera
        with both people); with "split_crop": false the whole picture stays in the frame and the zoom pushes towards
        the left side for A and the right side for B.
Who speaks when comes ONLY from content "turns" (no audio diarization).

CONTENT FILE (content.json). Every field is optional; {} gives the studio + speaker A + karaoke captions.
Word numbers ("from_word") are 0-based indexes into words.json "words".
{
  "show": "Borak Bisnes",              # show name next to the ON AIR sign (default none), cut to 22 characters
  "split_crop": true,                  # single --clip only: true = left half / right half (default), false = whole picture
  "speakers": {                        # name tags (default: no tag) and neon colours
    "A": {"name": "Aiman", "role": "Host", "color": "#ff2bd6"},      # name cut to 22 chars, role to 30
    "B": {"name": "Dr. Sarah", "role": "Pakar bisnes", "color": "#22e6ff"}   # color default A magenta, B cyan
  },
  "turns": [                           # who is speaking; each turn lasts until the next one starts
    {"from_word": 0, "speaker": "A"},  # speaker is "A" or "B"; from_word strictly increasing
    {"from_word": 19, "speaker": "B"}
  ]
}
Words before the first turn (or all words when "turns" is missing) belong to speaker A. A turn switches at the start
of its from_word. Karaoke lines hold up to 6 words, never mix two speakers, and shrink to fit 2 lines.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
DEFCOL = {'A': '#ff2bd6', 'B': '#22e6ff'}
FX, FY, FW, FH = 70, 300, 940, 1080            # the camera frame


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def dur_of(p): return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())


MIC = ('<svg id="mic" width="170" height="300" viewBox="0 0 170 300" fill="none" stroke="#fff" stroke-width="7" '
       'stroke-linecap="round"><rect x="45" y="10" width="80" height="140" rx="40" fill="#14121c"/>'
       '<line x1="55" y1="55" x2="115" y2="55"/><line x1="55" y1="80" x2="115" y2="80"/><line x1="55" y1="105" x2="115" y2="105"/>'
       '<path d="M22 120 a63 63 0 0 0 126 0"/><line x1="85" y1="183" x2="85" y2="250"/><line x1="40" y1="285" x2="130" y2="285"/>'
       '<line x1="85" y1="250" x2="85" y2="285"/></svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--clip2')
    ap.add_argument('--out', default=os.path.join(ENGINE, 'e76.html'))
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
    if 'show' in CT and not isinstance(CT['show'], (str, int, float)): fail('"show" must be text')
    show = cut(CT.get('show', ''), 22)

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
        if not isinstance(c, str) or not HEX.match(c): fail(f'speakers.{k}.color must look like "#ff2bd6", got {c!r}')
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

    # ---- words -> karaoke lines (max 6 words; break at turn changes)
    ws = []
    for i, w in enumerate(RAW):
        if w['start'] >= DUR - .05: break
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t) and ws[-1]['spk'] == spk[i]:   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, spk=spk[i], start=w['start'], end=w['end'], brk=bool(re.search(r'[.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .5 or cur[-1]['brk'] or len(cur) >= 6 or w['spk'] != cur[-1]['spk']): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        c = col[p[0]['spk']]
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 66, 1840, .66, 36), fit(max((w['w'] for w in p), key=len), 66, 920, .7, 26))
        sp = ''.join(f'<span class="w" id="w{pi}_{j}">{esc(w["w"].upper())}</span> ' for j, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{max(e - s, .05):.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.9,opacity:0,duration:.2,ease:"back.out(2)"}},{s:.2f});\n'
        for j, w in enumerate(p):
            on = max(s, w['start'])
            off = max(on + .05, p[j + 1]['start']) if j + 1 < len(p) else None
            js += f'tl.set("#w{pi}_{j}",{{color:"{c}",textShadow:"0 0 18px {c},0 0 4px {c}"}},{on:.2f});'
            if off is not None and off < e:
                js += f'tl.set("#w{pi}_{j}",{{color:"#ffffff",textShadow:"0 2px 10px rgba(0,0,0,.8)"}},{off:.2f});'
        js += '\n'

    # ---- camera: one wrapper per speaker; at each turn cut to it, punch in, then a slow push until the next turn
    orig = {'A': '50% 35%', 'B': '50% 35%'} if (clip2 or split_crop) else {'A': '25% 40%', 'B': '75% 40%'}
    z0, z1, z2 = (1.16, 1.04, 1.1) if (clip2 or split_crop) else (1.45, 1.3, 1.36)
    for n, (t, k) in enumerate(SEG):
        o = 'B' if k == 'A' else 'A'
        end = SEG[n + 1][0] if n + 1 < len(SEG) else DUR
        js += (f'tl.set("#cam{k}",{{opacity:1}},{t});tl.set("#cam{o}",{{opacity:0}},{t});'
               f'tl.set("#tag{k}",{{opacity:1}},{t});tl.set("#tag{o}",{{opacity:0}},{t});'
               f'tl.fromTo("#cam{k}",{{scale:{z0}}},{{scale:{z1},duration:.45,ease:"power3.out",immediateRender:false}},{t});'
               f'tl.fromTo("#tag{k}",{{x:-60}},{{x:0,duration:.4,ease:"power3.out",immediateRender:false}},{t});'
               f'tl.set("#frame",{{borderColor:"{col[k]}",boxShadow:"0 0 50px {col[k]}99,inset 0 0 30px {col[k]}55"}},{t});'
               f'tl.set("#mic",{{stroke:"{col[k]}",color:"{col[k]}"}},{t});')
        if end - t > .6:
            js += f'tl.fromTo("#cam{k}",{{scale:{z1}}},{{scale:{z2},duration:{end - t - .45:.2f},ease:"none",immediateRender:false}},{t + .45:.2f});'
        js += '\n'
    js += 'tl.fromTo(".glow",{opacity:.65},{opacity:1,duration:2.5,ease:"sine.inOut",yoyo:true,repeat:%d},0);\n' % max(0, int(DUR / 2.5) - 1)

    cams, tags = '', ''
    for k in ('A', 'B'):
        if clip2:
            src, vl, vw = (clip if k == 'A' else clip2), 0, FW
        elif split_crop:
            src, vl, vw = clip, (0 if k == 'A' else -FW), FW * 2
        else:
            src, vl, vw = clip, 0, FW
        audio = 'data-has-audio="true"' if k == 'A' else 'muted data-has-audio="false"'
        cams += (f'<div class="cam" id="cam{k}" style="transform-origin:{orig[k]};opacity:{1 if k == SEG[0][1] else 0}">'
                 f'<video id="v{k}" class="clip" src="{esc(src)}" playsinline data-start="0" data-duration="{DUR}" '
                 f'data-track-index="{0 if k == "A" else 1}" {audio} style="position:absolute;left:{vl}px;top:0;width:{vw}px;'
                 f'height:{FH}px;object-fit:cover;object-position:50% 35%"></video></div>')
        if name[k] or role[k]:
            tags += (f'<div class="tag" id="tag{k}" style="border-color:{col[k]};box-shadow:0 0 24px {col[k]}88;opacity:0">'
                     f'<div class="nm">{esc(name[k])}</div>' + (f'<div class="rl" style="color:{col[k]}">{esc(role[k].upper())}</div>' if role[k] else '')
                     + '</div>')
        else:
            tags += f'<div id="tag{k}" style="opacity:0"></div>'

    showh = f'<div class="show">{esc(show.upper())}</div>' if show else ''
    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#07060c}}
.glow{{position:absolute;border-radius:50%;filter:blur(90px)}}
.tube{{position:absolute;top:240px;width:10px;height:1240px;border-radius:5px;background:#fff}}
#air{{position:absolute;left:{FX}px;top:130px;height:84px;display:flex;align-items:center;gap:24px;white-space:nowrap}}
.onair{{padding:14px 30px;border:4px solid #ff3355;border-radius:16px;font-family:"Montserrat",sans-serif;font-weight:700;font-size:34px;letter-spacing:6px;color:#ff3355;text-shadow:0 0 14px #ff3355;box-shadow:0 0 26px #ff335588,inset 0 0 16px #ff335555}}
.show{{font-family:"Montserrat",sans-serif;font-weight:700;font-size:34px;letter-spacing:3px;color:#fff;max-width:600px;overflow:hidden}}
#frame{{position:absolute;left:{FX}px;top:{FY}px;width:{FW}px;height:{FH}px;border:6px solid {col[SEG[0][1]]};border-radius:40px;overflow:hidden;background:#000}}
.cam{{position:absolute;left:0;top:0;width:{FW}px;height:{FH}px}}
.vign{{position:absolute;inset:0;background:linear-gradient(rgba(7,6,12,0) 60%,rgba(7,6,12,.85))}}
.tag{{position:absolute;left:{FX + 40}px;top:{FY + FH - 170}px;max-width:700px;padding:14px 28px;border:4px solid;border-radius:18px;background:rgba(7,6,12,.7);font-family:"Montserrat",sans-serif;font-weight:700;white-space:nowrap;overflow:hidden}}
.nm{{font-size:40px;color:#fff}}
.rl{{font-size:22px;letter-spacing:3px;margin-top:4px}}
#mic{{position:absolute;left:{FX + FW - 140}px;top:{FY + FH - 250}px;filter:drop-shadow(0 0 12px currentColor);color:#fff}}
.cap{{position:absolute;left:0;top:1480px;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:940px;font-family:"Montserrat",sans-serif;font-weight:700;line-height:1.25;color:rgba(255,255,255,.4)}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div class="glow" style="left:-260px;top:120px;width:760px;height:760px;background:{col["A"]}55"></div>
<div class="glow" style="left:560px;top:1000px;width:800px;height:800px;background:{col["B"]}55"></div>
<div class="tube" style="left:24px;box-shadow:0 0 18px 6px {col["A"]},0 0 60px 12px {col["A"]}88"></div>
<div class="tube" style="left:1046px;box-shadow:0 0 18px 6px {col["B"]},0 0 60px 12px {col["B"]}88"></div>
<div id="air"><div class="onair">ON AIR</div>{showh}</div>
<div id="frame">{cams}<div class="vign"></div></div>
{tags}
{MIC}
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} karaoke lines, turns {[(t, k) for t, k in SEG]}, '
          f'camera from {"--clip + --clip2" if clip2 else ("--clip halves" if split_crop else "--clip whole, side zoom")}')


if __name__ == '__main__':
    main()
