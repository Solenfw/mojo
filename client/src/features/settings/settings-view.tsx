'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Separator } from '@/components/ui/separator';
import { UserAvatar } from '@/components/user-avatar';
import { announceUserUpdate, getCurrentUser } from '@/features/auth/session';
import type { UserRead } from '@/types/api.generated';
import { changePassword, removeAvatar, updateAccount, uploadAvatar } from './api';
import { MAX_PICTURE_BYTES, squarePicture } from './square-picture';

const MIN_PASSWORD_LENGTH = 8;

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

const labelClass = 'text-xs font-bold uppercase tracking-widest text-muted-foreground';

const ProfilePictureCard = ({ user, onSaved }: { user: UserRead; onSaved: (user: UserRead) => void }) => {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState<'upload' | 'remove' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (action: 'upload' | 'remove', save: () => Promise<UserRead>, fallback: string) => {
    setBusy(action);
    setError(null);
    let updated: UserRead;
    try {
      updated = await save();
    } catch (err) {
      setError(errorText(err, fallback));
      return;
    } finally {
      setBusy(null);
    }
    onSaved(updated); // outside the try: once saved, nothing after it should read as a failed upload
  };

  const upload = (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_PICTURE_BYTES) {
      setError('That file is too large. Pick a picture under 15 MB.');
      return;
    }
    void run('upload', async () => uploadAvatar(await squarePicture(file)), 'Unable to upload your picture.');
  };

  return (
    <Card id="profile-picture" className="scroll-mt-24">
      <CardHeader>
        <CardTitle>Profile Picture</CardTitle>
        <CardDescription>Shown on your profile and in the app. It&apos;s cropped to a square.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center gap-6">
        <UserAvatar src={user.avatarUrl} name={user.fullName || user.username} className="w-20 h-20" />
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => input.current?.click()} disabled={busy !== null}>
              {busy === 'upload' ? 'Uploading...' : user.avatarUrl ? 'Change picture' : 'Upload picture'}
            </Button>
            {user.avatarUrl && (
              <Button
                variant="outline"
                disabled={busy !== null}
                onClick={() => void run('remove', removeAvatar, 'Unable to remove your picture.')}
              >
                {busy === 'remove' ? 'Removing...' : 'Remove'}
              </Button>
            )}
          </div>
          <p className="text-xs text-muted-foreground">JPEG, PNG or WebP.</p>
          {error && <p className="text-xs font-bold text-destructive">{error}</p>}
        </div>
        <input
          ref={input}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(event) => {
            upload(event.target.files?.[0]);
            event.target.value = ''; // so picking the same file again still triggers a change
          }}
        />
      </CardContent>
    </Card>
  );
};

