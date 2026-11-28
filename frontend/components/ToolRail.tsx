import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { TOOLS, ToolDef } from '@/constants/tools';
import { colors, radius } from '@/constants/theme';
import { ProBadge } from './ProBadge';

export function ToolRail({ onSelect }: { onSelect: (t: ToolDef) => void }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.row}>
      {TOOLS.map((t) => (
        <Pressable key={t.id} style={styles.tool} onPress={() => onSelect(t)}>
          <View style={styles.badge}><ProBadge pro={t.pro} /></View>
          <Ionicons name={t.icon} size={22} color={colors.text} />
          <Text style={styles.label}>{t.label}</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  row: { paddingHorizontal: 12, gap: 10, paddingVertical: 8 },
  tool: {
    width: 76, height: 78, borderRadius: radius.md, backgroundColor: colors.surface,
    borderWidth: 1, borderColor: colors.border, alignItems: 'center', justifyContent: 'center', gap: 6,
  },
  badge: { position: 'absolute', top: 4, right: 4 },
  label: { color: colors.text, fontSize: 11, fontWeight: '600' },
});
