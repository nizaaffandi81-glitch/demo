"""Style 37 (blueprint look), VOICED story in the voice-first workflow: "mula dengan lima minit" (procrastination).
Not a list: an arc (hook, image, turn, rule, proof, task, payoff). Every scene is designed from scratch around what is said:
words appear as they are spoken and each drawing acts on a key word. Hard cuts, light and navy blueprint scenes alternate.
Order: script -> ElevenLabs clips voice/37v_s1..s7.mp3 -> make_words.py -> sync_words.py (voice/37v_words_sN.json) -> this file ->
make_m37.py -> hyperframes -> mix_voice.sh.   Run from video-templates/ :  python3 demos/37_tunda_voice_gen.py"""
import json, math
OFF = .25
CLIPS = [4.0, 5.84, 2.96, 3.92, 5.12, 4.64, 5.2]
DUR = [round(c + .7, 2) for c in CLIPS]
W = {i: json.load(open(f"voice/37v_words_s{i}.json"))["words"] for i in range(1, 8)}
at = lambda i, k: round(W[i][k]["start"] + OFF, 2)
INK, PAPER, BLUE, TEAL, ORANGE, GOLD, GREEN, RED, NAVY2 = "#1b2440", "#f5f8fd", "#2f5bea", "#0e9f9e", "#f08c00", "#fcc419", "#2b9348", "#e03131", "#7280b4"
CSS = (".t{position:absolute;font-family:var(--font);font-weight:900;white-space:nowrap;line-height:1.1;letter-spacing:-.01em} .f{position:absolute} svg{position:absolute;left:0;top:0;overflow:visible} &{transform-origin:50% 50%}")
def st(sel, frm, a, dur=.5, to=None, ease="back.out(1.8)", **kw):
    d = {"sel": sel, "from": frm, "at": round(a, 2), "dur": dur, "ease": ease}
    if to: d["to"] = to
    d.update(kw); return d
def pop(sel, a, dur=.45, ease="back.out(2)", **kw): return st(sel, {"scale": 0}, a, dur, ease=ease, **kw)
def draw(sel, L, a, dur, ease="power2.out"): return st(sel, {"strokeDashoffset": L}, a, dur, {"strokeDashoffset": 0}, ease)
def loop(sel, frm, to, start, dur, d, origin=None, ease="sine.inOut"):
    x = {"sel": sel, "from": frm, "to": to, "at": round(start, 2), "dur": dur, "ease": ease, "repeat": max(0, int((d - start - .05) / dur) - 1), "yoyo": True}
    if origin: x["origin"] = origin
    return x
def kb(d, k=.03): return {"sel": "&", "from": {"scale": 1}, "to": {"scale": 1 + k}, "at": 0, "dur": d, "ease": "none"}
def bg(dark):
    if dark: return "<div class='f' style='left:0;top:0;width:1080px;height:1080px;background-color:%s;background-image:linear-gradient(rgba(255,255,255,.09) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.09) 2px,transparent 2px),linear-gradient(rgba(255,255,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.04) 1px,transparent 1px);background-size:135px 135px,135px 135px,27px 27px,27px 27px'></div>" % INK
    return "<div class='f' style='left:0;top:0;width:1080px;height:1080px;background-color:%s;background-image:linear-gradient(#cdd8ee 2px,transparent 2px),linear-gradient(90deg,#cdd8ee 2px,transparent 2px),linear-gradient(#e4eaf6 1px,transparent 1px),linear-gradient(90deg,#e4eaf6 1px,transparent 1px);background-size:135px 135px,135px 135px,27px 27px,27px 27px'></div>" % PAPER
def caption(ci, lines, keys, ink, y=150, size=54):
    h, steps = "", []
    for li, idxs in enumerate(lines):
        sp = "".join(f"<span id='w{i}' style='display:inline-block;margin:0 .16em;color:{keys.get(i, ink)}'>{W[ci][i]['w']}</span>" for i in idxs)
        h += f"<div class='t' style='left:0;top:{y + li * round(size * 1.3)}px;width:1080px;text-align:center;font-size:{size}px;color:{ink}'>{sp}</div>"
        for i in idxs: steps.append(st(f"#w{i}", {"opacity": 0, "y": 14}, at(ci, i) - .04, .22, ease="power2.out"))
    return h, steps
