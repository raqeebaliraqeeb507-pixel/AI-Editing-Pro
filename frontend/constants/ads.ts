import { Platform } from 'react-native';
import { TestIds } from 'react-native-google-mobile-ads';

// Test IDs are used automatically in dev builds. Never click your own live ads.
export const AD_UNITS = {
  appOpen: __DEV__
    ? TestIds.APP_OPEN
    : process.env.EXPO_PUBLIC_ADMOB_APP_OPEN_ID ?? TestIds.APP_OPEN,
  exportInterstitial: __DEV__
    ? TestIds.INTERSTITIAL
    : process.env.EXPO_PUBLIC_ADMOB_EXPORT_INTERSTITIAL_ID ?? TestIds.INTERSTITIAL,
};

// If an ad has not loaded by the time the user taps Export, we never block them.
export const EXPORT_AD_TIMEOUT_MS = 4000;
export const PLATFORM = Platform.OS;
