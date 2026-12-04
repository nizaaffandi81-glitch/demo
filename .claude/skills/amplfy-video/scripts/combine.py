#!/usr/bin/env python3
"""Combine styles in ONE video, scene by scene, carrying every scene's own b-roll (and voice, and a-roll).

Usage: python3 scripts/combine.py --content mix.json --out results/voice/<name>.mp4 [--voice <prefix>] [--aspect auto|1:1|9:16]

mix.json: {"scenes":[ scene, ... ]}. Every scene needs "style" and an explicit "seconds" (so cuts and voice line up).

1) Styled scene (motion graphic, with its own b-roll): the normal content scene of its style (lines, broll, number,
   chart, ... whatever that style documents) plus   "style": "01" | "10" | "14" | ...  (any scripts/make_m<NN>.py)
2) Plain a-roll scene (your own footage, keeps its own sound, no voice clip):
     {"style":"aroll","file":"assets/talk-clip.mp4","from":2.0,"seconds":5}
   The clip is cut to that range, iPhone HDR is converted to normal colours (scripts/hdr_to_sdr.py) and it is
   centre-cropped to the video's shape.
3) Split-screen a-roll scene (style 100: speaker + b-roll/infographic panel on top, captions at the seam):
     {"style":"100","file":"assets/talk-clip.mp4","words":"assets/words.json","from":0,"seconds":10,
      "content":"content/100.broll.json"}          (content = a path, or the style-100 content object itself)
   "words" is the transcript of that file (words.json); the panels in "content" use its word numbers. The range
   from..from+seconds of the clip is rendered with the speaker's own sound. Style 100 is 9:16.

Video shape: --aspect auto (default) = 9:16 when the mix has a style-100 scene, otherwise 1:1. In a 9:16 video the
1:1 styled scenes sit in the middle of the frame on a blurred copy of themselves, plain a-roll is cropped to 9:16.
--voice <prefix>  uses voice/<prefix>_s1.mp3, _s2.mp3 ... one clip per scene (numbering counts every scene, a-roll
                  scenes just have none), each started 0.25 s into its scene. Omit it for no voice-over.

How it works: each run of consecutive scenes in the same style is rendered on its own time range with Hyperframes
(other scenes become plain placeholders so the timeline keeps its length), the pieces are joined with hard cuts, then
the voice and the a-roll sound are mixed in. Each scene keeps the look, b-roll and motion of its own style.
"""
import sys, os, json, argparse, subprocess, tempfile, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, 'engine')
HDR = ('arib-std-b67', 'smpte2084')


def die(msg):
    print('content error: ' + msg)
    sys.exit(1)


def run(cmd, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1500:], r.stderr[-1500:])
        die('command failed: ' + ' '.join(cmd[:4]))
    return r.stdout


def transfer(path):
    return run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=color_transfer',
                '-of', 'csv=p=0', path]).strip()


def sdr_clip_in_engine(src):
    """style 100 reads its clip from engine/: make a normal-colour copy once and reuse it"""
    dst = os.path.join(ENGINE, os.path.splitext(os.path.basename(src))[0] + '-sdr.mp4')
    if not os.path.exists(dst):
        if transfer(src) in HDR:
            run(['python3', 'scripts/hdr_to_sdr.py', src, dst])
        else:
            shutil.copy(src, dst)
    return os.path.basename(dst)


