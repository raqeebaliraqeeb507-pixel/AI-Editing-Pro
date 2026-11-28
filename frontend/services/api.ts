import { useAppStore } from '@/store/useAppStore';

const BASE = process.env.EXPO_PUBLIC_API_URL ?? 'http://10.0.2.2:8000';

export class ApiError extends Error {
  constructor(public status: number, message: string, public detail?: any) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const deviceId = useAppStore.getState().deviceId ?? 'unknown';
  const headers: Record<string, string> = {
    'X-Device-Id': deviceId,
    ...(init.headers as Record<string, string>),
  };
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    // 402 = Pro feature / not enough credits -> UI opens the paywall
    throw new ApiError(res.status, body?.detail?.message ?? body?.detail ?? 'Request failed', body?.detail);
  }
  return body as T;
}

const json = (data: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
});

export interface UserStatus { is_pro: boolean; credits: number }
export interface EditResult { video_id: string; url: string; message: string }
export interface RoutedCommand {
  action: string;
  params: Record<string, unknown>;
  requires_pro: boolean;
  message: string;
}

export const api = {
  status: () => request<UserStatus>('/user/status'),

  upload: async (uri: string) => {
    const form = new FormData();
    form.append('file', { uri, name: 'video.mp4', type: 'video/mp4' } as any);
    return request<{ video_id: string; url: string }>('/video/upload', { method: 'POST', body: form });
  },

  transcribe: async (audioUri: string) => {
    const form = new FormData();
    form.append('file', { uri: audioUri, name: 'voice.m4a', type: 'audio/m4a' } as any);
    return request<{ text: string; language: string }>('/ai/transcribe', { method: 'POST', body: form });
  },

  // Chat/voice command -> LLM router -> FFmpeg. Free tools run immediately;
  // Pro actions return 402 if the user lacks credits.
  command: (videoId: string | null, text: string) =>
    request<EditResult & { routed: RoutedCommand }>('/ai/command', json({ video_id: videoId, text })),

  captions: (videoId: string, language: string) =>
    request<EditResult>('/video/captions', json({ video_id: videoId, language })),

  applyTemplate: (videoId: string, presetId: string) =>
    request<EditResult>('/video/template', json({ video_id: videoId, preset_id: presetId })),

  generate: (prompt: string) =>
    request<{ job_id: string }>('/ai/generate', json({ prompt })),

  job: (jobId: string) =>
    request<{ status: 'pending' | 'running' | 'done' | 'failed'; video_id?: string; url?: string; error?: string }>(
      `/ai/jobs/${jobId}`
    ),

  exportVideo: (videoId: string) =>
    request<{ url: string }>('/video/export', json({ video_id: videoId })),

  absoluteUrl: (url: string) => (url.startsWith('http') ? url : `${BASE}${url}`),
};
