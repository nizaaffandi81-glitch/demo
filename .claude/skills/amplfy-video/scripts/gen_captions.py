#!/usr/bin/env python3
"""Generate the Hyperframes caption compositions (catalog styles 81-99) into ../engine/.
Usage: python3 gen_captions.py [words.json] [clip.mp4]   -> engine/s<NN>-<name>.html
  clip.mp4 = the SDR talking clip that sits in engine/ (default talk-clip-sdr.mp4); its length sets the video length.
Layout rule: face stays clear above y=950; captions live below it."""
import json, sys, os, html, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
WORDS = json.load(open(sys.argv[1] if len(sys.argv) > 1 else ROOT + '/assets/words.json', encoding='utf-8'))['words']
import subprocess
CLIP = sys.argv[2] if len(sys.argv) > 2 else 'talk-clip-sdr.mp4'
DUR = round(float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f'{ROOT}/engine/{CLIP}']).decode()), 2)
EMOJI = {'company': '🏢', 'hebat': '🔥', 'tutup': '❌', 'kos': '💸', 'goyang': '😬', 'wow': '😮', 'power': '💪', 'tahun': '📅', 'gah': '✨', 'sebab': '🤔'}
clean = lambda s: s.strip('.,?!…').strip('-')

# font, weight, size, color, hl(None|color|box), stroke(px,color), bg, chunk, reveal(chunk|word), anim, top, extra css, case
S = {
 81: ('karaoke-kuning', 'Montserrat', 800, 74, '#fff', 'color:#ffd23f', (8, '#000'), None, 4, 'chunk', 'pop', 1600, '', 'uppercase'),
 82: ('bold-tengah', 'Anton', 400, 150, '#fff', None, (14, '#000'), None, 2, 'word', 'pop', 1250, '', 'uppercase'),
 83: ('minimal-huruf-kecil', 'Inter', 400, 46, '#fff', None, None, None, 5, 'chunk', 'fade', 1700, 'letter-spacing:3px;text-shadow:0 2px 10px rgba(0,0,0,.7)', 'lowercase'),
 84: ('mesin-taip', 'Courier Prime', 700, 54, '#fff', None, None, 'rgba(0,0,0,.82)', 5, 'chars', 'none', 1640, '', 'none'),
 85: ('neon-glow', 'Tilt Neon', 400, 84, '#ffd1f0', None, None, None, 3, 'chunk', 'flicker', 1600, 'text-shadow:0 0 10px #ff2bd6,0 0 28px #ff2bd6,0 0 60px #29c5ff', 'uppercase'),
 86: ('bubble-comel', 'Fredoka', 700, 88, '#fff', None, (14, '#ff5fa8'), None, 3, 'word', 'bounce', 1580, '', 'none'),
 87: ('tulisan-tangan', 'Caveat', 700, 104, '#fff', None, None, None, 4, 'chunk', 'write', 1600, 'text-shadow:0 3px 12px rgba(0,0,0,.8)', 'none'),
 88: ('stabilo-highlight', 'Poppins', 700, 70, '#fff', 'box:#ffe14d', (6, '#000'), None, 4, 'chunk', 'pop', 1600, '', 'none'),
 89: ('kotak-hitam', 'Inter', 800, 62, '#fff', None, None, '#000', 5, 'chunk', 'none', 1640, '', 'none'),
 90: ('perkataan-melompat', 'Baloo 2', 800, 96, 'cycle', None, (10, '#000'), None, 3, 'word', 'jump', 1580, '', 'uppercase'),
 91: ('gegar-penekanan', 'Anton', 400, 124, '#fff', 'longest:#ff3b3b', (12, '#000'), None, 3, 'chunk', 'shake', 1560, '', 'uppercase'),
 92: ('serif-elegan', 'Playfair Display', 500, 64, '#fff', None, None, None, 5, 'chunk', 'slowfade', 1650, 'font-style:italic;text-shadow:0 2px 14px rgba(0,0,0,.8)', 'none'),
 93: ('teks-komik', 'Bangers', 400, 118, '#ffd23f', None, (12, '#d6202a'), None, 3, 'chunk', 'popshake', 1580, 'text-shadow:6px 6px 0 #000', 'uppercase'),
 94: ('dua-warna', 'Montserrat', 800, 84, '#fff', 'half:#ffd23f', (8, '#000'), None, 4, 'chunk', 'pop', 1590, '', 'uppercase'),
 95: ('tajuk-bertingkat', 'Bebas Neue', 400, 170, 'alt', None, (8, '#000'), None, 3, 'stack', 'slide', 1120, '', 'uppercase'),
 96: ('emoji-pop', 'Poppins', 700, 76, '#fff', None, (8, '#000'), None, 4, 'chunk', 'pop', 1600, '', 'none'),
 97: ('pil-pastel', 'Nunito', 800, 68, '#2b2b3c', None, None, 'pastel', 3, 'chunk', 'slide', 1620, '', 'none'),
 98: ('rumi-aksen-jawi', 'Amiri', 700, 80, '#fff', None, None, None, 4, 'chunk', 'slowfade', 1620, 'text-shadow:0 3px 14px rgba(0,0,0,.8)', 'none'),
 99: ('outline-tebal-ceria', 'Luckiest Guy', 400, 112, '#fff', None, (16, '#ff3d8b'), None, 2, 'chunk', 'zoompop', 1450, '', 'uppercase'),
}
PASTEL = ['#ffd1e8', '#d3f0ff', '#e4d9ff', '#d9f7d2', '#fff2b8']
CYCLE = ['#ffd23f', '#3ddc97', '#4dd9ff', '#ff5fa8', '#ff9f43']

