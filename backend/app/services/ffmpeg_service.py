import asyncio
import json
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..config import settings
from ..errors import MediaError, UserError

_sem = asyncio.Semaphore(settings.max_concurrent_ffmpeg)

ENC = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
]

# Whitelisted filter presets. The LLM only picks a NAME, never raw FFmpeg arguments.
FILTERS = {
    "warm": "eq=saturation=1.15,colorbalance=rs=.10:gs=.02:bs=-.10",
    "cool": "eq=saturation=1.05,colorbalance=rs=-.08:bs=.10",
    "bw": "hue=s=0,eq=contrast=1.1",
    "vintage": "curves=preset=vintage",
    "vivid": "eq=saturation=1.5:contrast=1.1",
    "cinematic": "eq=contrast=1.1:saturation=1.1,colorbalance=rs=.08:gs=-.02:bs=-.08,vignette",
}

_PORTRAIT = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"

# preset_id -> (video filter, fade_in_seconds, fade_out_seconds). Matches constants/templates.ts.
TEMPLATE_PRESETS = {
    "cinematic_travel": (FILTERS["cinematic"], 0.8, 0.6),
    "vlog_intro": ("eq=saturation=1.25:brightness=0.03", 0.3, 0.0),
    "product_reveal": ("eq=contrast=1.1:saturation=1.05", 0.5, 0.5),
    "reel_beat": (f"{_PORTRAIT},eq=saturation=1.3:contrast=1.08", 0.2, 0.0),
    "eid_greeting": (FILTERS["warm"], 0.6, 0.6),
    "minimal_story": (f"{_PORTRAIT},eq=saturation=0.85", 0.4, 0.4),
}


@dataclass
class Media:
    duration: float
    has_audio: bool
    width: int
    height: int


async def _run(cmd: list[str], cwd: str | None = None, timeout: int = 900) -> tuple[str, str]:
    # No shell, argument list only: user text can never become a command.
    async with _sem:
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise MediaError("Processing timed out")
    if proc.returncode != 0:
        raise MediaError(err.decode(errors="ignore")[-600:])
    return out.decode(errors="ignore"), err.decode(errors="ignore")


async def probe(path: Path) -> Media:
    out, _ = await _run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    )
    info = json.loads(out)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video:
        raise UserError("That file doesn't contain a video stream")
    return Media(
        duration=float(info.get("format", {}).get("duration", 0) or 0),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        width=int(video.get("width", 0)),
        height=int(video.get("height", 0)),
    )


async def normalize_upload(src: Path, dst: Path) -> None:
    """Uploads are re-encoded once to H.264/AAC (max 1080p) so every later step sees the same format."""
    vf = "scale='min(1080,iw)':-2"
    await _run(["ffmpeg", "-y", "-i", str(src), "-vf", vf, *ENC, str(dst)])


