#!/usr/bin/env python3
"""Give the words of a KNOWN script exact timings from a (possibly misheard) whisper words.json.
Usage: python3 scripts/sync_words.py "the narration text" words.json [out.json]
Matches script words to whisper words (anchors), spreads the rest between anchors by letter count, so every script word gets
{w, start, end} even when whisper wrote digits ("61") for number words ("enam puluh satu") or misheard a word.
Output: {"words": [{"w","start","end"}, ...]} in the script's own spelling. Use it to time word-by-word text reveals
and to fire an illustration on the exact word being spoken (find the word in the list, use its start)."""
import sys, json, re, difflib
norm = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
text, src = sys.argv[1], sys.argv[2]
out = sys.argv[3] if len(sys.argv) > 3 else None
S = text.split()
W = json.load(open(src, encoding='utf-8'))['words']
sn, wn = [norm(x) for x in S], [norm(x['w']) for x in W]
res = [None] * len(S)
for a, b, n in difflib.SequenceMatcher(None, sn, wn, autojunk=False).get_matching_blocks():
    for k in range(n): res[a + k] = (W[b + k]['start'], W[b + k]['end'])
t0, t1 = W[0]['start'], W[-1]['end']
i = 0
while i < len(S):
    if res[i]: i += 1; continue
    j = i
    while j < len(S) and not res[j]: j += 1
    lo = res[i - 1][1] if i else t0
    hi = res[j][0] if j < len(S) else t1
    wts = [max(2, len(norm(x))) for x in S[i:j]]; tot = sum(wts); t = lo
    for k in range(i, j):
        d = (hi - lo) * wts[k - i] / tot; res[k] = (round(t, 3), round(t + d, 3)); t += d
    i = j
words = [{'w': S[k], 'start': round(res[k][0], 3), 'end': round(res[k][1], 3)} for k in range(len(S))]
if out: json.dump({'words': words}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(' '.join(f"{x['w']}@{x['start']:.2f}" for x in words))
