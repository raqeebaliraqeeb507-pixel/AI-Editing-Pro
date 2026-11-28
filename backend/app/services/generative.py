"""Generative video providers behind one interface: Luma, Runway, Kling, plus a local mock for development.

IMPORTANT: these vendors change endpoints, model names and parameters often. The request shapes below
follow their public docs as I know them; verify each one against the vendor's current API reference
before going live, and set the *_MODEL env vars to a model your account can use.
"""
import asyncio
import subprocess
import time
import uuid
from pathlib import Path

import httpx
import jwt

from ..config import settings
from ..errors import ProviderError

POLL_SECONDS = 5
TIMEOUT_SECONDS = 600


async def _download(url: str, dest: Path) -> Path:
    async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                async for chunk in r.aiter_bytes():
                    f.write(chunk)
    return dest


async def _poll(fetch, is_done, is_failed):
    """Generic poll loop. fetch() -> dict. Returns the final payload."""
    deadline = time.monotonic() + TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        await asyncio.sleep(POLL_SECONDS)
        data = await fetch()
        if is_failed(data):
            raise ProviderError(str(data)[:300])
        if is_done(data):
            return data
    raise ProviderError("The video provider took too long")


class Luma:
    BASE = "https://api.lumalabs.ai/dream-machine/v1/generations"

    async def generate(self, prompt: str, *, duration: int, aspect: str, image_url: str | None, dest: Path) -> Path:
        if not settings.luma_api_key:
            raise ProviderError("LUMA_API_KEY is not set")
        body = {"prompt": prompt, "model": settings.luma_model, "aspect_ratio": aspect, "duration": f"{duration}s"}
        if image_url:
            body["keyframes"] = {"frame0": {"type": "image", "url": image_url}}
        headers = {"Authorization": f"Bearer {settings.luma_api_key}"}
        async with httpx.AsyncClient(timeout=60, headers=headers) as c:
            r = await c.post(self.BASE, json=body)
            if r.status_code >= 400:
                raise ProviderError(f"Luma rejected the request ({r.status_code})")
            gid = r.json()["id"]

            async def fetch():
                return (await c.get(f"{self.BASE}/{gid}")).json()

            data = await _poll(fetch, lambda d: d.get("state") == "completed", lambda d: d.get("state") == "failed")
        return await _download(data["assets"]["video"], dest)


class Runway:
    BASE = "https://api.dev.runwayml.com/v1"
    RATIOS = {"9:16": "720:1280", "16:9": "1280:720", "1:1": "960:960"}

    async def generate(self, prompt: str, *, duration: int, aspect: str, image_url: str | None, dest: Path) -> Path:
        if not settings.runway_api_key:
            raise ProviderError("RUNWAY_API_KEY is not set")
        headers = {"Authorization": f"Bearer {settings.runway_api_key}", "X-Runway-Version": "2024-11-06"}
        body = {"model": settings.runway_model, "promptText": prompt, "ratio": self.RATIOS.get(aspect, "720:1280"), "duration": duration}
        if image_url:
            path, body["promptImage"] = "image_to_video", image_url
        else:
            path = "text_to_video"
        async with httpx.AsyncClient(timeout=60, headers=headers) as c:
            r = await c.post(f"{self.BASE}/{path}", json=body)
            if r.status_code >= 400:
                raise ProviderError(f"Runway rejected the request ({r.status_code})")
            tid = r.json()["id"]

            async def fetch():
                return (await c.get(f"{self.BASE}/tasks/{tid}")).json()

            data = await _poll(fetch, lambda d: d.get("status") == "SUCCEEDED", lambda d: d.get("status") in ("FAILED", "CANCELED"))
        return await _download(data["output"][0], dest)


class Kling:
    BASE = "https://api.klingai.com/v1/videos"

    def _token(self) -> str:
        now = int(time.time())
        return jwt.encode(
            {"iss": settings.kling_access_key, "exp": now + 1800, "nbf": now - 5},
            settings.kling_secret_key,
            algorithm="HS256",
            headers={"alg": "HS256", "typ": "JWT"},
        )

    async def generate(self, prompt: str, *, duration: int, aspect: str, image_url: str | None, dest: Path) -> Path:
        if not (settings.kling_access_key and settings.kling_secret_key):
            raise ProviderError("KLING_ACCESS_KEY / KLING_SECRET_KEY are not set")
        kind = "image2video" if image_url else "text2video"
        body = {"model_name": settings.kling_model, "prompt": prompt, "duration": str(duration), "aspect_ratio": aspect}
        if image_url:
            body["image"] = image_url
        headers = {"Authorization": f"Bearer {self._token()}"}
        async with httpx.AsyncClient(timeout=60, headers=headers) as c:
            r = await c.post(f"{self.BASE}/{kind}", json=body)
            if r.status_code >= 400:
                raise ProviderError(f"Kling rejected the request ({r.status_code})")
            tid = r.json()["data"]["task_id"]

            async def fetch():
                c.headers["Authorization"] = f"Bearer {self._token()}"
                return (await c.get(f"{self.BASE}/{kind}/{tid}")).json().get("data", {})

            data = await _poll(fetch, lambda d: d.get("task_status") == "succeed", lambda d: d.get("task_status") == "failed")
        return await _download(data["task_result"]["videos"][0]["url"], dest)


class Mock:
    """Development provider: renders a test pattern locally so the whole flow works without paid keys."""

    async def generate(self, prompt: str, *, duration: int, aspect: str, image_url: str | None, dest: Path) -> Path:
        size = {"9:16": "720x1280", "16:9": "1280x720", "1:1": "720x720"}.get(aspect, "720x1280")
        cmd = [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={duration}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dest),
        ]
        await asyncio.to_thread(subprocess.run, cmd, check=True, capture_output=True)
        return dest


_PROVIDERS = {"luma": Luma, "runway": Runway, "kling": Kling, "mock": Mock}


def get_provider():
    cls = _PROVIDERS.get(settings.gen_provider)
    if not cls:
        raise ProviderError(f"Unknown GEN_PROVIDER '{settings.gen_provider}'")
    return cls()


def temp_path(suffix: str) -> Path:
    return settings.tmp_dir / f"{uuid.uuid4().hex}{suffix}"
