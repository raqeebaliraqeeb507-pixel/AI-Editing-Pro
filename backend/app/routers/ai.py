import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .. import credits, db
from ..config import settings
from ..deps import device_id_dep, resolve_video, url_for
from ..errors import ProviderError, UserError
from ..services import editor, llm_router, whisper_service
from .video import save_upload

log = logging.getLogger("ai")
router = APIRouter(prefix="/ai")
_tasks: set[asyncio.Task] = set()


@router.post("/transcribe")
async def transcribe(file: UploadFile, device_id: str = Depends(device_id_dep)):
    """Voice command audio -> text (Whisper). Free."""
    path = await save_upload(file, settings.max_audio_mb, ".m4a")
    try:
        text, lang = await whisper_service.transcribe_text(path)
    finally:
        path.unlink(missing_ok=True)
    if not text:
        raise HTTPException(422, "I couldn't hear anything. Try again.")
    return {"text": text, "language": lang}


class CommandBody(BaseModel):
    video_id: str | None = None
    text: str = Field(min_length=1, max_length=600)


@router.post("/command")
async def command(body: CommandBody, device_id: str = Depends(device_id_dep)):
    src = resolve_video(body.video_id, device_id) if body.video_id else None
    routed = await llm_router.route(body.text, has_video=src is not None)
    action, params = routed["action"], routed["params"]
    requires_pro = action in credits.COSTS
    info = {"action": action, "params": params, "requires_pro": requires_pro, "message": routed["reply"]}

    if action == "none":
        if not body.video_id or src is None:
            raise HTTPException(400, routed["reply"] or "Load a video first")
        return {**editor.result(body.video_id, routed["reply"]), "routed": info}

    if action in editor.NEEDS_VIDEO and src is None:
        raise HTTPException(400, "Load a video first")

    # Server-side Pro gate: charge BEFORE the expensive call, refund if it fails
    charge = credits.authorize(device_id, action) if requires_pro else None
    try:
        vid, msg = await editor.execute(action, params, src, device_id)
    except Exception:
        if charge:
            credits.refund(charge)
        raise
    return {**editor.result(vid, msg), "routed": info}


class GenerateBody(BaseModel):
    prompt: str = Field(min_length=3, max_length=500)
    duration: int = 5


@router.post("/generate")
async def generate(body: GenerateBody, device_id: str = Depends(device_id_dep)):
    """Text/voice-to-video (Pro). Runs as a background job because providers take 1 to 5 minutes."""
    charge = credits.authorize(device_id, "text_to_video")
    job_id = db.create_job(device_id, charge.amount)
    task = asyncio.create_task(_run_job(job_id, device_id, body.prompt, 10 if body.duration >= 8 else 5, charge))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return {"job_id": job_id}


async def _run_job(job_id: str, device_id: str, prompt: str, duration: int, charge: credits.Charge):
    try:
        db.update_job(job_id, status="running")
        vid = await editor.generate_new_video(device_id, prompt, duration)
        db.update_job(job_id, status="done", video_id=vid)
    except Exception as e:
        log.exception("generation job %s failed", job_id)
        credits.refund(charge)
        safe = str(e) if isinstance(e, (UserError, ProviderError)) else "Generation failed"
        db.update_job(job_id, status="failed", error=safe[:200])


@router.get("/jobs/{job_id}")
def job(job_id: str, device_id: str = Depends(device_id_dep)):
    j = db.get_job(job_id)
    if not j or j["device_id"] != device_id:
        raise HTTPException(404, "Job not found")
    out = {"status": j["status"]}
    if j["status"] == "done":
        out.update(video_id=j["video_id"], url=url_for(j["video_id"]))
    if j["status"] == "failed":
        out["error"] = j["error"]
    return out
