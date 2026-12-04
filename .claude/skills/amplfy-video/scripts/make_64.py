#!/usr/bin/env python3
"""Style 64: live selling recap. Full-frame A-roll dressed as a live-stream replay: a blinking LIVE badge with a recap
label top-left, a flash-sale countdown chip top-right, yellow price tags that flash in over the chest (below the face,
above the captions) and big Bebas Neue captions with the spoken word in yellow.
No audio is generated (no price "ding" or countdown beeps): the clip's own sound is used.

Usage (from the project root):
  python3 scripts/make_64.py --words assets/words.json --content content/64.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e64.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives the LIVE badge + captions only.
Word numbers ("at_word") are 0-based indexes into words.json "words".
{
  "accent": "#ff2d55",                 # LIVE badge, old-price strike and keywords (default hot pink-red)
  "badge": "Recap live",               # text next to LIVE (default "Recap live"), cut to 18 characters
  "keywords": ["murah", "free"],       # caption words shown in the accent colour (case/punctuation ignored)
  "deals": [                           # price tags, in time order
    {"at_word": 5, "item": "Serum vitamin C", "price": "RM29", "was": "RM59"}   # item and was optional
  ],
  "countdown": {"at_word": 40, "label": "Promo tamat", "starts_at": "00:10:00"}   # all optional except at_word
}
A deal tag shows from the start of at_word until the next deal starts, at most 4 s (min 0.6 s). price is cut to
9 characters, was to 9, item to 30; the price shrinks for longer strings.
The countdown chip shows from at_word to the end and ticks down one second per real second from starts_at
("HH:MM:SS" or "MM:SS", default "00:10:00", label default "Promo tamat", cut to 16 characters). It never goes below 0.
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
YELLOW = '#ffd400'


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e64.html'))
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

    accent = CT.get('accent', '#ff2d55')
    if not isinstance(accent, str) or not HEX.match(accent): fail(f'accent: colour must look like "#ff2d55", got {accent!r}')
    badge = cut(CT.get('badge', 'Recap live'), 18).upper()
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- words -> phrases (max 3 words; raw index kept)
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 3): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    # ---- LIVE dot blink + slow push-in
    js = 'tl.set("#a-roll",{transformOrigin:"50% 30%",scale:1.0},0);\n'
    js += f'tl.to("#a-roll",{{scale:1.06,duration:{DUR:.2f},ease:"none"}},0);\n'
    t = .5
    while t < DUR:
        js += f'tl.set("#ldot",{{opacity:{0 if round(t / .5) % 2 else 1}}},{t:.2f});'
        t += .5
    js += '\n'

    caps = ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        fs = min(fit(text, 104, 1900, .42, 60), fit(max((w['w'] for w in p), key=len), 104, 960, .45, 40))
        sp = ''.join(f'<span class="w" id="w{pi}_{k}"{" style=" + chr(34) + "color:" + accent + chr(34) if norm(w["w"]) in kw else ""}>'
                     f'{esc(w["w"])}</span> ' for k, w in enumerate(p))
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6">'
                 f'<div class="box" style="font-size:{fs}px">{sp}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{y:30,opacity:0,duration:.1,ease:"power2.out"}},{s:.2f});\n'
        for k, w in enumerate(p):
            if norm(w['w']) in kw: continue
            js += f'tl.set("#w{pi}_{k}",{{color:"{YELLOW}"}},{max(s, w["start"]):.2f});'
            nxt = p[k + 1]['start'] if k + 1 < len(p) else e
            if nxt < e: js += f'tl.set("#w{pi}_{k}",{{color:"#ffffff"}},{nxt:.2f});'
        js += '\n'

    # ---- deal price tags
    D = CT.get('deals', [])
    if not isinstance(D, list): fail('"deals" must be a list')
    starts, prev = [], -1
    for n, d in enumerate(D):
        w = f'deal {n}'
        if not isinstance(d, dict) or not str(d.get('price', '')).strip(): fail(f'{w}: needs "price" (e.g. "RM29")')
        i = widx(d.get('at_word'), w + ' at_word')
        if i <= prev: fail(f'{w}: at_word must be after the previous deal ({prev})')
        for f in ('item', 'was'):
            if f in d and not isinstance(d[f], (str, int, float)): fail(f'{w}: "{f}" must be text')
        prev = i
        starts.append((round(RAW[i]['start'], 2), cut(d['price'], 9), cut(d.get('was', ''), 9), cut(d.get('item', ''), 30)))
    deals = ''
    for n, (s, price, was, item) in enumerate(starts):
        e = min(s + 4, starts[n + 1][0] if n + 1 < len(starts) else DUR, DUR)
        if e - s < .6: fail(f'deal {n}: shows only {e - s:.1f}s before the next deal; move at_word (min 0.6 s)')
        pfs = fit(price, 170, 600, .42, 90)
        it = (f'<div class="item" style="font-size:{fit(item, 46, 900, .42, 30)}px">{esc(item.upper())}</div>' if item else '')
        wv = f'<div class="was" style="text-decoration-color:{accent}">{esc(was.upper())}</div>' if was else ''
        deals += (f'<div class="clip deal" id="dl{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="4">{it}'
                  f'<div class="tagrow"><div class="ptag" id="pt{n}"><span class="price" style="font-size:{pfs}px">{esc(price.upper())}</span></div>{wv}</div></div>\n')
        js += (f'tl.from("#dl{n} .tagrow",{{x:-700,duration:.22,ease:"power3.out"}},{s:.2f});'
               f'tl.from("#dl{n} .price",{{scale:1.5,duration:.3,ease:"back.out(2)"}},{s + .2:.2f});')
        if item: js += f'tl.from("#dl{n} .item",{{y:40,opacity:0,duration:.2}},{s + .1:.2f});'
        for k in range(6):                                                     # price flash: tag blinks accent/yellow
            js += f'tl.set("#pt{n}",{{backgroundColor:"{accent if k % 2 == 0 else YELLOW}"}},{s + .3 + k * .12:.2f});'
        js += f'tl.to("#dl{n}",{{opacity:0,duration:.15}},{max(s, e - .15):.2f});\n'

    # ---- countdown chip
    cd = CT.get('countdown')
    cdh = ''
    if cd is not None:
        if not isinstance(cd, dict): fail('"countdown" must be an object like {"at_word": 40}')
        i = widx(cd.get('at_word'), 'countdown at_word')
        st = str(cd.get('starts_at', '00:10:00')).strip()
        m = re.fullmatch(r'(?:(\d{1,2}):)?([0-5]?\d):([0-5]\d)', st)
        if not m: fail(f'countdown starts_at must look like "00:10:00" or "10:00", got {st!r}')
        total = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        s = round(RAW[i]['start'], 2)
        lab = cut(cd.get('label', 'Promo tamat'), 16).upper()
        cdh = (f'<div class="clip cd" id="cd" data-start="{s}" data-duration="{DUR - s:.2f}" data-track-index="5">'
               f'<div class="cdl">{esc(lab)}</div><div class="cdt" id="cdt">{total // 3600:02d}:{total // 60 % 60:02d}:{total % 60:02d}</div></div>\n')
        js += (f'tl.from("#cd",{{x:420,duration:.3,ease:"power3.out"}},{s:.2f});'
               f'const cdv={{v:0}};tl.to(cdv,{{v:{DUR - s:.2f},duration:{DUR - s:.2f},ease:"none",onUpdate:()=>{{'
               f'const r=Math.max(0,{total}-Math.floor(cdv.v)),p=n=>String(n).padStart(2,"0");'
               'document.getElementById("cdt").textContent=p(Math.floor(r/3600))+":"+p(Math.floor(r/60)%60)+":"+p(r%60);'
               f'}}}},{s:.2f});\n')
        t = s + 1
        while t < DUR - .05:                                                   # tiny pulse on every tick
            js += f'tl.fromTo("#cdt",{{scale:1.12}},{{scale:1,duration:.25,ease:"power2.out",immediateRender:false}},{t:.2f});'
            t += 1
        js += '\n'

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#cam{{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}}
.shade{{position:absolute;left:0;width:1080px;pointer-events:none}}
.live{{position:absolute;left:56px;top:110px;display:flex;align-items:stretch;font-family:"Bebas Neue",sans-serif;font-size:46px;letter-spacing:2px;line-height:1}}
.live .l{{display:flex;align-items:center;gap:12px;padding:10px 20px 6px;background:{accent};color:#fff;border-radius:10px 0 0 10px}}
.live .r{{padding:10px 20px 6px;background:rgba(0,0,0,.72);color:#fff;border-radius:0 10px 10px 0;white-space:nowrap}}
#ldot{{width:16px;height:16px;border-radius:50%;background:#fff;margin-top:-4px}}
.cd{{position:absolute;right:56px;top:104px;padding:10px 22px 8px;background:{YELLOW};color:#111;border-radius:12px;text-align:center;font-family:"Bebas Neue",sans-serif;line-height:1;box-shadow:0 8px 0 rgba(0,0,0,.35)}}
.cdl{{font-size:28px;letter-spacing:2px}}
.cdt{{font-size:64px;letter-spacing:2px}}
.deal{{position:absolute;left:56px;top:1236px;width:968px;height:250px;font-family:"Bebas Neue",sans-serif;line-height:1}}
.item{{display:inline-block;padding:8px 18px 4px;background:#111;color:#fff;letter-spacing:2px;margin-bottom:10px;max-width:968px;white-space:nowrap;overflow:hidden}}
.tagrow{{display:flex;align-items:center;gap:26px}}
.ptag{{position:relative;padding:14px 46px 4px 34px;background:{YELLOW};clip-path:polygon(0 0,88% 0,100% 50%,88% 100%,0 100%);transform:rotate(-3deg);box-shadow:0 10px 0 rgba(0,0,0,.3)}}
.price{{display:inline-block;color:#111;letter-spacing:1px;white-space:nowrap}}
.was{{font-size:84px;color:#fff;text-decoration:line-through;text-decoration-thickness:5px;text-shadow:0 4px 0 rgba(0,0,0,.6);white-space:nowrap}}
.cap{{position:absolute;left:0;top:1536px;width:1080px;height:260px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:980px;font-family:"Bebas Neue",sans-serif;line-height:1.02;color:#fff;letter-spacing:1px;text-shadow:0 6px 0 #000,0 0 18px rgba(0,0,0,.6)}}
.w{{display:inline-block}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="cam"><video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video></div>
<div class="shade" style="top:0;height:320px;background:linear-gradient(rgba(0,0,0,.45),rgba(0,0,0,0))"></div>
<div class="shade" style="top:1420px;height:500px;background:linear-gradient(rgba(0,0,0,0),rgba(0,0,0,.5))"></div>
<div class="live"><div class="l"><span id="ldot"></span>LIVE</div><div class="r">{esc(badge)}</div></div>
{cdh}{deals}{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(starts)} deals, countdown {"on" if cdh else "off"}')


if __name__ == '__main__':
    main()
