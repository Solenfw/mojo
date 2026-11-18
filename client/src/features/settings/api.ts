import { api, unwrap } from '@/lib/api-client';
import type { ChangePasswordRequest, UpdateAccountRequest, UserRead } from '@/types/api.generated';

/** /users/me isn't enveloped, so this returns the body itself. */
export const updateAccount = async (body: UpdateAccountRequest): Promise<UserRead> =>
  unwrap(await api.PATCH('/api/v1/users/me', { body }), 'Unable to save your name.');

/** Keeps this device signed in and signs out every other one. */
export const changePassword = async (body: ChangePasswordRequest): Promise<void> => {
  unwrap(await api.POST('/api/v1/users/me/password', { body }), 'Unable to change your password.');
};
