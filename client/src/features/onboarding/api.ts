import { forgetCurrentUser } from '@/features/auth/session';
import { api, unwrap } from '@/lib/api-client';
import type { OnboardingData, OnboardingRequest } from '@/types/api.generated';

export const submitOnboarding = async (answers: OnboardingRequest): Promise<OnboardingData> => {
  const data = unwrap(
    await api.POST('/api/v1/onboarding', { body: answers }),
    'Unable to save your onboarding answers.',
  ).data;
  forgetCurrentUser(); // the user is onboarded now
  return data;
};
