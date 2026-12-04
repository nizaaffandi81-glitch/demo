#!/usr/bin/env python3
"""Make compositions self-contained: GSAP from engine/gsap.min.js, Google Fonts -> engine/fonts/ + engine/fonts.css.
Run from the project root after (re)generating any composition: python3 scripts/make_offline.py [engine/x.html ...]
Why: sandboxes/offline machines block jsDelivr and Google Fonts; renders must not depend on the network."""
import re, glob, os, sys, urllib.request, urllib.parse
ENG = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36'
files = sys.argv[1:] or sorted(glob.glob(os.path.join(ENG, '*.html')))
LINK = re.compile(r'<link[^>]*href="(https://fonts\.googleapis\.com/css2[^"]+)"[^>]*/?>')
urls = set()
for f in files:
    urls.update(u.replace('&amp;', '&') for u in LINK.findall(open(f).read()))
fonts_css, seen = [], set()
os.makedirs(os.path.join(ENG, 'fonts'), exist_ok=True)
for u in sorted(urls):
    css = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA})).read().decode()
    for sub, body in re.findall(r'/\* (\S+) \*/\s*@font-face\s*\{(.*?)\}', css, re.S):
        fam = re.search(r"font-family:\s*'([^']+)'", body).group(1)
        if sub != 'latin' and not (fam == 'Amiri' and sub == 'arabic'): continue
        wt = re.search(r'font-weight:\s*([^;]+);', body).group(1).strip(); st = re.search(r'font-style:\s*(\w+)', body).group(1)
        src = re.search(r'url\((.*?)\)', body).group(1)
        name = f"{re.sub(r'[^a-z0-9]+','-',fam.lower())}-{wt.replace(' ','_')}-{st}-{sub}.woff2"
        if name not in seen:
            seen.add(name)
            open(os.path.join(ENG, 'fonts', name), 'wb').write(urllib.request.urlopen(src).read())
# fonts.css is rebuilt from EVERY file in fonts/ (name = family-weight-style-subset.woff2), so running this on a few files never drops other styles' fonts
for n in sorted(os.listdir(os.path.join(ENG, 'fonts'))):
    m = re.match(r'(.+)-([\d_]+)-(normal|italic)-(\w[\w-]*)\.woff2$', n)
    if m: fonts_css.append(f"@font-face{{font-family:'{' '.join(w.capitalize() for w in m.group(1).split('-'))}';font-weight:{m.group(2).replace('_',' ')};font-style:{m.group(3)};font-display:block;src:url('fonts/{n}') format('woff2')}}")
open(os.path.join(ENG, 'fonts.css'), 'w').write('\n'.join(fonts_css) + '\n')
for f in files:
    s = open(f).read()
    s = s.replace('https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js', 'gsap.min.js')
    s = LINK.sub('<link rel="stylesheet" href="fonts.css"/>', s)
    s = re.sub(r'(<link rel="stylesheet" href="fonts.css"/>)(\s*\1)+', r'\1', s)
    open(f, 'w').write(s)
print(len(files), 'files,', len(seen), 'font files,', sum(os.path.getsize(os.path.join(ENG,'fonts',n)) for n in seen)//1024, 'KB')
