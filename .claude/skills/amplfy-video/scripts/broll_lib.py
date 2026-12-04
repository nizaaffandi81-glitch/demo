"""Shared b-roll cutaways for the motion styles: icons / timeline / route, drawn in each style's own look.

Content field (same in every style):
  "broll": {"type": "icons",    "items":  [{"icon": "clove", "label": "Cengkih"}, ...],   2-4, label required
                                "link": "arrow" | "plus" | "none"}                        default "none"
           {"type": "timeline", "points": [{"year": "1602", "label": "VOC ditubuhkan"}, ...]}   2-5, year optional
           {"type": "route",    "points": [{"label": "Belanda"}, {"label": "Melaka", "year": "1641"}, ...],  2-5
                                "ship": true}                                              default true
  icons: spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea
           {"type": "custom",   "html": "<div id='a' ...>", "css": "#a{...}", "steps": [{"sel": "#a", "from": {"opacity": 0, "y": 40}, "at": 0.4, "dur": 0.6, "ease": "power3.out"}, ...]}
  custom = FREEFORM cutaway: you design any visual (bar chart, versus, checklist, flow, map, big stat, counter, diagram...) on a
  900x600 canvas, in the style's own look. See "CUSTOM CUTAWAYS" at the bottom of this docstring.
Timing: first element ~0.35 s into the scene, the last by 72% of it. Deterministic, paused-GSAP only, no CSS keyframes.
Optional: set br['times'] (after validate_broll) to a list of per-item starts in seconds from s; used instead of the spread.
The returned js already hides its own elements at t=0 (gsap.set + tl.set), so it works with or without a style's own prelude.

Hookup recipe (a style's make_mNN.py; scripts/ is on sys.path when run as python3 scripts/make_mNN.py):
  from broll_lib import validate_broll, render_broll
  THEME = dict(font='"Poppins",sans-serif', ink='#ffffff', accent='#ff7a1a', accent2='#ffb36b', card='#2a1a12')
  # parser:  broll = validate_broll(sc['broll'], f'{w} "broll"') if sc.get('broll') is not None else None
  # builder: bh, bcss, bjs = render_broll(broll, si, s, d, THEME, (90, 390, 900, 600)); inner += bh; js += bjs
  # page:    put bcss once inside <style> (same string every call; '' when no scene has b-roll)
Also: "chart OR broll OR number" check in the parser, and +2.4 s in the default scene length like make_m14.py.

CUSTOM CUTAWAYS ("type": "custom"). Make each scene's visual DIFFERENT and fitted to what is being said; never repeat the same layout in
consecutive scenes. Fields:
  html   markup inside the 900x600 canvas (max 6000 chars). Position things absolutely (left/top/width/height in px) inside it. Give
         every element you animate an id or class. Allowed: div span svg path rect circle line polyline polygon text g p b i img(data: only).
  css    optional rules for your html (max 4000 chars); every selector is auto-scoped to this cutaway. Use var(--ink) var(--accent)
         var(--accent2) var(--card) var(--warm) var(--gold) var(--line) var(--font) so it matches the style. Built-in helper classes:
         .br-v (centred label, set left/top/width/font-size), .br-tile (card), .br-dot, .br-track.
  steps  list (max 40) of animations: {"sel": "#a" or ".bar" ("&" = the whole cutaway), "from": {...}, "to": {...} optional, "at": seconds
         from the scene start, "dur": seconds, "ease": gsap ease}. Animatable keys: x y scale scaleX scaleY rotation opacity clipPath
         (only "inset(...)" values). If "to" is missing the element ends at rest (x,y 0, scale 1, opacity 1, clipPath open).
         Everything must start hidden/offscreen via "from" so it appears when its step runs. at+dur must fit inside the scene.
  Rotating/scaling an SVG element (circle, g, path)? Give the step "origin": "50% 50%" (or "50% 100%" for a tree sway) so it turns around its own
  centre; without it SVG shapes turn around the top-left corner of the canvas. HTML divs already turn around their centre.
  Idle loops: add "repeat": N (extra loops, 0-60) and "yoyo": true to a step to sway, pulse, bob or drift for as long as the scene runs
  (at + dur x (repeat+1) must fit in the scene). Do not put an idle step on an element that also has an entrance step: wrap it instead.
  Rules: no scripts, no external URLs/fonts/images, no CSS animations or @rules, no Math.random; text >= 28px and short; stay inside
  900x600. Bar/column growth: use "scaleY" (set transform-origin in css), not height.

THEME keys (all optional; colours are hex). Unset colour keys are mixed from card/ink/accent:
  font, ink (labels, icon dark), accent (years, track fill, dots, route path, last pin), accent2, warm, gold, ok (icon fills),
  card (tile/dot fill, icon cut-outs), card_line, line (track), muted (arrow/plus), paper, paper_dot, paper_line, wave (route panel),
  shadow (tile box-shadow css), drop (pin filter css), glow (colour -> drop-shadow glow on icons/track/dots/path),
  radius (tile corner as fraction of tile, .16), stroke (line width multiplier, 1), ease_in (replaces the back.out pops),
  label_weight (800), year_weight (900), tracking ('-.01em'), icon_mode 'flat' | 'outline' | 'glow',
  measure (optional fn(text, px, weight) -> px width; default is a conservative em estimate).
box = (x, y, w, h) px in the 1080x1080 frame; the cutaway is laid out on a 900x600 canvas scaled uniformly into it.
"""
import html, json, math, re