def build(no):
    name, font, wt, size, color, hl, stroke, bg, n, reveal, anim, top, extra, case = S[no]
    chunks = []
    for i in range(0, len(WORDS), n):
        ws = WORDS[i:i + n]
        end = WORDS[i + n]['start'] if i + n < len(WORDS) else min(DUR, ws[-1]['end'] + 0.3)
        chunks.append((ws[0]['start'], end, ws))
    h = ''; js = ''
    for ci, (a, b, ws) in enumerate(chunks):
        longest = max(range(len(ws)), key=lambda k: len(clean(ws[k]['w'])))
        wh = ''
        for k, w in enumerate(ws):
            t = html.escape(clean(w['w'])); style = ''; cls = 'w'
            if color == 'cycle': style += f'color:{CYCLE[(ci * n + k) % 5]};'
            if color == 'alt': style += f"color:{'#fff' if k % 2 == 0 else '#ffd23f'};"
            if bg == 'pastel': style += f'background:{PASTEL[(ci * n + k) % 5]};'; cls += ' pill'
            if hl and hl.startswith('half') and k >= (len(ws) + 1) // 2: style += f'color:{hl.split(":")[1]};'
            if hl and hl.startswith('longest') and k == longest: style += f'color:{hl.split(":")[1]};'; cls += ' key'
            inner = t
            if reveal == 'chars': inner = ''.join(f'<i class="ch" id="c{ci}_{k}_{j}">{html.escape(c)}</i>' for j, c in enumerate(clean(w['w'])))
            em = ''
            if no == 96 and clean(w['w']).lower() in EMOJI: em = f'<em class="em" id="e{ci}_{k}">{EMOJI[clean(w["w"]).lower()]}</em>'
            block = 'display:block;' if reveal == 'stack' else ''
            wh += f'<span class="{cls}" id="w{ci}_{k}" style="{style}{block}">{inner}{em}</span> '
        h += f'<div class="clip cap" id="cap{ci}" data-start="{a:.2f}" data-duration="{max(b - a, .3):.2f}" data-track-index="3"><div class="box" id="box{ci}">{wh}</div></div>\n'
        sel = f'#cap{ci} .box'
        if anim == 'pop': js += f'tl.from("{sel}",{{scale:.7,opacity:0,duration:.2,ease:"back.out(2.2)"}},{a:.2f});\n'
        if anim == 'zoompop': js += f'tl.from("{sel}",{{scale:2.2,opacity:0,duration:.22,ease:"power3.out"}},{a:.2f});\n'
        if anim == 'fade': js += f'tl.from("{sel}",{{opacity:0,y:8,duration:.3}},{a:.2f});\n'
        if anim == 'slowfade': js += f'tl.from("{sel}",{{opacity:0,duration:.6}},{a:.2f});\n'
        if anim == 'slide': js += f'tl.from("#cap{ci} .w",{{x:-90,opacity:0,stagger:.08,duration:.25,ease:"power3.out"}},{a:.2f});\n'
        if anim == 'flicker': js += f'tl.from("{sel}",{{opacity:0,duration:.05,repeat:3,yoyo:true}},{a:.2f});\n'
        if anim == 'write': js += f'tl.fromTo("{sel}",{{clipPath:"inset(0 100% 0 0)"}},{{clipPath:"inset(0 0% 0 0)",duration:{min(.9, (b - a) * .8):.2f},ease:"none"}},{a:.2f});\n'
        if anim == 'popshake': js += f'tl.from("{sel}",{{scale:.6,opacity:0,duration:.18,ease:"back.out(3)"}},{a:.2f});tl.to("{sel}",{{x:6,duration:.04,repeat:5,yoyo:true}},{a + .2:.2f});\n'
        if anim == 'shake': js += f'tl.from("{sel}",{{opacity:0,duration:.08}},{a:.2f});tl.to("#cap{ci} .key",{{x:8,rotation:3,duration:.05,repeat:7,yoyo:true}},{a + .1:.2f});\n'
        for k, w in enumerate(ws):
            ws_t = w['start']; wid = f'#w{ci}_{k}'
            if reveal in ('word', 'stack'):
                js += f'tl.set("{wid}",{{opacity:0}},0);'
                if anim == 'jump': js += f'tl.fromTo("{wid}",{{opacity:0,y:-70}},{{opacity:1,y:0,duration:.3,ease:"bounce.out"}},{ws_t:.2f});\n'
                elif anim == 'bounce': js += f'tl.fromTo("{wid}",{{opacity:0,scale:.3}},{{opacity:1,scale:1,duration:.35,ease:"elastic.out(1,.5)"}},{ws_t:.2f});\n'
                elif anim == 'slide': js += f'tl.fromTo("{wid}",{{opacity:0,x:-120}},{{opacity:1,x:0,duration:.3,ease:"power3.out"}},{ws_t:.2f});\n'
                else: js += f'tl.fromTo("{wid}",{{opacity:0,scale:.5}},{{opacity:1,scale:1,duration:.15,ease:"back.out(2.5)"}},{ws_t:.2f});\n'
            if reveal == 'chars':
                L = len(clean(w['w'])); dur = max(w['end'] - ws_t, .1)
                for j in range(L):
                    js += f'tl.set("#c{ci}_{k}_{j}",{{opacity:1}},{ws_t + dur * j / L:.3f});'
                js += f'tl.set("#cap{ci} .ch",{{opacity:0}},{a:.2f});\n' if k == 0 else '\n'
            if hl and hl.startswith('color'): js += f'tl.to("{wid}",{{color:"{hl.split(":")[1]}",duration:.05}},{ws_t:.2f});\n'
            if hl and hl.startswith('box'):
                js += f'tl.to("{wid}",{{backgroundColor:"{hl.split(":")[1]}",color:"#111",webkitTextStrokeWidth:"0px",duration:.08}},{ws_t:.2f});\n'
            if no == 96 and f'#e{ci}_{k}' and clean(w['w']).lower() in EMOJI:
                js += f'tl.from("#e{ci}_{k}",{{scale:0,opacity:0,y:20,duration:.35,ease:"back.out(3)"}},{ws_t:.2f});\n'
    st = f'-webkit-text-stroke:{stroke[0]}px {stroke[1]};paint-order:stroke fill;' if stroke else ''
    boxbg = ''
    if bg and bg != 'pastel': boxbg = f'background:{bg};padding:14px 34px;border-radius:14px;'
    deco = ''
    if no == 98: deco = f'<div class="clip" data-start="0" data-duration="{DUR}" data-track-index="2" style="position:absolute;left:240px;width:600px;top:%dpx;height:4px;background:linear-gradient(90deg,transparent,#e6c15a,transparent)"></div><div class="clip" data-start="0" data-duration="{DUR}" data-track-index="2" style="position:absolute;left:240px;width:600px;top:%dpx;height:4px;background:linear-gradient(90deg,transparent,#e6c15a,transparent)"></div>' % (top - 14, top + 190)
    fam = font.replace(' ', '+')
    wspace = '0 12px' if bg == 'pastel' else '0 10px'
    out = f'''<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family={fam}:wght@{wt if wt != 400 else 400}&display=swap" rel="stylesheet"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:#000}}
.cap{{position:absolute;left:0;top:{top}px;width:1080px;min-height:190px;display:flex;justify-content:center;align-items:flex-start;text-align:center}}
.box{{max-width:1000px;font-family:"{font}",sans-serif;font-weight:{wt};font-size:{size}px;line-height:1.08;color:{color if color not in ('cycle', 'alt') else '#fff'};text-transform:{case};{st}{boxbg}{extra}}}
.w{{display:inline-block;margin:{wspace}}} .pill{{padding:6px 28px;border-radius:40px;-webkit-text-stroke:0;margin:8px 6px}}
.ch{{font-style:normal;opacity:0}} .em{{font-style:normal;margin-left:8px;display:inline-block;-webkit-text-stroke:0}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
<video id="a-roll" class="clip" src="{CLIP}" playsinline data-start="0" data-duration="{DUR}" data-track-index="0" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover" data-has-audio="true"></video>
{deco}{h}</div>
<script>
const tl=gsap.timeline({{paused:true}});
{js}window.__timelines["main"]=tl;
</script></body></html>'''
    fn = f'{ROOT}/engine/s{no}-{name}.html'
    open(fn, 'w', encoding='utf-8').write(out)
    return fn

if __name__ == '__main__':
    for no in S: print(build(no))
subprocess.run([sys.executable, f'{HERE}/make_offline.py'] + sorted(glob.glob(f'{ROOT}/engine/s[0-9][0-9]-*.html')), check=True)   # keep compositions self-contained
