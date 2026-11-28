import { useCallback, useEffect, useRef } from 'react';
import { InterstitialAd, AdEventType } from 'react-native-google-mobile-ads';
import { AD_UNITS, EXPORT_AD_TIMEOUT_MS } from '@/constants/ads';
import { useAppStore } from '@/store/useAppStore';

/**
 * Ad Placement 2: interstitial shown ONLY when the user taps Export / Save.
 * Preloaded silently on mount so there is no wait. Pro users skip it.
 *
 *   const { showExportAd } = useExportAd();
 *   await showExportAd();   // resolves when the ad closes, fails, or times out
 *   startRendering();
 */
export function useExportAd() {
  const isPro = useAppStore((s) => s.isPro);
  const adRef = useRef<InterstitialAd | null>(null);
  const loaded = useRef(false);

  const load = useCallback(() => {
    loaded.current = false;
    const ad = InterstitialAd.createForAdRequest(AD_UNITS.exportInterstitial);
    ad.addAdEventListener(AdEventType.LOADED, () => {
      loaded.current = true;
    });
    ad.addAdEventListener(AdEventType.ERROR, () => {
      loaded.current = false;
    });
    ad.load();
    adRef.current = ad;
  }, []);

  useEffect(() => {
    if (!isPro) load();
  }, [isPro, load]);

  const showExportAd = useCallback((): Promise<void> => {
    return new Promise((resolve) => {
      const ad = adRef.current;
      if (isPro || !ad || !loaded.current) return resolve(); // never block the export

      let done = false;
      const finish = () => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        unsubClosed();
        unsubError();
        load(); // warm up the next one
        resolve();
      };
      const unsubClosed = ad.addAdEventListener(AdEventType.CLOSED, finish);
      const unsubError = ad.addAdEventListener(AdEventType.ERROR, finish);
      const timer = setTimeout(finish, EXPORT_AD_TIMEOUT_MS + 60000);

      ad.show().catch(finish);
    });
  }, [isPro, load]);

  return { showExportAd };
}
