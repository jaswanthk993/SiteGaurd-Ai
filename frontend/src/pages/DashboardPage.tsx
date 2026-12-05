import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Building2, CheckCircle2, Clock, Info, ShieldAlert } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useI18n } from '@/context/I18nContext';
import { Card, EmptyState, ErrorBanner, LoadingState, StatusBadge } from '@/components/ui/Primitives';

interface DashboardResponse {
  data_provenance: {
    has_synthetic_demo_data: boolean;
    synthetic_sites_count: number;
    operational_sites_count: number;
    note: string;
  };
  societal_impact_indicators?: {
    hazard_to_owner_assignment_rate_pct: number;
    confirmed_hazards_with_deadlines_pct: number;
    overdue_corrective_actions_count: number;
    overdue_action_rate_pct?: number;
    verified_closure_rate_pct: number;
    repeat_hazard_frequency_pct: number;
    median_time_to_action_hours: number | null;
    median_time_to_closure_hours: number | null;
    data_scope: string;
  };
  kpis: {
    total_sites: number;
    total_inspections: number;
    total_potential_hazards: number;
    confirmed_findings: number;
    high_priority_unresolved: number;
    open_corrective_actions: number;
    overdue_corrective_actions: number;
    actions_awaiting_verification: number;
    verified_closures: number;
    repeat_hazards: number;
    repeat_hazard_frequency_pct: number;
    median_time_to_action_hours: number | null;
    median_time_to_closure_hours: number | null;
  };
  charts: {
    hazard_distribution: Array<{ name: string; value: number }>;
    severity_distribution: Array<{ name: string; value: number }>;
    action_status_distribution: Array<{ name: string; value: number }>;
    inspection_activity: Array<{ date: string; count: number }>;
    repeat_hazard_trends: Array<{ category: string; count: number }>;
    site_comparison: Array<{
      site_id: string;
      site_name: string;
      inspections: number;
      hazards: number;
      open_actions: number;
      verified_closures: number;
      is_synthetic_demo: boolean;
    }>;
    verification_outcomes: Array<{ name: string; value: number }>;
  };
  overdue_actions: Array<{ id: string; action_code: string; title: string; priority: string; due_date: string; status: string }>;
  recent_events: Array<{ id: string; event_type: string; entity_type: string; entity_id: string; action: string; actor: string; created_at: string }>;
  recent_agent_executions: Array<{ id: string; agent_name: string; trigger_type: string; status: string; retry_count: number; created_at: string }>;
}

const CHART_COLORS = ['#0f2942', '#2563eb', '#d97706', '#dc2626', '#059669', '#6366f1'];

