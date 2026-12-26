import json
import subprocess
from pathlib import Path

def fmt_srt_time(sec: float) -> str:
    ms = int(round((sec - int(sec)) * 1000))
    total = int(sec)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def build_srt(manifest: dict, out_srt: Path) -> None:
    shots = manifest.get("shots", [])
    target = float(manifest.get("target_duration_sec", 61))
    cursor = 0.0
    lines = []
    for idx, shot in enumerate(shots, start=1):
        dur = float(shot.get("duration", target / max(len(shots), 1)))
        start, end = cursor, min(cursor + dur, target)
        text = shot.get("narration", f"Shot {idx}")
        lines.append(f"{idx}\n{fmt_srt_time(start)} --> {fmt_srt_time(end)}\n{text}\n")
        cursor = end
        if cursor >= target:
            break
    out_srt.write_text("\n".join(lines), encoding="utf-8")

def run_ffmpeg(args: list[str]) -> None:
    subprocess.run(["ffmpeg", "-y", *args], check=True)

def escape_filter_path(path: Path) -> str:
    s = str(path.resolve())
    return s.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")

def main() -> None:
    manifest = json.loads(Path("shot_manifest.json").read_text(encoding="utf-8"))
    width, height = manifest.get("resolution", [1080, 1920])
    fps = int(manifest.get("fps", 30))
    duration = float(manifest.get("target_duration_sec", 61))

    work_dir = Path("_work_clips")
    work_dir.mkdir(exist_ok=True)

    srt_path = work_dir / "subtitles.srt"
    build_srt(manifest, srt_path)

    video_raw = work_dir / "video_9x16.mp4"
    run_ffmpeg([
        "-f", "lavfi",
        "-i", f"color=c=0x111827:s={width}x{height}:r={fps}:d={duration}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(video_raw),
    ])

    video_sub = work_dir / "video_9x16_sub.mp4"
    srt_escaped = escape_filter_path(srt_path)
    force_style = "FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=180"
    run_ffmpeg([
        "-i", str(video_raw),
        "-vf", f"subtitles='{srt_escaped}':force_style='{force_style}'",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        str(video_sub),
    ])

    vo = Path(manifest.get("voiceover", "voiceover.mp3"))
    bgm = Path(manifest.get("bgm", "bgm.mp3"))
    out_final = Path("output_short_9x16.mp4")

    if vo.exists() and bgm.exists():
        filter_complex = (
            "[1:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[vo_main][vo_sc];"
            "[2:a]aresample=48000,aformat=channel_layouts=stereo[bgm_s];"
            "[bgm_s][vo_sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=250:makeup=1[ducked];"
            "[vo_main][ducked]amix=inputs=2:duration=first:weights=1.2 0.7:normalize=0[mix];"
            "[mix]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]"
        )
        run_ffmpeg([
            "-i", str(video_sub),
            "-i", str(vo),
            "-i", str(bgm),
            "-filter_complex", filter_complex,
            "-map", "0:v:0", "-map", "[aout]",
            "-t", str(duration),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            str(out_final),
        ])
    else:
        print("Catatan: voiceover.mp3 atau bgm.mp3 belum ada; menyimpan video sub saja.")
        out_final.write_bytes(video_sub.read_bytes())

    print(f"Selesai: {out_final} | SRT: {srt_path}")

if __name__ == "__main__":
    main()