async def apply(src: Path, dst: Path, vf: str | None = None, af: str | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-i", str(src)]
    if vf:
        cmd += ["-vf", vf]
    if af:
        cmd += ["-af", af]
    await _run(cmd + ENC + [str(dst)])


async def trim(src: Path, dst: Path, start: float, end: float) -> None:
    await _run(["ffmpeg", "-y", "-i", str(src), "-ss", f"{start:.3f}", "-to", f"{end:.3f}", *ENC, str(dst)])


async def detect_silence_bounds(src: Path, duration: float) -> tuple[float, float]:
    """Finds leading/trailing silence. Returns (start, end) of the part worth keeping."""
    _, err = await _run(
        ["ffmpeg", "-i", str(src), "-af", "silencedetect=noise=-35dB:d=0.5", "-f", "null", "-"]
    )
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    keep_start, keep_end = 0.0, duration
    if starts and starts[0] <= 0.1 and ends:
        keep_start = ends[0]
    if starts and (len(starts) > len(ends) or (ends and ends[-1] >= duration - 0.1)):
        keep_end = starts[-1]
    return keep_start, keep_end


def _atempo_chain(factor: float) -> str:
    # atempo accepts 0.5 to 2.0 per instance, so chain for bigger changes
    parts: list[float] = []
    while factor > 2.0:
        parts.append(2.0)
        factor /= 2.0
    while factor < 0.5:
        parts.append(0.5)
        factor /= 0.5
    parts.append(factor)
    return ",".join(f"atempo={p:.4f}" for p in parts)


async def change_speed(src: Path, dst: Path, factor: float, has_audio: bool) -> None:
    await apply(src, dst, vf=f"setpts=PTS/{factor:.4f}", af=_atempo_chain(factor) if has_audio else None)


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_srt(segments: list[tuple[float, float, str]]) -> str:
    blocks = []
    for i, (start, end, text) in enumerate(segments, 1):
        blocks.append(f"{i}\n{_srt_time(start)} --> {_srt_time(end)}\n{text.strip()}\n")
    return "\n".join(blocks)


async def burn_subtitles(src: Path, dst: Path, srt: str, language: str) -> None:
    # Run inside a temp dir and reference the .srt by bare name: avoids FFmpeg filter-path escaping.
    font = "Noto Naskh Arabic" if language in ("ur", "ar", "fa") else "Noto Sans"
    style = f"FontName={font},FontSize=20,Outline=2,Shadow=0,MarginV=60,Alignment=2,PrimaryColour=&H00FFFFFF"
    work = Path(tempfile.mkdtemp(dir=settings.tmp_dir))
    try:
        (work / "subs.srt").write_text(srt, encoding="utf-8")
        vf = f"subtitles=subs.srt:force_style='{style}'"
        await _run(["ffmpeg", "-y", "-i", str(src), "-vf", vf, *ENC, str(dst)], cwd=str(work))
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def extract_frame(src: Path, dst: Path, at: float) -> None:
    await _run(["ffmpeg", "-y", "-ss", f"{max(at, 0):.3f}", "-i", str(src), "-frames:v", "1", "-q:v", "2", str(dst)])


async def _ensure_audio(src: Path, dst: Path) -> Path:
    """Concat needs every part to have audio. Adds silence if the clip has none."""
    media = await probe(src)
    if media.has_audio:
        return src
    await _run([
        "ffmpeg", "-y", "-i", str(src), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-c:v", "copy", "-c:a", "aac", "-shortest", str(dst),
    ])
    return dst


async def concat(parts: list[Path], dst: Path, width: int, height: int) -> None:
    work = Path(tempfile.mkdtemp(dir=settings.tmp_dir))
    try:
        ready = [await _ensure_audio(p, work / f"a{i}.mp4") for i, p in enumerate(parts)]
        cmd = ["ffmpeg", "-y"]
        for p in ready:
            cmd += ["-i", str(p)]
        chains, labels = [], ""
        for i in range(len(ready)):
            chains.append(
                f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v{i}];"
                f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}]"
            )
            labels += f"[v{i}][a{i}]"
        graph = ";".join(chains) + f";{labels}concat=n={len(ready)}:v=1:a=1[v][a]"
        await _run(cmd + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", *ENC, str(dst)])
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def normalize_clip(src: Path, dst: Path) -> None:
    """Generated clips often have no audio track. Re-encode to the app's standard format with silent audio."""
    media = await probe(src)
    if media.has_audio:
        await _run(["ffmpeg", "-y", "-i", str(src), "-vf", "fps=30", *ENC, str(dst)])
    else:
        await _run([
            "ffmpeg", "-y", "-i", str(src), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-map", "0:v", "-map", "1:a", "-vf", "fps=30", "-shortest", *ENC, str(dst),
        ])


def template_filter(preset_id: str, duration: float) -> str:
    if preset_id not in TEMPLATE_PRESETS:
        raise UserError("Unknown template")
    vf, fade_in, fade_out = TEMPLATE_PRESETS[preset_id]
    chain = [vf]
    if fade_in:
        chain.append(f"fade=t=in:st=0:d={fade_in}")
    if fade_out and duration > fade_out * 2:
        chain.append(f"fade=t=out:st={duration - fade_out:.2f}:d={fade_out}")
    return ",".join(chain)


def remove_background_sync(src: Path, dst: Path, duration: float, has_audio: bool) -> None:
    """Optional AI background removal (rembg). Frame-by-frame, so it's limited to short clips."""
    import subprocess

    try:
        from PIL import Image
        from rembg import new_session, remove
    except ImportError:
        raise MediaError("Background removal needs the optional 'rembg' package")

    work = Path(tempfile.mkdtemp(dir=settings.tmp_dir))
    try:
        frames, out_frames = work / "in", work / "out"
        frames.mkdir()
        out_frames.mkdir()
        fps = 24
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(src), "-vf", f"fps={fps},scale=-2:720", str(frames / "%05d.png")],
            check=True, capture_output=True, timeout=600,
        )
        session = new_session("u2net_human_seg")
        for f in sorted(frames.glob("*.png")):
            cut = remove(Image.open(f).convert("RGB"), session=session).convert("RGBA")
            bg = Image.new("RGBA", cut.size, (0, 255, 0, 255))  # green screen, easy to key out later
            bg.alpha_composite(cut)
            bg.convert("RGB").save(out_frames / f.name)
        cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", str(out_frames / "%05d.png")]
        if has_audio:
            cmd += ["-i", str(src), "-map", "0:v", "-map", "1:a", "-shortest"]
        subprocess.run(cmd + ENC + [str(dst)], check=True, capture_output=True, timeout=600)
    except subprocess.CalledProcessError as e:
        raise MediaError(e.stderr.decode(errors="ignore")[-600:])
    finally:
        shutil.rmtree(work, ignore_errors=True)
