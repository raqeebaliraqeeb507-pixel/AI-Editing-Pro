import { Ionicons } from '@expo/vector-icons';

export type ToolId =
  | 'trim'
  | 'pacing'
  | 'filters'
  | 'captions'
  | 'bgremove'
  | 'text2video'
  | 'scene_replace'
  | 'scene_extend';

export interface ToolDef {
  id: ToolId;
  label: string;
  icon: keyof typeof Ionicons.glyphMap;
  pro: boolean;
  // Sample command sent to the LLM router when the tool chip is tapped
  command: string;
  creditCost: number;
}

export const TOOLS: ToolDef[] = [
  { id: 'trim', label: 'Trim', icon: 'cut-outline', pro: false, command: 'Trim the dead air at the start and end', creditCost: 0 },
  { id: 'pacing', label: 'Pacing', icon: 'speedometer-outline', pro: false, command: 'Make the pacing faster', creditCost: 0 },
  { id: 'filters', label: 'Filters', icon: 'color-filter-outline', pro: false, command: 'Apply a warm cinematic filter', creditCost: 0 },
  { id: 'captions', label: 'Captions', icon: 'chatbox-ellipses-outline', pro: false, command: 'Add captions', creditCost: 0 },
  { id: 'bgremove', label: 'BG Remove', icon: 'person-outline', pro: false, command: 'Remove the background', creditCost: 0 },
  { id: 'text2video', label: 'Text→Video', icon: 'sparkles-outline', pro: true, command: '', creditCost: 10 },
  { id: 'scene_replace', label: 'Scene Swap', icon: 'swap-horizontal-outline', pro: true, command: 'Replace the scene', creditCost: 8 },
  { id: 'scene_extend', label: 'Extend', icon: 'expand-outline', pro: true, command: 'Extend this scene by 4 seconds', creditCost: 6 },
];

export const CAPTION_LANGUAGES = [
  { code: 'auto', label: 'Auto' },
  { code: 'en', label: 'English' },
  { code: 'ur', label: 'اردو (Urdu)' },
];
