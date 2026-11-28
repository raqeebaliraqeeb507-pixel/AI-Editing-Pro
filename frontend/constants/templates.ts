export interface Template {
  id: string;
  title: string;
  category: string;
  duration: string;
  colors: [string, string];
  // Sent to the backend, which applies the matching FFmpeg preset
  presetId: string;
}

export const TEMPLATES: Template[] = [
  { id: 't1', title: 'Cinematic Travel', category: 'Travel', duration: '0:15', colors: ['#7C5CFF', '#22D3EE'], presetId: 'cinematic_travel' },
  { id: 't2', title: 'Vlog Intro', category: 'Vlog', duration: '0:08', colors: ['#F472B6', '#FB923C'], presetId: 'vlog_intro' },
  { id: 't3', title: 'Product Reveal', category: 'Business', duration: '0:12', colors: ['#34D399', '#3B82F6'], presetId: 'product_reveal' },
  { id: 't4', title: 'Reel Beat Sync', category: 'Reels', duration: '0:20', colors: ['#F43F5E', '#8B5CF6'], presetId: 'reel_beat' },
  { id: 't5', title: 'Eid Greeting', category: 'Festive', duration: '0:10', colors: ['#10B981', '#FBBF24'], presetId: 'eid_greeting' },
  { id: 't6', title: 'Minimal Story', category: 'Story', duration: '0:09', colors: ['#64748B', '#E2E8F0'], presetId: 'minimal_story' },
];
