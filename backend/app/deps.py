import re
import uuid
from pathlib import Path

from fastapi import Header, HTTPException

from . import db
from .config import settings

_DEVICE_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_VIDEO_RE = re.compile(r"^[0-9a-f]{32}$")


def device_id_dep(x_device_id: str = Header(default="")) -> str:
    # NOTE: a device id is an identifier, not a credential. Move to real auth (e.g. signed-in
    # users / RevenueCat app_user_id + JWT) before you rely on it for anything valuable.
    if not _DEVICE_RE.match(x_device_id):
        raise HTTPException(401, "Missing or invalid X-Device-Id")
    return x_device_id


def video_path(video_id: str) -> Path:
    return settings.public_dir / f"{video_id}.mp4"


def new_video_id() -> str:
    return uuid.uuid4().hex


def resolve_video(video_id: str | None, device_id: str) -> Path:
    """Returns the file for a video the device owns, or raises 404."""
    if not video_id or not _VIDEO_RE.match(video_id) or db.video_owner(video_id) != device_id:
        raise HTTPException(404, "Video not found")
    p = video_path(video_id)
    if not p.exists():
        raise HTTPException(404, "Video expired, please re-upload")
    return p


def url_for(video_id: str) -> str:
    return f"/files/{video_id}.mp4"
