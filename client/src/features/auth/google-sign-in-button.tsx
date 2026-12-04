'use client';

/**
 * Google's own "Sign in with Google" button (Google Identity Services). Signing in happens in Google's popup,
 * which hands back an ID token; `onCredential` sends it to the server, which checks it and signs the user in.
 * Renders nothing when NEXT_PUBLIC_GOOGLE_CLIENT_ID isn't set.
 */
import { useEffect, useRef, useState } from 'react';

const CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;
const SCRIPT_SRC = 'https://accounts.google.com/gsi/client';

export const isGoogleSignInEnabled = Boolean(CLIENT_ID);

interface GoogleIdApi {
  initialize: (config: { client_id: string; callback: (response: { credential: string }) => void }) => void;
  renderButton: (parent: HTMLElement, options: Record<string, string | number>) => void;
}

type GoogleWindow = Window & { google?: { accounts: { id: GoogleIdApi } } };

// One script for the whole app, however many buttons mount.
let scriptLoading: Promise<void> | null = null;

const loadScript = (): Promise<void> => {
  scriptLoading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT_SRC;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      scriptLoading = null; // let a later visit try again
      script.remove();
      reject(new Error("Google sign-in couldn't load."));
    };
    document.head.appendChild(script);
  });
  return scriptLoading;
};

export function GoogleSignInButton({
  onCredential,
  text = 'continue_with',
}: {
  onCredential: (credential: string) => void;
  text?: 'signin_with' | 'signup_with' | 'continue_with';
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  // Google keeps the callback from initialize(); it calls the latest handler through this.
  const callbackRef = useRef(onCredential);
  useEffect(() => {
    callbackRef.current = onCredential;
  });

  useEffect(() => {
    if (!CLIENT_ID) return;
    let cancelled = false;
    loadScript()
      .then(() => {
        const google = (window as GoogleWindow).google?.accounts.id;
        const container = containerRef.current;
        if (cancelled || !google || !container) return;
        google.initialize({ client_id: CLIENT_ID, callback: ({ credential }) => callbackRef.current(credential) });
        google.renderButton(container, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text,
          logo_alignment: 'center',
          width: Math.max(200, Math.min(400, container.offsetWidth)), // Google's limits, in pixels
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [text]);

  if (!CLIENT_ID) return null;
  if (failed) {
    return <p className="text-xs text-center text-muted-foreground">Google sign-in is unavailable right now.</p>;
  }
  return <div ref={containerRef} className="flex min-h-11 w-full justify-center" />;
}
