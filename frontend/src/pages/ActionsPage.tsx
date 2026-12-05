import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { apiRequest } from '@/services/api';
import type { CorrectiveActionItem } from '@/types';
import { Button, Card, DemoBadge, EmptyState, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const ActionsPage: React.FC = () => {
  const qc = useQueryClient();
  const [statusFilter, setStatusFilter] = useState('');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const { data: actions = [], isLoading, error, refetch } = useQuery({
    queryKey: ['actions', statusFilter, overdueOnly],
    queryFn: () => {
      const p = new URLSearchParams();
      if (statusFilter) p.set('status_filter', statusFilter);
      if (overdueOnly) p.set('overdue_only', 'true');
      return apiRequest<CorrectiveActionItem[]>(`/actions?${p.toString()}`);
    },
  });

  const handleFollowUpSweep = async () => {
    const res = await apiRequest<{ overdue_flagged: number; approaching_deadline_flagged: number }>('/actions/follow-up-sweep', {
      method: 'POST',
    });
    setToast(`Follow-up sweep complete: ${res.overdue_flagged} overdue action(s), ${res.approaching_deadline_flagged} approaching deadline.`);
    await qc.invalidateQueries({ queryKey: ['actions'] });
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Corrective Actions &amp; Follow-Up</h1>
          <p className="text-xs text-slate-500">Every confirmed hazard receives an owned, deadline-tracked action that requires verified evidence before closure.</p>
        </div>
        <Button variant="secondary" onClick={handleFollowUpSweep}>
          <RefreshCw className="w-3.5 h-3.5" /> Run Follow-Up &amp; Overdue Sweep
        </Button>
      </div>

      <ToastSuccess message={toast} />

      <div className="flex flex-wrap items-center gap-3">
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-md">
          <option value="">All Statuses</option>
          <option value="proposed">Proposed (Needs Assignment)</option>
          <option value="assigned">Assigned</option>
          <option value="in_progress">In Progress</option>
          <option value="overdue">Overdue</option>
          <option value="awaiting_verification">Awaiting Verification</option>
          <option value="verification_rejected">Verification Rejected</option>
          <option value="inconclusive">Inconclusive</option>
          <option value="closed_verified">Closed (Verified)</option>
        </select>
        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 px-3 py-2 rounded-md cursor-pointer">
          <input type="checkbox" checked={overdueOnly} onChange={(e) => setOverdueOnly(e.target.checked)} />
          <span>Overdue Only</span>
        </label>
      </div>

      {actions.length === 0 ? (
        <EmptyState title="No corrective actions found" description="Confirm a potential hazard in the Hazards queue to trigger CorrectiveActionAgent." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 uppercase">
                <tr>
                  <th className="py-2.5 pr-3">Action</th>
                  <th className="py-2.5 pr-3">Site / Zone</th>
                  <th className="py-2.5 pr-3">Assigned Supervisor</th>
                  <th className="py-2.5 pr-3">Priority</th>
                  <th className="py-2.5 pr-3">Due (UTC)</th>
                  <th className="py-2.5 pr-3">Status</th>
                  <th className="py-2.5 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {actions.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50/70">
                    <td className="py-3 pr-3">
                      <div className="flex items-center gap-1.5 font-bold text-navy-900">
                        <Link to={`/actions/${a.id}`} className="hover:underline">{a.action_code}</Link>
                        <DemoBadge isDemo={a.is_synthetic_demo} />
                      </div>
                      <div className="text-slate-700 truncate max-w-xs">{a.title}</div>
                    </td>
                    <td className="py-3 pr-3">
                      <div className="font-medium text-slate-800">{a.site_name}</div>
                      <div className="text-slate-500">{a.zone_name}</div>
                    </td>
                    <td className="py-3 pr-3 text-slate-700">{a.assigned_to_name || <span className="text-amber-700 font-medium">Unassigned</span>}</td>
                    <td className="py-3 pr-3"><StatusBadge status={a.priority} /></td>
                    <td className="py-3 pr-3 text-slate-600">{new Date(a.due_date).toLocaleString()}</td>
                    <td className="py-3 pr-3"><StatusBadge status={a.status} /></td>
                    <td className="py-3 text-right">
                      <Link to={`/actions/${a.id}`} className="px-2.5 py-1 rounded bg-navy-800 text-white font-medium hover:bg-navy-900">
                        Open
                      </Link>
                    </td>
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
