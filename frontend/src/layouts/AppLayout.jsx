import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Home,
  Cpu,
  CalendarClock,
  Zap,
  History,
  Settings,
  ShieldCheck,
  LogOut,
  Menu,
  X,
  Radio,
  Sun,
  Moon,
  Monitor,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import NotificationBell from '../components/NotificationBell';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/rooms', label: 'Rooms', icon: Home },
  { to: '/devices', label: 'Devices', icon: Cpu },
  { to: '/schedules', label: 'Automation', icon: CalendarClock },
  { to: '/energy', label: 'Energy', icon: Zap },
  { to: '/history', label: 'History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function AppLayout() {
  const { user, isAdmin, logout, themeMode, applyTheme } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navLinkClass = ({ isActive }) =>
    `flex items-center gap-3 rounded-full px-3.5 py-2.5 text-sm font-medium transition-all duration-300 ease-spring active:scale-[0.97] ${
      isActive
        ? 'bg-primary/20 text-primary border border-primary/35 shadow-[0_0_20px_-6px_rgb(var(--color-primary)/0.55),inset_0_1px_1px_rgba(255,255,255,0.25)]'
        : 'border border-transparent text-muted hover:bg-white/10 hover:text-text'
    }`;

  const SidebarContent = () => (
    <div className="flex h-full flex-col">
      {/* Brand */}
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-2xl bg-primary text-[#0a1018] shadow-glow-primary">
            <Home className="h-4 w-4 stroke-[2.5]" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-text">SmartHome</p>
            <p className="text-[11px] text-muted">Automation Platform</p>
          </div>
        </div>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden rounded-full p-1.5 text-muted transition hover:bg-white/10 hover:text-text"
          aria-label="Close menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-muted/80">
          Workspace
        </p>
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={navLinkClass}
            onClick={() => setMobileOpen(false)}
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}

        {isAdmin && (
          <div className="pt-4">
            <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-wider text-muted/80">
              Administration
            </p>
            <NavLink
              to="/admin"
              className={navLinkClass}
              onClick={() => setMobileOpen(false)}
            >
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>Admin Console</span>
            </NavLink>
          </div>
        )}
      </nav>

      {/* Footer user summary */}
      <div className="border-t border-white/10 p-4">
        <div className="mb-3 flex items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-secondary/30 bg-secondary/20 text-xs font-semibold text-secondary shadow-inner">
            {(user?.first_name?.[0] || user?.username?.[0] || 'U').toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-text">
              {user?.full_name || user?.username}
            </p>
            <p className="truncate text-[11px] text-muted">{user?.role}</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="liquid-button flex w-full items-center justify-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-muted hover:border-error/40 hover:bg-error/10 hover:text-error"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen text-text">
      {/* Desktop Floating Liquid Glass Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-3 lg:left-3 lg:flex lg:w-64 lg:flex-col rounded-3xl liquid-glass overflow-hidden">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-sm liquid-fade-in"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="fixed inset-y-3 left-3 w-64 rounded-3xl liquid-glass-elevated overflow-hidden liquid-spring-in">
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col lg:pl-[17.5rem] min-w-0">
        {/* Floating Liquid Glass Top Command Bar */}
        <header className="sticky top-3 z-30 mx-4 sm:mx-6 lg:mx-8 mt-3 flex h-14 items-center justify-between gap-4 rounded-full liquid-glass px-4 sm:px-5">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-full border border-white/15 bg-white/10 p-1.5 text-muted transition hover:text-text active:scale-95"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="inline-flex items-center gap-2 rounded-full border border-secondary/35 bg-secondary/15 px-3 py-1 text-[11px] font-medium text-secondary shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]">
              <Radio className="h-3 w-3 animate-pulse" />
              <span className="hidden sm:inline">Simulated IoT Environment</span>
              <span className="sm:hidden">Simulated</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div
              className="hidden sm:inline-flex items-center rounded-full border border-black/10 dark:border-white/15 bg-white/60 dark:bg-white/10 p-0.5 backdrop-blur-md"
              role="group"
              aria-label="Theme selector"
            >
              {[
                { key: 'light', icon: Sun, label: 'Light' },
                { key: 'dark', icon: Moon, label: 'Dark' },
                { key: 'system', icon: Monitor, label: 'System' },
              ].map(({ key, icon: Icon, label }) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => applyTheme(key)}
                  title={`${label} theme`}
                  aria-label={`${label} theme`}
                  className={`flex h-7 w-7 items-center justify-center rounded-full transition-all duration-200 ${
                    themeMode === key
                      ? 'bg-primary text-white shadow-sm'
                      : 'text-muted hover:text-text'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                </button>
              ))}
            </div>
            <NotificationBell />
          </div>
        </header>

        {/* Page Container */}
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8 max-w-[1440px] w-full mx-auto liquid-spring-in">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
