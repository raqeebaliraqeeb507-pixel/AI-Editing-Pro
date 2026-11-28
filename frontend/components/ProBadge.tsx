import { StyleSheet, Text, View } from 'react-native';
import { colors, radius } from '@/constants/theme';

export function ProBadge({ pro }: { pro: boolean }) {
  return (
    <View style={[styles.badge, { backgroundColor: pro ? colors.pro : colors.free }]}>
      <Text style={styles.text}>{pro ? 'PRO' : 'FREE'}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: { paddingHorizontal: 6, paddingVertical: 2, borderRadius: radius.sm },
  text: { color: '#0B0B10', fontSize: 9, fontWeight: '800', letterSpacing: 0.5 },
});