ICON_NAMES = 'spice clove nutmeg coin ship flag anchor cannon map building people chart star check clock globe cart phone idea'.split()


def _die(msg):
    raise SystemExit('content error: ' + msg)


def validate_broll(b, bw):
    if not isinstance(b, dict): _die(f'{bw}: must be an object like {{"type": "icons", "items": [...]}}')
    typ = str(b.get('type', '')).strip().lower()
    if typ == 'custom': return _validate_custom(b, bw)
    if typ not in ('icons', 'timeline', 'route', 'custom'): _die(f'{bw}: "type" must be "icons", "timeline", "route" or "custom"')
    key, hi = ('items', 4) if typ == 'icons' else ('points', 5)
    pts = b.get(key)
    if not isinstance(pts, list) or not 2 <= len(pts) <= hi: _die(f'{bw}: "{key}" must be a list of 2-{hi} objects')
    out = []
    for j, it in enumerate(pts, 1):
        iw = f'{bw} {key[:-1]} {j}'
        if not isinstance(it, dict) or not str(it.get('label', '')).strip(): _die(f'{iw}: needs non-empty "label"')
        e = {'label': ' '.join(str(it['label']).split())}
        if typ == 'icons':
            ic = str(it.get('icon', '')).strip().lower()
            if ic not in ICON_NAMES: _die(f'{iw}: "icon" must be one of {" ".join(ICON_NAMES)}')
            e['icon'] = ic
        else:
            e['year'] = ' '.join(str(it['year']).split()) if it.get('year') not in (None, '') else ''
        out.append(e)
    r = {'type': typ, 'pts': out}
    if typ == 'icons':
        r['link'] = str(b.get('link', 'none')).strip().lower()
        if r['link'] not in ('arrow', 'plus', 'none'): _die(f'{bw}: "link" must be "arrow", "plus" or "none"')
    if typ == 'route':
        r['ship'] = b.get('ship', True)
        if not isinstance(r['ship'], bool): _die(f'{bw}: "ship" must be true or false')
    return r

_BAD_MARKUP = re.compile(r'<\s*(script|iframe|object|embed|link|meta|style|form|input|button|video|audio)\b|\bon\w+\s*=|javascript:|srcdoc|@import|@keyframes|@font-face|Math\.random|position\s*:\s*fixed|(?<!data:image)\burl\s*\(\s*[\'"]?\s*(https?:|//)|\bhttps?://|animation\s*:|animation-name', re.I)
_ANIM_KEYS = {'x', 'y', 'scale', 'scaleX', 'scaleY', 'rotation', 'opacity', 'clipPath', 'skewX', 'skewY', 'rotationX', 'rotationY', 'strokeDashoffset', 'blur',
              'borderRadius', 'width', 'height', 'fontSize', 'letterSpacing', 'backgroundColor', 'color', 'fill', 'stroke'}
_COLOR_KEYS = {'backgroundColor', 'color', 'fill', 'stroke'}
_NEEDS_TO = {'borderRadius', 'width', 'height', 'fontSize', 'letterSpacing'} | _COLOR_KEYS   # no resting value known: "to" must give it
_REST = {'x': 0, 'y': 0, 'scale': 1, 'scaleX': 1, 'scaleY': 1, 'rotation': 0, 'opacity': 1, 'clipPath': 'inset(0% 0% 0% 0%)', 'skewX': 0, 'skewY': 0,
         'rotationX': 0, 'rotationY': 0, 'strokeDashoffset': 0, 'blur': 0}


def _scope_sel(sel, p, bw):
    out = []
    for one in sel.split(','):
        one = one.strip()
        if not one: _die(f'{bw}: empty selector')
        if '"' in one or '{' in one or '}' in one or ';' in one: _die(f'{bw}: bad selector {one!r}')
        out.append(f'#{p}' if one == '&' else f'#{p} {one}')
    return ','.join(out)


