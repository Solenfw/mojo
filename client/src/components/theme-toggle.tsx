'use client';

import { useEffect, useSyncExternalStore } from 'react';
import { usePathname } from 'next/navigation';
import { Moon, Sun } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { applyTheme, getTheme, onThemeChange, setTheme } from '@/lib/theme';

/** Keeps <html>'s theme right while navigating: the landing page is always light, every other page themed. */
export function ThemeSync() {
  const pathname = usePathname();
  useEffect(() => applyTheme(pathname), [pathname]);
  return null;
}

/** The light/dark switch for the top bars. */
export function ThemeToggle() {
  const theme = useSyncExternalStore(onThemeChange, getTheme, () => 'light' as const);
  const next = theme === 'dark' ? 'light' : 'dark';
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => setTheme(next)}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      {theme === 'dark' ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
    </Button>
  );
}
