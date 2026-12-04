/**
 * Light or dark theme. The choice is kept in this browser (localStorage); until one is made, the system's
 * setting decides. It's applied as the `dark` class on <html>, under which globals.css redefines the colours.
 * The landing page always stays light.
 */
export type Theme = 'light' | 'dark';

const STORAGE_KEY = 'mojo-theme';
const CHANGED = 'mojo:theme-changed';
const SYSTEM_DARK = '(prefers-color-scheme: dark)';

const storedTheme = (): Theme | null => {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null; // storage blocked: follow the system
  }
};

export const getTheme = (): Theme => storedTheme() ?? (window.matchMedia(SYSTEM_DARK).matches ? 'dark' : 'light');

const isThemed = (pathname: string) => pathname !== '/';

export const applyTheme = (pathname: string = window.location.pathname): void => {
  document.documentElement.classList.toggle('dark', isThemed(pathname) && getTheme() === 'dark');
};

export const setTheme = (theme: Theme): void => {
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Not remembered, but still applied for this page.
  }
  applyTheme();
  window.dispatchEvent(new Event(CHANGED));
};

/** Calls `listener` when the theme changes: a toggle here, or the system's while no choice is stored. */
export const onThemeChange = (listener: () => void): (() => void) => {
  const system = window.matchMedia(SYSTEM_DARK);
  const handleSystem = () => {
    if (storedTheme() === null) {
      applyTheme();
      listener();
    }
  };
  window.addEventListener(CHANGED, listener);
  system.addEventListener('change', handleSystem);
  return () => {
    window.removeEventListener(CHANGED, listener);
    system.removeEventListener('change', handleSystem);
  };
};

/** Runs in <head> before the first paint, so a dark page never flashes light. Mirrors getTheme and applyTheme. */
export const THEME_SCRIPT = `(function(){try{var t=localStorage.getItem('${STORAGE_KEY}');if(t!=='light'&&t!=='dark')t=matchMedia('${SYSTEM_DARK}').matches?'dark':'light';if(t==='dark'&&location.pathname!=='/')document.documentElement.classList.add('dark')}catch(e){}})()`;
