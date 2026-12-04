#!/usr/bin/env python3
"""Style 59: green-screen react. While the creator talks about a post or a news story, the frame drops the creator
to the lower part (top edge feathered) and a generated screenshot card (a generic social post or news card, no real
brand or logo) rises from behind them and sits above their head; a marker sweeps over the key phrase. Montserrat
captions: black text on white label boxes, keywords on accent boxes.

Usage (from the project root):
  python3 scripts/make_59.py --words assets/words.json --content content/59.sample.json \
      --clip talk-clip-sdr.mp4 [--out engine/e59.html]
--clip is a file inside engine/ (its ffprobe duration is the video length).

CONTENT FILE (content.json). Every field is optional; {} gives full-frame video with captions only.
Word numbers ("from_word", "to_word") are 0-based indexes into words.json "words".
{
  "accent": "#ff3d71",                # marker, keyword boxes, avatar/news colour (default pink)
  "keywords": ["tutup", "kos"],       # caption words put on accent boxes (case/punctuation ignored)
  "cards": [                          # screenshot cards, in time order, no overlaps
    {"type": "post", "from_word": 0, "to_word": 11, "author": "Ali Niaga",
     "text": "Company ni nampak gah tapi tutup juga...", "likes": "12K", "highlight": "tutup juga"},
    {"type": "news", "from_word": 32, "to_word": 45, "source": "BERITA TERKINI",
     "headline": "Syarikat besar tutup selepas 3 tahun", "text": "Kos operasi jadi punca utama.", "highlight": "tutup"}
  ]
}
post: "text" required; "author" (default "Pengguna"; the @handle is made from it), "likes" (default "2.4K").
news: "headline" required; "text" (optional sub line), "source" (label on the red bar, default "BERITA TERKINI").
"highlight": optional words copied exactly from the text/headline; a marker sweeps over them.
A card shows from the start of from_word until the start of word to_word+1 (or the end), at least 1.5 s.
Text rules: post text shrinks to fit 5 lines, headline 3 lines, sub line 2 lines, then cut with "…".
"""
import argparse, html, json, os, re, subprocess, sys

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
TOP = 760                       # in a card stretch the creator's video starts here
ICONS = ('<svg viewBox="0 0 24 24" width="38" height="38"><path d="M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11z" fill="{a}"/></svg>',
         '<svg viewBox="0 0 24 24" width="38" height="38"><path d="M4 5h16v11H9l-5 4z" fill="none" stroke="#6b7280" stroke-width="2.2" stroke-linejoin="round"/></svg>',
         '<svg viewBox="0 0 24 24" width="38" height="38"><path d="M14 4l7 7-7 7v-4c-6 0-9 2-11 6 0-7 4-11 11-12z" fill="none" stroke="#6b7280" stroke-width="2.2" stroke-linejoin="round"/></svg>')


def fail(msg): sys.exit('content error: ' + msg)
def esc(s): return html.escape(str(s))
def cut(s, n): s = str(s); return s if len(s) <= n else s[:n - 1] + '…'
def fit(text, max_px, width, em, min_px=0): return max(min_px, min(max_px, int(width / (max(len(str(text)), 1) * em))))
def clean(v): return ' '.join(str(v or '').split())


def color(v, where, default):
    if v is None: return default
    if not isinstance(v, str) or not HEX.match(v): fail(f'{where}: colour must look like "#ff3d71", got {v!r}')
    return v