def fig(p, x, gy, col, bgc, s=1.0):
    hr, hy, neck, sh, hip = 22 * s, gy - 212 * s, gy - 190 * s, gy - 165 * s, gy - 80 * s
    w = 9 if s >= .9 else 7
    k = f"stroke='{col}' stroke-width='{w}' stroke-linecap='round' fill='none'"
    return (f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='{p}g'><path id='{p}t' d='M{x} {neck:.0f} V{hip:.0f}' {k}/>"
            f"<path id='{p}a1' d='M{x} {sh:.0f} L{x - 34 * s:.0f} {sh + 62 * s:.0f}' {k}/><path id='{p}a2' d='M{x} {sh:.0f} L{x + 34 * s:.0f} {sh + 62 * s:.0f}' {k}/>"
            f"<path id='{p}l1' d='M{x} {hip:.0f} V{gy:.0f}' {k}/><path id='{p}l2' d='M{x} {hip:.0f} V{gy:.0f}' {k}/>"
            f"<circle id='{p}h' cx='{x}' cy='{hy:.0f}' r='{hr:.0f}' fill='{bgc}' stroke='{col}' stroke-width='{w}'/></g></svg>")
O = "50% 0%"
scenes = []
# ================= S1 (navy): the weight of "everything"
ci, d = 1, DUR[0]; ink = PAPER
h = bg(True)
cap, steps = caption(ci, [[0, 1, 2], [3, 4, 5, 6], [7, 8]], {1: GOLD, 5: ORANGE, 6: ORANGE, 8: GOLD}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><path d='M60 900 H1020' stroke='{PAPER}' stroke-width='7' stroke-linecap='round'/></svg>"
h += fig("a", 250, 900, PAPER, INK)
h += "<div id='pile' class='f' style='left:0;top:0;width:1080px;height:1080px;transform-origin:700px 900px'>"
boxes = [("kerja", 300, BLUE, 2), ("email", 260, ORANGE, 5), ("laporan", 300, TEAL, 6), ("kutipan", 240, GOLD, 7), ("semua", 280, BLUE, 8)]
for k, (lab, bw, c, wi) in enumerate(boxes):
    top = 900 - 84 * (k + 1); left = 700 - bw // 2 + (k % 2) * 14 - 7
    h += f"<div class='f' id='bx{k}' style='left:{left}px;top:{top}px;width:{bw}px;height:84px;background:{c};border:5px solid {PAPER};border-radius:12px;box-shadow:6px 7px 0 rgba(0,0,0,.35);color:{INK if c in (GOLD, ORANGE) else PAPER};font-family:var(--font);font-weight:900;font-size:34px;line-height:74px;text-align:center'>{lab}</div>"
    steps.append(st(f"#bx{k}", {"y": -110, "opacity": 0, "scale": .6}, at(ci, wi), .55, ease="back.out(1.6)"))
h += "</div>"
steps += [st("#ah", {"y": 0}, at(ci, 5), .35, {"y": 16}, "power2.out"), st("#aa1", {"rotation": 0}, at(ci, 5), .35, {"rotation": 14}, "power2.out", origin=O), st("#aa2", {"rotation": 0}, at(ci, 5), .35, {"rotation": -14}, "power2.out", origin=O),
          loop("#pile", {"rotation": -1.4}, {"rotation": 1.4}, at(ci, 8) + .5, .3, d), kb(d)]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S2 (light): the mountain, the flag, the hesitation
ci, d = 2, DUR[1]; ink = INK
h = bg(False)
cap, steps = caption(ci, [[0, 1, 2, 3], [4, 5, 6, 7, 8], [9, 10, 11]], {0: BLUE, 6: ORANGE, 9: RED, 11: RED}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><polygon id='mf' points='400,900 700,430 1000,900' fill='#dfe8fb'/><path id='mo' d='M400 900 L700 430 L1000 900 Z' fill='none' stroke='{INK}' stroke-width='8' stroke-linejoin='round' stroke-dasharray='1750'/>"
h += f"<path d='M60 900 H1020' stroke='{INK}' stroke-width='7' stroke-linecap='round'/><path id='ha' d='M1045 900 V440 M1030 465 L1045 440 L1060 465 M1030 875 L1045 900 L1060 875' stroke='{ORANGE}' stroke-width='6' stroke-linecap='round' stroke-linejoin='round' fill='none' stroke-dasharray='520'/>"
h += f"<g id='fl'><path d='M700 430 V335' stroke='{INK}' stroke-width='7' stroke-linecap='round'/><polygon id='fg' points='700,335 770,360 700,388' fill='{GOLD}' stroke='{INK}' stroke-width='6' stroke-linejoin='round'/></g>"
h += f"<path id='sl' d='M268 700 L690 345' stroke='{BLUE}' stroke-width='5' stroke-dasharray='12 12' stroke-linecap='round' fill='none'/></svg>"
h += fig("a", 240, 900, INK, PAPER)
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='stop'><circle cx='240' cy='560' r='46' fill='{RED}' stroke='{INK}' stroke-width='6'/><path d='M214 560 H266' stroke='{PAPER}' stroke-width='12' stroke-linecap='round'/></g></svg>"
steps += [draw("#mo", 1750, at(ci, 0), 1.3, "power2.inOut"), st("#mf", {"opacity": 0}, at(ci, 1) + .3, .8, {"opacity": 1}, "power2.out"), draw("#ha", 520, at(ci, 3), .8), pop("#fl", at(ci, 6), .5, origin="0% 100%"), draw("#sl", 500, at(ci, 6) + .1, .6),
          pop("#stop", at(ci, 9), .45, origin="50% 50%"), loop("#fg", {"rotation": -5}, {"rotation": 5}, at(ci, 6) + .6, .7, d, origin="0% 50%"),
          loop("#al2", {"rotation": 0}, {"rotation": -24}, at(ci, 10), .45, d, origin=O), loop("#stop", {"rotation": -6}, {"rotation": 6}, at(ci, 9) + .5, .35, d, origin="50% 50%"), kb(d)]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S3 (navy): not the peak, today
ci, d = 3, DUR[2]; ink = PAPER
h = bg(True)
cap, steps = caption(ci, [[0, 1, 2], [3, 4, 5, 6]], {2: ORANGE, 5: GOLD, 6: GOLD}, ink); h += cap
h += "<div id='world' class='f' style='left:0;top:0;width:1080px;height:1080px;transform-origin:250px 880px'>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><polygon id='mf' points='400,900 700,430 1000,900' fill='rgba(255,255,255,.10)'/><path d='M400 900 L700 430 L1000 900 Z' fill='none' stroke='{PAPER}' stroke-width='8' stroke-linejoin='round'/><path d='M60 900 H1020' stroke='{PAPER}' stroke-width='7' stroke-linecap='round'/>"
h += f"<g id='fl'><path d='M700 430 V335' stroke='{PAPER}' stroke-width='7' stroke-linecap='round'/><polygon points='700,335 770,360 700,388' fill='{GOLD}' stroke='{PAPER}' stroke-width='6' stroke-linejoin='round'/></g>"
h += f"<path id='x1' d='M672 330 L798 400' stroke='{RED}' stroke-width='12' stroke-linecap='round' stroke-dasharray='160'/><path id='x2' d='M798 330 L672 400' stroke='{RED}' stroke-width='12' stroke-linecap='round' stroke-dasharray='160'/>"
h += f"<ellipse id='ring' cx='250' cy='902' rx='120' ry='26' fill='none' stroke='{GOLD}' stroke-width='8' stroke-dasharray='700' stroke-linecap='round'/></svg>"
h += fig("a", 250, 900, PAPER, INK) + "</div>"
h += f"<div class='t' id='tag' style='left:120px;top:490px;padding:.1em .35em;background:{GOLD};color:{INK};font-size:48px;box-shadow:8px 8px 0 rgba(0,0,0,.4);transform-origin:0 50%'>HARI INI</div>"
steps += [draw("#x1", 160, at(ci, 2), .3), draw("#x2", 160, at(ci, 2) + .2, .3), st("#mf", {"opacity": 1}, at(ci, 3), .6, {"opacity": .2}, "power2.out"), st("#fl", {"opacity": 1}, at(ci, 3), .6, {"opacity": 0}, "power2.out"), st("#x1", {"opacity": 1}, at(ci, 3) + .1, .5, {"opacity": 0}, "power2.out"), st("#x2", {"opacity": 1}, at(ci, 3) + .1, .5, {"opacity": 0}, "power2.out"),
          draw("#ring", 700, at(ci, 5), .6), st("#tag", {"scale": 0, "rotation": -8}, at(ci, 5) + .1, .45, {"scale": 1, "rotation": -2}, "back.out(2)"),
          {"sel": "#world", "from": {"scale": 1}, "to": {"scale": 1.18}, "at": at(ci, 3), "dur": round(d - at(ci, 3) - .06, 2), "ease": "power2.inOut"}]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S4 (light): one step, five minutes
ci, d = 4, DUR[3]; ink = INK
h = bg(False)
cap, steps = caption(ci, [[0, 1, 2, 3, 4], [5, 6, 7, 8]], {3: ORANGE, 4: ORANGE, 5: BLUE, 6: BLUE}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><path d='M60 900 H1020' stroke='{INK}' stroke-width='7' stroke-linecap='round'/></svg>" + fig("a", 300, 900, INK, PAPER)
h += f"<div class='f' id='stp' style='left:400px;top:810px;width:170px;height:90px;background:{GOLD};border:6px solid {INK};border-radius:10px;box-shadow:7px 8px 0 rgba(27,36,64,.2);font-family:var(--font);font-weight:900;font-size:60px;line-height:78px;text-align:center;color:{INK}'>1</div>"
C = round(2 * math.pi * 150)
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><circle cx='790' cy='590' r='150' fill='#fff' stroke='{INK}' stroke-width='8'/><circle id='arc' cx='790' cy='590' r='150' fill='none' stroke='{BLUE}' stroke-width='26' stroke-linecap='round' stroke-dasharray='{C}' transform='rotate(-90 790 590)'/></svg>"
h += f"<div class='t' id='tm' style='left:640px;top:545px;width:300px;text-align:center;font-size:84px;color:{INK}'>5:00</div>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='ck'><circle cx='560' cy='820' r='34' fill='{GREEN}' stroke='{INK}' stroke-width='6'/><path d='M544 821 L556 833 L578 806' stroke='#fff' stroke-width='9' stroke-linecap='round' stroke-linejoin='round' fill='none'/></g></svg>"
steps += [pop("#stp", at(ci, 3), .45, origin="50% 100%"), st("#al2", {"rotation": 0}, at(ci, 4), .5, {"rotation": -58}, "power2.out", origin=O), pop("#tm", at(ci, 5), .4), draw("#arc", C, at(ci, 5), round(d - at(ci, 5) - .08, 2), "none"), pop("#ck", at(ci, 8), .4, origin="50% 50%"), kb(d, .025)]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S5 (navy): the fear shrinks, energy rises, he walks
ci, d = 5, DUR[4]; ink = PAPER
h = bg(True)
cap, steps = caption(ci, [[0, 1, 2, 3], [4, 5, 6], [7, 8, 9, 10]], {4: ORANGE, 6: ORANGE, 8: GOLD, 10: GOLD}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><path id='gd' d='M-80 900 H1160' stroke='{PAPER}' stroke-width='7' stroke-dasharray='34 26'/></svg>"
h += fig("a", 400, 900, PAPER, INK)
h += "<div id='cld' class='f' style='left:0;top:0;width:1080px;height:1080px;transform-origin:300px 560px'>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='cin'><circle cx='230' cy='580' r='70' fill='{NAVY2}' stroke='{PAPER}' stroke-width='6'/><circle cx='310' cy='540' r='90' fill='{NAVY2}' stroke='{PAPER}' stroke-width='6'/><circle cx='390' cy='590' r='65' fill='{NAVY2}' stroke='{PAPER}' stroke-width='6'/><rect x='215' y='585' width='190' height='70' fill='{NAVY2}'/><path d='M222 652 H395' stroke='{PAPER}' stroke-width='6' stroke-linecap='round'/><path d='M250 670 l-12 34 M310 670 l-12 34 M370 670 l-12 34' stroke='{ORANGE}' stroke-width='7' stroke-linecap='round'/></g></svg>"
h += f"<div class='t' id='tk' style='left:210px;top:552px;width:200px;text-align:center;font-size:44px;color:{PAPER}'>TAKUT</div></div>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><rect x='860' y='520' width='90' height='380' rx='45' fill='none' stroke='{PAPER}' stroke-width='7'/></svg>"
h += f"<div class='f' id='en' style='left:870px;top:530px;width:70px;height:360px;border-radius:35px;background:{GOLD};transform-origin:50% 100%'></div>"
for k in range(3): h += f"<div class='t' id='pl{k}' style='left:{868 + k * 26}px;top:470px;font-size:56px;color:{GOLD}'>+</div>"
steps += [{"sel": "#gd", "from": {"strokeDashoffset": 0}, "to": {"strokeDashoffset": -520}, "at": at(ci, 3), "dur": d - at(ci, 3) - .1, "ease": "none"},
          loop("#aa1", {"rotation": -22}, {"rotation": 22}, at(ci, 3), .5, d, O), loop("#aa2", {"rotation": 22}, {"rotation": -22}, at(ci, 3), .5, d, O), loop("#al1", {"rotation": 24}, {"rotation": -24}, at(ci, 3), .5, d, O), loop("#al2", {"rotation": -24}, {"rotation": 24}, at(ci, 3), .5, d, O),
          pop("#cin", at(ci, 4), .5, origin="50% 50%"), st("#cld", {"scale": 1, "x": 0, "y": 0, "opacity": 1}, at(ci, 6), .9, {"scale": .2, "x": -260, "y": -200, "opacity": 0}, "power2.in"),
          st("#en", {"scaleY": 0}, at(ci, 8), 1.2, ease="power2.out"), kb(d, .025)]
for k in range(3): steps.append({"sel": f"#pl{k}", "from": {"opacity": 0, "y": 40}, "to": {"opacity": 1, "y": -60 - k * 14}, "at": round(at(ci, 10) + k * .18, 2), "dur": .6, "ease": "power2.out"})
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S6 (light): tonight: one small task, a timer
ci, d = 6, DUR[5]; ink = INK
h = bg(False)
cap, steps = caption(ci, [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]], {0: BLUE, 3: ORANGE, 5: ORANGE, 8: BLUE, 9: BLUE}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='mn'><circle cx='900' cy='470' r='56' fill='{GOLD}' stroke='{INK}' stroke-width='6'/><circle cx='926' cy='452' r='50' fill='{PAPER}'/></g>"
for k, (sx, sy) in enumerate([(780, 430), (840, 380), (980, 540)]): h += f"<path id='s{k}' d='M{sx - 14} {sy} H{sx + 14} M{sx} {sy - 14} V{sy + 14}' stroke='{ORANGE}' stroke-width='6' stroke-linecap='round'/>"
h += "</svg>"
h += f"<div class='f' id='card' style='left:110px;top:500px;width:520px;height:400px;background:#fff;border:7px solid {INK};border-radius:22px;box-shadow:9px 10px 0 rgba(27,36,64,.18)'></div>"
for k in range(3):
    y = 570 + k * 100
    h += f"<div class='f' id='r{k}' style='left:150px;top:{y}px;width:440px;height:64px'><div class='f' style='left:0;top:6px;width:46px;height:46px;border:6px solid {INK};border-radius:9px'></div><div class='f' style='left:76px;top:20px;width:{[300, 360, 250][k]}px;height:20px;border-radius:10px;background:#cdd8ee'></div></div>"
h += f"<div class='f' id='hl' style='left:134px;top:556px;width:472px;height:92px;border:7px solid {GOLD};border-radius:16px;background:rgba(252,196,25,.18)'></div>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='alm'><path d='M730 640 l-40 -40 M870 640 l40 -40' stroke='{INK}' stroke-width='8' stroke-linecap='round'/><circle cx='690' cy='596' r='24' fill='{ORANGE}' stroke='{INK}' stroke-width='6'/><circle cx='910' cy='596' r='24' fill='{ORANGE}' stroke='{INK}' stroke-width='6'/><circle cx='800' cy='740' r='110' fill='#fff' stroke='{INK}' stroke-width='9'/><path d='M730 840 l-30 50 M870 840 l30 50' stroke='{INK}' stroke-width='9' stroke-linecap='round'/></g>"
h += f"<path id='hd' d='M800 740 V672' stroke='{BLUE}' stroke-width='9' stroke-linecap='round'/><circle cx='800' cy='740' r='9' fill='{INK}'/></svg>"
h += f"<div class='t' id='n5' style='left:700px;top:748px;width:200px;text-align:center;font-size:48px;color:{INK}'>5 min</div>"
steps += [pop("#mn", at(ci, 0), .5, origin="50% 50%")] + [pop(f"#s{k}", at(ci, 0) + .15 + k * .15, .35, origin="50% 50%") for k in range(3)]
steps += [st("#card", {"opacity": 0, "y": 40}, at(ci, 2) - .1, .5, ease="power3.out")] + [st(f"#r{k}", {"opacity": 0, "x": -40}, at(ci, 2) + .2 + k * .2, .4, ease="power3.out") for k in range(3)]
steps += [st("#hl", {"scale": 0, "opacity": 0}, at(ci, 3), .45), pop("#alm", at(ci, 6), .5, origin="50% 50%"), st("#hd", {"rotation": 0}, at(ci, 8), 1.0, {"rotation": 330}, "none", origin="50% 100%"), pop("#n5", at(ci, 8), .35),
          loop("#alm", {"rotation": -4}, {"rotation": 4}, at(ci, 9) + .4, .12, d, "50% 90%"), kb(d, .025)]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
# ================= S7 (navy): the alarm rings, he keeps going
ci, d = 7, DUR[6]; ink = PAPER
h = bg(True)
cap, steps = caption(ci, [[0, 1, 2, 3, 4], [5, 6, 7], [8, 9]], {1: GOLD, 2: GOLD, 5: ORANGE, 6: ORANGE, 9: GOLD}, ink); h += cap
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><polygon points='540,900 780,470 1020,900' fill='rgba(255,255,255,.10)'/><path d='M540 900 L780 470 L1020 900 Z' fill='none' stroke='{PAPER}' stroke-width='8' stroke-linejoin='round'/><path d='M60 900 H1020' stroke='{PAPER}' stroke-width='7' stroke-linecap='round'/>"
h += f"<path id='tr' d='M572 880 L772 495' stroke='{GOLD}' stroke-width='7' stroke-dasharray='4 16' stroke-linecap='round' fill='none'/><g id='fl'><path d='M780 470 V400' stroke='{PAPER}' stroke-width='6' stroke-linecap='round'/><polygon points='780,400 832,418 780,438' fill='{GOLD}' stroke='{PAPER}' stroke-width='5' stroke-linejoin='round'/></g>"
h += f"<g id='alm'><path d='M150 650 l-30 -30 M250 650 l30 -30' stroke='{PAPER}' stroke-width='7' stroke-linecap='round'/><circle cx='120' cy='620' r='18' fill='{ORANGE}'/><circle cx='280' cy='620' r='18' fill='{ORANGE}'/><circle cx='200' cy='730' r='86' fill='{INK}' stroke='{PAPER}' stroke-width='8'/><path d='M200 730 V680 M200 730 L236 748' stroke='{GOLD}' stroke-width='8' stroke-linecap='round'/><path d='M135 800 l-24 40 M265 800 l24 40' stroke='{PAPER}' stroke-width='8' stroke-linecap='round'/></g>"
h += f"<path id='rg1' d='M60 700 q-18 30 0 60 M30 680 q-34 50 0 100' stroke='{GOLD}' stroke-width='6' stroke-linecap='round' fill='none'/><path id='rg2' d='M340 700 q18 30 0 60 M370 680 q34 50 0 100' stroke='{GOLD}' stroke-width='6' stroke-linecap='round' fill='none'/></svg>"
h += "<div id='walker' class='f' style='left:0;top:0;width:1080px;height:1080px'>" + fig("a", 628, 744, PAPER, INK, .62) + "</div>"
h += f"<svg width='1080' height='1080' viewBox='0 0 1080 1080'><g id='pz'><rect x='660' y='600' width='12' height='44' rx='4' fill='{GOLD}'/><rect x='684' y='600' width='12' height='44' rx='4' fill='{GOLD}'/></g><polygon id='pl' points='664,596 664,648 712,622' fill='{GREEN}' stroke='{PAPER}' stroke-width='5' stroke-linejoin='round'/></svg>"
h += f"<div class='t' id='md' style='left:260px;top:940px;padding:.1em .4em;background:{GOLD};color:{INK};font-size:62px;box-shadow:10px 10px 0 rgba(0,0,0,.4)'>MULA DULU</div>"
steps += [pop("#alm", at(ci, 0), .45, origin="50% 90%"), loop("#alm", {"rotation": -7}, {"rotation": 7}, at(ci, 0) + .45, .11, 2.4, "50% 90%"),
          loop("#rg1", {"opacity": .2}, {"opacity": 1}, at(ci, 0) + .4, .22, 2.4), loop("#rg2", {"opacity": .2}, {"opacity": 1}, at(ci, 0) + .4, .22, 2.4),
          pop("#pz", at(ci, 5), .4, origin="50% 50%"), pop("#pl", at(ci, 7), .4, origin="50% 50%"), draw("#tr", 560, at(ci, 7), 2.3, "none"),
          {"sel": "#walker", "from": {"x": 0, "y": 0}, "to": {"x": 96, "y": -184}, "at": at(ci, 7), "dur": 2.3, "ease": "none"},
          loop("#aa1", {"rotation": -20}, {"rotation": 20}, at(ci, 7), .5, d, O), loop("#aa2", {"rotation": 20}, {"rotation": -20}, at(ci, 7), .5, d, O), loop("#al1", {"rotation": 22}, {"rotation": -22}, at(ci, 7), .5, d, O), loop("#al2", {"rotation": -22}, {"rotation": 22}, at(ci, 7), .5, d, O),
          st("#md", {"x": 1100, "skewX": -18}, at(ci, 9), .5, {"x": 0, "skewX": 0}, "power4.out"), loop("#fl", {"rotation": -4}, {"rotation": 4}, at(ci, 9), .6, d, "0% 100%"), kb(d, .025)]
scenes.append({"free": {"html": h, "css": CSS, "steps": steps}, "seconds": d, "in": "cut"})
json.dump({"scenes": scenes}, open("content/37.tunda_voice.json", "w"), ensure_ascii=False, indent=1)
starts, t = [], 0
for x in DUR: starts.append(round(t, 2)); t += x
print("total", round(t, 2), "starts", " ".join(map(str, starts)))
