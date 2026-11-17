'use client';

import { notFound, useRouter } from 'next/navigation';
import { AdminDashboard } from '@/features/admin/admin-dashboard';

export default function AdminPage() {
  const router = useRouter();
  // A mockup on sample data with no admin role behind it yet, so it exists in development only.
  if (process.env.NODE_ENV === 'production') notFound();

  return <AdminDashboard onSignOut={() => router.push('/')} />;
}
