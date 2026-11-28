#!/bin/bash
# B6: attach the owner's real voice-over to the picture-lock video, then make subtitles.
#   ./finalize.sh <vo.wav | folder with 01_hook.wav ... 08_penutup.wav>  [MUSIC=<royalty-free.mp3>]
# - One file: placed from 0:00 (record it with the same pauses as the guide video).
# - A folder: each section file is placed at its slot from build/sections.json (recommended).
# Steps: high-pass 80 Hz + light de-noise (afftdn) + loudnorm −16 LUFS; optional music at −24 LUFS with sidechain ducking;
# faster-whisper (id) subtitles corrected with a glossary, max 42 characters per line and 2 lines; burned-in version.
# Outputs in ~/Desktop/VIDEO_CAC: RemediAide_CAC2026_FINAL.mp4 (burned subs), RemediAide_CAC2026_FINAL_clean.mp4 + .srt
set -euo pipefail
V=~/Desktop/VIDEO_CAC
PY=/Users/salmonella/Downloads/remediaide-main/ml/.venv/bin/python
FF=$($PY -c "import static_ffmpeg,shutil; static_ffmpeg.add_paths(); print(shutil.which('ffmpeg'))")
PIC=$V/RemediAide_CAC2026_PICTURELOCK_v1.mp4
IN=${1:?usage: finalize.sh <vo.wav | folder>}
W=$V/build/final; mkdir -p $W
VOF="voclean"   # high-pass, de-noise, loudness
CLEAN="highpass=f=80,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11"

if [ -d "$IN" ]; then
  ARGS=(); MIX=""; n=0
  for s in 01_hook 02_masalah 03_solusi 04_wow 05_bukti 06_indonesia 07_mitra 08_penutup; do
    f=$(ls "$IN"/${s}.* 2>/dev/null | head -1 || true); [ -n "$f" ] || { echo "missing $s"; continue; }
    ms=$($PY -c "import json;print(int(json.load(open('$V/build/sections.json'))['starts']['$s']*1000)+150)")
    ARGS+=(-i "$f"); MIX+="[$n:a]aresample=48000,aformat=channel_layouts=mono,adelay=${ms}|${ms}[a$n];"; n=$((n+1))
  done
  LBL=$(for i in $(seq 0 $((n-1))); do printf "[a%d]" $i; done)
  $FF -v error -y "${ARGS[@]}" -filter_complex "${MIX}${LBL}amix=inputs=$n:normalize=0,$CLEAN[o]" -map "[o]" -ar 48000 $W/vo.wav
else
  $FF -v error -y -i "$IN" -af "aresample=48000,aformat=channel_layouts=mono,$CLEAN" -ar 48000 $W/vo.wav
fi

if [ -n "${MUSIC:-}" ]; then
  $FF -v error -y -i $W/vo.wav -stream_loop -1 -i "$MUSIC" -filter_complex \
    "[1:a]aresample=48000,loudnorm=I=-24[m];[0:a]asplit=2[v][sc];[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md];[v][md]amix=inputs=2:normalize=0:duration=first[o]" \
    -map "[o]" $W/mix.wav
else
  cp $W/vo.wav $W/mix.wav
fi

VDUR=$($PY -c "import static_ffmpeg,shutil,subprocess; static_ffmpeg.add_paths(); print(subprocess.run([shutil.which('ffprobe'),'-v','error','-show_entries','format=duration','-of','csv=p=0','$PIC'],capture_output=True,text=True).stdout.strip())")
$FF -v error -y -i $PIC -i $W/mix.wav -filter_complex "[1:a]apad=whole_dur=${VDUR}[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -t $VDUR -movflags +faststart \
  $V/RemediAide_CAC2026_FINAL_clean.mp4

$PY - "$W/vo.wav" "$V/RemediAide_CAC2026_FINAL.srt" <<'PYEOF'
import re, sys, textwrap
import numpy as np
from scipy.io import wavfile
from faster_whisper import WhisperModel
GLOSS = {r"\bremedi ?a[iy]d(e)?\b": "RemediAide", r"\bc ?r ?i\b": "CRI", r"\bco[ -]?kt\b|\bko[ -]?kt\b|\bkoka te\b": "CO-KT",
         r"\bmap[ -]?id\b": "MAP-ID", r"\bkonformal\b|\bconformal\b": "conformal", r"\be ?di\b|\beedi\b": "Eedi",
         r"\bmiskonsep(s|t)i\b": "miskonsepsi", r"\bpisa\b": "PISA", r"\bmap ?at ?(3|tiga|tri)\b": "MAP@3",
         r"\bnol rupiah\b": "Rp0", r"\bgpu\b|\bji pi yu\b": "GPU", r"\bem ?el\b": "ML"}
sr, a = wavfile.read(sys.argv[1]); a = a.astype(np.float32) / (32768.0 if a.dtype == np.int16 else 1.0)
if a.ndim > 1: a = a.mean(1)
m = WhisperModel("small", device="cpu", compute_type="int8")
segs, _ = m.transcribe(a if sr == 16000 else np.interp(np.linspace(0, len(a), int(len(a) * 16000 / sr)), np.arange(len(a)), a).astype(np.float32),
                       language="id", vad_filter=True, word_timestamps=True)
def ts(t): h, r = divmod(t, 3600); mi, s = divmod(r, 60); return f"{int(h):02d}:{int(mi):02d}:{s:06.3f}".replace(".", ",")
cues = []
for s in segs:
    words = s.words or []
    chunk, start = [], None
    for w in words:
        if start is None: start = w.start
        chunk.append(w.word)
        txt = "".join(chunk).strip()
        if len(txt) > 70 or w.word.strip().endswith((".", "?", ",", ";")) and len(txt) > 35:
            cues.append((start, w.end, txt)); chunk, start = [], None
    if chunk: cues.append((start, words[-1].end, "".join(chunk).strip()))
out = []
for i, (a0, a1, t) in enumerate(cues, 1):
    for pat, rep in GLOSS.items(): t = re.sub(pat, rep, t, flags=re.I)
    lines = textwrap.wrap(t, 42)[:2]
    out.append(f"{i}\n{ts(a0)} --> {ts(a1)}\n" + "\n".join(lines) + "\n")
open(sys.argv[2], "w").write("\n".join(out))
print(len(out), "cues")
PYEOF
cp $V/RemediAide_CAC2026_FINAL.srt $V/RemediAide_CAC2026_FINAL_clean.srt
SRT_ESC=$(echo "$V/RemediAide_CAC2026_FINAL.srt" | sed 's/:/\\:/g')
$FF -v error -y -i $V/RemediAide_CAC2026_FINAL_clean.mp4 -vf \
  "subtitles='$SRT_ESC':force_style='FontName=Arial,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=1,Shadow=1,Alignment=2,MarginV=22'" \
  -c:v libx264 -crf 19 -preset medium -c:a copy -movflags +faststart $V/RemediAide_CAC2026_FINAL.mp4
ls -la $V/RemediAide_CAC2026_FINAL*
