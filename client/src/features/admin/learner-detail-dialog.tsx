'use client';

import { useCallback, useState } from 'react';

import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Progress } from '@/components/ui/progress';
import { ErrorState, LoadingState } from '@/components/practice/states';
import { UserAvatar } from '@/components/user-avatar';
import type { UpdateUserRequest } from '@/types/api.generated';
import { getAdminUser, updateAdminUser } from './api';
import { formatDate } from './format';
import { useAdminData } from './use-admin-data';

const SKILL_NAMES: Record<string, string> = {
  vocab: 'Vocabulary',
  reading: 'Reading',
  speaking: 'Speaking',
  writing: 'Writing',
  listening: 'Listening',
};

const Fact = ({ label, value }: { label: string; value: string | number }) => (
  <div>
    <p className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">{label}</p>
    <p className="text-sm font-bold">{value}</p>
  </div>
);

const LearnerDetail = ({ userId, onChanged }: { userId: number; onChanged: () => void }) => {
  const load = useCallback(() => getAdminUser(userId), [userId]);
  const { data: user, error, setData } = useAdminData(load, 'Unable to load this account.');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const change = async (body: UpdateUserRequest) => {
    setSaving(true);
    setSaveError(null);
    try {
      setData(await updateAdminUser(userId, body));
      onChanged();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Unable to update this account.');
    } finally {
      setSaving(false);
    }
  };

  if (error) return <ErrorState message={error} />;
  if (!user) return <LoadingState label="Loading the account..." />;

  const current = user.progress.levels.find((level) => level.current);

  return (
    <>
      <DialogHeader className="flex-row items-center gap-4">
        <UserAvatar src={user.avatarUrl} name={user.fullName || user.username} className="w-14 h-14" />
        <div className="space-y-1">
          <DialogTitle className="text-lg font-bold">{user.fullName || user.username}</DialogTitle>
          <DialogDescription>
            @{user.username} · {user.email}
          </DialogDescription>
        </div>
      </DialogHeader>

      <div className="space-y-6">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <Fact label="XP" value={user.xp.toLocaleString()} />
          <Fact label="Streak" value={`${user.streak} days`} />
          <Fact label="Joined" value={formatDate(user.createdAt)} />
          <Fact label="Last login" value={formatDate(user.lastLoginAt)} />
          <Fact label="Target" value={user.targetLevel ?? '—'} />
          <Fact label="Daily goal" value={user.dailyStudyMinutes ? `${user.dailyStudyMinutes} min` : '—'} />
          <Fact label="XP this week" value={user.activity.reduce((sum, day) => sum + day.xp, 0)} />
          <Fact label="Signed in on" value={`${user.activeSessions} device${user.activeSessions === 1 ? '' : 's'}`} />
        </div>

        {current && (
          <div className="space-y-3">
            <p className="text-xs font-bold uppercase tracking-widest text-muted-foreground">
              Progress at {current.name}: {current.percent}%
            </p>
            {current.skills.map((skill) => (
              <div key={skill.skill} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-bold">{SKILL_NAMES[skill.skill] ?? skill.skill}</span>
                  <span className="text-muted-foreground">
                    {skill.completed} / {skill.total}
                  </span>
                </div>
                <Progress value={skill.percent} />
              </div>
            ))}
          </div>
        )}

        <div className="space-y-4 border-t pt-4">
          {saveError && <ErrorState message={saveError} />}
          <div className="flex flex-wrap items-center gap-3">
            <label htmlFor="admin-level" className="text-xs font-bold uppercase tracking-widest text-muted-foreground">
              Level
            </label>
            <select
              id="admin-level"
              value={user.levelId ?? ''}
              disabled={saving}
              onChange={(event) => change({ levelId: Number(event.target.value) })}
              className="h-9 rounded-md border bg-white px-3 text-sm font-bold"
            >
              {user.progress.levels.map((level) => (
                <option key={level.id} value={level.id}>
                  {level.name}
                </option>
              ))}
            </select>
            <span className="text-xs text-muted-foreground">Every level up to this one is open.</span>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={saving}
              onClick={() => change({ role: user.role === 'admin' ? 'learner' : 'admin' })}
            >
              {user.role === 'admin' ? 'Remove admin' : 'Make admin'}
            </Button>
            <Button
              variant={user.disabled ? 'outline' : 'destructive'}
              disabled={saving}
              onClick={() => change({ disabled: !user.disabled })}
            >
              {user.disabled ? 'Enable account' : 'Disable account'}
            </Button>
          </div>
          {user.disabled && (
            <p className="text-xs text-destructive">
              Disabled {formatDate(user.disabledAt)}: this account can&apos;t sign in.
            </p>
          )}
        </div>
      </div>
    </>
  );
};

/** One account: facts, progress at the current level, and the actions an admin can take. */
export const LearnerDetailDialog = ({
  userId,
  onClose,
  onChanged,
}: {
  userId: number | null;
  onClose: () => void;
  /** Called after a change, so the list can refresh. */
  onChanged: () => void;
}) => (
  <Dialog open={userId !== null} onOpenChange={(open) => !open && onClose()}>
    <DialogContent className="sm:max-w-2xl max-h-[90vh] overflow-y-auto">
      {/* Keyed by account, so switching accounts never shows the previous one's data. */}
      {userId !== null && <LearnerDetail key={userId} userId={userId} onChanged={onChanged} />}
    </DialogContent>
  </Dialog>
);
