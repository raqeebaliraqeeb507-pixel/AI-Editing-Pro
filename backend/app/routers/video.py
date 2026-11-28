import shutil
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel

from .. import db
from ..config import settings
from ..deps import device_id_dep, resolve_video, new_video_id, url_for, video_path
from ..errors import UserError
from ..services import editor
from ..services import ffmpeg_service as ff

router = APIRouter(prefix="/video")


async def save_upload(file: UploadFile, max_mb: int, suffix: str):
    dest = settings.tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    size = 0
    with open(dest, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > max_mb * 1024 * 1024:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"File is larger than {max_mb} MB")
            out.write(chunk)
    return dest


@router.post("/upload")
async def upload(file: UploadFile, device_id: str = Depends(device_id_dep)):
    raw = await save_upload(file, settings.max_upload_mb, ".bin")
    try:
        media = await ff.probe(raw)  # rejects anything that isn't a real video
        if media.duration > settings.max_video_seconds:
            raise UserError(f"Videos can be up to {settings.max_video_seconds // 60} minutes long")
        vid = new_video_id()
        await ff.normalize_upload(raw, video_path(vid))
        db.add_video(vid, device_id)
        return {"video_id": vid, "url": url_for(vid)}
    finally:
        raw.unlink(missing_ok=True)


class CaptionsBody(BaseModel):
    video_id: str
    language: str = "auto"


@router.post("/captions")
async def captions(body: CaptionsBody, device_id: str = Depends(device_id_dep)):
    src = resolve_video(body.video_id, device_id)
    lang = body.language if body.language in ("auto", "en", "ur") else "auto"
    vid, msg = await editor.execute("captions", {"language": lang}, src, device_id)
    return editor.result(vid, msg)


class TemplateBody(BaseModel):
    video_id: str
    preset_id: str


@router.post("/template")
async def template(body: TemplateBody, device_id: str = Depends(device_id_dep)):
    src = resolve_video(body.video_id, device_id)
    media = await ff.probe(src)
    vf = ff.template_filter(body.preset_id, media.duration)  # raises UserError for unknown ids
    vid = new_video_id()
    await ff.apply(src, video_path(vid), vf=vf)
    db.add_video(vid, device_id)
    return editor.result(vid, "Template applied.")


class ExportBody(BaseModel):
    video_id: str


@router.post("/export")
async def export(body: ExportBody, device_id: str = Depends(device_id_dep)):
    """Final render: clean re-encode with metadata stripped. Ads are handled in the app, not here."""
    src = resolve_video(body.video_id, device_id)
    vid = new_video_id()
    dst = video_path(vid)
    await ff._run([
        "ffmpeg", "-y", "-i", str(src), "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dst),
    ])
    db.add_video(vid, device_id)
    return {"url": url_for(vid)}