def text_block(txt, best, lines, width, mn, hl, cid):
    """One wrapped text block: size so it fits `lines` lines, cut with … below mn; `hl` gets the marker span."""
    fs = fit(txt, best, width * lines, .6, mn)
    txt = cut(txt, int(width * lines / (fs * .6)))
    k = txt.lower().find(hl.lower()) if hl else -1
    body = esc(txt) if k < 0 else (esc(txt[:k]) + f'<span class="mk" id="{cid}">{esc(txt[k:k + len(hl)])}</span>' + esc(txt[k + len(hl):]))
    return fs, body, k >= 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--words', required=True); ap.add_argument('--content', required=True)
    ap.add_argument('--clip', required=True); ap.add_argument('--out', default=os.path.join(ENGINE, 'e59.html'))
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

    accent = color(CT.get('accent'), 'accent', '#ff3d71')
    kws = CT.get('keywords', [])
    if not isinstance(kws, list): fail('"keywords" must be a list of words')
    kw = {norm(k) for k in kws}

    # ---- cards -> split stretches
    C = CT.get('cards', [])
    if not isinstance(C, list): fail('"cards" must be a list')
    prev, SPL = -1, []
    for n, c in enumerate(C):
        w = f'card {n}'
        if not isinstance(c, dict) or c.get('type') not in ('post', 'news'): fail(f'{w}: "type" must be "post" or "news"')
        if c['type'] == 'post' and not clean(c.get('text')): fail(f'{w}: a post needs "text"')
        if c['type'] == 'news' and not clean(c.get('headline')): fail(f'{w}: a news card needs "headline"')
        f, to = widx(c.get('from_word'), w + ' from_word'), widx(c.get('to_word'), w + ' to_word')
        if to < f: fail(f'{w}: to_word must be >= from_word')
        if f <= prev: fail(f'{w}: overlaps the previous card (from_word must be > {prev})')
        c['s'] = round(RAW[f]['start'], 2); c['e'] = round(RAW[to + 1]['start'], 2) if to + 1 < N else DUR
        if c['e'] - c['s'] < 1.5: fail(f'{w}: lasts only {c["e"] - c["s"]:.1f}s; cover more words (min 1.5 s)')
        if SPL and prev + 1 == f: SPL[-1][1] = c['e']        # touching cards share one stretch
        else: SPL.append([c['s'], c['e']])
        prev = to

    def in_split(t): return any(s <= t < e for s, e in SPL)

    # ---- words -> phrases (max 4 words, never across a stretch edge; raw index kept)
    edges = sorted({x for st in SPL for x in st})
    ws = []
    for i, w in enumerate(RAW):
        t = re.sub(r'[,.?!…]+$', '', str(w['w'])).strip()
        if not t: continue
        if ws and re.fullmatch(r'\d+', ws[-1]['w']) and re.fullmatch(r'-\d+', t):   # whisper splits "2-3"
            ws[-1].update(w=ws[-1]['w'] + t, end=w['end']); continue
        ws.append(dict(w=t, i=i, start=w['start'], end=w['end'], brk=bool(re.search(r'[,.?!…]$', str(w['w'])))))
    ph, cur = [], []
    for w in ws:
        if cur and (w['start'] - cur[-1]['end'] > .3 or cur[-1]['brk'] or len(cur) >= 4
                    or any(cur[0]['start'] < b <= w['start'] for b in edges)): ph.append(cur); cur = []
        cur.append(w)
    if cur: ph.append(cur)

    caps, js = '', ''
    for pi, p in enumerate(ph):
        s = p[0]['start']
        e = min(ph[pi + 1][0]['start'], p[-1]['end'] + .4) if pi + 1 < len(ph) else DUR
        text = ' '.join(w['w'] for w in p)
        sp = in_split(s)
        fs = fit(text + 'xx', 58, 1000, .66, 26) if sp else min(fit(text, 66, 1800, .64, 40), fit(max((w['w'] for w in p), key=len), 66, 900, .7, 26))
        sp_ = ''.join(f'<span class="w{" kw" if norm(w["w"]) in kw else ""}">{esc(w["w"])}</span>' for w in p)
        caps += (f'<div class="clip cap" id="cap{pi}" data-start="{s:.2f}" data-duration="{e - s:.2f}" data-track-index="6" '
                 f'style="top:{1740 if sp else 1420}px"><div class="box{" one" if sp else ""}" style="font-size:{fs}px">{sp_}</div></div>\n')
        js += f'tl.from("#cap{pi} .box",{{scale:.85,opacity:0,duration:.16,ease:"back.out(2)"}},{s:.2f});\n'

    # ---- video layout per stretch
    js += 'tl.set("#a-roll",{top:0,height:1920,objectPosition:"50% 50%"},0);\n'
    for s, e in SPL:
        js += (f'tl.set("#a-roll",{{top:{TOP},height:{1920 - TOP},objectPosition:"50% 30%"}},{s});'
               f'tl.fromTo("#a-roll",{{y:120}},{{y:0,duration:.4,ease:"power3.out",immediateRender:false}},{s});\n')
        if e < DUR: js += f'tl.set("#a-roll",{{top:0,height:1920,objectPosition:"50% 50%"}},{e});\n'

    # ---- cards (behind the video: they rise from behind the creator)
    cards = ''
    for n, c in enumerate(C):
        s, e, hl = c['s'], c['e'], clean(c.get('highlight'))
        if c['type'] == 'post':
            author = cut(clean(c.get('author')) or 'Pengguna', 22)
            handle = cut('@' + (re.sub(r'[^a-z0-9]', '', author.lower()) or 'pengguna'), 18)
            fs, body, mk = text_block(clean(c['text']), 50, 5, 800, 30, hl, f'c{n}m')
            inner = (f'<div class="hd"><div class="av" style="background:linear-gradient(135deg,{accent},#ffb36b)">{esc(author[0].upper())}</div>'
                     f'<div><div class="an">{esc(author)}</div><div class="ah">{esc(handle)} · 2j</div></div></div>'
                     f'<div class="tx" style="font-size:{fs}px;-webkit-line-clamp:5">{body}</div>'
                     f'<div class="ft">{ICONS[0].format(a=accent)}<span>{esc(cut(clean(c.get("likes")) or "2.4K", 8))}</span>{ICONS[1]}{ICONS[2]}</div>')
        else:
            fs, body, mk = text_block(clean(c['headline']), 58, 3, 800, 34, hl, f'c{n}m')
            sub = clean(c.get('text'))
            sfs, sbody, smk = text_block(sub, 34, 2, 800, 26, '' if mk else hl, f'c{n}m')
            mk = mk or smk
            inner = (f'<div class="nb" style="background:{accent}">{esc(cut(clean(c.get("source")) or "BERITA TERKINI", 26).upper())}</div>'
                     f'<div class="im" style="background:linear-gradient(135deg,#1f2937,{accent})"><div class="sun"></div><div class="hill"></div></div>'
                     f'<div class="hl" style="font-size:{fs}px">{body}</div>'
                     + (f'<div class="sb" style="font-size:{sfs}px">{sbody}</div>' if sub else '') + '<div class="ah" style="margin-top:14px">Baru sahaja</div>')
        cards += (f'<div class="clip card" id="c{n}" data-start="{s}" data-duration="{e - s:.2f}" data-track-index="1">{inner}</div>\n')
        js += (f'tl.fromTo("#c{n}",{{y:520,rotation:-4}},{{y:0,rotation:0,duration:.6,ease:"power3.out",immediateRender:false}},{s:.2f});'
               f'tl.to("#c{n}",{{scale:1.03,duration:{max(.3, e - s - 1):.2f},ease:"none"}},{s + .6:.2f});'
               + (f'tl.fromTo("#c{n}m",{{backgroundSize:"0% 100%"}},{{backgroundSize:"100% 100%",duration:.45,ease:"power2.out",immediateRender:false}},{s + .8:.2f});' if mk else '')
               + (f'tl.to("#c{n}",{{y:620,duration:.3,ease:"power2.in"}},{e - .3:.2f});' if e < DUR else '') + '\n')

    css = f'''*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
#bd{{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:0;background:radial-gradient(circle at 50% 30%,#2a2f3a,#0d0f14 70%)}}
#a-roll{{z-index:2;-webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 170px);mask-image:linear-gradient(to bottom,transparent 0,#000 170px)}}
.card{{position:absolute;left:90px;top:110px;width:900px;max-height:700px;overflow:hidden;z-index:1;padding:40px 50px;border-radius:30px;background:#fff;box-shadow:0 24px 60px rgba(0,0,0,.5);font-family:"Montserrat",sans-serif;color:#111827}}
.hd{{display:flex;align-items:center;gap:20px;margin-bottom:24px}}
.av{{width:84px;height:84px;border-radius:50%;color:#fff;font-weight:800;font-size:40px;display:flex;align-items:center;justify-content:center}}
.an{{font-weight:800;font-size:34px;white-space:nowrap}}
.ah{{font-weight:800;font-size:26px;color:#6b7280;white-space:nowrap}}
.tx,.hl,.sb{{line-height:1.25;overflow:hidden;display:-webkit-box;-webkit-box-orient:vertical}}
.tx{{font-weight:800}}
.hl{{font-weight:800;-webkit-line-clamp:3}}
.sb{{font-weight:800;color:#4b5563;margin-top:12px;-webkit-line-clamp:2}}
.mk{{background-image:linear-gradient({accent}88,{accent}88);background-repeat:no-repeat;background-size:0% 100%;border-radius:6px;padding:0 4px}}
.ft{{display:flex;align-items:center;gap:14px;margin-top:26px;font-weight:800;font-size:28px;color:#6b7280}}
.ft svg+span{{margin-right:30px}}
.nb{{display:inline-block;color:#fff;font-weight:800;font-size:26px;letter-spacing:4px;padding:8px 18px;border-radius:8px;margin-bottom:22px}}
.im{{position:relative;height:220px;border-radius:18px;overflow:hidden;margin-bottom:24px}}
.sun{{position:absolute;right:90px;top:40px;width:90px;height:90px;border-radius:50%;background:rgba(255,255,255,.75)}}
.hill{{position:absolute;left:-60px;bottom:-140px;width:700px;height:260px;border-radius:50%;background:rgba(0,0,0,.35)}}
.cap{{position:absolute;left:0;width:1080px;z-index:3;display:flex;justify-content:center;text-align:center}}
.box{{max-width:1000px;font-family:"Montserrat",sans-serif;font-weight:800;line-height:1.45}}
.box.one{{white-space:nowrap}}
.w{{display:inline-block;margin:4px 5px;padding:2px 16px;border-radius:12px;background:#fff;color:#111}}
.w.kw{{background:{accent};color:#fff}}'''
    doc = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="gsap.min.js"></script>
<link rel="stylesheet" href="fonts.css"/>
<style>
{css}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<div id="bd"></div>
{cards}<video id="a-roll" class="clip" src="{esc(clip)}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;left:0;top:0;width:1080px;height:1920px;object-fit:cover" data-has-audio="true"></video>
{caps}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;
</script></body></html>
'''
    open(a.out, 'w', encoding='utf-8').write(doc)
    print(f'{a.out}: {DUR:.2f}s, {len(ph)} phrases, {len(C)} cards, stretches {SPL}')


if __name__ == '__main__':
    main()