const AccountCard = ({ user, onSaved }: { user: UserRead; onSaved: (user: UserRead) => void }) => {
  const [name, setName] = useState(user.fullName ?? '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const trimmed = name.trim();
  const changed = trimmed !== (user.fullName ?? '');
  const valid = trimmed.length >= 2 && trimmed.length <= 100;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await updateAccount({ fullName: trimmed });
      onSaved(updated);
      setName(updated.fullName ?? '');
      setSaved(true);
    } catch (err) {
      setError(errorText(err, 'Unable to save your name.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile Information</CardTitle>
        <CardDescription>The name shown on your profile and dashboard.</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="space-y-4" onSubmit={(event) => void save(event)}>
          <div className="space-y-2">
            <label htmlFor="full-name" className={labelClass}>Full Name</label>
            <Input
              id="full-name"
              value={name}
              maxLength={100}
              onChange={(event) => {
                setName(event.target.value);
                setSaved(false);
              }}
            />
            {!valid && <p className="text-xs text-destructive">Use 2 to 100 characters.</p>}
          </div>
          <div className="space-y-2">
            <label htmlFor="email" className={labelClass}>Email Address</label>
            <Input id="email" value={user.email} readOnly className="bg-gray-50 text-gray-500" />
          </div>
          <div className="space-y-2">
            <label htmlFor="username" className={labelClass}>Username</label>
            <Input id="username" value={user.username} readOnly className="bg-gray-50 text-gray-500" />
          </div>
          <p className="text-xs text-muted-foreground italic">Email and username can&apos;t be changed yet.</p>
          {error && <p className="text-xs font-bold text-destructive">{error}</p>}
          <div className="flex items-center justify-end gap-3">
            {saved && (
              <span className="text-xs font-bold text-emerald-600 flex items-center gap-1">
                <CheckCircle2 className="w-4 h-4" /> Saved
              </span>
            )}
            <Button type="submit" className="bg-primary hover:bg-primary/90" disabled={!changed || !valid || saving}>
              {saving ? 'Saving…' : 'Save name'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
};

const PasswordCard = () => {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const tooShort = next.length > 0 && next.length < MIN_PASSWORD_LENGTH;
  const mismatch = confirm.length > 0 && next !== confirm;
  const ready = current.length > 0 && next.length >= MIN_PASSWORD_LENGTH && next === confirm;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setDone(false);
    try {
      await changePassword({ currentPassword: current, newPassword: next });
      setCurrent('');
      setNext('');
      setConfirm('');
      setDone(true);
    } catch (err) {
      setError(errorText(err, 'Unable to change your password.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Change Password</CardTitle>
        <CardDescription>You stay signed in here; every other device is signed out.</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="space-y-4" onSubmit={(event) => void submit(event)}>
          <div className="space-y-2">
            <label htmlFor="current-password" className={labelClass}>Current Password</label>
            <Input
              id="current-password"
              type="password"
              autoComplete="current-password"
              value={current}
              onChange={(event) => setCurrent(event.target.value)}
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-2">
              <label htmlFor="new-password" className={labelClass}>New Password</label>
              <Input
                id="new-password"
                type="password"
                autoComplete="new-password"
                value={next}
                onChange={(event) => setNext(event.target.value)}
              />
              {tooShort && <p className="text-xs text-destructive">At least {MIN_PASSWORD_LENGTH} characters.</p>}
            </div>
            <div className="space-y-2">
              <label htmlFor="confirm-password" className={labelClass}>Confirm New Password</label>
              <Input
                id="confirm-password"
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
              {mismatch && <p className="text-xs text-destructive">The passwords don&apos;t match.</p>}
            </div>
          </div>
          {error && <p className="text-xs font-bold text-destructive">{error}</p>}
          <div className="flex items-center justify-end gap-3">
            {done && (
              <span className="text-xs font-bold text-emerald-600 flex items-center gap-1">
                <CheckCircle2 className="w-4 h-4" /> Password changed. Other devices were signed out.
              </span>
            )}
            <Button type="submit" className="bg-primary hover:bg-primary/90" disabled={!ready || saving}>
              {saving ? 'Changing…' : 'Change password'}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
};

export function SettingsView() {
  const [user, setUser] = useState<UserRead | null>(null);

  useEffect(() => {
    getCurrentUser().then(setUser);
  }, []);

  // The profile page links to #profile-picture; jump there once the cards exist.
  const loaded = user !== null;
  useEffect(() => {
    if (loaded && window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView();
  }, [loaded]);

  const saved = (updated: UserRead) => {
    setUser(updated);
    announceUserUpdate(updated); // the header shows the new picture and name
  };

  if (!user) return <p className="text-muted-foreground animate-pulse">Loading settings...</p>;

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-3xl font-bold tracking-tighter text-primary">Settings</h2>
        <p className="text-muted-foreground">Manage your account settings and preferences.</p>
      </div>

      <ProfilePictureCard user={user} onSaved={saved} />
      <AccountCard user={user} onSaved={saved} />
      {user.hasPassword ? (
        <PasswordCard />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Password</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">You sign in with Google, so there&apos;s no password to change.</p>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Preferences</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-bold text-primary">Email Notifications</p>
              <p className="text-sm text-muted-foreground">Receive daily reminders to practice.</p>
            </div>
            <Button variant="outline" className="border-emerald-500 text-emerald-600 bg-emerald-50 pointer-events-none">Enabled</Button>
          </div>
          <Separator />
          <div className="flex items-center justify-between">
            <div>
              <p className="font-bold text-primary">Public Profile</p>
              <p className="text-sm text-muted-foreground">Allow others to see your XP and streak.</p>
            </div>
            <Button variant="outline" className="pointer-events-none">Disabled</Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