def square_to_916(src, dst):
    """1:1 video in the middle of a 9:16 frame, on a blurred copy of itself"""
    run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-filter_complex',
         '[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:5[bg];'
         '[b]scale=1080:1080[fg];[bg][fg]overlay=0:420,format=yuv420p[v]',
         '-map', '[v]', '-an', '-c:v', 'libx264', '-crf', '18', dst])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--voice')
    ap.add_argument('--aspect', default='auto', choices=['auto', '1:1', '9:16'])
    a = ap.parse_args()
    data = json.load(open(a.content))
    scenes = data['scenes'] if isinstance(data, dict) else data
    if not scenes:
        die('scenes: need at least one scene')
    starts, t = [], 0.0
    for i, s in enumerate(scenes):
        if 'style' not in s:
            die(f'scene {i+1}: missing "style"')
        if 'seconds' not in s:
            die(f'scene {i+1}: missing "seconds" (needed for cuts and voice)')
        s['style'] = str(s['style'])
        if s['style'] in ('aroll', '100'):
            f = s.get('file')
            if not f:
                die(f'scene {i+1}: {s["style"]} needs "file"')
            s['file'] = f if os.path.isabs(f) else os.path.join(ROOT, f)
            if not os.path.exists(s['file']):
                die(f'scene {i+1}: file not found: {f}')
            s['from'] = float(s.get('from', 0))
            if s['style'] == '100':
                w = s.get('words')
                if not w:
                    die(f'scene {i+1}: style 100 needs "words" (words.json of the clip)')
                s['words'] = w if os.path.isabs(w) else os.path.join(ROOT, w)
                if not os.path.exists(s['words']):
                    die(f'scene {i+1}: words file not found: {w}')
                c = s.get('content', {})
                if isinstance(c, str):
                    c = c if os.path.isabs(c) else os.path.join(ROOT, c)
                    if not os.path.exists(c):
                        die(f'scene {i+1}: content file not found')
                s['content'] = c
        else:
            s['style'] = s['style'].zfill(2)
            if not os.path.exists(os.path.join(ROOT, 'scripts', f"make_m{s['style']}.py")):
                die(f"scene {i+1}: style {s['style']} has no scripts/make_m{s['style']}.py")
        starts.append(round(t, 3))
        t += float(s['seconds'])
    total = round(t, 3)
    portrait = a.aspect == '9:16' or (a.aspect == 'auto' and any(s['style'] == '100' for s in scenes))
    tmp = tempfile.mkdtemp(prefix='combine_', dir=ENGINE)
    # runs of consecutive scenes in the same styled style (a-roll scenes are always alone)
    runs, i = [], 0
    while i < len(scenes):
        j = i
        while scenes[i]['style'] not in ('aroll', '100') and j + 1 < len(scenes) \
                and scenes[j + 1]['style'] == scenes[i]['style']:
            j += 1
        runs.append((scenes[i]['style'], i, j))
        i = j + 1
    parts, aroll_audio = [], []  # aroll_audio: (start second, wav)
    for k, (st, i, j) in enumerate(runs):
        end_t = round(starts[j] + float(scenes[j]['seconds']), 3)
        seg = os.path.join(tmp, f'seg{k}.mp4')
        if st in ('aroll', '100'):
            sc_ = scenes[i]
            frm, dur = sc_['from'], float(sc_['seconds'])
            # the speaker's own sound for this range (original file)
            wav = os.path.join(tmp, f'sound{k}.wav')
            r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(frm), '-t', str(dur), '-i', sc_['file'],
                                '-vn', '-ar', '48000', '-ac', '2', wav], cwd=ROOT)
            if r.returncode == 0 and os.path.exists(wav):
                aroll_audio.append((starts[i], wav))
        if st == '100':
            c = sc_['content']
            if isinstance(c, dict):
                cpath = os.path.join(tmp, f'c100_{k}.json')
                json.dump(c, open(cpath, 'w'), ensure_ascii=False)
            else:
                cpath = c
            clip = sdr_clip_in_engine(sc_['file'])
            html = os.path.join(tmp, f'e100_{k}.html')
            run(['python3', 'scripts/make_100.py', '--words', sc_['words'], '--content', cpath, '--clip', clip,
                 '--out', html])
            run(['python3', 'scripts/make_offline.py', html])
            print(f'render style 100 scene {i+1}: clip {frm}s to {frm + dur}s', flush=True)
            run(['npx', '--yes', 'hyperframes@0.9.56', 'render', '-c', os.path.relpath(html, ENGINE),
                 '--start', str(frm), '--end', str(round(frm + dur, 3)), '-o', seg], cwd=ENGINE)
            norm = os.path.join(tmp, f'n{k}.mp4')  # same frame rate / format as every other piece
            vf = ('fps=30,format=yuv420p' if portrait else 'crop=1080:1080:0:420,fps=30,format=yuv420p')
            run(['ffmpeg', '-y', '-v', 'error', '-i', seg, '-t', str(dur), '-vf', vf, '-an',
                 '-c:v', 'libx264', '-crf', '18', norm])
            seg = norm
        elif st == 'aroll':
            raw = os.path.join(tmp, f'raw{k}.mp4')
            run(['ffmpeg', '-y', '-v', 'error', '-ss', str(frm), '-t', str(dur), '-i', sc_['file'],
                 '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p10le', '-an', raw])
            if transfer(raw) in HDR:
                sdr = os.path.join(tmp, f'sdr{k}.mp4')
                run(['python3', 'scripts/hdr_to_sdr.py', raw, sdr])
                raw = sdr
            crop = ("crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920" if portrait
                    else "crop='min(iw,ih)':'min(iw,ih)',scale=1080:1080")
            run(['ffmpeg', '-y', '-v', 'error', '-i', raw, '-vf', crop + ',fps=30,format=yuv420p', '-an',
                 '-c:v', 'libx264', '-crf', '18', seg])
        else:
            sc = []
            for n, s in enumerate(scenes):
                if i <= n <= j:
                    sc.append({kk: v for kk, v in s.items() if kk != 'style'})
                else:  # placeholder keeps the timeline length; never rendered
                    plain = [(l['text'] if isinstance(l, dict) else str(l)) for l in s.get('lines', ['.'])]
                    sc.append({'lines': plain, 'seconds': s['seconds']})
            short = 0.5 - sum(float(x['seconds']) for x in sc)
            if short > 0:  # no length limit; this unrendered tail only pads a near-empty timeline
                sc.append({'lines': ['.'], 'seconds': round(max(short, 2.0) + 0.1, 2)})
            cfile = os.path.join(tmp, f'{st}_{k}.json')
            json.dump({'scenes': sc}, open(cfile, 'w'), ensure_ascii=False)
            html = os.path.join(tmp, f'm{st}_{k}.html')
            run(['python3', 'scripts/make_m%s.py' % st, '--content', cfile, '--out', html])
            run(['python3', 'scripts/make_offline.py', html])
            print(f'render style {st} scenes {i+1}-{j+1}: {starts[i]}s to {end_t}s', flush=True)
            run(['npx', '--yes', 'hyperframes@0.9.56', 'render', '-c', os.path.relpath(html, ENGINE),
                 '--start', str(starts[i]), '--end', str(end_t), '-o', seg], cwd=ENGINE)
            if portrait:
                big = os.path.join(tmp, f'big{k}.mp4')
                square_to_916(seg, big)
                seg = big
        parts.append(seg)
    for k_, p_ in enumerate(parts):  # every piece must be as long as its scenes, else stop and keep the files
        want = sum(float(scenes[x]['seconds']) for x in range(runs[k_][1], runs[k_][2] + 1))
        got = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p_]).strip())
        print(f'piece {k_+1}: {got:.2f}s (scenes want {want:.2f}s)', flush=True)
        if abs(got - want) > 0.4:
            die(f'piece {k_+1} is {got:.1f}s but its scenes add up to {want:.1f}s; files kept in {tmp}')
    lst = os.path.join(tmp, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    silent = os.path.join(tmp, 'silent.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-r', '30',
         '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', '-an', silent])
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    inputs, fc, labels, n = [], '', '', 0
    if a.voice:
        for i, sc_ in enumerate(scenes):
            if sc_['style'] in ('aroll', '100'):
                continue
            clip = os.path.join(ROOT, 'voice', f'{a.voice}_s{i+1}.mp3')
            if not os.path.exists(clip):
                die(f'voice clip missing: voice/{a.voice}_s{i+1}.mp3')
            ms = int((starts[i] + 0.25) * 1000)
            inputs += ['-i', clip]
            n += 1
            fc += f'[{n}:a]adelay={ms}|{ms}[a{n}];'
            labels += f'[a{n}]'
    for st_, wav in aroll_audio:
        ms = int(st_ * 1000)
        inputs += ['-i', wav]
        n += 1
        fc += f'[{n}:a]adelay={ms}|{ms}[a{n}];'
        labels += f'[a{n}]'
    if n:
        run(['ffmpeg', '-y', '-v', 'error', '-i', silent] + inputs + ['-filter_complex',
             f'{fc}{labels}amix=inputs={n}:normalize=0,apad[a]', '-map', '0:v', '-map', '[a]', '-c:v', 'copy',
             '-c:a', 'aac', '-b:a', '192k', '-shortest', out])
    else:
        shutil.copy(silent, out)
    shutil.rmtree(tmp, ignore_errors=True)
    shape = '9:16' if portrait else '1:1'
    print(f'done: {out} ({total}s, {len(scenes)} scenes, {shape}, styles {sorted(set(s["style"] for s in scenes))})')


if __name__ == '__main__':
    main()
