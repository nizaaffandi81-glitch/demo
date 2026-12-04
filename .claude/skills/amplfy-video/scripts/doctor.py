#!/usr/bin/env python3
"""AMPLFY doctor: checks the tools the video styles need and prints exact install commands. Changes nothing."""
import shutil, subprocess, sys, platform, os, urllib.request, urllib.error
OS = platform.system()
HOW = {'Darwin': {'ffmpeg': 'brew install ffmpeg', 'node': 'brew install node', 'numpy': 'python3 -m pip install numpy'},
       'Windows': {'ffmpeg': 'winget install Gyan.FFmpeg', 'node': 'winget install OpenJS.NodeJS.LTS', 'numpy': 'python -m pip install numpy'},
       'Linux': {'ffmpeg': 'sudo apt install ffmpeg', 'node': 'sudo apt install nodejs npm', 'numpy': 'python3 -m pip install numpy'}}.get(OS, {})
def out(c):
    try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception: return ''
bad = []
for tool, key in (('ffmpeg', 'ffmpeg'), ('ffprobe', 'ffmpeg'), ('node', 'node'), ('npx', 'node')):
    ok = bool(shutil.which(tool)); print(('OK      ' if ok else 'MISSING ') + tool)
    if not ok: bad.append((tool, HOW.get(key, 'install ' + tool)))
v = out('node -v').lstrip('v').split('.')[0]
if v.isdigit() and int(v) < 18: print('OLD     node', v, '(need 18 or newer)'); bad.append(('node 18+', HOW.get('node', '')))
try: import numpy; print('OK      numpy', numpy.__version__)
except ImportError: print('MISSING numpy'); bad.append(('numpy', HOW.get('numpy', 'pip install numpy')))
# --- transcription: whisper ONLY (Hyperframes' whisper.cpp). Never any other engine.
has_cli = bool(shutil.which('whisper-cli') or shutil.which('whisper-cpp'))
can_build = bool(shutil.which('git') and shutil.which('cmake') and (shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')))
if has_cli: print('OK      whisper runtime (whisper-cli)')
elif OS != 'Windows' and can_build and OS == 'Linux': print('OK      whisper runtime can be built (git, cmake, compiler found)')
else:
    print('MISSING whisper runtime (speech to text)')
    bad.append(('whisper runtime', {'Darwin': 'brew install whisper-cpp', 'Linux': 'sudo apt install git cmake build-essential', 'Windows': 'not tested on Windows: tell AMPLFY support'}.get(OS, 'see https://github.com/ggml-org/whisper.cpp#building')))
# --- network: hosts the pipeline needs. Blocked host -> the user must ALLOW it (never switch source)
blocked = []
for host, why in (('registry.npmjs.org', 'the hyperframes package'), ('huggingface.co', 'the whisper model file (first run only)'), ('github.com', 'whisper.cpp source (Linux build only)')):
    if host == 'github.com' and OS != 'Linux': continue
    try: urllib.request.urlopen(urllib.request.Request('https://' + host, method='HEAD'), timeout=8); print('OK      network ' + host)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 407) and 'blocked' in (e.headers.get('x-deny-reason', '') + str(e.reason)).lower(): print('BLOCKED network ' + host); blocked.append((host, why))
        else: print('OK      network ' + host + f' (answers {e.code})')
    except Exception: print('BLOCKED network ' + host); blocked.append((host, why))
if blocked:
    print('\nBLOCKED hosts: ask the user to ALLOW each one (Claude Code shows an Allow button), then run doctor again. Never use another source or engine:')
    for h, w in blocked: print(f'  {h}  ({w})')
    bad.append(('network access', 'allow the hosts above'))
print('\nAll good.' if not bad else '\nInstall (ask the user first):\n' + '\n'.join(f'  {t}: {c}' for t, c in bad))
sys.exit(1 if bad else 0)
