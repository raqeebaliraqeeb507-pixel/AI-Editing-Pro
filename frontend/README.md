# AI Video Studio: Frontend (Expo / React Native)

## Architecture

```
 Phone (Expo dev client)                         Backend (FastAPI, next step)
 ┌──────────────────────────────┐                ┌──────────────────────────────┐
 │ Home ── Editor ── Export     │   HTTPS/JSON   │ /user/status   credits & Pro │
 │  │        │         │        │ ─────────────► │ /ai/transcribe Whisper       │
 │  │   Voice/Chat bar │        │  X-Device-Id   │ /ai/command    LLM router    │
 │  │   Tool rail      │        │                │ /video/*       FFmpeg        │
 │  │   Paywall modal  │        │ ◄───────────── │ /ai/generate   Runway/Luma   │
 │  └─ Zustand store   │        │  402 = paywall │ /video/export                │
 │  AdMob: App Open + Export    │                └──────────────────────────────┘
 └──────────────────────────────┘
```

**Monetization rules in code**
- Free tools: trim, pacing, filters, captions (auto / English / Urdu), templates, background removal.
- Pro tools: text/voice-to-video, scene replacement, scene extension (`constants/tools.ts`, `pro: true`).
- The UI checks Pro/credits before a Pro action and opens the paywall. The backend is the real gate and answers `402`, which also opens the paywall (`app/editor.tsx`).
- Ads: no banners anywhere. One App Open ad per launch (`hooks/useAppOpenAd.ts`, mounted in `app/_layout.tsx`) and one interstitial on Export (`hooks/useExportAd.ts`, used in `app/export.tsx`). Pro users see neither. If an ad is not loaded, the user is never blocked.

## Directory tree

```
frontend/
├── app/
│   ├── _layout.tsx          root: init, Pro status, App Open ad, paywall host
│   ├── index.tsx            Home: New edit, Create with AI, template gallery
│   ├── editor.tsx           preview, tool rail, chat history, voice/chat bar
│   └── export.tsx           export flow with the interstitial
├── components/
│   ├── AICommandBar.tsx     chat input + hold-to-talk mic
│   ├── PaywallModal.tsx
│   ├── ProBadge.tsx         FREE / PRO badge
│   ├── TemplateCard.tsx
│   └── ToolRail.tsx
├── hooks/
│   ├── useAppOpenAd.ts
│   ├── useExportAd.ts
│   └── useVoiceRecorder.ts
├── services/api.ts          typed client for the backend
├── store/useAppStore.ts     Zustand: user status, video, chat, paywall
├── constants/               ads.ts, theme.ts, tools.ts, templates.ts
├── app.json  babel.config.js  tsconfig.json  package.json  .env.example
```

## Setup

```bash
cd frontend
cp .env.example .env
npm install
npx expo prebuild --clean        # AdMob needs native code, so Expo Go will not work
npm run android                  # or: npm run ios
```

Notes
- `react-native-google-mobile-ads` is a native module. Use a dev client (`expo-dev-client` is already included), not Expo Go.
- `app.json` uses Google's **test** AdMob app IDs. Replace them with your real IDs, and set `EXPO_PUBLIC_ADMOB_APP_OPEN_ID` and `EXPO_PUBLIC_ADMOB_EXPORT_INTERSTITIAL_ID` in `.env` for release builds. Test IDs are used automatically in `__DEV__`.
- On the Android emulator, the host machine is `10.0.2.2`. On a physical phone, use your computer's LAN IP in `EXPO_PUBLIC_API_URL`.
- The "Go Pro" and "Buy credits" buttons are stubs. Connect RevenueCat or Play Billing, and have a webhook set `is_pro` / credits on the backend.

## Backend contract the frontend expects

| Endpoint | Purpose |
|---|---|
| `GET /user/status` | `{is_pro, credits}` |
| `POST /video/upload` (multipart `file`) | `{video_id, url}` |
| `POST /ai/transcribe` (multipart `file`) | `{text, language}` |
| `POST /ai/command` `{video_id, text}` | `{video_id, url, message, routed}` |
| `POST /video/captions` `{video_id, language}` | `{video_id, url, message}` |
| `POST /video/template` `{video_id, preset_id}` | `{video_id, url, message}` |
| `POST /ai/generate` `{prompt}` | `{job_id}` (Pro, `402` if no credits) |
| `GET /ai/jobs/{id}` | `{status, video_id?, url?, error?}` |
| `POST /video/export` `{video_id}` | `{url}` |

Every request carries an `X-Device-Id` header used to identify the user until you add real auth.
