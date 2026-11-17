'use client';

import { useRouter } from 'next/navigation';
import { Listening } from '@/features/listening/listening-view';

export default function ListeningPage() {
  const router = useRouter();
  return <Listening onBack={() => router.push('/dashboard')} />;
}