export const DashboardPage: React.FC = () => {
  const { t } = useI18n();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard-analytics'],
    queryFn: () => apiRequest<DashboardResponse>('/dashboard/analytics'),
  });

  if (isLoading) return <LoadingState />;
  if (error || !data) return <ErrorBanner message={(error as Error)?.message || 'Failed to load dashboard'} onRetry={() => refetch()} />;

  const k = data.kpis;
  const kpiCards = [
    { label: 'Construction Sites', value: k.total_sites, icon: Building2, tone: 'text-navy-800' },
    { label: 'Total Inspections', value: k.total_inspections, icon: CheckCircle2, tone: 'text-blue-700' },
    { label: 'Potential Hazards', value: k.total_potential_hazards, icon: AlertTriangle, tone: 'text-amber-700' },
    { label: 'Confirmed Findings', value: k.confirmed_findings, icon: ShieldAlert, tone: 'text-orange-700' },
    { label: 'High-Priority Unresolved', value: k.high_priority_unresolved, icon: AlertTriangle, tone: 'text-red-700' },
    { label: 'Open Actions', value: k.open_corrective_actions, icon: Clock, tone: 'text-blue-700' },
    { label: 'Overdue Actions', value: k.overdue_corrective_actions, icon: Clock, tone: 'text-red-700' },
    { label: 'Awaiting Verification', value: k.actions_awaiting_verification, icon: ShieldAlert, tone: 'text-amber-700' },
    { label: 'Verified Closures', value: k.verified_closures, icon: CheckCircle2, tone: 'text-emerald-700' },
    { label: 'Repeat Hazard Freq.', value: `${k.repeat_hazard_frequency_pct}%`, icon: AlertTriangle, tone: 'text-indigo-700' },
    {
      label: 'Median Closure Time',
      value: k.median_time_to_closure_hours !== null ? `${k.median_time_to_closure_hours}h` : 'N/A',
      icon: Clock,
      tone: 'text-slate-700',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t('dashboard_title')}</h1>
          <p className="text-xs text-slate-500 mt-0.5">{t('dashboard_subtitle')}</p>
        </div>
        <div className="flex gap-2">
          <Link to="/inspections/new" className="px-3 py-2 rounded-md bg-navy-800 text-white text-xs font-medium hover:bg-navy-900">
            {t('create_inspection')}
          </Link>
          <Link to="/verification" className="px-3 py-2 rounded-md bg-white border border-slate-300 text-slate-700 text-xs font-medium hover:bg-slate-50">
            {t('nav_verification')}
          </Link>
        </div>
      </div>

      {data.data_provenance.has_synthetic_demo_data && (
        <div className="bg-indigo-50 border border-indigo-200 text-indigo-900 rounded-lg px-4 py-2.5 flex items-center gap-2.5 text-xs">
          <Info className="w-4 h-4 shrink-0 text-indigo-700" />
          <span>
            <strong>{t('demo_banner')}</strong> ({data.data_provenance.synthetic_sites_count} synthetic demo site(s),{' '}
            {data.data_provenance.operational_sites_count} operational site(s)).
          </span>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6 gap-3">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bg-white border border-slate-200 rounded-lg p-3.5 shadow-sm">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span className="truncate">{card.label}</span>
                <Icon className={`w-4 h-4 shrink-0 ${card.tone}`} />
              </div>
              <div className={`text-2xl font-bold mt-1.5 ${card.tone}`}>{card.value}</div>
            </div>
          );
        })}
      </div>

      {data.societal_impact_indicators && (
        <Card
          title={t('societal_title')}
          subtitle={`${t('societal_subtitle')} (${data.societal_impact_indicators.data_scope.replace(/_/g, ' ')})`}
        >
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 text-xs">
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Hazard-to-Owner Rate</div>
              <div className="text-lg font-bold text-navy-900 mt-1">{data.societal_impact_indicators.hazard_to_owner_assignment_rate_pct}%</div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Confirmed w/ Deadlines</div>
              <div className="text-lg font-bold text-navy-900 mt-1">{data.societal_impact_indicators.confirmed_hazards_with_deadlines_pct}%</div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">{t('si_overdue')}</div>
              <div className="text-lg font-bold text-red-700 mt-1">
                {data.societal_impact_indicators.overdue_corrective_actions_count}
                {data.societal_impact_indicators.overdue_action_rate_pct !== undefined ? ` (${data.societal_impact_indicators.overdue_action_rate_pct}%)` : ''}
              </div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Verified Closure Rate</div>
              <div className="text-lg font-bold text-emerald-700 mt-1">{data.societal_impact_indicators.verified_closure_rate_pct}%</div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Repeat Hazard Freq.</div>
              <div className="text-lg font-bold text-amber-700 mt-1">{data.societal_impact_indicators.repeat_hazard_frequency_pct}%</div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Median Time to Action</div>
              <div className="text-lg font-bold text-slate-800 mt-1">
                {data.societal_impact_indicators.median_time_to_action_hours !== null ? `${data.societal_impact_indicators.median_time_to_action_hours}h` : 'N/A'}
              </div>
            </div>
            <div className="p-2.5 rounded bg-slate-50 border">
              <div className="text-slate-500">Median Time to Closure</div>
              <div className="text-lg font-bold text-slate-800 mt-1">
                {data.societal_impact_indicators.median_time_to_closure_hours !== null ? `${data.societal_impact_indicators.median_time_to_closure_hours}h` : 'N/A'}
              </div>
            </div>
          </div>
        </Card>
      )}

      {k.total_inspections === 0 ? (
        <EmptyState
          title="No safety records in database yet"
          description="Create a construction site and submit an inspection to populate live hazard, risk, and verification analytics."
          action={
            <Link to="/sites" className="inline-block px-4 py-2 rounded-md bg-navy-800 text-white text-xs font-medium">
              Go to Construction Sites
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card title="Hazard Distribution by Category" subtitle="Database-backed potential & confirmed findings">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.charts.hazard_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#0f2942" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Risk Severity Distribution" subtitle="Deterministic matrix classification">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.charts.severity_distribution} dataKey="value" nameKey="name" outerRadius={80} label>
                      {data.charts.severity_distribution.map((entry, idx) => (
                        <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Corrective Action Status" subtitle="Open vs Overdue vs Verified Closures">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.charts.action_status_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Inspection Activity Over Time" subtitle="Submitted & analyzed inspections by date">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.charts.inspection_activity}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="count" stroke="#0f2942" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <Card title="Site-Level Performance" subtitle="Inspections, hazards & verified closures">
              <div className="space-y-2.5">
                {data.charts.site_comparison.map((s) => (
                  <Link
                    key={s.site_id}
                    to={`/sites/${s.site_id}`}
                    className="block p-3 rounded border border-slate-200 hover:bg-slate-50 transition"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-slate-900">{s.site_name}</span>
                      {s.is_synthetic_demo && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">DEMO</span>
                      )}
                    </div>
                    <div className="grid grid-cols-4 gap-2 mt-2 text-xs text-slate-600">
                      <div>Insp: <strong>{s.inspections}</strong></div>
                      <div>Haz: <strong>{s.hazards}</strong></div>
                      <div>Open: <strong>{s.open_actions}</strong></div>
                      <div>Closed: <strong className="text-emerald-700">{s.verified_closures}</strong></div>
                    </div>
                  </Link>
                ))}
              </div>
            </Card>

            <Card title="Overdue Action Monitoring" subtitle="Actions past SLA deadline">
              {data.overdue_actions.length === 0 ? (
                <p className="text-xs text-slate-500">No overdue corrective actions.</p>
              ) : (
                <div className="space-y-2">
                  {data.overdue_actions.map((a) => (
                    <Link
                      key={a.id}
                      to={`/actions/${a.id}`}
                      className="block p-2.5 rounded border border-red-200 bg-red-50/40 hover:bg-red-50"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-red-900">{a.action_code}</span>
                        <StatusBadge status={a.priority} />
                      </div>
                      <div className="text-xs text-slate-700 mt-1 truncate">{a.title}</div>
                    </Link>
                  ))}
                </div>
              )}
            </Card>

            <Card title="Recent Agent Activity & Audit" subtitle="Multi-agent executions & safety events">
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {data.recent_agent_executions.slice(0, 6).map((ex) => (
                  <div key={ex.id} className="p-2 rounded border border-slate-100 bg-slate-50/60 flex items-center justify-between gap-2 text-xs">
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-800 truncate">{ex.agent_name}</div>
                      <div className="text-slate-500 truncate">{ex.trigger_type}</div>
                    </div>
                    <StatusBadge status={ex.status} />
                  </div>
                ))}
                {data.recent_events.slice(0, 4).map((ev) => (
                  <div key={ev.id} className="p-2 rounded border border-slate-100 text-xs flex items-center justify-between gap-2">
                    <span className="text-slate-700 truncate">{ev.event_type.replace(/_/g, ' ')}</span>
                    <span className="text-slate-400 shrink-0">{ev.actor}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card title="Repeat Hazard Trends" subtitle="Recurring safety categories across inspections">
              {data.charts.repeat_hazard_trends.length === 0 ? (
                <p className="text-xs text-slate-500">No repeat hazards detected yet.</p>
              ) : (
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.charts.repeat_hazard_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#d97706" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card title="Verification Outcomes" subtitle="VERIFIED vs REJECTED vs INCONCLUSIVE">
              {data.charts.verification_outcomes.length === 0 ? (
                <p className="text-xs text-slate-500">No verification comparisons recorded yet.</p>
              ) : (
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.charts.verification_outcomes}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="value" fill="#059669" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
