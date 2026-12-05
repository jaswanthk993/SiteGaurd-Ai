import React, { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Upload, UserCheck, XCircle } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { CorrectiveActionItem, UserSummary } from '@/types';
import { AuthImage, Button, Card, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

interface ActionDetailResponse {
  action: CorrectiveActionItem;
  raw_action: { required_evidence_description: string; escalation_conditions: string; closure_notes: string };
  hazard: { id: string; hazard_code: string; title: string; observation_description: string } | null;
  original_evidence: { id: string; evidence_code: string; original_filename: string; mime_type: string } | null;
  corrective_evidence_files: Array<{ id: string; evidence_code: string; original_filename: string; mime_type: string; created_at: string }>;
  follow_ups: Array<{ id: string; event_type: string; message: string; triggered_by: string; created_at: string }>;
  verifications: Array<{
    id: string;
    outcome: string;
    explanation: string;
    comparison_metrics_json: Record<string, unknown>;
    reviewer_decision: string;
    reviewer_comments: string;
    created_at: string;
  }>;
}

export const ActionDetailPage: React.FC = () => {
  const { actionId } = useParams<{ actionId: string }>();
  const { hasPermission } = useAuth();
  const qc = useQueryClient();

  const [assigneeId, setAssigneeId] = useState('');
  const [assignNotes, setAssignNotes] = useState('');
  const [progressNote, setProgressNote] = useState('');
  const [supNotes, setSupNotes] = useState('');
  const [proofFile, setProofFile] = useState<File | null>(null);
  const [closureNotes, setClosureNotes] = useState('');
  const [overrideInconclusive, setOverrideInconclusive] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['action-detail', actionId],
    queryFn: () => apiRequest<ActionDetailResponse>(`/actions/${actionId}`),
    enabled: Boolean(actionId),
  });

  const { data: supervisors = [] } = useQuery({
    queryKey: ['supervisors'],
    queryFn: () => apiRequest<UserSummary[]>('/users?role=Supervisor'),
    enabled: hasPermission('action:assign'),
  });

  if (isLoading) return <LoadingState />;
  if (error || !data) return <ErrorBanner message={(error as Error)?.message || 'Action not found'} onRetry={() => refetch()} />;

  const { action, raw_action, hazard, original_evidence, corrective_evidence_files, follow_ups, verifications } = data;
  const latestVer = verifications[0];

  const refresh = async () => {
    await qc.invalidateQueries({ queryKey: ['action-detail', actionId] });
    await qc.invalidateQueries({ queryKey: ['actions'] });
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await apiRequest(`/actions/${action.id}/assign`, {
        method: 'POST',
        body: JSON.stringify({ assigned_to_user_id: assigneeId, notes: assignNotes }),
      });
      setToast('Action approved and assigned to supervisor.');
      await refresh();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const handleProgress = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await apiRequest(`/actions/${action.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: 'in_progress', progress_note: progressNote }),
      });
      setProgressNote('');
      setToast('Progress update recorded.');
      await refresh();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const handleSubmitProof = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!proofFile) return setErr('Select a corrective evidence image first.');
    setErr(null);
    try {
      const fd = new FormData();
      fd.append('file', proofFile);
      fd.append('supervisor_notes', supNotes);
      const res = await apiRequest<{ verification_output: { outcome: string } }>(`/actions/${action.id}/submit-evidence`, {
        method: 'POST',
        body: fd,
      });
      setProofFile(null);
      setSupNotes('');
      setToast(`Corrective evidence submitted. VerificationAgent outcome: ${res.verification_output.outcome}.`);
      await refresh();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const handleCloseDecision = async (decision: 'closure_approved' | 'closure_rejected') => {
    setErr(null);
    try {
      await apiRequest(`/actions/${action.id}/close`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          closure_notes: closureNotes || `Officer decision: ${decision}`,
          override_inconclusive: overrideInconclusive,
        }),
      });
      setToast(`Safety officer closure decision recorded: ${decision.replace(/_/g, ' ')}.`);
      await refresh();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{action.action_code} — {action.title}</h1>
          <p className="text-xs text-slate-500">{action.site_name} • {action.zone_name} • Due: {new Date(action.due_date).toLocaleString()}</p>
        </div>
        <div className="flex gap-2">
          <StatusBadge status={action.priority} />
          <StatusBadge status={action.status} />
        </div>
      </div>

      {err && <ErrorBanner message={err} />}
      <ToastSuccess message={toast} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Corrective Action Specification">
          <div className="text-xs space-y-2 text-slate-700">
            <p className="text-sm text-slate-900">{action.description}</p>
            <div><strong>Required Evidence:</strong> {raw_action.required_evidence_description}</div>
            <div><strong>Escalation Policy:</strong> {raw_action.escalation_conditions}</div>
            <div><strong>Assigned Supervisor:</strong> {action.assigned_to_name || 'Pending Assignment'}</div>
            {hazard && (
              <div><strong>Linked Hazard:</strong> {hazard.hazard_code} — {hazard.observation_description}</div>
            )}
          </div>
        </Card>

        <Card title="Before / After Visual Evidence Comparison">
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="font-semibold text-slate-700 mb-1">Original Hazard Evidence</div>
              <AuthImage evidenceId={original_evidence?.id} mimeType={original_evidence?.mime_type} alt="Original hazard" className="w-full h-40 object-contain bg-slate-100 rounded border" />
            </div>
            <div>
              <div className="font-semibold text-slate-700 mb-1">Latest Corrective Proof</div>
              <AuthImage evidenceId={corrective_evidence_files[0]?.id} mimeType={corrective_evidence_files[0]?.mime_type} alt="Corrective proof" className="w-full h-40 object-contain bg-slate-100 rounded border" />
            </div>
          </div>
          {latestVer && (
            <div className="mt-3 p-3 rounded border bg-slate-50 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <strong>VerificationAgent Outcome:</strong>
                <StatusBadge status={latestVer.outcome} />
              </div>
              <p className="text-slate-700">{latestVer.explanation}</p>
              {Array.isArray(latestVer.comparison_metrics_json?.hazard_specific_requirements) &&
                (latestVer.comparison_metrics_json.hazard_specific_requirements as Array<{ requirement: string; satisfied: boolean }>).length > 0 && (
                  <div className="pt-2 border-t border-slate-200">
                    <div className="font-semibold text-slate-700 mb-1">Hazard-Specific Requirements:</div>
                    <ul className="space-y-0.5">
                      {(latestVer.comparison_metrics_json.hazard_specific_requirements as Array<{ requirement: string; satisfied: boolean }>).map((req, idx) => (
                        <li key={idx} className={req.satisfied ? 'text-emerald-700' : 'text-amber-800'}>
                          {req.satisfied ? '✓' : '•'} {req.requirement}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              {Array.isArray(latestVer.comparison_metrics_json?.additional_evidence_requests) &&
                (latestVer.comparison_metrics_json.additional_evidence_requests as string[]).length > 0 && (
                  <div className="p-2 rounded bg-amber-50 border border-amber-200 text-amber-900">
                    <strong>Requested Evidence:</strong>{' '}
                    {(latestVer.comparison_metrics_json.additional_evidence_requests as string[]).join(' ')}
                  </div>
                )}
            </div>
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {hasPermission('action:assign') && action.status !== 'closed_verified' && (
          <Card title="Step 6: Approve &amp; Assign Supervisor">
            <form onSubmit={handleAssign} className="space-y-3 text-xs">
              <select required value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)} className="w-full px-3 py-2 border rounded bg-white">
                <option value="">Select responsible supervisor...</option>
                {supervisors.map((s) => (
                  <option key={s.id} value={s.id}>{s.full_name} ({s.email})</option>
                ))}
              </select>
              <input value={assignNotes} onChange={(e) => setAssignNotes(e.target.value)} placeholder="Assignment instructions..." className="w-full px-3 py-2 border rounded" />
              <Button type="submit" size="sm"><UserCheck className="w-3.5 h-3.5" /> Approve &amp; Assign Action</Button>
            </form>
          </Card>
        )}

        {hasPermission('action:execute') && action.status !== 'closed_verified' && (
          <Card title="Step 7–8: Supervisor Progress &amp; Corrective Evidence">
            <form onSubmit={handleProgress} className="flex gap-2 mb-4 text-xs">
              <input required value={progressNote} onChange={(e) => setProgressNote(e.target.value)} placeholder="Log remediation progress note..." className="flex-1 px-3 py-2 border rounded" />
              <Button type="submit" size="sm" variant="secondary">Mark In Progress</Button>
            </form>

            <form onSubmit={handleSubmitProof} className="space-y-2.5 text-xs pt-3 border-t border-slate-100">
              <label className="block font-semibold text-slate-700">Upload Corrective Proof Photo (Triggers VerificationAgent)</label>
              <input type="file" accept=".jpg,.jpeg,.png,.webp" onChange={(e) => setProofFile(e.target.files?.[0] || null)} className="w-full text-xs" />
              <textarea required value={supNotes} onChange={(e) => setSupNotes(e.target.value)} rows={2} placeholder="Describe corrective measures completed..." className="w-full px-3 py-2 border rounded" />
              <Button type="submit" size="sm"><Upload className="w-3.5 h-3.5" /> Submit Evidence for Verification</Button>
            </form>
          </Card>
        )}
      </div>

      {hasPermission('action:close') && action.status !== 'closed_verified' && (
        <Card title="Step 10: Authorized Safety Officer Closure Gate" subtitle="AI verification never closes safety findings autonomously. Authorized human approval is mandatory.">
          <div className="space-y-3 text-xs">
            <textarea value={closureNotes} onChange={(e) => setClosureNotes(e.target.value)} rows={2} placeholder="Enter safety officer closure notes..." className="w-full px-3 py-2 border rounded" />
            {latestVer?.outcome === 'INCONCLUSIVE' && (
              <label className="inline-flex items-center gap-2 text-amber-800 bg-amber-50 border border-amber-200 px-3 py-1.5 rounded cursor-pointer">
                <input type="checkbox" checked={overrideInconclusive} onChange={(e) => setOverrideInconclusive(e.target.checked)} />
                <span>Explicit Safety Officer Override (latest verification was INCONCLUSIVE)</span>
              </label>
            )}
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => handleCloseDecision('closure_approved')}>
                <CheckCircle2 className="w-4 h-4" /> Approve Verified Closure
              </Button>
              <Button variant="danger" onClick={() => handleCloseDecision('closure_rejected')}>
                <XCircle className="w-4 h-4" /> Reject Closure (Request Remediation)
              </Button>
            </div>
          </div>
        </Card>
      )}

      <Card title={`Follow-Up & Audit Timeline (${follow_ups.length})`}>
        <div className="space-y-2 text-xs">
          {follow_ups.map((f) => (
            <div key={f.id} className="p-2.5 rounded border border-slate-100 flex items-center justify-between gap-2">
              <div>
                <StatusBadge status={f.event_type} />
                <span className="ml-2 text-slate-800">{f.message}</span>
              </div>
              <span className="text-slate-400 shrink-0">{new Date(f.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
