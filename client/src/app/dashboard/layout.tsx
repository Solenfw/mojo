'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { usePathname, useRouter } from 'next/navigation';
import { 
  BookOpen, 
  LayoutDashboard, 
  PenTool, 
  User, 
  Settings, 
  Zap, 
  LogOut,
  Bell,
  Search,
  Award,
  Library,
  Book,
  Mic,
  Headphones,
  Menu,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { AuthGuard } from '@/features/auth/auth-guard';
import { getCurrentUser, logout } from '@/features/auth/session';
import type { UserRead } from '@/types/api.generated';

const Sidebar = ({
  onSignOut,
  onNavigate,
  className = '',
}: {
  onSignOut: () => void;
  /** Called when a link is followed, so the phone menu can close. */
  onNavigate?: () => void;
  className?: string;
}) => {
  const pathname = usePathname();
  const menuItems = [
    { href: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { href: '/dashboard/profile', icon: User, label: 'Profile' },
    { href: '/dashboard/curriculum', icon: BookOpen, label: 'Curriculum' },
    { href: '/dashboard/vocabulary', icon: Library, label: 'Vocabulary' },
    { href: '/dashboard/speaking', icon: Mic, label: 'Kaiwa Partner' },
    { href: '/dashboard/listening', icon: Headphones, label: 'Listening' },
    { href: '/dashboard/reading', icon: Book, label: 'Reading' },
    { href: '/dashboard/writing', icon: PenTool, label: 'Writing' },
  ];

  return (
    <div className={`w-64 h-screen border-r bg-white flex flex-col ${className}`}>
      <div className="px-6 py-5 border-b">
        <div className="flex items-center gap-3">
          <Image
            src="/logo.png"
            alt="Mojo Logo"
            width={40}
            height={40}
            className="w-10 h-10 object-contain"
          />

          <span className="text-xl font-bold tracking-tight text-primary">
            Mojo
          </span>
        </div>
      </div>
      
      <ScrollArea className="flex-1 px-4">
        <div className="space-y-1 py-4">
          {menuItems.map((item) => {
            const isActive =
              pathname === item.href || (item.href !== '/dashboard' && pathname.startsWith(`${item.href}/`));

            return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-all cursor-pointer ${
                isActive 
                ? 'bg-primary text-white shadow-sm' 
                : 'text-muted-foreground hover:bg-secondary hover:text-primary'
              }`}
            >
              <item.icon className="w-4 h-4" />
              {item.label}
            </Link>
          )})}
        </div>

        <Separator className="my-4" />

        <div className="space-y-1 py-4">
          <p className="px-3 text-[10px] uppercase tracking-widest font-bold text-muted-foreground mb-2">Support</p>
          <Link href="/dashboard/settings" onClick={onNavigate} className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-primary transition-all cursor-pointer">
            <Settings className="w-4 h-4" />
            Settings
          </Link>
          <button 
            onClick={onSignOut}
            className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-destructive hover:bg-destructive/10 transition-all cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
            Sign Out
          </button>
        </div>
      </ScrollArea>
    </div>
  );
};

const Header = ({ user, onOpenMenu }: { user: UserRead; onOpenMenu: () => void }) => {
  const avatarUrl = `https://api.dicebear.com/7.x/avataaars/svg?seed=${user?.username || 'user'}`;
  
  return (
    <header className="h-16 border-b bg-white flex items-center justify-between gap-3 px-4 sm:px-8 sticky top-0 z-10 w-full">
      <Button variant="ghost" size="icon" className="lg:hidden shrink-0" onClick={onOpenMenu} aria-label="Open menu">
        <Menu className="w-5 h-5" />
      </Button>
      <div className="hidden md:flex items-center gap-4 bg-muted/50 px-3 py-1 rounded-full border">
        <Search className="w-4 h-4 text-muted-foreground" />
        <input 
          type="text" 
          placeholder="Search lessons, kanji..." 
          className="bg-transparent border-none text-sm outline-none w-48 focus:w-64 transition-all"
        />
      </div>

      <div className="flex items-center gap-3 sm:gap-6 ml-auto">
        <div className="flex items-center gap-2">
          <Zap className="w-5 h-5 text-orange-500 fill-orange-500" />
          <span className="font-bold text-sm tracking-tight">{user?.streak || 0} Days</span>
        </div>
        <div className="flex items-center gap-2">
          <Award className="w-5 h-5 text-primary fill-primary/10" />
          <span className="font-bold text-sm tracking-tight">{(user?.xp || 0).toLocaleString()} XP</span>
        </div>
        <Separator orientation="vertical" className="h-6 hidden sm:block" />
        <Button variant="ghost" size="icon" className="relative hidden sm:inline-flex">
          <Bell className="w-5 h-5" />
          <span className="absolute top-2 right-2 w-2 h-2 bg-accent rounded-full border-2 border-white"></span>
        </Button>
        <Link href="/dashboard/profile" aria-label="Open profile">
          <Avatar className="w-8 h-8 cursor-pointer ring-2 ring-transparent hover:ring-primary transition-all">
            <AvatarImage src={avatarUrl} />
            <AvatarFallback>{(user?.username || 'U')[0].toUpperCase()}</AvatarFallback>
          </Avatar>
        </Link>
      </div>
    </header>
  );
};

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const router = useRouter();
  const [user, setUser] = useState<UserRead | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    getCurrentUser().then(setUser);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [menuOpen]);

  const handleSignOut = async () => {
    await logout();
    router.push('/login');
  };

  if (!user) return <div className="flex h-screen items-center justify-center font-bold text-muted-foreground animate-pulse">Loading Environment...</div>;

  return (
    <AuthGuard>
      <div className="flex min-h-screen bg-background font-sans">
        {/* <Mask /> */}
        <Sidebar onSignOut={handleSignOut} className="hidden lg:flex sticky top-0 shrink-0" />
        {/* Phones and tablets: the same sidebar as a slide-in menu. */}
        {menuOpen && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
            <div className="absolute inset-0 bg-black/30" onClick={() => setMenuOpen(false)} />
            <div className="absolute inset-y-0 left-0 shadow-2xl">
              <Sidebar onSignOut={handleSignOut} onNavigate={() => setMenuOpen(false)} />
              <Button
                variant="ghost"
                size="icon"
                className="absolute top-4 right-3"
                onClick={() => setMenuOpen(false)}
                aria-label="Close menu"
              >
                <X className="w-5 h-5" />
              </Button>
            </div>
          </div>
        )}
        <main className="flex-1 flex flex-col min-w-0">
          <Header user={user} onOpenMenu={() => setMenuOpen(true)} />
          <div className="flex-1 p-4 sm:p-8 overflow-y-auto">
            <div className="max-w-6xl mx-auto">
              {children}
            </div>
          </div>
        </main>
      </div>
    </AuthGuard>
  );
}