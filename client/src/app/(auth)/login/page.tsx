// client/src/app/(auth)/login/page.tsx
'use client';

import React from 'react';
import { useRouter } from 'next/navigation';
import { AuthLayout } from '@/features/auth/auth-layout';
import { LoginForm } from '@/features/auth/login-form';
import { getCurrentUser, login, loginWithGoogle, pathAfterSignIn } from '@/features/auth/session';

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);

  const handleAuthSubmit = async (e: React.SubmitEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    const formData = new FormData(e.target as HTMLFormElement);
    const email = formData.get('email') as string;
    const password = formData.get('password') as string;

    try {
      await login(email, password);
      router.push(pathAfterSignIn(await getCurrentUser()));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to sign in');
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogle = async (credential: string) => {
    setError(null);
    setIsLoading(true);
    try {
      await loginWithGoogle(credential);
      router.push(pathAfterSignIn(await getCurrentUser()));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Google sign-in failed');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AuthLayout title="Welcome Back" subtitle="Sign in to continue your path to mastery" onBack={() => router.push('/')}>
      <LoginForm 
        onSubmit={handleAuthSubmit} 
        onSignUp={() => router.push('/signup')} 
        onForgotPassword={() => router.push('/forgot-password')}
        onGoogleCredential={(credential) => void handleGoogle(credential)}
        error={error}
        isLoading={isLoading}
      />
    </AuthLayout>
  );
}