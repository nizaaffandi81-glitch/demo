#!/bin/bash
# usage: mix_voice.sh video.mp4 out.mp4 prefix start1 start2 ... (scene start seconds; clips voice/<prefix>_s1.mp3 ...)
V=$1; O=$2; P=$3; shift 3
ins=(); fc=""; i=1; n=0
for s in "$@"; do ms=$(python3 -c "print(int(($s+0.25)*1000))"); ins+=(-i voice/${P}_s$i.mp3); fc+="[$i:a]adelay=${ms}|${ms}[a$i];"; mix+="[a$i]"; i=$((i+1)); n=$((n+1)); done
ffmpeg -y -loglevel error -i "$V" "${ins[@]}" -filter_complex "${fc}${mix}amix=inputs=$n:normalize=0,apad[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest "$O"
