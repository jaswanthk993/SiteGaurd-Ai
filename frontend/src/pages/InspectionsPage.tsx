import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, Send } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { InspectionItem } from '@/types';
import { Button, Card, DemoBadge, EmptyState, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const InspectionsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [toast, setToast] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['inspections', search, statusFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search) params.set('search', search);
      if (statusFilter) params.set('status_filter', statusFilter);
      return apiRequest<{ total: number; items: InspectionItem[] }>(`/inspections?${params.toString()}`);
    },
  });

  const handleSubmitDraft = async (id: string) => {
    await apiRequest(`/inspections/${id}/submit`, { method: 'POST' });
    setToast('Inspection submitted and analyzed by multi-agent pipeline.');
    await qc.invalidateQueries({ queryKey: ['inspections'] });
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  const items = data?.items || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Inspection Management</h1>
          <p className="text-xs text-slate-500">Create site inspections, upload photographs/documents, and trigger CoordinatorAgent analysis.</p>
        </div>
        {hasPermission('inspection:write') && (
          <Link to="/inspections/new" className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-md bg-navy-800 hover:bg-navy-900 text-white text-xs font-medium">
            <Plus className="w-4 h-4" /> New Inspection
          </Link>
        )}
      </div>

      <ToastSuccess message={toast} />

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-sm">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search reference code or notes..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-300 rounded-md"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-md"
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="submitted">Submitted</option>
          <option value="analyzed">Analyzed</option>
        </select>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No inspections recorded" description="Start a new inspection to upload evidence and evaluate potential hazards." />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 uppercase">
                <tr>
                  <th className="py-2.5 pr-3">Reference</th>
                  <th className="py-2.5 pr-3">Site / Zone</th>
                  <th className="py-2.5 pr-3">Type</th>
                  <th className="py-2.5 pr-3">Inspector</th>
                  <th className="py-2.5 pr-3">Evidence / Hazards</th>
                  <th className="py-2.5 pr-3">Status</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((insp) => (
                  <tr key={insp.id} className="hover:bg-slate-50/70">
                    <td className="py-3 pr-3 font-semibold text-navy-900">
                      <div className="flex items-center gap-1.5">
                        <Link to={`/inspections/${insp.id}`} className="hover:underline">{insp.reference_code}</Link>
                        <DemoBadge isDemo={insp.is_synthetic_demo} />
                      </div>
                    </td>
                    <td className="py-3 pr-3">
                      <div className="font-medium text-slate-800">{insp.site_name}</div>
                      <div className="text-slate-500">{insp.zone_name}</div>
                    </td>
                    <td className="py-3 pr-3 text-slate-700">{insp.inspection_type}</td>
                    <td className="py-3 pr-3 text-slate-600">{insp.inspector_name}</td>
                    <td className="py-3 pr-3 text-slate-700">
                      {insp.evidence_count} files • <strong>{insp.hazard_count}</strong> hazards
                    </td>
                    <td className="py-3 pr-3"><StatusBadge status={insp.status} /></td>
                    <td className="py-3 text-right space-x-2">
                      {insp.status === 'draft' && hasPermission('inspection:submit') && (
                        <Button size="sm" onClick={() => handleSubmitDraft(insp.id)}>
                          <Send className="w-3 h-3" /> Submit
                        </Button>
                      )}
                      <Link to={`/hazards?siteId=${insp.site_id}`} className="text-navy-700 font-medium hover:underline">
                        View Findings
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
