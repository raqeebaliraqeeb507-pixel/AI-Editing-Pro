import asyncio
import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from . import db
from .config import settings
from .deps import video_path
from .errors import MediaError, UserError
from .routers import ai, user, video

log = logging.getLogger("app")
logging.basicConfig(level=logging.INFO)

for d in (settings.public_dir / "frames", settings.tmp_dir):
    d.mkdir(parents=True, exist_ok=True)


async def _janitor():
    """Deletes old videos so the disk doesn't fill up."""
    while True:
        try:
            ids = db.expired_videos(time.time() - settings.retention_hours * 3600)
            for vid in ids:
                video_path(vid).unlink(missing_ok=True)
            if ids:
                db.delete_video_rows(ids)
        except Exception:
            log.exception("janitor failed")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    db.fail_orphan_jobs()
    task = asyncio.create_task(_janitor())
    yield
    task.cancel()


app = FastAPI(title="AI Video Studio API", lifespan=lifespan)

# Video ids are random 128-bit values, so /files/<id>.mp4 URLs work without headers (the player and
# downloader in the app can't send them). Treat them as private links.
app.mount("/files", StaticFiles(directory=settings.public_dir), name="files")

app.include_router(user.router)
app.include_router(video.router)
app.include_router(ai.router)


@app.get("/health")
def health():
    return {"ok": True, "provider": settings.gen_provider}


@app.exception_handler(UserError)
async def user_error(_: Request, e: UserError):
    return JSONResponse({"detail": str(e)}, status_code=400)


@app.exception_handler(MediaError)
async def media_error(_: Request, e: MediaError):
    log.error("media error: %s", e)
    return JSONResponse({"detail": "Video processing failed"}, status_code=500)
