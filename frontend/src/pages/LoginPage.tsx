import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldCheck, Lock, Mail } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { Button, ErrorBanner } from '@/components/ui/Primitives';

const DEMO_ACCOUNTS = [
  { label: 'Safety Manager', email: 'manager@siteguard.ai' },
  { label: 'Site Inspector', email: 'inspector@siteguard.ai' },
  { label: 'Reviewer', email: 'reviewer@siteguard.ai' },
  { label: 'Supervisor', email: 'supervisor@siteguard.ai' },
  { label: 'Administrator', email: 'admin@siteguard.ai' },
];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const initialDemoEnabled = import.meta.env.VITE_DISABLE_DEMO !== 'true';
  const [demoMode, setDemoMode] = useState(initialDemoEnabled);
  const [email, setEmail] = useState(initialDemoEnabled ? 'manager@siteguard.ai' : '');
  const [password, setPassword] = useState(initialDemoEnabled ? 'SiteGuard123!' : '');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/health')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!active || !data) return;
        const enabled = data.demo_login_enabled !== false;
        setDemoMode(enabled);
        if (!enabled) {
          setEmail('');
          setPassword('');
        }
      })
      .catch(() => {
        // ignore health check errors in offline unit tests
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign in failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-xl shadow-lg border border-slate-200 overflow-hidden">
        <div className="bg-navy-900 px-6 py-6 text-white">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-500/20 border border-blue-400/40 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6 text-blue-300" />
            </div>
            <div>
              <h1 className="text-lg font-bold">SiteGuard AI</h1>
              <p className="text-xs text-slate-300">From Hazard Detection to Verified Prevention</p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && <ErrorBanner message={error} />}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-navy-700"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-navy-700"
              />
            </div>
          </div>

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? 'Signing in...' : 'Sign In to Operations Platform'}
          </Button>

          {demoMode && (
            <div className="pt-3 border-t border-slate-200">
              <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-2">
                Demo Role Quick-Select (Password: SiteGuard123!)
              </div>
              <div className="flex flex-wrap gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword('SiteGuard123!');
                    }}
                    className="px-2 py-1 text-xs rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700"
                  >
                    {acc.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <p className="text-[11px] text-slate-500 leading-relaxed pt-1">
            Decision-support safety system. AI does not independently certify site safety or replace authorized safety officers.
          </p>
        </form>
      </div>
    </div>
  );
};
