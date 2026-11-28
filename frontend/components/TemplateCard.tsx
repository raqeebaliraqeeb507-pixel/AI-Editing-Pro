import { Pressable, StyleSheet, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Template } from '@/constants/templates';
import { radius } from '@/constants/theme';
import { ProBadge } from './ProBadge';

export function TemplateCard({ t, onPress }: { t: Template; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} style={styles.wrap}>
      <LinearGradient colors={t.colors} style={styles.card} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}>
        <View style={styles.top}>
          <ProBadge pro={false} />
          <Text style={styles.dur}>{t.duration}</Text>
        </View>
        <View>
          <Text style={styles.cat}>{t.category}</Text>
          <Text style={styles.title}>{t.title}</Text>
        </View>
      </LinearGradient>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, margin: 6 },
  card: { height: 190, borderRadius: radius.lg, padding: 12, justifyContent: 'space-between' },
  top: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  dur: { color: '#fff', fontSize: 12, fontWeight: '700' },
  cat: { color: 'rgba(255,255,255,0.8)', fontSize: 11, fontWeight: '600' },
  title: { color: '#fff', fontSize: 17, fontWeight: '800', marginTop: 2 },
});
