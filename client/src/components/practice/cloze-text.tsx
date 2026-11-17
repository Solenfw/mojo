import { Fragment, type ReactNode } from 'react';
import type { Segment } from '@/lib/practice/answers';
import type { BlankRead } from '@/types/api.generated';

/** Text with blanks in place; the caller decides how each blank renders (usually a BlankInput). */
export function ClozeText({
  segments,
  renderBlank,
  className = 'text-lg font-jp text-primary leading-loose wrap-break-word',
}: {
  segments: Segment[];
  renderBlank: (blank: BlankRead) => ReactNode;
  className?: string;
}) {
  return (
    <p className={className}>
      {segments.map((segment, index) =>
        segment.type === 'text' ? (
          <Fragment key={index}>{segment.text}</Fragment>
        ) : (
          <Fragment key={segment.blank.id}>{renderBlank(segment.blank)}</Fragment>
        ),
      )}
    </p>
  );
}
