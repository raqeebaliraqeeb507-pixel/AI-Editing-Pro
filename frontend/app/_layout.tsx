import { useEffect, useState } from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import mobileAds from 'react-native-google-mobile-ads';
import { colors } from '@/constants/theme';
import { PaywallModal } from '@/components/PaywallModal';
import { useAppOpenAd } from '@/hooks/useAppOpenAd';
import { useAppStore } from '@/store/useAppStore';
import { api } from '@/services/api';

export default function RootLayout() {
  const [ready, setReady] = useState(false);
  const init = useAppStore((s) => s.init);
  const setUserStatus = useAppStore((s) => s.setUserStatus);

  useEffect(() => {
    (async () => {
      await init();
      try {
        const s = await api.status(); // Pro status first, so Pro users never see the ad
        setUserStatus({ isPro: s.is_pro, credits: s.credits });
      } catch {
        /* offline: treat as free user */
      }
      await mobileAds().initialize();
      setReady(true);
    })();
  }, [init, setUserStatus]);

  // Ad Placement 1: a single App Open Ad per launch
  useAppOpenAd(ready);

  return (
    <>
      <StatusBar style="light" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }} />
      <PaywallModal />
    </>
  );
}
