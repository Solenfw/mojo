/**
 * Starting and ending a session: login, registration, logout and the current user.
 * The token handling itself lives in `@/lib/api-client`.
 */
import { API_BASE_URL, applySession, api, clearSession, getErrorMessage } from '@/lib/api-client';
import type {
  AccessTokenData,
  GoogleSignInRequest,
  LoginRequest,
  LoginResponse,
  RegisterData,
  RegisterRequest,
  RegisterResponse,
  UserRead,
} from '@/types/api.generated';

const AUTH_URL = `${API_BASE_URL}/api/v1/auth`;

export const login = async (email: string, password: string): Promise<AccessTokenData> => {
  const response = await fetch(`${AUTH_URL}/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ email, password } satisfies LoginRequest),
  });
  if (!response.ok) {
    throw new Error(await getErrorMessage(response, 'Authentication failed'));
  }
  const result = (await response.json()) as LoginResponse;
  applySession(result.data);
  forgetCurrentUser();
  return result.data;
};

/** Sign in with the ID token from Google's button; creates the account the first time. */
export const loginWithGoogle = async (credential: string): Promise<AccessTokenData> => {
  const response = await fetch(`${AUTH_URL}/google`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ credential } satisfies GoogleSignInRequest),
  });
  if (!response.ok) {
    throw new Error(await getErrorMessage(response, 'Google sign-in failed'));
  }
  const result = (await response.json()) as LoginResponse;
  applySession(result.data);
  forgetCurrentUser();
  return result.data;
};

/** Where a just-signed-in user goes: admins to the portal, learners to onboarding until they've done it. */
export const pathAfterSignIn = (user: UserRead | null): string =>
  user?.role === 'admin' ? '/admin' : user?.isOnboarded ? '/dashboard' : '/onboarding';

export const register = async (payload: RegisterRequest): Promise<RegisterData> => {
  const response = await fetch(`${AUTH_URL}/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await getErrorMessage(response, 'Unable to create account'));
  }
  const result = (await response.json()) as RegisterResponse;
  return result.data;
};

export const logout = async (): Promise<void> => {
  try {
    await fetch(`${AUTH_URL}/logout`, { method: 'POST', credentials: 'include' });
  } catch {
    // Signing out locally still matters if the server is unreachable.
  } finally {
    clearSession();
    forgetCurrentUser();
  }
};

// One /users/me per page load, shared by the auth guard, the layout and the pages. Signing in or out drops it,
// announceUserUpdate replaces it, and a failed lookup isn't kept.
let currentUser: Promise<UserRead | null> | null = null;

/** Look the user up again next time (after something the server changed, e.g. onboarding). */
export const forgetCurrentUser = (): void => {
  currentUser = null;
};

const fetchCurrentUser = async (): Promise<UserRead | null> => {
  try {
    const { data, response } = await api.GET('/api/v1/users/me');
    return response.ok && data ? data : null;
  } catch {
    return null;
  }
};

export const getCurrentUser = (): Promise<UserRead | null> => {
  currentUser ??= fetchCurrentUser().then((user) => {
    if (!user) currentUser = null;
    return user;
  });
  return currentUser;
};

const USER_UPDATED = 'mojo:user-updated';

/** Tell the rest of the open app (the header) that the signed-in user changed, e.g. a new picture. */
export const announceUserUpdate = (user: UserRead): void => {
  currentUser = Promise.resolve(user);
  window.dispatchEvent(new CustomEvent<UserRead>(USER_UPDATED, { detail: user }));
};

/** Listen for announceUserUpdate; returns the function that stops listening. */
export const onUserUpdate = (listener: (user: UserRead) => void): (() => void) => {
  const handle = (event: Event) => listener((event as CustomEvent<UserRead>).detail);
  window.addEventListener(USER_UPDATED, handle);
  return () => window.removeEventListener(USER_UPDATED, handle);
};
