'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { AuthLayout } from '@/features/auth/auth-layout';
import { SignUpForm } from '@/features/auth/signup-form';
import { getCurrentUser, login, loginWithGoogle, pathAfterSignIn, register } from '@/features/auth/session';

export default function SignUpPage() {
  const router = useRouter();
  const [error, setError] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);

  const handleAuthSubmit = async (e: React.SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    const formData = new FormData(e.currentTarget);
    const fullName = (formData.get('fullName') as string).trim();
    const username = (formData.get('username') as string).trim();
    const email = formData.get('email') as string;
    const password = formData.get('password') as string;

    try {
      await register({ username, fullName, email, password });
      await login(email, password);
      router.push('/onboarding');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create account');
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogle = async (credential: string) => {
    setError(null);
    setIsLoading(true);
    try {
      await loginWithGoogle(credential); // creates the account, or signs into one with the same email
      router.push(pathAfterSignIn(await getCurrentUser()));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Google sign-up failed');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AuthLayout title="Start Journey" subtitle="Create your account to unlock AI powered learning" onBack={() => router.push('/')}>
      <SignUpForm
        onSubmit={handleAuthSubmit}
        onLogin={() => router.push('/login')}
        onGoogleCredential={(credential) => void handleGoogle(credential)}
        error={error}
        isLoading={isLoading}
      />
    </AuthLayout>
  );
}