def _validate_custom(b, bw):
    h = b.get('html')
    if not isinstance(h, str) or not h.strip(): _die(f'{bw}: custom needs "html" (markup for the 900x600 canvas)')
    if len(h) > 14000: _die(f'{bw}: "html" is {len(h)} characters; keep it under 14000')
    css = b.get('css', '')
    if not isinstance(css, str) or len(css) > 8000: _die(f'{bw}: "css" must be text under 8000 characters')
    for name, txt in (('html', h), ('css', css)):
        m = _BAD_MARKUP.search(txt)
        if m: _die(f'{bw}: "{name}" contains something not allowed ({m.group(0).strip()[:24]!r}): no scripts, external links, CSS animations or @rules')
    if '@' in css: _die(f'{bw}: "css" may not contain @rules (use plain rules only)')
    steps = b.get('steps')
    if not isinstance(steps, list) or not 1 <= len(steps) <= 90: _die(f'{bw}: "steps" must be a list of 1-90 animation steps')
    out = []
    for i, st in enumerate(steps, 1):
        sw = f'{bw} step {i}'
        if not isinstance(st, dict) or not isinstance(st.get('sel'), str) or not st['sel'].strip(): _die(f'{sw}: needs "sel" (a css selector, "&" for the whole cutaway)')
        fr, to = st.get('from'), st.get('to')
        if not isinstance(fr, dict) or not fr: _die(f'{sw}: needs "from" (e.g. {{"opacity": 0, "y": 40}})')
        if to is not None and not isinstance(to, dict): _die(f'{sw}: "to" must be an object')
        for nm, dct in (('from', fr), ('to', to or {})):
            for k, v in dct.items():
                if k not in _ANIM_KEYS: _die(f'{sw}: "{nm}" key {k!r} not allowed; use only {" ".join(sorted(_ANIM_KEYS))}')
                if k == 'clipPath':
                    if not (isinstance(v, str) and re.fullmatch(r'inset\([0-9.%\s]+\)', v)): _die(f'{sw}: clipPath must look like "inset(0% 100% 0% 0%)"')
                elif k in _COLOR_KEYS:
                    if not (isinstance(v, str) and re.fullmatch(r'#[0-9a-fA-F]{3,8}|rgba?\([0-9.,%\s]+\)', v)): _die(f'{sw}: "{nm}" {k} must be a hex like "#c8643c" or rgb(...)')
                elif isinstance(v, bool) or not isinstance(v, (int, float)): _die(f'{sw}: "{nm}" {k} must be a number')
            if nm == 'from':
                for k in dct:
                    if k in _NEEDS_TO and k not in (to or {}): _die(f'{sw}: "{k}" in "from" needs the end value in "to" (e.g. "to": {{"{k}": ...}})')
        try: at, dur = float(st.get('at', 0)), float(st.get('dur', .5))
        except (TypeError, ValueError): _die(f'{sw}: "at" and "dur" must be numbers (seconds)')
        if at < 0 or not .05 <= dur <= 20: _die(f'{sw}: "at" must be >= 0 and "dur" between 0.05 and 20 seconds')
        ease = str(st.get('ease', 'power3.out')).strip()
        if not re.fullmatch(r'[A-Za-z0-9.(),\- ]{1,40}', ease): _die(f'{sw}: bad "ease"')
        org = st.get('origin')
        if org is not None and not (isinstance(org, str) and re.fullmatch(r'\d+(\.\d+)?%\s+\d+(\.\d+)?%', org.strip())): _die(f'{sw}: "origin" must look like "50% 50%" or "50% 100%"')
        rep, yo = st.get('repeat', 0), st.get('yoyo', False)
        if isinstance(rep, bool) or not isinstance(rep, int) or not 0 <= rep <= 60: _die(f'{sw}: "repeat" must be a whole number from 0 to 60 (extra loops)')
        if not isinstance(yo, bool): _die(f'{sw}: "yoyo" must be true or false')
        out.append({'sel': st['sel'].strip(), 'from': fr, 'to': to or {}, 'at': at, 'dur': dur, 'ease': ease, 'repeat': rep, 'yoyo': yo, 'origin': org.strip() if org else None})
    return {'type': 'custom', 'html': h, 'css': css, 'steps': out}


# ---- theme -------------------------------------------------------------------------------------------------
def _hex(c):
    c = c.lstrip('#')
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)] if len(c) == 6 else [int(x * 2, 16) for x in c]


def _mix(a, b, t):
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(_hex(a), _hex(b)))


def _rgba(c, a):
    return 'rgba({},{},{},{})'.format(*_hex(c), a)


def _theme(t):
    t = {'font': '"Inter",sans-serif', 'ink': '#0d1b3e', 'accent': '#1f5eff', 'accent2': '#5aa9ff', 'warm': '#ff8a1f',
         'gold': '#f5b800', 'ok': '#0fb5a6', 'card': '#ffffff', 'radius': .16, 'stroke': 1, 'ease_in': None,
         'label_weight': 800, 'year_weight': 900, 'tracking': '-.01em', 'icon_mode': 'flat', 'glow': '', 'measure': None, **t}
    c, a, k = t['card'], t['accent'], t['ink']
    sh = k if sum(_hex(k)) < sum(_hex(c)) else '#000000'   # light ink on a dark card: shadows stay dark
    d = {'card_line': _mix(c, k, .1), 'line': _mix(c, a, .14), 'muted': _mix(c, a, .45), 'paper': _mix(c, a, .1),
         'paper_dot': _mix(c, a, .22), 'paper_line': _mix(c, a, .18), 'wave': _mix(c, a, .3),
         'shadow': f'0 14px 34px {_rgba(sh, .12)}', 'drop': f'drop-shadow(0 6px 8px {_rgba(sh, .2)})'}
    t = {**d, **t}
    if t['icon_mode'] == 'glow' and not t['glow']: t['glow'] = a
    return t


