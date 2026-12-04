#!/usr/bin/env python3
"""Convert an iPhone HDR (HLG, BT.2020, 10-bit) clip to a normal SDR BT.709 H.264 mp4 with correct colours.
Why: the render engine treats every clip as SDR, so raw HLG pixels look washed-out and too bright ("pale").
Usage: hdr_to_sdr.py in.mov out.mp4            (whole clip, audio copied/encoded as AAC)
       hdr_to_sdr.py in.mov out.png --frame 5   (one frame at 5s, for a quick colour check)
Needs ffmpeg + numpy. No zscale/libplacebo needed."""
import sys, subprocess, json, numpy as np

SRC, DST = sys.argv[1], sys.argv[2]
FRAME = float(sys.argv[sys.argv.index('--frame') + 1]) if '--frame' in sys.argv else None
import os
SDR_WHITE_NITS, PEAK_NITS = float(os.environ.get('SDR_WHITE_NITS', 450)), 1000.0   # tuned by eye on iPhone clips: 203 (BT.2408) is too bright, 450 looks natural

p = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
    'stream=width,height,r_frame_rate:stream_side_data=rotation', '-of', 'json', SRC]))['streams'][0]
w, h = p['width'], p['height']
rot = next((abs(int(s.get('rotation', 0))) for s in p.get('side_data_list', []) if 'rotation' in s), 0)
if rot in (90, 270): w, h = h, w              # ffmpeg auto-rotates on decode
fr = p['r_frame_rate']

# --- lookup: HLG signal (16-bit) -> scene linear (inverse OETF)
a, b, c = 0.17883277, 0.28466892, 0.55991073
x = np.arange(65536, dtype=np.float32) / 65535
inv = np.where(x <= 0.5, x * x / 3, (np.exp((x - c) / a) + b) / 12).astype(np.float32)
M = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]], np.float32)  # 2020 -> 709 linear

def convert(raw):
    rgb = inv[raw]                                            # scene-linear, BT.2020
    ys = 0.2627 * rgb[..., 0] + 0.6780 * rgb[..., 1] + 0.0593 * rgb[..., 2]
    d = rgb * (PEAK_NITS * np.power(ys, 0.2, dtype=np.float32))[..., None] / SDR_WHITE_NITS   # HLG OOTF (gamma 1.2), 203 nits = 1.0
    d = d @ M.T                                               # primaries -> BT.709
    d = np.clip(d, 0, None)
    knee = 0.8                                                # soft highlight roll-off instead of hard clip
    d = np.where(d > knee, knee + (1 - knee) * np.tanh((d - knee) / (1 - knee)), d)
    return (np.power(np.clip(d, 0, 1), 1 / 2.2) * 255 + .5).astype(np.uint8)

dec = ['ffmpeg', '-v', 'error', '-i', SRC] + (['-ss', str(FRAME), '-frames:v', '1'] if FRAME is not None else []) + \
      ['-an', '-vf', 'scale=in_color_matrix=bt2020:in_range=tv:out_range=pc,format=rgb48le', '-f', 'rawvideo', '-']
# NB: -ss after -i decodes up to the frame (accurate); fine for a single test frame
dec_p = subprocess.Popen(dec, stdout=subprocess.PIPE)
n = w * h * 6
if FRAME is not None:
    out = convert(np.frombuffer(dec_p.stdout.read(n), np.uint16).reshape(h, w, 3))
    enc = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-i', '-', DST], input=out.tobytes())
    sys.exit(enc.returncode)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', fr, '-i', '-', '-i', SRC,
    '-map', '0:v', '-map', '1:a:0?', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', '-c:a', 'aac', '-b:a', '192k', '-shortest', DST], stdin=subprocess.PIPE)
cnt = 0
while True:
    buf = dec_p.stdout.read(n)
    if len(buf) < n: break
    try: enc.stdin.write(convert(np.frombuffer(buf, np.uint16).reshape(h, w, 3)).tobytes()); cnt += 1
    except BrokenPipeError: break          # encoder stopped early (-shortest, audio ended first): normal
enc.stdin.close(); enc.wait(); print(cnt, 'frames ->', DST)
