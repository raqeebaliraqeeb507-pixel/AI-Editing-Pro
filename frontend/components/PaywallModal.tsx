import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors, radius, spacing } from '@/constants/theme';
import { useAppStore } from '@/store/useAppStore';

const PERKS = [
  'Text & voice to video generation',
  'Full AI scene replacement',
  'Auto scene extension',
  'No ads on export',
];

/** Shown whenever a Pro feature is tapped, or the backend answers 402. */
export function PaywallModal() {
  const { paywallVisible, paywallReason, closePaywall, credits } = useAppStore();

  const onUpgrade = () => {
    // TODO: wire to RevenueCat / Play Billing. The backend flips is_pro via webhook.
    closePaywall();
  };

  return (
    <Modal visible={paywallVisible} transparent animationType="slide" onRequestClose={closePaywall}>
      <View style={styles.backdrop}>
        <View style={styles.sheet}>
          <Pressable style={styles.close} onPress={closePaywall} hitSlop={12}>
            <Ionicons name="close" size={22} color={colors.textDim} />
          </Pressable>

          <View style={styles.iconWrap}>
            <Ionicons name="sparkles" size={30} color={colors.pro} />
          </View>
          <Text style={styles.title}>Unlock Pro AI</Text>
          <Text style={styles.sub}>
            {paywallReason ?? 'Generative AI features need Pro or credits.'}
          </Text>

          <View style={styles.perks}>
            {PERKS.map((p) => (
              <View key={p} style={styles.perkRow}>
                <Ionicons name="checkmark-circle" size={18} color={colors.free} />
                <Text style={styles.perk}>{p}</Text>
              </View>
            ))}
          </View>

          <Text style={styles.credits}>Your credits: {credits}</Text>

          <Pressable style={styles.primaryBtn} onPress={onUpgrade}>
            <Text style={styles.primaryText}>Go Pro</Text>
          </Pressable>
          <Pressable style={styles.secondaryBtn} onPress={onUpgrade}>
            <Text style={styles.secondaryText}>Buy credits</Text>
          </Pressable>
          <Pressable onPress={closePaywall}>
            <Text style={styles.later}>Maybe later. Editing, captions & templates stay free.</Text>
          </Pressable>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.6)', justifyContent: 'flex-end' },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.lg,
    borderTopRightRadius: radius.lg,
    padding: spacing.xl,
    paddingBottom: 36,
    alignItems: 'center',
  },
  close: { position: 'absolute', right: 16, top: 16 },
  iconWrap: {
    width: 64, height: 64, borderRadius: 32, backgroundColor: colors.surfaceAlt,
    alignItems: 'center', justifyContent: 'center', marginBottom: spacing.md,
  },
  title: { color: colors.text, fontSize: 22, fontWeight: '800' },
  sub: { color: colors.textDim, textAlign: 'center', marginTop: 6, marginBottom: spacing.lg },
  perks: { alignSelf: 'stretch', gap: 8, marginBottom: spacing.md },
  perkRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  perk: { color: colors.text, fontSize: 14 },
  credits: { color: colors.pro, fontWeight: '700', marginBottom: spacing.md },
  primaryBtn: {
    alignSelf: 'stretch', backgroundColor: colors.primary, paddingVertical: 14,
    borderRadius: radius.md, alignItems: 'center',
  },
  primaryText: { color: '#fff', fontWeight: '800', fontSize: 16 },
  secondaryBtn: {
    alignSelf: 'stretch', borderColor: colors.border, borderWidth: 1, paddingVertical: 12,
    borderRadius: radius.md, alignItems: 'center', marginTop: 8,
  },
  secondaryText: { color: colors.text, fontWeight: '600' },
  later: { color: colors.textDim, fontSize: 12, marginTop: spacing.md, textAlign: 'center' },
});