def _est(text, px, wt=800):
    """Conservative width for any display font: em per character, a little wider for heavy weights."""
    em = sum(.3 if c in " .,:;!|il'`" else .92 if c in 'MWmw' else .74 if c.isupper() or c.isdigit() else .6 for c in text)
    return em * px * (1.1 if wt >= 700 else 1.0)


def _fit(text, maxw, best, minimum, wt, ms):
    """Largest size <= best that keeps text within maxw; below minimum, cut with … at minimum."""
    px = min(best, int(maxw / max(ms(text, 1, wt), 1e-6)))
    if px >= minimum: return text, px
    while len(text) > 1 and ms(text + '…', minimum, wt) > maxw: text = text[:-1]
    return text.rstrip() + '…', minimum


# ---- icons: flat, viewBox 0 0 100 100; N ink, B accent, S accent2, T ok, O warm, Y gold, W card -----------------------
def _band(y1, y2, c):
    return f'<path d="M28 {y1} Q44 {y1 - 8} 58 {y1} T84 {y1} V{y2} Q72 {y2 + 8} 58 {y2} T28 {y2}Z" fill="{c}"/>'


ICONS = {
    'spice': '<path d="M28 54 Q50 18 72 54Z" fill="{O}"/><circle cx="42" cy="44" r="3.5" fill="{Y}"/><circle cx="57" cy="38" r="3.5" fill="{Y}"/>'
             '<path d="M14 54h72a36 30 0 0 1-72 0Z" fill="{B}"/><rect x="12" y="50" width="76" height="8" rx="4" fill="{N}"/>',
    'clove': '<path d="M50 44 L46 90" stroke="{N}" stroke-width="10" stroke-linecap="round"/><path d="M30 42 L50 54 L70 42 L62 34 H38Z" fill="{N}"/>'
             '<circle cx="50" cy="26" r="15" fill="{O}"/><circle cx="45" cy="21" r="4" fill="{Y}"/>',
    'nutmeg': '<ellipse cx="50" cy="54" rx="31" ry="36" fill="{O}"/><path d="M34 30 Q46 52 34 78 M50 18 Q62 52 50 90 M66 30 Q54 54 66 78" stroke="{Y}" stroke-width="5" fill="none" stroke-linecap="round"/>',
    'coin': '<circle cx="50" cy="54" r="36" fill="{O}"/><circle cx="50" cy="48" r="36" fill="{Y}"/><circle cx="50" cy="48" r="25" fill="none" stroke="{O}" stroke-width="5"/>'
            '<path d="M50 34 L58 48 L50 62 L42 48Z" fill="{O}"/>',
    'ship': '<rect x="47" y="14" width="6" height="52" fill="{N}"/><path d="M53 20 L82 60 H53Z" fill="{S}"/><path d="M47 28 L22 60 H47Z" fill="{B}"/>'
            '<path d="M53 14 L68 19 L53 24Z" fill="{O}"/><path d="M12 64 H88 L75 84 H25Z" fill="{N}"/>',
    'flag': '<rect x="20" y="10" width="7" height="82" rx="3.5" fill="{N}"/>' + _band(16, 28, '{O}') + _band(28, 40, '{W}') + _band(40, 52, '{B}'),
    'anchor': '<circle cx="50" cy="18" r="8" fill="none" stroke="{B}" stroke-width="6"/><path d="M50 26 V84 M34 40 H66 M20 60 Q24 84 50 84 Q76 84 80 60" stroke="{N}" stroke-width="8" fill="none" stroke-linecap="round"/>'
              '<path d="M12 64 L20 50 L28 64Z M88 64 L80 50 L72 64Z" fill="{N}"/>',
    'cannon': '<path d="M16 60 L80 30 L87 46 L24 76Z" fill="{N}"/><rect x="78" y="28" width="12" height="22" rx="3" transform="rotate(-25 84 39)" fill="{B}"/>'
              '<circle cx="40" cy="72" r="16" fill="{O}"/><circle cx="40" cy="72" r="6" fill="{N}"/><circle cx="80" cy="82" r="7" fill="{N}"/>',
    'map': '<path d="M12 24 L37 16 L63 24 L88 16 V76 L63 84 L37 76 L12 84Z" fill="{S}"/><path d="M37 16 V76 M63 24 V84" stroke="{W}" stroke-width="3"/>'
           '<path d="M50 64 C50 64 37 49 37 40 A13 13 0 1 1 63 40 C63 49 50 64 50 64Z" fill="{O}"/><circle cx="50" cy="40" r="5" fill="{W}"/>',
    'building': '<path d="M12 30 L50 10 L88 30Z" fill="{N}"/><rect x="18" y="32" width="64" height="52" fill="{B}"/><rect x="26" y="40" width="9" height="34" fill="{S}"/>'
                '<rect x="45.5" y="40" width="9" height="34" fill="{S}"/><rect x="65" y="40" width="9" height="34" fill="{S}"/><rect x="12" y="84" width="76" height="8" rx="2" fill="{N}"/>',
    'people': '<circle cx="64" cy="36" r="12" fill="{S}"/><path d="M42 84 Q42 54 64 54 Q86 54 86 84Z" fill="{S}"/>'
              '<circle cx="36" cy="32" r="13" fill="{B}"/><path d="M12 84 Q12 52 36 52 Q60 52 60 84Z" fill="{B}"/>',
    'chart': '<rect x="20" y="56" width="14" height="28" rx="3" fill="{S}"/><rect x="43" y="40" width="14" height="44" rx="3" fill="{B}"/><rect x="66" y="22" width="14" height="62" rx="3" fill="{B}"/>'
             '<rect x="14" y="84" width="72" height="6" rx="3" fill="{N}"/><path d="M16 46 L42 28 L56 36 L84 12" stroke="{O}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    'star': '<polygon points="50,10 61,38 91,38 67,56 76,86 50,68 24,86 33,56 9,38 39,38" fill="{Y}" stroke="{O}" stroke-width="4" stroke-linejoin="round"/>',
    'check': '<circle cx="50" cy="50" r="38" fill="{T}"/><path d="M32 51 L45 64 L69 38" stroke="{W}" stroke-width="9" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
    'clock': '<circle cx="50" cy="50" r="37" fill="{W}" stroke="{N}" stroke-width="7"/><path d="M50 27 V50 L66 60" stroke="{B}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none"/><circle cx="50" cy="50" r="5" fill="{O}"/>',
    'globe': '<circle cx="50" cy="50" r="38" fill="{B}"/><path d="M12 50 H88 M50 12 Q28 50 50 88 Q72 50 50 12 M18 31 H82 M18 69 H82" stroke="{S}" stroke-width="4" fill="none"/>',
    'cart': '<path d="M30 36 H82 L77 58 H35Z" fill="{S}"/><path d="M10 20 H24 L34 66 H78 M28 32 H86 L80 58" stroke="{N}" stroke-width="7" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
            '<circle cx="38" cy="80" r="7" fill="{O}"/><circle cx="74" cy="80" r="7" fill="{O}"/>',
    'phone': '<rect x="28" y="8" width="44" height="84" rx="9" fill="{N}"/><rect x="33" y="18" width="34" height="58" rx="3" fill="{S}"/><circle cx="50" cy="84" r="4" fill="{W}"/>',
    'idea': '<path d="M50 10 A28 28 0 0 1 66 61 V70 H34 V61 A28 28 0 0 1 50 10Z" fill="{Y}"/><path d="M42 48 L50 56 L58 48" stroke="{O}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
            '<rect x="36" y="72" width="28" height="8" rx="3" fill="{N}"/><rect x="40" y="82" width="20" height="7" rx="3" fill="{N}"/>',
}


