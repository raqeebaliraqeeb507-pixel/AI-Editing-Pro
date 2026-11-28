import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
}

interface AppState {
  deviceId: string | null;
  isPro: boolean;
  credits: number;

  videoId: string | null;
  videoUri: string | null;
  presetId: string | null;

  messages: ChatMessage[];
  busy: boolean;

  paywallVisible: boolean;
  paywallReason: string | null;

  init: () => Promise<void>;
  setUserStatus: (s: { isPro: boolean; credits: number }) => void;
  setVideo: (v: { videoId: string; videoUri: string }) => void;
  setPreset: (id: string | null) => void;
  addMessage: (role: ChatMessage['role'], text: string) => void;
  setBusy: (b: boolean) => void;
  openPaywall: (reason?: string) => void;
  closePaywall: () => void;
}

const uid = () => Math.random().toString(36).slice(2) + Date.now().toString(36);

export const useAppStore = create<AppState>((set, get) => ({
  deviceId: null,
  isPro: false,
  credits: 0,
  videoId: null,
  videoUri: null,
  presetId: null,
  messages: [],
  busy: false,
  paywallVisible: false,
  paywallReason: null,

  init: async () => {
    let id = await AsyncStorage.getItem('device_id');
    if (!id) {
      id = uid();
      await AsyncStorage.setItem('device_id', id);
    }
    set({ deviceId: id });
  },

  setUserStatus: ({ isPro, credits }) => set({ isPro, credits }),
  setVideo: ({ videoId, videoUri }) => set({ videoId, videoUri }),
  setPreset: (presetId) => set({ presetId }),
  addMessage: (role, text) =>
    set({ messages: [...get().messages, { id: uid(), role, text }] }),
  setBusy: (busy) => set({ busy }),
  openPaywall: (reason) => set({ paywallVisible: true, paywallReason: reason ?? null }),
  closePaywall: () => set({ paywallVisible: false, paywallReason: null }),
}));
