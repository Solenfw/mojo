'use client';

import { useRouter } from 'next/navigation';
import { KanjiCanvas } from '@/features/writing/kanji-canvas';

export default function KanjiPracticePage() {
  const router = useRouter();

  return <KanjiCanvas onBack={() => router.push(`/dashboard/writing${window.location.search}`)} />;
}