def _outline(s, sw):
    """Filled shapes -> stroked outlines in the same colour (shapes that already have a stroke just lose their fill)."""
    def f(m):
        tag, fill = m[0], m[1]
        if fill == 'none': return tag
        tag = tag.replace(f'fill="{fill}"', 'fill="none"')
        return tag if 'stroke=' in tag else tag[:-2] + f' stroke="{fill}" stroke-width="{sw:g}" stroke-linejoin="round" stroke-linecap="round"/>'
    return re.sub(r'<\w+[^>]*?fill="([^"]*)"[^>]*/>', f, s)


def _svg(icon, px, t):
    s = ICONS[icon].format(N=t['ink'], B=t['accent'], S=t['accent2'], T=t['ok'], O=t['warm'], Y=t['gold'], W=t['card'])
    if t['icon_mode'] == 'outline': s = _outline(s, 5 * t['stroke'])
    return f'<svg width="{px:.0f}" height="{px:.0f}" viewBox="0 0 100 100">{s}</svg>'


def _css(t):
    k = t['stroke']
    g = (f'.br-ic svg,.br-shp svg,.br-rw,.br-dot,.br-track.br-fill{{filter:drop-shadow(0 0 12px {t["glow"]})}}' if t['glow'] else '')
    return (f'.br{{position:absolute;width:900px;height:600px;transform-origin:0 0;font-family:{t["font"]}}}\n'
            '.br-tw{position:absolute;display:flex;flex-direction:column;align-items:center}\n'
            f'.br-tile{{background:{t["card"]};border:2px solid {t["card_line"]};box-shadow:{t["shadow"]};display:flex;align-items:center;justify-content:center}}\n'
            f'.br-tlab{{margin-top:24px;font-weight:{t["label_weight"]};color:{t["ink"]};white-space:nowrap;letter-spacing:{t["tracking"]}}}\n'
            '.br-cn,.br-wave,.br-rw,.br-shp{position:absolute} .br-rw{left:0;top:0} .br-shp{left:0;top:0;width:96px;height:96px;transform-origin:50% 88%}\n'
            f'.br-track{{position:absolute;height:{8 * k:g}px;border-radius:{4 * k:g}px;background:{t["line"]}}} .br-track.br-fill{{background:{t["accent"]};transform-origin:left}}\n'
            f'.br-v{{position:absolute;text-align:center;white-space:nowrap;font-weight:{t["label_weight"]};letter-spacing:{t["tracking"]};color:{t["ink"]}}}\n'
            f'.br-ty{{color:{t["accent"]};font-weight:{t["year_weight"]}}}\n'
            f'.br-dot{{position:absolute;border-radius:50%;background:{t["card"]};border:{6 * k:g}px solid {t["accent"]}}}\n'
            f'.br-panel{{position:absolute;left:0;top:0;width:900px;height:590px;border-radius:{t["radius"] * 200:g}px;border:2px solid {t["paper_line"]};overflow:hidden;'
            f'background-color:{t["paper"]};background-image:radial-gradient({t["paper_dot"]} 3px,transparent 3.5px);background-size:36px 36px}}\n'
            f'.br-pin{{position:absolute;width:48px;height:60px;transform-origin:50% 100%;filter:{t["drop"]}}}\n' + g)


