import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ShieldCheck, XCircle } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { CorrectiveActionItem } from '@/types';
import { Button, Card, EmptyState, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const VerificationCenterPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [toast, setToast] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: actions = [], isLoading, error, refetch } = useQuery({
    queryKey: ['actions'],
    queryFn: () => apiRequest<CorrectiveActionItem[]>('/actions'),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  const verificationQueue = actions.filter((a) =>
    ['awaiting_verification', 'verification_rejected', 'inconclusive', 'closed_verified', 'closure_rejected'].includes(a.status),
  );

  const quickDecision = async (actionId: string, decision: 'closure_approved' | 'closure_rejected') => {
    setErr(null);
    try {
      await apiRequest(`/actions/${actionId}/close`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          closure_notes:
            decision === 'closure_approved'
              ? 'Approved from Verification Center after reviewing before/after evidence.'
              : 'Rejected from Verification Center; additional remediation required.',
        }),
      });
      setToast(`Updated action closure decision: ${decision.replace(/_/g, ' ')}.`);
      await qc.invalidateQueries({ queryKey: ['actions'] });
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Verification Center</h1>
        <p className="text-xs text-slate-500">
          Review VerificationAgent outcomes (VERIFIED / REJECTED / INCONCLUSIVE) before authorized human closure. Image comparison alone never certifies an entire site.
        </p>
      </div>

      {err && <ErrorBanner message={err} />}
      <ToastSuccess message={toast} />

      {verificationQueue.length === 0 ? (
        <EmptyState title="No corrective evidence submitted yet" description="Supervisors upload corrective evidence on assigned actions to populate the verification queue." />
      ) : (
        <div className="space-y-3">
          {verificationQueue.map((a) => (
            <Card key={a.id}>
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <ShieldCheck className="w-4 h-4 text-navy-700" />
                    <Link to={`/actions/${a.id}`} className="text-sm font-bold text-navy-900 hover:underline">
                      {a.action_code} — {a.title}
                    </Link>
                    {a.latest_verification_outcome && <StatusBadge status={a.latest_verification_outcome} />}
                    <StatusBadge status={a.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {a.site_name} • {a.zone_name} • Supervisor: {a.assigned_to_name || 'Unassigned'}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0 flex-wrap">
                  <Link to={`/actions/${a.id}`} className="px-3 py-1.5 rounded border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50">
                    Side-by-Side Comparison
                  </Link>
                  {hasPermission('action:close') && a.status === 'awaiting_verification' && (
                    <>
                      <Button size="sm" onClick={() => quickDecision(a.id, 'closure_approved')}>
                        <CheckCircle2 className="w-3.5 h-3.5" /> Approve Closure
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => quickDecision(a.id, 'closure_rejected')}>
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
