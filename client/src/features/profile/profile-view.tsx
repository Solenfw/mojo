'use client';

import { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  BookOpen, CalendarDays, CheckCircle2, Circle, CircleDashed, Clock, Flame, Globe, Mail,
  Pencil, Sparkles, Star, Target, Trophy, User, Zap
} from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { UserAvatar } from '@/components/user-avatar';
import { DAILY_TIMES, TARGET_LEVELS, targetLevelLabel } from '@/features/onboarding/goal-options';
import { STUDY_REASONS, studyReasonLabel } from '@/features/onboarding/study-reasons';
import type { DailyPractice, ProfileData, UpdateProfileRequest } from '@/types/api.generated';
import { getProfile, updateProfile } from './api';

const jlpt = (level: string | null) => targetLevelLabel(level) ?? 'Not set';

/** "Mon", or "Today" for the last day; the API's days are plain local dates (YYYY-MM-DD). */
const dayLabel = (day: string, isToday: boolean) =>
  isToday ? 'Today' : new Date(`${day}T00:00:00`).toLocaleDateString(undefined, { weekday: 'short' });

const selectClass =
  'w-full h-10 rounded-md border bg-white px-3 text-sm font-medium text-primary outline-none focus:border-primary';

const GoalEditor = ({
  profile,
  onSaved,
  onCancel,
}: {
  profile: ProfileData;
  onSaved: (profile: ProfileData) => void;
  onCancel: () => void;
}) => {
  const [draft, setDraft] = useState<UpdateProfileRequest>({
    studyReason: (STUDY_REASONS.find((reason) => reason.id === profile.studyIntention)?.id) ?? null,
    targetLevel: (TARGET_LEVELS.find((level) => level.id === profile.targetLevel)?.id) ?? null,
    dailyStudyMinutes: (DAILY_TIMES.find((time) => time.id === profile.dailyStudyMinutes)?.id) ?? null,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      onSaved(await updateProfile(draft));
    } catch (err) {
      console.error('Failed to save goals:', err);
      setError(err instanceof Error ? err.message : 'Unable to save your goals.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <label className="space-y-2">
          <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Why you study</span>
          <select
            className={selectClass}
            value={draft.studyReason ?? ''}
            onChange={(e) => setDraft({ ...draft, studyReason: e.target.value as UpdateProfileRequest['studyReason'] })}
          >
            {!draft.studyReason && <option value="">Choose…</option>}
            {STUDY_REASONS.map((reason) => (
              <option key={reason.id} value={reason.id}>{reason.title}</option>
            ))}
          </select>
        </label>
        <label className="space-y-2">
          <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Target level</span>
          <select
            className={selectClass}
            value={draft.targetLevel ?? ''}
            onChange={(e) => setDraft({ ...draft, targetLevel: e.target.value as UpdateProfileRequest['targetLevel'] })}
          >
            {!draft.targetLevel && <option value="">Choose…</option>}
            {TARGET_LEVELS.map((level) => (
              <option key={level.id} value={level.id}>{level.label}</option>
            ))}
          </select>
        </label>
        <label className="space-y-2">
          <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Daily study time</span>
          <select
            className={selectClass}
            value={draft.dailyStudyMinutes ?? ''}
            onChange={(e) =>
              setDraft({ ...draft, dailyStudyMinutes: Number(e.target.value) as UpdateProfileRequest['dailyStudyMinutes'] })
            }
          >
            {!draft.dailyStudyMinutes && <option value="">Choose…</option>}
            {DAILY_TIMES.map((time) => (
              <option key={time.id} value={time.id}>{time.label} · {time.intensity}</option>
            ))}
          </select>
        </label>
      </div>
      <p className="text-xs text-muted-foreground">
        Your daily goal is counted in practices: about one passage, exercise, kanji or dialogue per 5 minutes, or 10
        flashcard reviews.
      </p>
      {error && <p className="text-xs font-bold text-destructive">{error}</p>}
      <div className="flex justify-end gap-2">
        <Button variant="outline" onClick={onCancel} disabled={saving}>Cancel</Button>
        <Button className="bg-primary" onClick={() => void save()} disabled={saving}>
          {saving ? 'Saving…' : 'Save goals'}
        </Button>
      </div>
    </div>
  );
};

const WeekCard = ({
  week,
  goal,
  onSetGoal,
}: {
  week: DailyPractice[];
  goal: number | null | undefined;
  onSetGoal: () => void;
}) => {
  const daysMet = goal ? week.filter((day) => day.practices >= goal).length : 0;
  const percent = goal
    ? Math.round((100 * week.reduce((sum, day) => sum + Math.min(day.practices, goal), 0)) / (goal * week.length))
    : 0;

  return (
    <Card className="bg-primary text-white relative overflow-hidden">
      <div className="absolute -top-5 -right-5 w-32 h-32 bg-white/10 rounded-full blur-2xl" />
      <CardHeader>
        <CardTitle className="text-lg font-bold">This Week</CardTitle>
        <CardDescription className="text-white/60">
          {goal ? `Goal: ${goal} ${goal === 1 ? 'practice' : 'practices'} a day` : 'No daily goal yet'}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="bg-white/10 rounded-xl p-6 backdrop-blur-md border border-white/10 space-y-5">
          {goal ? (
            <div>
              <div className="flex items-end justify-between mb-2">
                <span className="text-4xl font-black tracking-tight">{percent}%</span>
                <span className="text-[10px] font-bold uppercase tracking-widest text-white/60">
                  {daysMet}/{week.length} days met
                </span>
              </div>
              <div className="h-2 bg-white/10 rounded-full overflow-hidden">
                <div className="h-full bg-accent rounded-full transition-[width] duration-700" style={{ width: `${percent}%` }} />
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-sm text-white/80">Set a daily study time and each day is checked against it.</p>
              <Button size="sm" className="bg-white text-primary hover:bg-white/90 font-bold" onClick={onSetGoal}>
                Set a goal
              </Button>
            </div>
          )}
          <div className="space-y-3">
            {week.map((day, index) => {
              const isToday = index === week.length - 1;
              const met = !!goal && day.practices >= goal;
              const Icon = met ? CheckCircle2 : day.practices > 0 ? CircleDashed : Circle;
              return (
                <div key={day.day} className={`flex items-center justify-between text-sm ${isToday ? 'font-black' : ''}`}>
                  <div className="flex items-center gap-2">
                    <Icon className={`w-4 h-4 ${met ? 'text-accent' : day.practices > 0 ? 'text-white/70' : 'text-white/30'}`} />
                    <span className="font-bold">{dayLabel(day.day, isToday)}</span>
                  </div>
                  <span className="text-[10px] font-bold text-white/60">
                    {goal ? `${day.practices}/${goal}` : day.practices} {day.practices === 1 && !goal ? 'practice' : 'practices'}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

export const ProfileView = () => {
  const router = useRouter();
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  useEffect(() => {
    getProfile()
      .then(setProfile)
      .catch((err) => {
        console.error('Failed to fetch profile:', err);
        setError(err instanceof Error ? err.message : 'Unable to load your profile.');
      });
  }, []);

  if (!profile) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        {error
          ? <p className="text-destructive font-bold">{error}</p>
          : <p className="text-muted-foreground font-bold animate-pulse">Loading Profile...</p>}
      </div>
    );
  }

  const memberSince = new Date(profile.memberSince).toLocaleDateString(undefined, {
    year: 'numeric', month: 'long', day: 'numeric'
  });
  const goal = profile.dailyPracticeGoal;

  const PROFILE_DETAILS = [
    { label: 'Email', value: profile.email, icon: Mail },
    {
      label: 'Daily Goal',
      value: profile.dailyStudyMinutes && goal
        ? `${profile.dailyStudyMinutes} min / day · ${goal} ${goal === 1 ? 'practice' : 'practices'}`
        : 'Not set',
      icon: Clock,
    },
    { label: 'Target Level', value: jlpt(profile.targetLevel), icon: Trophy },
    { label: 'Interface Language', value: 'English', icon: Globe }
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-6"
    >
      {/* Top Profile Summary Header */}
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="flex items-center gap-5">
          <Link href="/dashboard/settings#profile-picture" title="Change your picture" className="rounded-full">
            <UserAvatar src={profile.avatarUrl} name={profile.name} className="w-20 h-20 ring-4 ring-secondary" />
          </Link>
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-2">
              <Badge variant="secondary" className="font-bold">{jlpt(profile.currentLevel)}</Badge>
              <Badge className="bg-primary text-white border-none font-bold">Active Learner</Badge>
            </div>
            <h2 className="text-3xl font-bold tracking-tighter text-primary">{profile.name}</h2>
            <p className="text-muted-foreground">Target Level: {jlpt(profile.targetLevel)}</p>
          </div>
        </div>

        <Button className="bg-primary group w-full sm:w-fit" onClick={() => router.push('/dashboard/curriculum')}>
          Continue Curriculum
          <Sparkles className="ml-2 w-4 h-4 group-hover:scale-110 transition-transform" />
        </Button>
      </div>

      {/* KPI Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {[
          { label: 'Current Level', value: jlpt(profile.currentLevel), helper: 'current level', icon: BookOpen },
          {
            label: 'Active Streak',
            value: `${profile.streak} ${profile.streak === 1 ? 'Day' : 'Days'}`,
            helper: 'practise every day to keep it',
            icon: Flame,
          },
          { label: 'Total XP', value: profile.xp.toLocaleString(), helper: 'Total XP', icon: Zap },
          { label: 'Target Level', value: jlpt(profile.targetLevel), helper: 'Target Level', icon: Trophy }
        ].map((stat) => (
          <Card key={stat.label}>
            <CardContent className="p-5">
              <div className="flex items-start justify-between">
                <div className="space-y-1">
                  <p className="text-xs font-bold text-muted-foreground uppercase tracking-widest">{stat.label}</p>
                  <h3 className="text-2xl font-black text-primary tracking-tight">{stat.value}</h3>
                  <p className="text-[10px] font-bold text-muted-foreground">{stat.helper}</p>
                </div>
                <div className="w-10 h-10 rounded-xl bg-primary/5 flex items-center justify-center">
                  <stat.icon className="w-5 h-5 text-primary" />
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        {/* Profile Details Panel */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle className="text-lg font-bold flex items-center gap-2">
                  <User className="w-4 h-4 text-accent" /> Profile Details
                </CardTitle>
                <CardDescription>Account information and learning goals</CardDescription>
              </div>
              {!editing && (
                <Button variant="outline" size="sm" className="gap-2 w-fit" onClick={() => setEditing(true)}>
                  <Pencil className="w-3.5 h-3.5" /> Edit goals
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            {editing ? (
              <GoalEditor
                profile={profile}
                onCancel={() => setEditing(false)}
                onSaved={(saved) => {
                  setProfile(saved);
                  setEditing(false);
                }}
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {PROFILE_DETAILS.map((detail) => (
                  <div key={detail.label} className="p-4 border rounded-lg bg-muted/20">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-8 h-8 rounded-lg bg-white border flex items-center justify-center shadow-xs">
                        <detail.icon className="w-4 h-4 text-primary" />
                      </div>
                      <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">{detail.label}</span>
                    </div>
                    <p className="text-sm font-bold text-primary">{detail.value}</p>
                  </div>
                ))}
              </div>
            )}

            <Separator />

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl bg-primary text-white p-5 relative overflow-hidden">
                <Star className="absolute -right-3 -top-3 w-20 h-20 text-white/10" />
                <p className="text-[10px] font-black uppercase tracking-widest text-white/70 mb-2 flex items-center gap-1.5">
                  <Target className="w-3 h-3" /> Why you study
                </p>
                <p className="text-lg font-bold">{studyReasonLabel(profile.studyIntention) ?? 'Not set'}</p>
              </div>
              <div className="rounded-xl bg-secondary/50 p-5">
                <CalendarDays className="w-5 h-5 text-primary mb-3" />
                <p className="text-[10px] font-black uppercase tracking-widest text-muted-foreground mb-2">Member Since</p>
                <p className="text-lg font-bold text-primary">{memberSince}</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <WeekCard week={profile.week} goal={goal} onSetGoal={() => setEditing(true)} />
      </div>
    </motion.div>
  );
};
