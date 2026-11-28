import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import * as ImagePicker from 'expo-image-picker';
import { Ionicons } from '@expo/vector-icons';
import { TEMPLATES } from '@/constants/templates';
import { colors, radius } from '@/constants/theme';
import { TemplateCard } from '@/components/TemplateCard';
import { useAppStore } from '@/store/useAppStore';
import { api } from '@/services/api';

export default function Home() {
  const router = useRouter();
  const { isPro, credits, setVideo, setPreset, openPaywall, setBusy } = useAppStore();

  const pickVideo = async (presetId: string | null) => {
    const res = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['videos'], quality: 1 });
    if (res.canceled) return;
    setBusy(true);
    try {
      const up = await api.upload(res.assets[0].uri);
      setVideo({ videoId: up.video_id, videoUri: api.absoluteUrl(up.url) });
      setPreset(presetId);
      router.push('/editor');
    } finally {
      setBusy(false);
    }
  };

  const createWithAI = () => {
    // Text/Voice-to-Video is a Pro feature: gate before opening the editor
    if (!isPro && credits < 10) {
      openPaywall('Creating videos from scratch with AI needs Pro or credits.');
      return;
    }
    setPreset(null);
    router.push({ pathname: '/editor', params: { mode: 'generate' } });
  };

  return (
    <SafeAreaView style={styles.root}>
      <View style={styles.header}>
        <Text style={styles.logo}>AI Video Studio</Text>
        <Pressable style={styles.pill} onPress={() => openPaywall()}>
          <Ionicons name={isPro ? 'diamond' : 'flash'} size={14} color={colors.pro} />
          <Text style={styles.pillText}>{isPro ? 'PRO' : `${credits} credits`}</Text>
        </Pressable>
      </View>

      <View style={styles.actions}>
        <Pressable style={[styles.action, { backgroundColor: colors.primary }]} onPress={() => pickVideo(null)}>
          <Ionicons name="add-circle" size={26} color="#fff" />
          <Text style={styles.actionTitle}>New edit</Text>
          <Text style={styles.actionSub}>Import a video</Text>
        </Pressable>
        <Pressable style={[styles.action, { backgroundColor: colors.surfaceAlt, borderColor: colors.pro, borderWidth: 1 }]} onPress={createWithAI}>
          <Ionicons name="sparkles" size={26} color={colors.pro} />
          <Text style={styles.actionTitle}>Create with AI</Text>
          <Text style={styles.actionSub}>Speak a prompt · Pro</Text>
        </Pressable>
      </View>

      <Text style={styles.section}>Templates · Free</Text>
      <FlatList
        data={TEMPLATES}
        numColumns={2}
        keyExtractor={(t) => t.id}
        contentContainerStyle={{ paddingHorizontal: 10, paddingBottom: 30 }}
        renderItem={({ item }) => <TemplateCard t={item} onPress={() => pickVideo(item.presetId)} />}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 16 },
  logo: { color: colors.text, fontSize: 22, fontWeight: '800' },
  pill: {
    flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: colors.surface,
    paddingHorizontal: 12, paddingVertical: 7, borderRadius: radius.pill,
  },
  pillText: { color: colors.text, fontSize: 12, fontWeight: '700' },
  actions: { flexDirection: 'row', gap: 12, paddingHorizontal: 16 },
  action: { flex: 1, borderRadius: radius.lg, padding: 16, gap: 4 },
  actionTitle: { color: '#fff', fontSize: 16, fontWeight: '800', marginTop: 6 },
  actionSub: { color: 'rgba(255,255,255,0.7)', fontSize: 12 },
  section: { color: colors.text, fontSize: 16, fontWeight: '700', margin: 16, marginBottom: 6 },
});
