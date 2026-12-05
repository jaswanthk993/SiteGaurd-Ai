import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, FileBarChart2 } from 'lucide-react';
import { apiRequest, downloadPdfReport } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { CorrectiveActionItem, InspectionItem, SiteSummary } from '@/types';
import { Button, Card, ErrorBanner, LoadingState, ToastSuccess } from '@/components/ui/Primitives';

interface AuditItem {
  id: string;
  event_type: string;
  entity_type: string;
  entity_id: string;
  action: string;
  actor_agent_name: string | null;
  actor_user_id: string | null;
  created_at: string;
}

export const ReportsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [selectedSite, setSelectedSite] = useState('');
  const [selectedInspection, setSelectedInspection] = useState('');
  const [selectedAction, setSelectedAction] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const { data: sites = [] } = useQuery({ queryKey: ['sites'], queryFn: () => apiRequest<SiteSummary[]>('/sites') });
  const { data: inspData } = useQuery({ queryKey: ['inspections'], queryFn: () => apiRequest<{ items: InspectionItem[] }>('/inspections') });
  const { data: actions = [] } = useQuery({ queryKey: ['actions'], queryFn: () => apiRequest<CorrectiveActionItem[]>('/actions') });
  const { data: audits = [], isLoading } = useQuery({
    queryKey: ['audit-events'],
    queryFn: () => apiRequest<AuditItem[]>('/audit-events'),
    enabled: hasPermission('audit:read'),
  });

  const handleDownload = async (reportType: string, targetId?: string) => {
    setErr(null);
    setBusy(reportType);
    try {
      await downloadPdfReport(reportType, targetId || undefined);
      setToast(`Generated and downloaded ${reportType.replace(/_/g, ' ')} PDF report.`);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  if (isLoading) return <LoadingState />;

  const cards = [
    {
      type: 'inspection',
      title: 'A. Inspection Report (PDF)',
      desc: 'Includes site, zone, inspector, observations, SHA-256 evidence references, findings, and risk scores.',
      selector: (
        <select value={selectedInspection} onChange={(e) => setSelectedInspection(e.target.value)} className="w-full px-2.5 py-1.5 text-xs border rounded bg-white">
          <option value="">Latest Inspection</option>
          {(inspData?.items || []).map((i) => (
            <option key={i.id} value={i.id}>{i.reference_code} — {i.inspection_type}</option>
          ))}
        </select>
      ),
      targetId: selectedInspection,
    },
    {
      type: 'corrective_action',
      title: 'B. Corrective Action Report (PDF)',
      desc: 'Finding details, assigned supervisor, SLA deadline, action status, and follow-up history.',
      selector: (
        <select value={selectedAction} onChange={(e) => setSelectedAction(e.target.value)} className="w-full px-2.5 py-1.5 text-xs border rounded bg-white">
          <option value="">Latest Corrective Action</option>
          {actions.map((a) => (
            <option key={a.id} value={a.id}>{a.action_code} — {a.title}</option>
          ))}
        </select>
      ),
      targetId: selectedAction,
    },
    {
      type: 'verification',
      title: 'C. Verification Report (PDF)',
      desc: 'Original vs corrective evidence, deterministic comparison metrics, explanation, and officer closure decision.',
      selector: (
        <select value={selectedAction} onChange={(e) => setSelectedAction(e.target.value)} className="w-full px-2.5 py-1.5 text-xs border rounded bg-white">
          <option value="">Latest Verification</option>
          {actions.map((a) => (
            <option key={a.id} value={a.id}>{a.action_code} — {a.latest_verification_outcome || a.status}</option>
          ))}
        </select>
      ),
      targetId: selectedAction,
    },
    {
      type: 'site_summary',
      title: 'D. Site Safety Summary (PDF)',
      desc: 'Site-level inspection totals, hazard distribution, overdue actions, verified closures, and repeat hazards.',
      selector: (
        <select value={selectedSite} onChange={(e) => setSelectedSite(e.target.value)} className="w-full px-2.5 py-1.5 text-xs border rounded bg-white">
          <option value="">Latest Site</option>
          {sites.map((s) => (
            <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
          ))}
        </select>
      ),
      targetId: selectedSite,
    },
    {
      type: 'audit',
      title: 'E. Complete Audit Report (PDF)',
      desc: 'End-to-end traceable governance log: workflow transitions, agent executions, and human approvals.',
      selector: null,
      targetId: undefined,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Safety Reports &amp; Audit Trail</h1>
        <p className="text-xs text-slate-500">Export ReportLab PDF reports grounded strictly in persisted database records.</p>
      </div>

      {err && <ErrorBanner message={err} />}
      <ToastSuccess message={toast} />

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => (
          <Card key={c.type}>
            <div className="flex items-start gap-2.5">
              <FileBarChart2 className="w-5 h-5 text-navy-700 shrink-0 mt-0.5" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">{c.title}</h3>
                <p className="text-xs text-slate-600 mt-1">{c.desc}</p>
              </div>
            </div>
            {c.selector && <div className="mt-3">{c.selector}</div>}
            <div className="mt-4">
              <Button size="sm" className="w-full" disabled={busy === c.type} onClick={() => handleDownload(c.type, c.targetId)}>
                <Download className="w-3.5 h-3.5" />
                {busy === c.type ? 'Generating PDF...' : 'Download PDF Report'}
              </Button>
            </div>
          </Card>
        ))}
      </div>

      {hasPermission('audit:read') && (
        <Card title="Immutable Audit Trail (Latest Events)">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 uppercase">
                <tr>
                  <th className="py-2 pr-3">Timestamp (UTC)</th>
                  <th className="py-2 pr-3">Event Type</th>
                  <th className="py-2 pr-3">Entity</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2">Actor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {audits.slice(0, 30).map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-3 text-slate-500">{new Date(a.created_at).toLocaleString()}</td>
                    <td className="py-2 pr-3 font-medium text-slate-900">{a.event_type}</td>
                    <td className="py-2 pr-3 text-slate-600">{a.entity_type}:{a.entity_id.slice(0, 8)}</td>
                    <td className="py-2 pr-3">{a.action}</td>
                    <td className="py-2 text-slate-700">{a.actor_agent_name || (a.actor_user_id ? a.actor_user_id.slice(0, 8) : 'system')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
