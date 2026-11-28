import { useEffect, useRef, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useVideoPlayer, VideoView } from 'expo-video';
import { Ionicons } from '@expo/vector-icons';
import { AICommandBar } from '@/components/AICommandBar';
import { ToolRail } from '@/components/ToolRail';
import { CAPTION_LANGUAGES, ToolDef } from '@/constants/tools';
import { colors, radius } from '@/constants/theme';
import { useAppStore } from '@/store/useAppStore';
import { api, ApiError } from '@/services/api';

export default function Editor() {
  const router = useRouter();
  const { mode } = useLocalSearchParams<{ mode?: string }>();
  const generateMode = mode === 'generate';

  const {
    videoId, videoUri, presetId, messages, isPro, credits,
    setVideo, setBusy, addMessage, openPaywall, setUserStatus,
  } = useAppStore();
  const [captionLang, setCaptionLang] = useState('auto');
  const listRef = useRef<FlatList>(null);

  const player = useVideoPlayer(videoUri ? { uri: videoUri } : null, (p) => {
    p.loop = true;
    p.play();
  });

  // Swap the preview whenever the backend returns a new version of the video
  useEffect(() => {
    if (videoUri) player.replaceAsync({ uri: videoUri }).then(() => player.play());
  }, [videoUri, player]);

  // Apply a template once when the editor opens from the gallery
  useEffect(() => {
    if (videoId && presetId) {
      run(() => api.applyTemplate(videoId, presetId), 'Applying template…');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    listRef.current?.scrollToEnd({ animated: true });
  }, [messages.length]);

  const refreshStatus = async () => {
    try {
      const s = await api.status();
      setUserStatus({ isPro: s.is_pro, credits: s.credits });
    } catch {}
  };

  /** Runs any backend edit. A 402 from the server opens the paywall. */
  const run = async (fn: () => Promise<{ video_id: string; url: string; message: string }>, note: string) => {
    setBusy(true);
    addMessage('assistant', note);
    try {
      const r = await fn();
      setVideo({ videoId: r.video_id, videoUri: api.absoluteUrl(r.url) });
      addMessage('assistant', r.message || 'Done.');
      refreshStatus();
    } catch (e) {
      if (e instanceof ApiError && e.status === 402) {
        openPaywall(e.message);
      } else {
        addMessage('assistant', 'Something went wrong. Please try again.');
      }
    } finally {
      setBusy(false);
    }
  };

  const pollGeneration = async (jobId: string) => {
    for (let i = 0; i < 90; i++) {
      await new Promise((r) => setTimeout(r, 4000));
      const j = await api.job(jobId);
      if (j.status === 'done' && j.video_id && j.url) {
        setVideo({ videoId: j.video_id, videoUri: api.absoluteUrl(j.url) });
        addMessage('assistant', 'Your video is ready.');
        return;
      }
      if (j.status === 'failed') throw new Error(j.error ?? 'Generation failed');
    }
    throw new Error('Generation timed out');
  };

  const handleSubmit = async (text: string, via: 'chat' | 'voice') => {
    addMessage('user', via === 'voice' ? `🎤 ${text}` : text);

    // Create-from-scratch (Pro): the prompt becomes a generation job
    if (generateMode && !videoId) {
      setBusy(true);
      try {
        addMessage('assistant', 'Generating your video. This can take a minute…');
        const { job_id } = await api.generate(text);
        await pollGeneration(job_id);
        refreshStatus();
      } catch (e) {
        if (e instanceof ApiError && e.status === 402) openPaywall(e.message);
        else addMessage('assistant', 'Generation failed. Please try again.');
      } finally {
        setBusy(false);
      }
      return;
    }

    await run(() => api.command(videoId, text), 'Working on it…');
  };

  const onTool = (t: ToolDef) => {
    if (t.pro && !isPro && credits < t.creditCost) {
      openPaywall(`${t.label} is a Pro feature (${t.creditCost} credits per use).`);
      return;
    }
    if (t.id === 'text2video') {
      addMessage('assistant', 'Describe the video you want, by voice or text.');
      return;
    }
    if (!videoId) return;
    if (t.id === 'captions') {
      run(() => api.captions(videoId, captionLang), 'Generating captions…');
      return;
    }
    handleSubmit(t.command, 'chat');
  };

  const transcribe = async (uri: string) => {
    try {
      const r = await api.transcribe(uri);
      return r.text;
    } catch {
      addMessage('assistant', 'I could not understand the audio. Try again.');
      return '';
    }
  };

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <View style={styles.topBar}>
        <Pressable onPress={() => router.back()} hitSlop={12}>
          <Ionicons name="chevron-back" size={26} color={colors.text} />
        </Pressable>
        <Pressable
          style={[styles.exportBtn, !videoId && { opacity: 0.4 }]}
          disabled={!videoId}
          onPress={() => router.push('/export')}
        >
          <Text style={styles.exportText}>Export</Text>
        </Pressable>
      </View>

      <View style={styles.preview}>
        {videoUri ? (
          <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls />
        ) : (
          <Text style={styles.empty}>
            {generateMode ? 'Speak or type a prompt to generate a video' : 'No video loaded'}
          </Text>
        )}
      </View>

      <View style={styles.langRow}>
        {CAPTION_LANGUAGES.map((l) => (
          <Pressable
            key={l.code}
            onPress={() => setCaptionLang(l.code)}
            style={[styles.langChip, captionLang === l.code && styles.langChipOn]}
          >
            <Text style={styles.langText}>{l.label}</Text>
          </Pressable>
        ))}
      </View>

      <ToolRail onSelect={onTool} />

      <FlatList
        ref={listRef}
        style={styles.chat}
        data={messages}
        keyExtractor={(m) => m.id}
        renderItem={({ item }) => (
          <View style={[styles.bubble, item.role === 'user' ? styles.userBubble : styles.aiBubble]}>
            <Text style={styles.bubbleText}>{item.text}</Text>
          </View>
        )}
      />

      <AICommandBar onSubmit={handleSubmit} transcribe={transcribe} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  topBar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: 12, paddingVertical: 6 },
  exportBtn: { backgroundColor: colors.primary, paddingHorizontal: 18, paddingVertical: 8, borderRadius: radius.pill },
  exportText: { color: '#fff', fontWeight: '800' },
  preview: { height: 260, backgroundColor: '#000', alignItems: 'center', justifyContent: 'center' },
  empty: { color: colors.textDim, textAlign: 'center', paddingHorizontal: 24 },
  langRow: { flexDirection: 'row', gap: 8, paddingHorizontal: 12, paddingTop: 10 },
  langChip: { paddingHorizontal: 12, paddingVertical: 5, borderRadius: radius.pill, backgroundColor: colors.surface },
  langChipOn: { backgroundColor: colors.primaryDim },
  langText: { color: colors.text, fontSize: 12 },
  chat: { flex: 1, paddingHorizontal: 12 },
  bubble: { maxWidth: '85%', padding: 10, borderRadius: radius.md, marginVertical: 3 },
  userBubble: { alignSelf: 'flex-end', backgroundColor: colors.primary },
  aiBubble: { alignSelf: 'flex-start', backgroundColor: colors.surface },
  bubbleText: { color: colors.text, fontSize: 14 },
});
