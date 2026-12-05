import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, HelpCircle, XCircle } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { HazardItem } from '@/types';
import { AuthImage, Button, Card, DemoBadge, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

interface HazardDetailResponse {
  hazard: HazardItem;
  primary_evidence: {
    id: string;
    evidence_code: string;
    original_filename: string;
    mime_type: string;
    sha256_hash: string;
    annotated_preview_url?: string | null;
  } | null;
  corrective_actions: Array<{ id: string; action_code: string; title: string; status: string; priority: string }>;
}

export const HazardDetailPage: React.FC = () => {
  const { hazardId } = useParams<{ hazardId: string }>();
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [reviewNotes, setReviewNotes] = useState('');
  const [toast, setToast] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['hazard-detail', hazardId],
    queryFn: () => apiRequest<HazardDetailResponse>(`/hazards/${hazardId}`),
    enabled: Boolean(hazardId),
  });

  if (isLoading) return <LoadingState />;
  if (error || !data) return <ErrorBanner message={(error as Error)?.message || 'Hazard not found'} onRetry={() => refetch()} />;

  const { hazard: h, primary_evidence: ev, corrective_actions: actions } = data;
  const limitations = (h.uncertainty?.limitations as string[]) || [];
  const histContext = h.uncertainty?.historical_context as { recurrence_pattern?: string; historical_summary?: string } | undefined;

  const handleReview = async (decision: 'confirmed' | 'rejected' | 'needs_clarification') => {
    setErr(null);
    try {
      await apiRequest(`/hazards/${h.id}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision, review_notes: reviewNotes }),
      });
      setToast(`Hazard marked '${decision.replace(/_/g, ' ')}'.${decision === 'confirmed' ? ' CorrectiveActionAgent proposed a remediation action.' : ''}`);
      await qc.invalidateQueries({ queryKey: ['hazard-detail', hazardId] });
      await qc.invalidateQueries({ queryKey: ['hazards'] });
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl font-bold text-slate-900">{h.hazard_code} — {h.title}</h1>
            <DemoBadge isDemo={h.is_synthetic_demo} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">{h.site_name} • {h.zone_name} • Category: {h.category}</p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={h.finding_stage} />
          <StatusBadge status={h.review_status} />
        </div>
      </div>

      {err && <ErrorBanner message={err} />}
      <ToastSuccess message={toast} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Linked Visual Evidence & Quality Telemetry" subtitle={ev ? `${ev.evidence_code} • ${ev.original_filename}` : 'Observation-only record'}>
          <div className={ev?.annotated_preview_url ? 'grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3' : 'mb-3'}>
            <div>
              {ev?.annotated_preview_url && <div className="text-[11px] font-semibold text-slate-600 mb-1">Original Immutable Photo</div>}
              <AuthImage evidenceId={ev?.id} mimeType={ev?.mime_type} alt={h.title} className="w-full h-64 object-contain bg-slate-100 rounded border" />
            </div>
            {ev?.annotated_preview_url && (
              <div>
                <div className="text-[11px] font-semibold text-blue-800 mb-1">AI Model Bounding-Box Preview</div>
                <AuthImage
                  evidenceId={ev.id}
                  filePathOverride={ev.annotated_preview_url}
                  mimeType="image/png"
                  alt={`${h.title} annotated`}
                  className="w-full h-64 object-contain bg-slate-100 rounded border border-blue-300"
                />
              </div>
            )}
          </div>
          <div className="text-xs space-y-1.5 text-slate-700">
            <div><strong>Model Used:</strong> {h.detection_model_name} (v{h.detection_model_version})</div>
            <div>
              <strong>Model Confidence:</strong>{' '}
              {h.model_confidence !== null && h.model_confidence !== undefined
                ? `${(h.model_confidence * 100).toFixed(1)}%`
                : 'Not applicable (honest observation fallback — no PPE weights installed)'}
            </div>
            <div><strong>Image Quality Grade:</strong> <StatusBadge status={String(h.image_quality?.quality_grade || 'unknown')} /></div>
            {Boolean(h.image_quality?.laplacian_variance) && (
              <div className="text-slate-500">
                Sharpness (Laplacian): {String(h.image_quality.laplacian_variance)} • Brightness: {String(h.image_quality.mean_brightness)}
              </div>
            )}
          </div>
        </Card>

        <div className="space-y-5">
          <Card title="AI Observation & Uncertainty Disclosure">
            <p className="text-sm text-slate-800">{h.observation_description}</p>
            <div className="mt-4 bg-amber-50 border border-amber-200 rounded-md p-3 text-xs text-amber-900 space-y-1">
              <div className="font-semibold flex items-center gap-1.5">
                <AlertCircle className="w-4 h-4" /> AI Limitations &amp; Uncertainty Factors
              </div>
              <ul className="list-disc pl-5 space-y-0.5">
                {limitations.map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
            </div>
            {histContext?.historical_summary && (
              <div className="mt-3 bg-indigo-50 border border-indigo-200 rounded-md p-3 text-xs text-indigo-900">
                <strong>Historical Repeat-Hazard Analysis ({String(histContext.recurrence_pattern || 'isolated').replace(/_/g, ' ')}):</strong>{' '}
                {histContext.historical_summary}
              </div>
            )}
          </Card>

          {h.risk_assessment && (
            <Card title="Deterministic Risk Assessment" subtitle="Calculated in Python (not LLM-generated)">
              <div className="flex items-center justify-between mb-2">
                <div className="text-2xl font-bold text-navy-900">
                  Score: {h.risk_assessment.final_score}
                </div>
                <StatusBadge status={h.risk_assessment.severity_level} />
              </div>
              <div className="grid grid-cols-4 gap-2 text-xs bg-slate-50 p-2.5 rounded border mb-2">
                <div>Likelihood: <strong>{h.risk_assessment.likelihood}/5</strong></div>
                <div>Consequence: <strong>{h.risk_assessment.consequence}/5</strong></div>
                <div>Exposure: <strong>{h.risk_assessment.exposure}x</strong></div>
                <div>Controls: <strong>{h.risk_assessment.existing_controls_factor}x</strong></div>
              </div>
              <p className="text-xs text-slate-700">{h.risk_assessment.explanation}</p>
              <p className="text-xs text-navy-800 font-medium mt-2">Recommended Response: {h.risk_assessment.recommended_response}</p>
            </Card>
          )}
        </div>
      </div>

      {hasPermission('hazard:review') && (
        <Card title="Human Safety Review Gate" subtitle="Confirming a potential concern promotes it to a Confirmed Safety Finding and triggers CorrectiveActionAgent.">
          <div className="space-y-3">
            <textarea
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              rows={2}
              placeholder="Enter reviewer notes or clarification request..."
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
            />
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => handleReview('confirmed')}>
                <CheckCircle2 className="w-4 h-4" /> Confirm Finding &amp; Propose Action
              </Button>
              <Button variant="secondary" onClick={() => handleReview('needs_clarification')}>
                <HelpCircle className="w-4 h-4" /> Request Clarification / Clearer Photo
              </Button>
              <Button variant="danger" onClick={() => handleReview('rejected')}>
                <XCircle className="w-4 h-4" /> Reject (False Concern)
              </Button>
            </div>
          </div>
        </Card>
      )}

      {actions.length > 0 && (
        <Card title="Linked Corrective Actions">
          <div className="space-y-2">
            {actions.map((a) => (
              <div key={a.id} className="p-3 rounded border border-slate-200 flex items-center justify-between">
                <div>
                  <div className="text-sm font-bold text-navy-900">{a.action_code} — {a.title}</div>
                  <div className="text-xs text-slate-500">Priority: {a.priority}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={a.status} />
                  <Link to={`/actions/${a.id}`} className="px-3 py-1.5 rounded bg-navy-800 text-white text-xs font-medium">
                    Manage Action
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
