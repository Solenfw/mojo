import { api, unwrap } from '@/lib/api-client';
import type { ChangePasswordRequest, UpdateAccountRequest, UserRead } from '@/types/api.generated';

/** /users/me isn't enveloped, so this returns the body itself. */
export const updateAccount = async (body: UpdateAccountRequest): Promise<UserRead> =>
  unwrap(await api.PATCH('/api/v1/users/me', { body }), 'Unable to save your name.');

/** Keeps this device signed in and signs out every other one. */
export const changePassword = async (body: ChangePasswordRequest): Promise<void> => {
  unwrap(await api.POST('/api/v1/users/me/password', { body }), 'Unable to change your password.');
};

/** Upload a profile picture (already cropped to a square by `squarePicture`); returns the updated user. */
export const uploadAvatar = async (picture: Blob): Promise<UserRead> =>
  unwrap(
    await api.PUT('/api/v1/users/me/avatar', {
      // The contract types the file as a binary string; it's sent as multipart form data.
      body: { file: picture as unknown as string },
      bodySerializer: () => {
        const form = new FormData();
        form.append('file', picture, `avatar.${picture.type.split('/')[1] ?? 'jpg'}`);
        return form;
      },
    }),
    'Unable to upload your picture.',
  );

/** Back to the default picture. */
export const removeAvatar = async (): Promise<UserRead> =>
  unwrap(await api.DELETE('/api/v1/users/me/avatar'), 'Unable to remove your picture.');
