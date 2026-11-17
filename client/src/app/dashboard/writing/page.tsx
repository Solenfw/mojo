'use client';

import { useRouter } from 'next/navigation';
import { Writing } from '@/features/writing/writing-view';

export default function WritingPage() {
  const router = useRouter();

  return (
    <Writing
      onBack={() => router.push('/dashboard')}
      onOpenKanji={() => router.push(`/dashboard/writing/kanji${window.location.search}`)} // keeps ?level=
    />
  );
}
