import { useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, StyleSheet, TextInput, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { colors, radius } from '@/constants/theme';
import { useVoiceRecorder } from '@/hooks/useVoiceRecorder';
import { useAppStore } from '@/store/useAppStore';

interface Props {
  /** Called with the final text, from typing or from Whisper transcription */
  onSubmit: (text: string, via: 'chat' | 'voice') => Promise<void> | void;
  transcribe: (audioUri: string) => Promise<string>;
}

/** The prominent bottom bar: chat input + hold-to-talk microphone. */
export function AICommandBar({ onSubmit, transcribe }: Props) {
  const [text, setText] = useState('');
  const busy = useAppStore((s) => s.busy);
  const { isRecording, start, stop } = useVoiceRecorder();

  const send = async () => {
    const t = text.trim();
    if (!t || busy) return;
    setText('');
    await onSubmit(t, 'chat');
  };

  const onMicPressOut = async () => {
    const uri = await stop();
    if (!uri) return;
    try {
      const spoken = await transcribe(uri);
      if (spoken) await onSubmit(spoken, 'voice');
    } catch {
      /* the editor screen shows the error message */
    }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.bar}>
        <TextInput
          style={styles.input}
          value={text}
          onChangeText={setText}
          placeholder={isRecording ? 'Listening…' : 'Tell AI what to edit…'}
          placeholderTextColor={colors.textDim}
          onSubmitEditing={send}
          returnKeyType="send"
          editable={!isRecording}
        />
        {text.trim().length > 0 ? (
          <Pressable style={[styles.btn, { backgroundColor: colors.primary }]} onPress={send}>
            {busy ? <ActivityIndicator color="#fff" /> : <Ionicons name="arrow-up" size={22} color="#fff" />}
          </Pressable>
        ) : (
          <Pressable
            style={[styles.btn, { backgroundColor: isRecording ? colors.danger : colors.primary }]}
            onPressIn={() => start().catch(() => {})}
            onPressOut={onMicPressOut}
            disabled={busy}
          >
            {busy ? <ActivityIndicator color="#fff" /> : <Ionicons name="mic" size={24} color="#fff" />}
          </Pressable>
        )}
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row', alignItems: 'center', gap: 10, padding: 12,
    backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.border,
  },
  input: {
    flex: 1, height: 48, borderRadius: radius.pill, paddingHorizontal: 18,
    backgroundColor: colors.surfaceAlt, color: colors.text, fontSize: 15,
  },
  btn: { width: 52, height: 52, borderRadius: 26, alignItems: 'center', justifyContent: 'center' },
});
