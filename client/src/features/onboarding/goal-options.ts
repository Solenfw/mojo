import type { OnboardingRequest } from '@/types/api.generated';

// Answer choices for the learning goals, shared by onboarding and the profile's goal editor.

export const TARGET_LEVELS: { id: OnboardingRequest['targetLevel']; label: string; desc: string }[] = [
  { id: 'beginner', label: 'Complete Beginner', desc: 'Starting from zero: hiragana, katakana and survival phrases.' },
  { id: 'N5', label: 'JLPT N5', desc: 'Basic greetings, simple sentences and everyday words.' },
  { id: 'N4', label: 'JLPT N4', desc: 'Basic conversations and simple everyday reading.' },
  { id: 'N3', label: 'JLPT N3', desc: 'Everyday situations and moderately complex texts.' },
  { id: 'N2', label: 'JLPT N2', desc: 'News, articles and most workplace situations.' },
  { id: 'N1', label: 'JLPT N1', desc: 'Near-native: complex, abstract topics at natural speed.' },
];

export const DAILY_TIMES: { id: OnboardingRequest['dailyStudyMinutes']; label: string; intensity: string }[] = [
  { id: 10, label: '10 Minutes', intensity: 'Casual' },
  { id: 20, label: '20 Minutes', intensity: 'Regular' },
  { id: 30, label: '30 Minutes', intensity: 'Steady' },
  { id: 60, label: '60+ Minutes', intensity: 'Intense' },
];

/** Display name for a stored target level. */
export const targetLevelLabel = (level: string | null): string | null =>
  TARGET_LEVELS.find((option) => option.id === level)?.label ?? level;
