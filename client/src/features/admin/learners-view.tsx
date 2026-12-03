'use client';

import { useCallback, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, Search } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { EmptyState, ErrorState, LoadingState } from '@/components/practice/states';
import { UserAvatar } from '@/components/user-avatar';
import type { AdminUserSummary } from '@/types/api.generated';
import { listAdminUsers } from './api';
import { formatDate } from './format';
import { LearnerDetailDialog } from './learner-detail-dialog';
import { useAdminData } from './use-admin-data';

const PAGE_SIZE = 20;
const SEARCH_DELAY_MS = 300;

const StatusBadge = ({ user }: { user: AdminUserSummary }) =>
  user.disabled ? (
    <Badge variant="destructive">Disabled</Badge>
  ) : user.role === 'admin' ? (
    <Badge>Admin</Badge>
  ) : (
    <Badge variant="secondary">Learner</Badge>
  );

export const LearnersView = () => {
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<number | null>(null);

  // Search once typing pauses, from the first page.
  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search.trim());
      setPage(1);
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(
    () => listAdminUsers({ search: query || undefined, page, pageSize: PAGE_SIZE }),
    [query, page],
  );
  const { data, error, reload } = useAdminData(load, 'Unable to load accounts.');

  const pages = data ? Math.max(1, Math.ceil(data.total / data.pageSize)) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-primary tracking-tight">Learners</h1>
          <p className="text-sm text-muted-foreground">
            {data ? `${data.total} account${data.total === 1 ? '' : 's'}` : 'Every account, newest first'}
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search name, username or email"
            className="pl-9"
            aria-label="Search accounts"
          />
        </div>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data ? (
        <LoadingState label="Loading accounts..." />
      ) : !data.items.length ? (
        <EmptyState title="No accounts found" body="Try a different name, username or email." />
      ) : (
        <Card className="p-0 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-gray-50 text-[10px] font-bold uppercase tracking-widest text-muted-foreground border-b">
                  <th className="px-4 py-3">Account</th>
                  <th className="px-4 py-3">Level</th>
                  <th className="px-4 py-3 text-right">XP</th>
                  <th className="px-4 py-3 text-right">Streak</th>
                  <th className="px-4 py-3">Last login</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data.items.map((user) => (
                  <tr
                    key={user.id}
                    onClick={() => setOpenId(user.id)}
                    className="cursor-pointer hover:bg-gray-50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <UserAvatar src={user.avatarUrl} name={user.fullName || user.username} className="w-9 h-9" />
                        <div>
                          <p className="font-bold">{user.fullName || user.username}</p>
                          <p className="text-xs text-muted-foreground">{user.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-bold text-primary">{user.level ?? '—'}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{user.xp.toLocaleString()}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{user.streak}</td>
                    <td className="px-4 py-3 text-muted-foreground">{formatDate(user.lastLoginAt)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge user={user} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between px-4 py-3 border-t bg-gray-50/50">
            <span className="text-xs text-muted-foreground">
              Page {data.page} of {pages}
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                <ChevronLeft className="w-4 h-4" /> Previous
              </Button>
              <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>
                Next <ChevronRight className="w-4 h-4" />
              </Button>
            </div>
          </div>
        </Card>
      )}

      <LearnerDetailDialog userId={openId} onClose={() => setOpenId(null)} onChanged={reload} />
    </div>
  );
};
