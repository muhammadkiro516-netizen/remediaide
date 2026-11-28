"""B6: assemble the picture-lock video (no VO) and the TTS guide version.

  ml/.venv/bin/python scripts/video/build_video.py [--guide]
Inputs live in ~/Desktop/VIDEO_CAC (aset_sdr/, aset_olah/, klip/, grafis/, tts/). The edit decision list (EDL) below gives
each section's segments; section lengths follow the guide TTS (tts/NN_*.aiff + 0.6 s), so the real VO recorded later
fits the same slots. Crossfades of 10 frames between all segments; segment lengths are padded to keep section starts.
Outputs: RemediAide_CAC2026_PICTURELOCK_v1.mp4, RemediAide_CAC2026_GUIDE_TTS.mp4, build/sections.json
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import static_ffmpeg

static_ffmpeg.add_paths()
FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")
V = Path.home() / "Desktop/VIDEO_CAC"
SEG = V / "build/seg"
SEG.mkdir(parents=True, exist_ok=True)
XF = 10 / 30  # crossfade
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
GRADE = "eq=contrast=1.04:saturation=1.06,colorbalance=rs=0.03:gs=0.01:bs=-0.03"


def dur(p):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def run(args):
    r = subprocess.run([FF, "-v", "error", "-y", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


SECTIONS = ["01_hook", "02_masalah", "03_solusi", "04_wow", "05_bukti", "06_indonesia", "07_mitra", "08_penutup"]

# (kind, source, start, share) — share = fraction of the section length; None = fixed seconds given in `start2`
EDL = {
    "01_hook": [("cam", "aset_sdr/lama_video_76.mp4", 0.0, 4.0), ("gfx", "grafis/g02_hook.webm", 0.5, 9.0),
                ("cam", "aset_sdr/lama_video_76.mp4", 7.2, None)],
    "02_masalah": [("cam", "aset_sdr/lama_video_4.mp4", 12.0, 4.3), ("cam", "aset_sdr/lama_video_4.mp4", 0.0, 1.4),
                   ("screen", "klip/c03_login_juri.webm", "C03", None)],
    "03_solusi": [("gfx", "grafis/g03_tiga_lapis.webm", 0.5, 11.0), ("phone", "klip2/c02_siswa.webm", "C02", None)],
    "04_wow": [("screen", "klip/c06_budi.webm", "C06", 12.5), ("screen", "klip/c04_mode_ai.webm", "C04", 8.5),
               ("screen", "klip/c05_toggle.webm", "C05", None)],
    "05_bukti": [("gfx", "grafis/g06_bukti.webm", 0.5, 8.0), ("gfx", "grafis/g04_e8.webm", 0.5, 9.0),
                 ("gfx", "grafis/g05_fairness.webm", 0.5, 8.6), ("screen", "klip/c09_metodologi.webm", "C09", None)],
    "06_indonesia": [("screen", "klip/c07_edge_live.webm", "C07", 6.0), ("gfx", "grafis/g07_indonesia.webm", 0.5, None)],
    "07_mitra": [("cam", "aset_sdr/IMG_8298.mp4", 7.0, 2.4), ("photo", "aset_olah/IMG_8328_blur.jpg", 0, 4.6),
                 ("gfx", "grafis/g08_belum.webm", 2.0, None)],
    "08_penutup": [("screen", "klip/c10_github.webm", "C10", 4.6), ("gfx", "grafis/g09_penutup.webm", 0.5, None)],
}
STARTS = json.loads((V / "build/clip_starts.json").read_text()) if (V / "build/clip_starts.json").exists() else {}
END_HOLD = 2.5  # extra seconds on the closing card


def seg(i, kind, src, start, length):
    out = SEG / f"{i:02d}.mp4"
    src = V / src
    base = "fps=30,format=yuv420p"
    if kind == "cam":
        # slow pan across a 10% larger frame (stable alternative to zoompan on video input)
        vf = (f"scale=2112:1188:flags=lanczos,{GRADE},crop=1920:1080:x='(iw-ow)*min(t/{length},1)':y='(ih-oh)/2',{base}")
        run(["-ss", start, "-t", length, "-i", src, "-vf", vf, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", out])
    elif kind in ("screen", "gfx"):
        # app clips were recorded at a 1440×810 viewport: the page sits in the top-left of the 1920×1080 frame
        crop = "crop=1440:810:0:0," if kind == "screen" and "klip" in str(src) else ""
        vf = f"{crop}scale=1920:1080:flags=lanczos,{base}"
        run(["-ss", start, "-t", length, "-i", src, "-vf", vf, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", out])
    elif kind == "phone":
        bg = V / "grafis/phone_bg.png"
        fc = (f"[1:v]fps=30,crop=390:844:0:0,scale=-2:960:flags=lanczos,trim=duration={length},setpts=PTS-STARTPTS[p];"
              f"[0:v][p]overlay=(W-w)/2:60,{base}")
        run(["-loop", "1", "-t", length, "-i", bg, "-ss", start, "-i", src, "-filter_complex", fc, "-t", length,
             "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", out])
    elif kind == "photo":
        n = int(length * 30)
        cap = "Kami sudah bertemu guru di SMA mitra. Pilot dengan label guru adalah langkah berikutnya."
        vf = (f"scale=3840:-2,zoompan=z='1.0+0.06*on/{n}':d={n}:x='iw/2-(iw/zoom/2)':y='ih*0.42-(ih/zoom/2)':s=1920x1080:fps=30,"
              f"drawtext=fontfile='{FONT}':text='{cap}':fontsize=38:fontcolor=white:box=1:boxcolor=0x0f172a@0.8:"
              f"boxborderw=18:x=(w-text_w)/2:y=h-120,"
              f"drawtext=fontfile='{FONT}':text='wajah siswa diburamkan':fontsize=24:fontcolor=white:box=1:"
              f"boxcolor=0x0f172a@0.6:boxborderw=8:x=w-text_w-30:y=30,{base}")
        run(["-loop", "1", "-i", src, "-vf", vf, "-t", length, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", out])
    return out


def main():
    guide = "--guide" in sys.argv
    tts = {s: dur(V / f"tts/{s}.aiff") for s in SECTIONS}
    secs = {s: round(tts[s] + 0.6, 3) for s in SECTIONS}
    secs[SECTIONS[-1]] += END_HOLD
    files, lens, starts, t = [], [], {}, 0.0
    i = 0
    for s in SECTIONS:
        starts[s] = t
        parts = EDL[s]
        fixed = sum(p[3] for p in parts if p[3] is not None)
        free = [p for p in parts if p[3] is None]
        rest = max(secs[s] - fixed, 1.0)
        for kind, src, start, length in parts:
            L = length if length is not None else rest / len(free)
            st = STARTS.get(start, 0.0) if isinstance(start, str) else start
            L_eff = L + (XF if i > 0 else 0)  # pad to absorb the crossfade
            files.append(seg(i, kind, src, st, round(L_eff, 3)))
            lens.append(L_eff)
            i += 1
        t += secs[s]
    # crossfade chain
    inputs, fc, prev, off = [], [], "0:v", 0.0
    for k, f in enumerate(files):
        inputs += ["-i", f]
    for k in range(1, len(files)):
        off += lens[k - 1] - XF
        fc.append(f"[{prev}][{k}:v]xfade=transition=fade:duration={XF:.4f}:offset={off:.4f}[x{k}]")
        prev = f"x{k}"
    total = sum(lens) - XF * (len(files) - 1)
    pl = V / "RemediAide_CAC2026_PICTURELOCK_v1.mp4"
    run([*inputs, "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", ";".join(fc),
         "-map", f"[{prev}]", "-map", f"{len(files)}:a", "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt",
         "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", pl])
    (V / "build/sections.json").write_text(json.dumps({"starts": starts, "lengths": secs, "total": total}, indent=1))
    print("picture lock", pl, round(total, 2), "s")
    if guide:
        ins, mix = ["-i", pl], []
        for k, s in enumerate(SECTIONS):
            ins += ["-i", V / f"tts/{s}.aiff"]
            ms = int(starts[s] * 1000) + 150
            mix.append(f"[{k + 1}:a]aresample=48000,adelay={ms}|{ms}[a{k}]")
        mix.append("".join(f"[a{k}]" for k in range(len(SECTIONS))) + f"amix=inputs={len(SECTIONS)}:normalize=0,loudnorm=I=-16:TP=-1.5[a]")
        mix.append(f"[0:v]drawtext=fontfile='{FONT}':text='VO sementara (TTS)':fontsize=26:fontcolor=white@0.85:box=1:"
                   f"boxcolor=black@0.45:boxborderw=8:x=w-text_w-24:y=h-54[v]")
        g = V / "RemediAide_CAC2026_GUIDE_TTS.mp4"
        run([*ins, "-filter_complex", ";".join(mix), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-preset",
             "medium", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", "-movflags", "+faststart", g])
        print("guide", g)


if __name__ == "__main__":
    main()
