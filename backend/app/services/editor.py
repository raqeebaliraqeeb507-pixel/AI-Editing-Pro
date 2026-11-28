"""Executes one routed action against a source video and produces a new video file."""
import asyncio
import logging
from pathlib import Path

from .. import db
from ..config import settings
from ..deps import new_video_id, url_for, video_path
from ..errors import MediaError, UserError
from . import ffmpeg_service as ff
from . import generative, whisper_service

log = logging.getLogger("editor")

NEEDS_VIDEO = {"trim", "speed", "filter", "captions", "bg_remove", "scene_replace", "scene_extend"}


async def generate_new_video(device_id: str, prompt: str, duration: int) -> str:
    """Text-to-video: provider -> normalized mp4 -> registered video id."""
    if len(prompt) < 3:
        raise UserError("Describe the video you want to create")
    raw = generative.temp_path(".mp4")
    try:
        await generative.get_provider().generate(prompt, duration=duration, aspect="9:16", image_url=None, dest=raw)
        vid = new_video_id()
        await ff.normalize_clip(raw, video_path(vid))
        db.add_video(vid, device_id)
        return vid
    finally:
        raw.unlink(missing_ok=True)


async def _generate_from_frame(src: Path, at: float, prompt: str, duration: int, dest: Path) -> None:
    """Image-to-video: the provider fetches the frame over HTTP, so PUBLIC_BASE_URL must be reachable by it."""
    frames_dir = settings.public_dir / "frames"
    frames_dir.mkdir(exist_ok=True)
    frame = frames_dir / f"{new_video_id()}.jpg"
    try:
        await ff.extract_frame(src, frame, at)
        image_url = f"{settings.public_base_url.rstrip('/')}/files/frames/{frame.name}"
        await generative.get_provider().generate(
            prompt or "Continue the scene naturally", duration=duration, aspect="9:16", image_url=image_url, dest=dest
        )
    finally:
        frame.unlink(missing_ok=True)


async def execute(action: str, params: dict, src: Path | None, device_id: str) -> tuple[str, str]:
    """Returns (new_video_id, message). The caller handles credits and ownership."""
    if action == "text_to_video":
        vid = await generate_new_video(device_id, params["prompt"], params.get("duration", 5))
        return vid, "Your AI video is ready."

    if src is None:
        raise UserError("Load a video first")

    vid = new_video_id()
    dst = video_path(vid)
    media = await ff.probe(src)
    msg = "Done."

    if action == "trim":
        if params.get("auto_silence"):
            start, end = await ff.detect_silence_bounds(src, media.duration)
        else:
            start, end = params.get("start", 0.0), params.get("end", media.duration)
        end = min(end, media.duration)
        if not (0 <= start < end) or end - start < 0.3:
            raise UserError("That trim range doesn't work for this video")
        await ff.trim(src, dst, start, end)
        msg = f"Trimmed to {start:.1f}s to {end:.1f}s."

    elif action == "speed":
        factor = params["factor"]
        await ff.change_speed(src, dst, factor, media.has_audio)
        msg = f"Playback is now {factor:g}x."

    elif action == "filter":
        name = params["name"]
        await ff.apply(src, dst, vf=ff.FILTERS[name])
        msg = f"Applied the {name} look."

    elif action == "captions":
        segments, lang = await whisper_service.transcribe_segments(src, params.get("language", "auto"))
        if not segments:
            raise UserError("I couldn't find any speech to caption")
        await ff.burn_subtitles(src, dst, ff.make_srt(segments), lang)
        msg = f"Added captions ({lang})."

    elif action == "bg_remove":
        if media.duration > settings.bg_remove_max_seconds:
            raise UserError(f"Background removal works on clips up to {settings.bg_remove_max_seconds} seconds for now")
        await asyncio.to_thread(ff.remove_background_sync, src, dst, media.duration, media.has_audio)
        msg = "Background removed (green screen)."

    elif action == "scene_extend":
        seconds = params.get("seconds", 5)
        clip = generative.temp_path(".mp4")
        norm = generative.temp_path(".mp4")
        try:
            await _generate_from_frame(src, media.duration - 0.1, params.get("prompt", ""), seconds, clip)
            await ff.normalize_clip(clip, norm)
            await ff.concat([src, norm], dst, media.width or 720, media.height or 1280)
        finally:
            clip.unlink(missing_ok=True)
            norm.unlink(missing_ok=True)
        msg = f"Extended the scene by about {seconds} seconds."

    elif action == "scene_replace":
        start, end = params.get("start", 0.0), min(params.get("end", 0.0), media.duration)
        if not (0 <= start < end):
            raise UserError("Tell me which part to replace, e.g. 'replace 2s to 6s with a beach at sunset'")
        clip = generative.temp_path(".mp4")
        norm = generative.temp_path(".mp4")
        before = generative.temp_path(".mp4")
        after = generative.temp_path(".mp4")
        temps = [clip, norm, before, after]
        try:
            await _generate_from_frame(src, start, params.get("prompt", ""), 10 if end - start > 6 else 5, clip)
            await ff.normalize_clip(clip, norm)
            parts: list[Path] = []
            if start > 0.3:
                await ff.trim(src, before, 0, start)
                parts.append(before)
            parts.append(norm)
            if media.duration - end > 0.3:
                await ff.trim(src, after, end, media.duration)
                parts.append(after)
            await ff.concat(parts, dst, media.width or 720, media.height or 1280)
        finally:
            for t in temps:
                t.unlink(missing_ok=True)
        msg = f"Replaced {start:.1f}s to {end:.1f}s with a new AI scene."

    else:
        raise UserError("That edit isn't supported yet")

    if not dst.exists():
        raise MediaError("No output produced")
    db.add_video(vid, device_id)
    return vid, msg


def result(video_id: str, message: str) -> dict:
    return {"video_id": video_id, "url": url_for(video_id), "message": message}
