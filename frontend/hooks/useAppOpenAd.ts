import { useEffect, useRef } from 'react';
import { AppOpenAd, AdEventType } from 'react-native-google-mobile-ads';
import { AD_UNITS } from '@/constants/ads';
import { useAppStore } from '@/store/useAppStore';

/**
 * Ad Placement 1: shows ONE App Open Ad per launch.
 * Mounted once in the root layout. Skipped for Pro users and never retried
 * after the first attempt, so it can never reappear mid-session.
 */
export function useAppOpenAd(ready: boolean) {
  const isPro = useAppStore((s) => s.isPro);
  const attempted = useRef(false);

  useEffect(() => {
    // `ready` = store initialised and Pro status fetched, so Pro users never see it
    if (!ready || attempted.current) return;
    attempted.current = true;
    if (isPro) return;

    const ad = AppOpenAd.createForAdRequest(AD_UNITS.appOpen);
    const unsubs = [
      ad.addAdEventListener(AdEventType.LOADED, () => ad.show().catch(() => {})),
      ad.addAdEventListener(AdEventType.ERROR, () => {}),
    ];
    ad.load();

    // Give up quietly if it takes too long; the user is already using the app
    const t = setTimeout(() => unsubs.forEach((u) => u()), 8000);
    return () => {
      clearTimeout(t);
      unsubs.forEach((u) => u());
    };
  }, [ready, isPro]);
}
