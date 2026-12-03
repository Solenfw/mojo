import { UserRound } from 'lucide-react';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { cn } from '@/lib/utils';

/**
 * A user's profile picture, or the default silhouette when they haven't uploaded one (`src` is null)
 * or it fails to load. Size it with `className` (e.g. "w-20 h-20").
 */
export const UserAvatar = ({
  src,
  name,
  className,
}: {
  src: string | null | undefined;
  /** Who it shows, for screen readers. */
  name: string;
  className?: string;
}) => (
  <Avatar className={cn('w-8 h-8', className)}>
    {src && <AvatarImage src={src} alt={name} />}
    <AvatarFallback className="bg-gray-100 text-gray-400" aria-label={name}>
      <UserRound className="w-3/5 h-3/5" strokeWidth={1.75} />
    </AvatarFallback>
  </Avatar>
);
