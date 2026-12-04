'use client';

import { Activity, Flame, UserPlus, Users } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ErrorState, LoadingState } from '@/components/practice/states';
import { getAdminOverview } from './api';
import { useAdminData } from './use-admin-data';

// `day` is a UTC calendar date ("2026-10-01"); show it as a weekday.
const weekday = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString(undefined, { weekday: 'short', timeZone: 'UTC' });

const Stat = ({
  label,
  value,
  note,
  icon: Icon,
}: {
  label: string;
  value: number;
  note: string;
  icon: typeof Users;
}) => (
  <Card>
    <CardContent className="space-y-3">
      <div className="w-10 h-10 rounded-xl bg-primary/5 flex items-center justify-center">
        <Icon className="w-5 h-5 text-primary" />
      </div>
      <div>
        <p className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">{label}</p>
        <p className="text-3xl font-black text-primary">{value.toLocaleString()}</p>
        <p className="text-xs text-muted-foreground">{note}</p>
      </div>
    </CardContent>
  </Card>
);

export const OverviewView = () => {
  const { data, error, reload } = useAdminData(getAdminOverview, 'Unable to load the overview.');

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <LoadingState label="Loading the overview..." />;

  const chart = data.activity.map((day) => ({ ...day, label: weekday(day.day) }));
  const mostLearners = Math.max(1, ...data.levels.map((level) => level.learners));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-black text-primary tracking-tight">Overview</h1>
        <p className="text-sm text-muted-foreground">Learners and their activity over the last 7 days (UTC).</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Stat
          label="Learners"
          value={data.learners}
          note={`${data.admins} admin${data.admins === 1 ? '' : 's'}, ${data.disabled} disabled`}
          icon={Users}
        />
        <Stat label="New this week" value={data.newThisWeek} note="registered in the last 7 days" icon={UserPlus} />
        <Stat label="Active today" value={data.activeToday} note={`${data.practicesToday} practices today`} icon={Flame} />
        <Stat label="Active this week" value={data.activeThisWeek} note="practised at least once" icon={Activity} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Daily activity</CardTitle>
            <CardDescription>Learners who practised, and the practices they finished</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer
              width="100%"
              height="100%"
              initialDimension={{ width: 1, height: 1 }} // measured right after; the default -1 only logs a warning
            >
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} width={32} />
                <Tooltip
                  contentStyle={{ background: 'var(--color-popover)', color: 'var(--color-popover-foreground)' }}
                  cursor={{ fill: 'var(--color-muted)' }}
                />
                <Bar dataKey="activeLearners" name="Active learners" fill="var(--color-primary)" radius={[4, 4, 0, 0]} />
                <Bar dataKey="practices" name="Practices" fill="var(--color-accent)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Levels</CardTitle>
            <CardDescription>Learners at each level, and its lessons</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {data.levels.map((level) => (
              <div key={level.levelId} className="space-y-1.5">
                <div className="flex justify-between text-xs font-bold">
                  <span className="text-primary">{level.level}</span>
                  <span className="text-muted-foreground">
                    {level.learners} learner{level.learners === 1 ? '' : 's'} · {level.lessons} lessons
                  </span>
                </div>
                <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full"
                    style={{ width: `${(100 * level.learners) / mostLearners}%` }}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
