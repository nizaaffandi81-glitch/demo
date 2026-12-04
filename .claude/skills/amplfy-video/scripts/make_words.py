#!/usr/bin/env python3
"""Transcribe a talking clip or a voice-over clip to our words.json format (word timings) with WHISPER ONLY (Hyperframes' built-in whisper.cpp).
Usage: python3 scripts/make_words.py clip.mov [out/words.json] [--model medium] [--lang ms]
Rules (do not change): the engine is always whisper; never use any other speech engine, library, model, website or API (no faster-whisper,
no transformers / Hugging Face pipelines, no cloud transcription). The only network hosts this step uses are the ones listed below; if one is
blocked this script stops with a clear message and the user must allow that host (Claude Code shows an Allow button); then run it again.
  registry.npmjs.org  (the hyperframes package)   huggingface.co (+ its CDN hosts; ONLY to fetch the whisper model file ggml-<model>.bin)
  github.com          (Linux/Windows only, to fetch whisper.cpp source when it is built)
Default model medium (about 1.5 GB, downloaded once): small mishears Malay ("Fir'aun" -> "firang awan"). First run is slow because of the download.
Prints the transcript: SHOW IT TO THE CUSTOMER and fix mistakes by editing the 'w' values in words.json (keep start/end)."""
import sys, os, json, subprocess, tempfile, re
a = [x for x in sys.argv[1:] if not x.startswith('--')]
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
model, lang = opt('--model', 'medium'), opt('--lang', 'ms')
for k in ('--model', '--lang'):
    if k in sys.argv: a = [x for x in a if x != opt(k, '')]
if not a: print(__doc__); sys.exit(1)
src, out = a[0], (a[1] if len(a) > 1 else 'words.json')
HOSTS = ['huggingface.co', 'cdn-lfs.huggingface.co', 'cas-bridge.xethub.hf.co', 'github.com', 'registry.npmjs.org', 'objects.githubusercontent.com']
def stop(why, log=''):
    hit = [h for h in HOSTS if h in log]
    print('\nTRANSCRIPTION STOPPED: ' + why)
    print('Do NOT switch to any other speech engine, model, library or website. Tell the user exactly what failed' + (f' (blocked host looks like: {", ".join(hit)})' if hit else '') +
          ', ask them to allow that host (Claude Code shows an Allow button for network access), then run this same command again.')
    if log: print('--- last lines of the log ---\n' + '\n'.join(log.strip().splitlines()[-12:]))
    sys.exit(2)
with tempfile.TemporaryDirectory() as d:
    try: subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-map', '0:a:0', '-c:a', 'aac', f'{d}/clip.m4a'], check=True, capture_output=True, text=True)  # AAC explicitly: iPhone MOV also has an apple_apac track
    except subprocess.CalledProcessError as e: stop('could not read the audio of ' + src, e.stderr or '')
    r = subprocess.run(['npx', '--yes', 'hyperframes@0.9.56', 'transcribe', f'{d}/clip.m4a', '-d', d, '-e', 'whisper', '-m', model, '-l', lang], capture_output=True, text=True)
    log = (r.stdout or '') + '\n' + (r.stderr or '')
    if r.returncode != 0 or not os.path.exists(f'{d}/transcript.json'):
        why = 'whisper could not run'
        if re.search(r'ENOTFOUND|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|403|407|Forbidden|blocked|fetch failed|getaddrinfo|Could not resolve', log, re.I): why = 'a network host is blocked or unreachable (whisper model or runtime download)'
        elif re.search(r'Download failed', log, re.I): why = 'a model or runtime download failed (a host is blocked, there is no internet, or the model name is wrong)'
        elif re.search(r'cmake|compiler|whisper-cpp|whisper-cli|brew', log, re.I): why = 'the whisper runtime is missing (macOS: brew install whisper-cpp; Linux: sudo apt install git cmake build-essential)'
        stop(why, log)
    t = json.load(open(f'{d}/transcript.json'))
words = [{'w': x['text'], 'start': round(x['start'], 3), 'end': round(x['end'], 3)} for x in t]
json.dump({'language': lang, 'words': words, 'engine': 'whisper', 'model': model}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(words), 'words ->', out, '\n' + ' '.join(w['w'] for w in words))
