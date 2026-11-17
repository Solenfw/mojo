import { api, unwrap } from '@/lib/api-client';
import type { ProfileData, UpdateProfileRequest } from '@/types/api.generated';

export const getProfile = async (): Promise<ProfileData> =>
  unwrap(await api.GET('/api/v1/users/me/profile'), 'Unable to load your profile.').data;

export const updateProfile = async (body: UpdateProfileRequest): Promise<ProfileData> =>
  unwrap(await api.PATCH('/api/v1/users/me/profile', { body }), 'Unable to save your goals.').data;
