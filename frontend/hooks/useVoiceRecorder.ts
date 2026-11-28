import { useCallback, useRef, useState } from 'react';
import { Audio } from 'expo-av';
import * as Haptics from 'expo-haptics';

/** Push-to-record voice capture. stop() resolves with the local audio file URI. */
export function useVoiceRecorder() {
  const recording = useRef<Audio.Recording | null>(null);
  const [isRecording, setIsRecording] = useState(false);

  const start = useCallback(async () => {
    const perm = await Audio.requestPermissionsAsync();
    if (!perm.granted) throw new Error('Microphone permission denied');
    await Audio.setAudioModeAsync({ allowsRecordingIOS: true, playsInSilentModeIOS: true });
    const { recording: rec } = await Audio.Recording.createAsync(
      Audio.RecordingOptionsPresets.HIGH_QUALITY
    );
    recording.current = rec;
    setIsRecording(true);
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
  }, []);

  const stop = useCallback(async (): Promise<string | null> => {
    const rec = recording.current;
    if (!rec) return null;
    recording.current = null;
    setIsRecording(false);
    await rec.stopAndUnloadAsync();
    await Audio.setAudioModeAsync({ allowsRecordingIOS: false });
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    return rec.getURI();
  }, []);

  return { isRecording, start, stop };
}
