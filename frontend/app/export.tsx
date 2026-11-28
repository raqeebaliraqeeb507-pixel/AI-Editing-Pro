import { useState } from 'react';
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import * as FileSystem from 'expo-file-system';
import * as MediaLibrary from 'expo-media-library';
import { Ionicons } from '@expo/vector-icons';
import { colors, radius } from '@/constants/theme';
import { useExportAd } from '@/hooks/useExportAd';
import { useAppStore } from '@/store/useAppStore';
import { api } from '@/services/api';

type Stage = 'idle' | 'ad' | 'rendering' | 'saving' | 'done' | 'error';

const LABELS: Record<Stage, string> = {
  idle: 'Ready to export',
  ad: 'Almost there…',
  rendering: 'Rendering your video…',
  saving: 'Saving to your gallery…',
  done: 'Saved to your gallery',
  error: 'Export failed',
};

export default function ExportScreen() {
  const router = useRouter();
  const { videoId, isPro } = useAppStore();
  const { showExportAd } = useExportAd();
  const [stage, setStage] = useState<Stage>('idle');

  const onExport = async () => {
    if (!videoId) return;
    try {
      // Ad Placement 2: only here, right before rendering. Pro users skip it.
      setStage('ad');
      await showExportAd();

      setStage('rendering');
      const { url } = await api.exportVideo(videoId);

      setStage('saving');
      const perm = await MediaLibrary.requestPermissionsAsync();
      if (!perm.granted) throw new Error('Gallery permission denied');
      const target = `${FileSystem.cacheDirectory}export_${Date.now()}.mp4`;
      const dl = await FileSystem.downloadAsync(api.absoluteUrl(url), target);
      await MediaLibrary.saveToLibraryAsync(dl.uri);

      setStage('done');
    } catch (e: any) {
      setStage('error');
      Alert.alert('Export failed', e?.message ?? 'Please try again.');
    }
  };

  const working = stage === 'ad' || stage === 'rendering' || stage === 'saving';

  return (
    <SafeAreaView style={styles.root}>
      <Pressable onPress={() => router.back()} style={styles.back} hitSlop={12} disabled={working}>
        <Ionicons name="chevron-back" size={26} color={colors.text} />
      </Pressable>

      <View style={styles.center}>
        <View style={styles.circle}>
          {working ? (
            <ActivityIndicator size="large" color={colors.primary} />
          ) : (
            <Ionicons
              name={stage === 'done' ? 'checkmark-circle' : stage === 'error' ? 'alert-circle' : 'cloud-download-outline'}
              size={64}
              color={stage === 'done' ? colors.free : stage === 'error' ? colors.danger : colors.primary}
            />
          )}
        </View>
        <Text style={styles.title}>{LABELS[stage]}</Text>
        <Text style={styles.sub}>
          {isPro ? 'Pro: exports are ad-free.' : 'A short ad plays before export. Pro removes it.'}
        </Text>
      </View>

      {stage === 'done' ? (
        <Pressable style={styles.cta} onPress={() => router.replace('/')}>
          <Text style={styles.ctaText}>Back to home</Text>
        </Pressable>
      ) : (
        <Pressable style={[styles.cta, working && { opacity: 0.5 }]} onPress={onExport} disabled={working}>
          <Text style={styles.ctaText}>{stage === 'error' ? 'Try again' : 'Export / Save Video'}</Text>
        </Pressable>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg, padding: 16 },
  back: { alignSelf: 'flex-start' },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 10 },
  circle: {
    width: 130, height: 130, borderRadius: 65, backgroundColor: colors.surface,
    alignItems: 'center', justifyContent: 'center', marginBottom: 10,
  },
  title: { color: colors.text, fontSize: 20, fontWeight: '800' },
  sub: { color: colors.textDim, fontSize: 13, textAlign: 'center' },
  cta: { backgroundColor: colors.primary, borderRadius: radius.md, paddingVertical: 16, alignItems: 'center', marginBottom: 12 },
  ctaText: { color: '#fff', fontSize: 16, fontWeight: '800' },
});
