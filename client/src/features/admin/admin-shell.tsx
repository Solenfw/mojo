'use client';

import { useEffect, useState, type ReactNode } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { BookOpen, GraduationCap, LayoutDashboard, LogOut, Menu, Users, X } from 'lucide-react';

import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { LoadingState } from '@/components/practice/states';
import { getCurrentUser, logout } from '@/features/auth/session';
import type { UserRead } from '@/types/api.generated';

const NAV = [
  { href: '/admin', icon: LayoutDashboard, label: 'Overview' },
  { href: '/admin/learners', icon: Users, label: 'Learners' },
  { href: '/admin/content', icon: BookOpen, label: 'Content' },
];

const Sidebar = ({ onSignOut, onNavigate }: { onSignOut: () => void; onNavigate?: () => void }) => {
  const pathname = usePathname();
  return (
    <div className="w-64 h-screen bg-[#0F172A] text-white flex flex-col">
      <div className="px-6 py-5 border-b border-white/10 flex items-center gap-3">
        <Image src="/logo.png" alt="Mojo Logo" width={36} height={36} className="w-9 h-9 object-contain" />
        <div>
          <p className="text-lg font-bold tracking-tight leading-none">Mojo</p>
          <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-white/50 mt-1">Admin</p>
        </div>
      </div>
      <nav className="flex-1 px-4 py-4 space-y-1">
        {NAV.map((item) => {
          const active = item.href === '/admin' ? pathname === '/admin' : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-all ${
                active ? 'bg-primary text-white' : 'text-white/60 hover:bg-white/10 hover:text-white'
              }`}
            >
              <item.icon className="w-4 h-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="px-4 py-4 border-t border-white/10 space-y-1">
        <Link
          href="/dashboard"
          className="flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-white/60 hover:bg-white/10 hover:text-white"
        >
          <GraduationCap className="w-4 h-4" />
          Learner app
        </Link>
        <button
          onClick={onSignOut}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-red-300 hover:bg-red-500/10"
        >
          <LogOut className="w-4 h-4" />
          Sign Out
        </button>
      </div>
    </div>
  );
};

/** The admin area: only accounts with the admin role get past it (learners go to their dashboard). */
export const AdminShell = ({ children }: { children: ReactNode }) => {
  const router = useRouter();
  const [user, setUser] = useState<UserRead | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    let active = true;
    getCurrentUser().then((current) => {
      if (!active) return;
      if (!current) router.replace('/login');
      else if (current.role !== 'admin') router.replace('/dashboard');
      else setUser(current);
    });
    return () => {
      active = false;
    };
  }, [router]);

  const handleSignOut = async () => {
    await logout();
    router.push('/login');
  };

  if (!user) return <LoadingState label="Checking access..." />;

  return (
    <div className="flex min-h-screen bg-[#f7f9fb] font-sans">
      <div className="hidden lg:block sticky top-0 h-screen shrink-0">
        <Sidebar onSignOut={handleSignOut} />
      </div>
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-black/30" onClick={() => setMenuOpen(false)} />
          <div className="absolute inset-y-0 left-0 shadow-2xl">
            <Sidebar onSignOut={handleSignOut} onNavigate={() => setMenuOpen(false)} />
            <Button
              variant="ghost"
              size="icon"
              className="absolute top-4 right-3 text-white"
              onClick={() => setMenuOpen(false)}
              aria-label="Close menu"
            >
              <X className="w-5 h-5" />
            </Button>
          </div>
        </div>
      )}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b bg-white flex items-center justify-between gap-3 px-4 sm:px-8 sticky top-0 z-10">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setMenuOpen(true)} aria-label="Open menu">
            <Menu className="w-5 h-5" />
          </Button>
          <div className="flex items-center gap-3 ml-auto">
            <div className="text-right">
              <p className="text-sm font-bold leading-none">{user.fullName || user.username}</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground mt-1">Administrator</p>
            </div>
            <Avatar className="w-8 h-8">
              <AvatarImage src={`https://api.dicebear.com/7.x/avataaars/svg?seed=${user.username}`} />
              <AvatarFallback>{user.username[0].toUpperCase()}</AvatarFallback>
            </Avatar>
          </div>
        </header>
        <div className="flex-1 p-4 sm:p-8 overflow-y-auto">
          <div className="max-w-6xl mx-auto">{children}</div>
        </div>
      </main>
    </div>
  );
};
