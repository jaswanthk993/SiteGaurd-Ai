import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Send } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import { AuthImage, Button, Card, DemoBadge, ErrorBanner, LoadingState, StatusBadge } from '@/components/ui/Primitives';

interface InspectionDetailResponse {
  inspection: {
    id: string;
    reference_code: string;
    inspection_type: string;
    status: string;
    inspected_at: string;
    summary_notes: string;
    worker_friendly_mode: boolean;
    is_synthetic_demo: boolean;
  };
  site: { id: string; name: string; code: string } | null;
  zone: { id: string; name: string } | null;
  inspector_name: string;
  observations: Array<{ id: string; category: string; observation_text: string; extracted_from_document: boolean; created_at: string }>;
  evidence_files: Array<{ id: string; evidence_code: string; original_filename: string; mime_type: string; sha256_hash: string }>;
  hazards: Array<{ id: string; hazard_code: string; title: string; finding_stage: string; review_status: string; risk_score: number | null; severity_level: string | null }>;
}

export const InspectionDetailPage: React.FC = () => {
  const { inspectionId } = useParams<{ inspectionId: string }>();
  const { hasPermission } = useAuth();
  const qc = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['inspection-detail', inspectionId],
    queryFn: () => apiRequest<InspectionDetailResponse>(`/inspections/${inspectionId}`),
    enabled: Boolean(inspectionId),
  });

  if (isLoading) return <LoadingState />;
  if (error || !data) return <ErrorBanner message={(error as Error)?.message || 'Inspection not found'} onRetry={() => refetch()} />;

  const { inspection: insp, site, zone, inspector_name, observations, evidence_files, hazards } = data;

  const submitNow = async () => {
    await apiRequest(`/inspections/${insp.id}/submit`, { method: 'POST' });
    await qc.invalidateQueries({ queryKey: ['inspection-detail', inspectionId] });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">{insp.reference_code} — {insp.inspection_type}</h1>
            <DemoBadge isDemo={insp.is_synthetic_demo} />
            <StatusBadge status={insp.status} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            {site?.name || 'Site'} • {zone?.name || 'General'} • Inspector: {inspector_name}
          </p>
        </div>
        {insp.status === 'draft' && hasPermission('inspection:submit') && (
          <Button size="sm" onClick={submitNow}><Send className="w-3.5 h-3.5" /> Submit for AI Analysis</Button>
        )}
      </div>

      <Card title="Summary &amp; Observations">
        <p className="text-sm text-slate-800">{insp.summary_notes || 'No summary notes recorded.'}</p>
        {observations.length > 0 && (
          <div className="mt-3 space-y-2 border-t pt-3">
            {observations.map((o) => (
              <div key={o.id} className="text-xs bg-slate-50 p-2.5 rounded border">
                <span className="font-semibold">{o.category}</span>
                {o.extracted_from_document && <span className="ml-2 text-blue-700 font-medium">[Extracted from Document]</span>}
                <div className="text-slate-700 mt-0.5">{o.observation_text}</div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title={`Evidence Files (${evidence_files.length})`}>
          <div className="space-y-3">
            {evidence_files.map((e) => (
              <div key={e.id} className="p-2.5 border rounded space-y-2 text-xs">
                <AuthImage evidenceId={e.id} mimeType={e.mime_type} alt={e.original_filename} className="w-full h-40 object-contain bg-slate-100 rounded" />
                <div className="font-semibold">{e.evidence_code} — {e.original_filename}</div>
              </div>
            ))}
          </div>
        </Card>

        <Card title={`Identified Potential & Confirmed Hazards (${hazards.length})`}>
          <div className="space-y-2">
            {hazards.map((h) => (
              <Link key={h.id} to={`/hazards/${h.id}`} className="block p-3 rounded border hover:bg-slate-50 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-navy-900">{h.hazard_code} — {h.title}</span>
                  <StatusBadge status={h.review_status} />
                </div>
                <div className="flex items-center gap-2 mt-1">
                  <StatusBadge status={h.finding_stage} />
                  {h.severity_level && <StatusBadge status={h.severity_level} />}
                  {h.risk_score !== null && <span className="text-slate-600">Risk Score: <strong>{h.risk_score}</strong></span>}
                </div>
              </Link>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
