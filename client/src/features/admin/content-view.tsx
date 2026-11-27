'use client';

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { EmptyState, ErrorState, LoadingState } from '@/components/practice/states';
import type { AdminContentCourse } from '@/types/api.generated';
import { getAdminContent } from './api';
import { useAdminData } from './use-admin-data';

const COLUMNS: { key: keyof AdminContentCourse; label: string }[] = [
  { key: 'lessons', label: 'Lessons' },
  { key: 'vocabulary', label: 'Words' },
  { key: 'kanji', label: 'Kanji' },
  { key: 'reading', label: 'Reading' },
  { key: 'dialogues', label: 'Dialogues' },
  { key: 'listening', label: 'Listening' },
  { key: 'writing', label: 'Writing' },
];

const total = (courses: AdminContentCourse[], key: keyof AdminContentCourse) =>
  courses.reduce((sum, course) => sum + Number(course[key]), 0);

export const ContentView = () => {
  const { data, error, reload } = useAdminData(getAdminContent, 'Unable to load the content summary.');

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <LoadingState label="Loading content..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-black text-primary tracking-tight">Content</h1>
        <p className="text-sm text-muted-foreground">
          What&apos;s imported. Lessons are edited as files in <code>server/content</code> and loaded with{' '}
          <code>make content-import</code>.
        </p>
      </div>

      {data.levels.map((level) => (
        <Card key={level.id}>
          <CardHeader>
            <CardTitle>
              {level.name}
              <span className="ml-2 text-sm font-medium text-muted-foreground">
                {level.courses.length} topics · {total(level.courses, 'lessons')} lessons
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {!level.courses.length ? (
              <EmptyState title="Nothing imported yet" body={`No topics for ${level.name} in the database.`} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground border-b">
                      <th className="py-2 pr-4 text-left">Topic</th>
                      {COLUMNS.map((column) => (
                        <th key={column.key} className="py-2 px-2 text-right">
                          {column.label}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {level.courses.map((course) => (
                      <tr key={course.id}>
                        <td className="py-2 pr-4 font-bold">{course.title}</td>
                        {COLUMNS.map((column) => (
                          <td
                            key={column.key}
                            className={`py-2 px-2 text-right tabular-nums ${course[column.key] ? '' : 'text-muted-foreground'}`}
                          >
                            {course[column.key]}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
};
