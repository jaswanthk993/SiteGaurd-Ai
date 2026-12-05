import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, Search } from 'lucide-react';
import { apiRequest } from '@/services/api';
import type { HazardItem } from '@/types';
import { Card, DemoBadge, EmptyState, ErrorBanner, LoadingState, StatusBadge } from '@/components/ui/Primitives';

export const HazardsPage: React.FC = () => {
  const [search, setSearch] = useState('');
  const [reviewFilter, setReviewFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');

  const { data: hazards = [], isLoading, error, refetch } = useQuery({
    queryKey: ['hazards', search, reviewFilter, severityFilter],
    queryFn: () => {
      const p = new URLSearchParams();
      if (search) p.set('search', search);
      if (reviewFilter) p.set('review_status', reviewFilter);
      if (severityFilter) p.set('severity', severityFilter);
      return apiRequest<HazardItem[]>(`/hazards?${p.toString()}`);
    },
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Hazard Intelligence &amp; Human Review Queue</h1>
        <p className="text-xs text-slate-500">
          Distinguishes detected objects, potential safety concerns, and human-confirmed findings. Uncertainty is always disclosed.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search hazard code or description..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-300 rounded-md"
          />
        </div>
        <select value={reviewFilter} onChange={(e) => setReviewFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-md">
          <option value="">All Review States</option>
          <option value="pending_review">Pending Review</option>
          <option value="confirmed">Confirmed</option>
          <option value="needs_clarification">Needs Clarification</option>
          <option value="rejected">Rejected</option>
        </select>
        <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-md">
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="moderate">Moderate</option>
          <option value="low">Low</option>
        </select>
      </div>

      {hazards.length === 0 ? (
        <EmptyState title="No hazards match your filters" description="Submit an inspection with observations or evidence to run HazardIntelligenceAgent." />
      ) : (
        <div className="space-y-3">
          {hazards.map((h) => (
            <Card key={h.id}>
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <AlertTriangle className="w-4 h-4 text-amber-600" />
                    <Link to={`/hazards/${h.id}`} className="text-sm font-bold text-navy-900 hover:underline">
                      {h.hazard_code} — {h.title}
                    </Link>
                    <DemoBadge isDemo={h.is_synthetic_demo} />
                    {h.is_repeat_hazard && (
                      <span className="px-2 py-0.5 text-[11px] font-semibold rounded bg-purple-50 text-purple-800 border border-purple-200">
                        Repeat #{h.repeat_count}
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500">
                    {h.site_name} • {h.zone_name} • Category: <strong>{h.category.replace(/_/g, ' ')}</strong> • Model: {h.detection_model_name}
                  </div>
                  <p className="text-xs text-slate-700 line-clamp-2">{h.observation_description}</p>
                </div>

                <div className="flex items-center gap-2 shrink-0 flex-wrap">
                  <StatusBadge status={h.finding_stage} />
                  <StatusBadge status={h.review_status} />
                  {h.risk_assessment && <StatusBadge status={h.risk_assessment.severity_level} />}
                  <Link to={`/hazards/${h.id}`} className="px-3 py-1.5 rounded bg-navy-800 text-white text-xs font-medium hover:bg-navy-900">
                    Review / Inspect
                  </Link>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