def _pop(sel, t, frm='scale:0', ease='back.out(3)', dur=.35):
    """Animate from frm to the rest state (x/y -> 0, everything else -> 1)."""
    to = re.sub(r'(\w+):[^,]+', lambda m: m[1] + (':0' if m[1] in ('x', 'y') else ':1'), frm)
    return f'tl.fromTo("{sel}",{{{frm}}},{{{to},duration:{dur},ease:"{ease}",immediateRender:false}},{t});\n'


def render_broll(br, si, s, d, theme, box=(90, 390, 900, 600), canvas=(900, 600)):
    """-> (html, css, js) for scene index si starting at s seconds, d long. js lines use the style's paused `tl`."""
    if not br: return '', '', ''
    T = _theme(theme)
    ms = T['measure'] or _est
    LW, YW, k = T['label_weight'], T['year_weight'], T['stroke']
    fit = lambda txt, mw, best, mn, wt=LW: _fit(txt, mw, best, mn, wt, ms)
    pe = lambda e: T['ease_in'] or e
    if br['type'] == 'custom':
        pe_ = f'br{si}_'
        cw_, ch_ = canvas
        sc_ = min(box[2] / cw_, box[3] / ch_)
        pos_ = f'left:{box[0] + (box[2] - cw_ * sc_) / 2:.0f}px;top:{box[1] + (box[3] - ch_ * sc_) / 2:.0f}px;width:{cw_}px;height:{ch_}px' + (f';transform:scale({sc_:.4f})' if sc_ != 1 else '')
        vars_ = ';'.join(f'--{k}:{T[k]}' for k in ('ink', 'accent', 'accent2', 'card', 'warm', 'gold', 'line', 'ok', 'paper', 'muted') ) + ';--shadow:' + T['shadow'] + f';--font:{T["font"].replace(chr(34), chr(39))}'
        rules = ''.join(f'{_scope_sel(sel_, pe_, "custom css")}{{{body_}}}\n' for sel_, body_ in re.findall(r'([^{}]+)\{([^{}]*)\}', br['css']))
        h_ = f'<div class="br" id="{pe_}" style="{pos_};overflow:hidden;{vars_}"><style>{rules}</style>{br["html"]}</div>'
        j_ = ''
        for st in br['steps']:
            if s + st['at'] + st['dur'] * (st['repeat'] + 1) > s + d + 1e-6: _die(f'custom step {st["sel"]!r}: ends at {st["at"] + st["dur"] * (st["repeat"] + 1):.1f}s but the scene is only {d:.1f}s long')
            to_ = {**{k: _REST[k] for k in st['from'] if k in _REST}, **st['to']}
            fr_ = st['from']
            if st.get('origin'): fr_, to_ = {**fr_, 'transformOrigin': st['origin']}, {**to_, 'transformOrigin': st['origin']}
            fmt = lambda dct: ','.join((f'filter:"blur({v}px)"' if k == 'blur' else f'{k}:{json.dumps(v)}') for k, v in dct.items())
            j_ += f'tl.fromTo("{_scope_sel(st["sel"], pe_, "custom step")}",{{{fmt(fr_)}}},{{{fmt(to_)},duration:{st["dur"]},ease:"{st["ease"]}"{(",repeat:%d" % st["repeat"]) if st["repeat"] else ""}{",yoyo:true" if st["yoyo"] else ""},immediateRender:false}},{round(s + st["at"], 2)});\n'
        hide_ = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', j_))
        return h_, _css(T), hide_ + '\n' + j_
    p = f'br{si}_'
    pts, n = br['pts'], len(br['pts'])
    first, last = .35, max(1.2, .72 * d)
    tm = br.get('times')   # optional per-item start, seconds from s (overrides the automatic spread)
    at = (lambda i: round(s + tm[i], 2)) if tm else (lambda i: round(s + first + (last - first) * i / (n - 1), 2))
    bx, by, bw, bhh = box
    sc = min(bw / 900, bhh / 600)
    pos = f'left:{bx + (bw - 900 * sc) / 2:.0f}px;top:{by + (bhh - 600 * sc) / 2:.0f}px' + (f';transform:scale({sc:.4f})' if sc != 1 else '')
    h, js = f'<div class="br" id="{p}" style="{pos}">', ''
    if br['type'] == 'icons':
        slot = 900 / n; tile = min(260, slot - 90); top = 240 - tile / 2
        lpx = min(fit(e['label'], slot - 8, 44, 20)[1] for e in pts)
        for i, e in enumerate(pts):
            t = at(i)
            h += (f'<div class="br-tw" id="{p}i{i}" style="left:{slot * i:.0f}px;top:{top:.0f}px;width:{slot:.0f}px">'
                  f'<div class="br-tile" style="width:{tile:.0f}px;height:{tile:.0f}px;border-radius:{tile * T["radius"]:.0f}px"><div class="br-ic">{_svg(e["icon"], tile * .64, T)}</div></div>'
                  f'<div class="br-tlab" style="font-size:{lpx}px">{html.escape(fit(e["label"], slot - 8, lpx, 20)[0])}</div></div>')
            js += _pop(f'#{p}i{i}', t, 'scale:0,opacity:0,y:30', pe('back.out(1.7)'), .6)
            rep = max(0, int((s + d - t - .6) / .9) - 1)
            js += f'tl.fromTo("#{p}i{i} .br-ic",{{y:0}},{{y:-10,duration:.9,ease:"sine.inOut",yoyo:true,repeat:{rep},immediateRender:false}},{round(t + .6, 2)});\n'
            if i and br['link'] != 'none':
                cw = min(80, slot - tile - 24); cx = slot * i
                if br['link'] == 'arrow':
                    h += (f'<svg class="br-cn" id="{p}k{i}" style="left:{cx - cw / 2:.0f}px;top:{240 - 15}px" width="{cw:.0f}" height="30">'
                          f'<path d="M3 15 H{cw - 6:.0f} M{cw - 17:.0f} 5 L{cw - 5:.0f} 15 L{cw - 17:.0f} 25" stroke="{T["muted"]}" stroke-width="{5 * k:g}" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')
                    js += f'tl.fromTo("#{p}k{i}",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.35,ease:"power1.out",immediateRender:false}},{round(t - .4, 2)});\n'
                else:
                    pw = min(40, cw)
                    h += (f'<svg class="br-cn" id="{p}k{i}" style="left:{cx - pw / 2:.0f}px;top:{240 - pw / 2:.0f}px" width="{pw:.0f}" height="{pw:.0f}" viewBox="0 0 40 40">'
                          f'<path d="M20 5 V35 M5 20 H35" stroke="{T["muted"]}" stroke-width="{6 * k:g}" stroke-linecap="round"/></svg>')
                    js += _pop(f'#{p}k{i}', round(t - .35, 2), ease=pe('back.out(3)'))
    elif br['type'] == 'timeline':
        slot = 900 / n; xs = [slot * (i + .5) for i in range(n)]; ly = 250
        ypx = min([fit(e['year'], slot - 10, 64, 24, YW)[1] for e in pts if e['year']] or [64])
        lpx = min(fit(e['label'], slot - 10, 40, 20)[1] for e in pts)
        h += (f'<div class="br-track" style="left:{xs[0]:.0f}px;width:{xs[-1] - xs[0]:.0f}px;top:{ly - 4}px"></div>'
              f'<div class="br-track br-fill" id="{p}tl" style="left:{xs[0]:.0f}px;width:{xs[-1] - xs[0]:.0f}px;top:{ly - 4}px"></div>')
        js += f'tl.fromTo("#{p}tl",{{scaleX:0}},{{scaleX:1,duration:{(max(.1, tm[-1] - tm[0]) if tm else last - first):.2f},ease:"none",immediateRender:false}},{at(0)});\n'
        for i, (x, e) in enumerate(zip(xs, pts)):
            t = at(i)
            h += f'<div class="br-dot" id="{p}d{i}" style="left:{x - 18:.0f}px;top:{ly - 18}px;width:36px;height:36px"></div>'
            if e['year']:
                h += f'<div class="br-v br-ty" id="{p}y{i}" style="left:{x - slot / 2:.0f}px;width:{slot:.0f}px;top:{ly - 40 - ypx * 1.15:.0f}px;font-size:{ypx}px">{html.escape(fit(e["year"], slot - 10, ypx, 24, YW)[0])}</div>'
                js += _pop(f'#{p}y{i}', round(t + .08, 2), 'opacity:0,y:24', 'power3.out', .45)
            h += f'<div class="br-v" id="{p}l{i}" style="left:{x - slot / 2:.0f}px;width:{slot:.0f}px;top:{ly + 44}px;font-size:{lpx}px">{html.escape(fit(e["label"], slot - 10, lpx, 20)[0])}</div>'
            js += _pop(f'#{p}d{i}', t, ease=pe('back.out(3)'))
            js += _pop(f'#{p}l{i}', round(t + .15, 2), 'opacity:0,y:-20', 'power3.out', .45)
    else:  # route
        X = lambda u: 150 + 600 * u
        Y = lambda u: 430 - 190 * math.sin(math.pi * u)
        dense = [(X(j / 400), Y(j / 400)) for j in range(401)]
        cum = [0.0]
        for a, b in zip(dense, dense[1:]): cum.append(cum[-1] + math.dist(a, b))
        L = cum[-1]
        samp, j = [], 0
        for m in range(81):
            want = L * m / 80
            while j < 399 and cum[j + 1] < want: j += 1
            u = (j + (want - cum[j]) / max(cum[j + 1] - cum[j], 1e-9)) / 400
            ang = math.degrees(math.atan(-190 * math.pi * math.cos(math.pi * u) / 600)) * .5
            samp.append([round(X(u), 1), round(Y(u), 1), round(ang, 1)])
        path = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in dense[::4])
        h += (f'<div class="br-panel" id="{p}p">'
              + ''.join(f'<svg class="br-wave" style="left:{wx}px;top:{wy}px" width="120" height="20"><path d="M2 10 Q17 0 32 10 T62 10 T92 10 T118 10" stroke="{T["wave"]}" stroke-width="{4 * k:g}" fill="none" stroke-linecap="round"/></svg>'
                        for wx, wy in ((60, 520), (700, 520), (330, 50)))
              + f'</div><svg class="br-rw" id="{p}rw" width="900" height="590"><path d="{path}" stroke="{T["accent"]}" stroke-width="{7 * k:g}" fill="none" stroke-dasharray="18 14" stroke-linecap="round"/></svg>')
        js += _pop(f'#{p}p', round(s + .05, 2), 'opacity:0,scale:.96', 'power2.out', .4)
        js += f'tl.fromTo("#{p}p .br-wave",{{x:-18}},{{x:18,duration:{d},ease:"sine.inOut",immediateRender:false}},{s});\n'
        sp = 600 / (n - 1); lw = min(sp - 10, 280)
        lpx = min(fit(e['label'], lw, 44, 22)[1] for e in pts)
        ypx = min([fit(e['year'], lw, 38, 20, YW)[1] for e in pts if e['year']] or [38])
        for i, e in enumerate(pts):
            u = i / (n - 1); x, y = X(u), Y(u)
            t = at(i) if tm else round(s + first, 2) if i == 0 else round(s + .5 + (last - .5) * cum[round(u * 400)] / L, 2)
            h += (f'<div class="br-pin" id="{p}q{i}" style="left:{x - 24:.0f}px;top:{y - 58:.0f}px"><svg width="48" height="60" viewBox="0 0 48 60">'
                  f'<path d="M24 58 C24 58 4 34 4 22 A20 20 0 1 1 44 22 C44 34 24 58 24 58Z" fill="{T["warm"] if i < n - 1 else T["accent"]}"/><circle cx="24" cy="22" r="8" fill="{T["card"]}"/></svg></div>'
                  f'<div class="br-v" id="{p}l{i}" style="left:{x - lw / 2:.0f}px;width:{lw:.0f}px;top:{y - 72 - lpx * 1.2:.0f}px;font-size:{lpx}px">{html.escape(fit(e["label"], lw, lpx, 22)[0])}</div>')
            js += _pop(f'#{p}q{i}', t, 'scale:0,y:-30', pe('back.out(2.5)'), .45)
            js += _pop(f'#{p}l{i}', round(t + .1, 2), 'opacity:0,y:16', 'power3.out', .4)
            if e['year']:
                h += f'<div class="br-v br-ty" id="{p}y{i}" style="left:{x - lw / 2:.0f}px;width:{lw:.0f}px;top:{y + 14:.0f}px;font-size:{ypx}px">{html.escape(fit(e["year"], lw, ypx, 20, YW)[0])}</div>'
                js += _pop(f'#{p}y{i}', round(t + .2, 2), 'opacity:0,y:-12', 'power3.out', .4)
        if br['ship']: h += f'<div class="br-shp" id="{p}sh">{_svg("ship", 96, T)}</div>'
        js += (f'(()=>{{const P={json.dumps(samp, separators=(",", ":"))},w=document.getElementById("{p}rw"),h=document.getElementById("{p}sh"),o={{p:0}};'
               'const up=()=>{const f=o.p*(P.length-1),i=Math.min(P.length-2,Math.floor(f)),r=f-i,a=P[i],b=P[i+1],x=a[0]+(b[0]-a[0])*r,y=a[1]+(b[1]-a[1])*r;'
               'w.style.clipPath="inset(0px "+(900-x)+"px 0px 0px)";if(h)h.style.transform="translate("+(x-48)+"px,"+(y-84)+"px) rotate("+(a[2]+(b[2]-a[2])*r)+"deg)";};'
               'up();' + (''.join(f'tl.to(o,{{p:{cum[round(i / (n - 1) * 400)] / L:.4f},duration:{max(.1, at(i) - at(i - 1)):.2f},ease:"power1.inOut",onUpdate:up}},{at(i - 1)});'
                                  for i in range(1, n)) if tm else
                          f'tl.to(o,{{p:1,duration:{last - .5:.2f},ease:"none",onUpdate:up}},{round(s + .5, 2)});') + '})();\n')
    # hide every animated-in element from frame 0 (the tweens use immediateRender:false)
    hide = ''.join(f'gsap.set({m[0]},{m[1]});tl.set({m[0]},{m[1]},0);' for m in re.findall(r'tl\.fromTo\(("[^"]+"),(\{[^{}]*\})', js))
    return h + '</div>', _css(T), hide + '\n' + js
