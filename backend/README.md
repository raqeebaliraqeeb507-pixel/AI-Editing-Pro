# AI Video Studio: Backend (FastAPI)

## Layout

```
backend/
├── app/
│   ├── main.py                  app, static /files, error handlers, janitor
│   ├── config.py                env-driven settings
│   ├── db.py                    SQLite: users, credits, videos, jobs, daily usage
│   ├── deps.py                  X-Device-Id check, video ownership
│   ├── credits.py               Pro / credit gate (authorize + refund)
│   ├── errors.py
│   ├── routers/
│   │   ├── user.py              /user/status, /admin/grant, /billing/revenuecat
│   │   ├── video.py             /video/upload, captions, template, export
│   │   └── ai.py                /ai/transcribe, command, generate, jobs/{id}
│   └── services/
│       ├── whisper_service.py   faster-whisper (English, Urdu, auto-detect)
│       ├── llm_router.py        Claude picks ONE whitelisted action; params are clamped
│       ├── ffmpeg_service.py    trim, speed, filters, templates, SRT burn-in, concat
│       ├── generative.py        Luma / Runway / Kling wrappers + local mock
│       └── editor.py            runs one action and produces a new video
├── requirements.txt  Dockerfile  .env.example
```

## Run locally

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add ANTHROPIC_API_KEY; leave GEN_PROVIDER=mock for now
# FFmpeg must be installed: sudo apt install ffmpeg fonts-noto-core   (macOS: brew install ffmpeg)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Docker: `docker build -t avs-api . && docker run -p 8000:8000 --env-file .env -v avs-data:/data avs-api`

Interactive docs: http://localhost:8000/docs

## Test the Pro gate

```bash
# a new device has 0 credits, so this returns 402
curl -X POST localhost:8000/ai/generate -H "X-Device-Id: testdevice123" \
  -H "Content-Type: application/json" -d '{"prompt":"a red kite over a beach"}'

# grant credits (or is_pro) with your ADMIN_KEY, then retry
curl -X POST localhost:8000/admin/grant -H "X-Admin-Key: $ADMIN_KEY" \
  -H "Content-Type: application/json" -d '{"device_id":"testdevice123","credits_add":50}'
```

## How the rules are enforced

- **Free:** transcribe, trim, speed, filters, captions (en / ur / auto), templates, background removal, export. No credit check.
- **Pro:** `text_to_video` (10 credits), `scene_replace` (8), `scene_extend` (6), in `credits.COSTS`. `authorize()` runs before any paid call. Credits are deducted atomically, refunded if the work fails, and Pro subscribers are capped by `PRO_DAILY_GENERATIONS`.
- **402 response:** `{"detail": {"message": ...}}`, which is what the app's paywall expects.
- **Billing:** point a RevenueCat webhook at `/billing/revenuecat` with `REVENUECAT_WEBHOOK_SECRET`, and use the app's device id as the RevenueCat app user id.

## Known limitations (read before launch)

1. **Auth:** `X-Device-Id` identifies a device but is not a credential. Add real sign-in before taking payments.
2. **Provider APIs:** verify the Luma / Runway / Kling request shapes and model names against their current docs. `GEN_PROVIDER=mock` lets you test everything else first.
3. **Image-to-video** (scene extend / replace) makes the provider download a frame from `PUBLIC_BASE_URL`, so that URL must be publicly reachable (not `10.0.2.2` or localhost).
4. **Scene extend / replace** run inside the `/ai/command` request and can take minutes. Move them to the job queue (like `/ai/generate`) once the app can poll for them.
5. **Background removal** needs `rembg`, is slow, and is limited to 20 s clips. It outputs a green background rather than transparency.
6. **Urdu captions** need an Arabic-script font on the server (the Dockerfile installs Noto). Check a sample before shipping.
7. Jobs run in-process and SQLite is single-node. Fine for an MVP; use a worker queue and Postgres to scale.
8. Video links are unguessable but public. Files are deleted after `RETENTION_HOURS`.
