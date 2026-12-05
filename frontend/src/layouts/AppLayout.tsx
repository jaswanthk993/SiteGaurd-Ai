import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  Bell,
  Building2,
  CheckSquare,
  ClipboardCheck,
  FileBarChart2,
  FolderLock,
  Globe,
  LayoutDashboard,
  LogOut,
  Menu,
  Scale,
  Settings,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useI18n } from '@/context/I18nContext';
import { apiRequest } from '@/services/api';
import type { NotificationItem } from '@/types';

export const AppLayout: React.FC = () => {
  const { user, logout, hasPermission } = useAuth();
  const { lang, setLang, t } = useI18n();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => apiRequest<NotificationItem[]>('/notifications'),
    refetchInterval: 30000,
    enabled: Boolean(user),
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const navItems = [
    { to: '/', label: t('nav_dashboard'), icon: LayoutDashboard, show: true },
    { to: '/sites', label: t('nav_sites'), icon: Building2, show: true },
    { to: '/inspections', label: t('nav_inspections'), icon: ClipboardCheck, show: true },
    { to: '/evidence', label: t('nav_evidence'), icon: FolderLock, show: true },
    { to: '/hazards', label: t('nav_hazards'), icon: AlertTriangle, show: true },
    { to: '/risk-assessments', label: t('nav_risk'), icon: Scale, show: true },
    { to: '/actions', label: t('nav_actions'), icon: CheckSquare, show: true },
    { to: '/verification', label: t('nav_verification'), icon: ShieldCheck, show: true },
    { to: '/agents', label: t('nav_agents'), icon: Activity, show: true },
    { to: '/reports', label: t('nav_reports'), icon: FileBarChart2, show: hasPermission('report:generate') },
    { to: '/settings', label: t('nav_settings'), icon: Settings, show: true },
    { to: '/users', label: t('nav_users'), icon: Users, show: hasPermission('user:read') },
  ].filter((item) => item.show);

  const toggleLanguage = async () => {
    const next = lang === 'en' ? 'ar' : 'en';
    setLang(next);
    try {
      await apiRequest('/auth/me/preferences', {
        method: 'PATCH',
        body: JSON.stringify({ preferred_language: next }),
      });
    } catch {
      // keep local switch even if preference sync fails
    }
  };

  const markAllRead = async () => {
    await apiRequest('/notifications/read-all', { method: 'POST' });
    await qc.invalidateQueries({ queryKey: ['notifications'] });
  };

  const SidebarContent = (
    <div className="flex flex-col h-full bg-navy-900 text-slate-100">
      <div className="px-5 py-4 border-b border-navy-700 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5" onClick={() => setMobileOpen(false)}>
          <div className="w-8 h-8 rounded-md bg-blue-500/20 border border-blue-400/40 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-blue-300" />
          </div>
          <div>
            <div className="font-bold text-sm tracking-tight text-white">{t('brand')}</div>
            <div className="text-[10px] text-slate-300 leading-tight">{t('tagline')}</div>
          </div>
        </Link>
        <button className="lg:hidden text-slate-300" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto py-3 px-3 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-md text-sm font-medium transition ${
                  isActive
                    ? 'bg-navy-700 text-white border-l-2 border-blue-400'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 border-t border-navy-700 text-[11px] text-slate-300 bg-navy-900/80">
        <div className="font-medium text-slate-200 truncate">{user?.full_name}</div>
        <div className="text-slate-400 truncate">{user?.role}</div>
        <button
          onClick={() => {
            logout();
            navigate('/login');
          }}
          className="mt-2.5 w-full flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded bg-navy-800 hover:bg-navy-700 text-slate-200 text-xs font-medium"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>{t('logout')}</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="hidden lg:block w-64 shrink-0 border-r border-slate-200">{SidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{SidebarContent}</div>
          <div className="flex-1 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 lg:px-6 py-2.5 flex items-center justify-between gap-3 sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-1.5 rounded border border-slate-200 text-slate-600"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-600 bg-slate-100 px-2.5 py-1 rounded-md truncate">
              <ShieldCheck className="w-3.5 h-3.5 text-navy-700 shrink-0" />
              <span className="truncate">{t('decision_notice')}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 relative">
            {hasPermission('inspection:write') && (
              <Link
                to="/inspections/new"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium"
              >
                <ClipboardCheck className="w-3.5 h-3.5" />
                <span>{t('create_inspection')}</span>
              </Link>
            )}

            <button
              onClick={toggleLanguage}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-slate-200 hover:bg-slate-50 text-xs font-medium text-slate-700"
              title="Switch Language (English / Arabic)"
            >
              <Globe className="w-3.5 h-3.5" />
              <span>{lang === 'en' ? 'AR' : 'EN'}</span>
            </button>

            <button
              onClick={() => setNotifOpen((v) => !v)}
              className="relative p-2 rounded-md border border-slate-200 hover:bg-slate-50 text-slate-700"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center">
                  {unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-11 w-80 bg-white border border-slate-200 rounded-lg shadow-xl z-40">
                <div className="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-900">Safety Notifications ({unreadCount})</span>
                  {unreadCount > 0 && (
                    <button onClick={markAllRead} className="text-xs text-blue-600 hover:underline">
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                  {notifications.length === 0 ? (
                    <div className="p-4 text-xs text-slate-500 text-center">No notifications yet.</div>
                  ) : (
                    notifications.slice(0, 12).map((n) => (
                      <div
                        key={n.id}
                        className={`p-3 text-xs ${n.is_read ? 'bg-white text-slate-600' : 'bg-blue-50/50 text-slate-900'}`}
                      >
                        <div className="font-semibold">{n.title}</div>
                        <div className="mt-0.5 text-slate-600">{n.message}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
