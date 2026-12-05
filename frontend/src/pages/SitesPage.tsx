import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, MapPin, Plus, Search } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { SiteSummary } from '@/types';
import { Button, Card, DemoBadge, EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge } from '@/components/ui/Primitives';

export const SitesPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [openCreate, setOpenCreate] = useState(false);
  const [form, setForm] = useState({ name: '', code: '', location: '', country: 'United Arab Emirates', description: '' });
  const [submitErr, setSubmitErr] = useState<string | null>(null);

  const { data: sites = [], isLoading, error, refetch } = useQuery({
    queryKey: ['sites', search],
    queryFn: () => apiRequest<SiteSummary[]>(`/sites${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitErr(null);
    try {
      await apiRequest('/sites', { method: 'POST', body: JSON.stringify(form) });
      setOpenCreate(false);
      setForm({ name: '', code: '', location: '', country: 'United Arab Emirates', description: '' });
      await qc.invalidateQueries({ queryKey: ['sites'] });
    } catch (err) {
      setSubmitErr((err as Error).message);
    }
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Construction Sites</h1>
          <p className="text-xs text-slate-500">Manage project sites, zones, contractors, and site-specific safety rules.</p>
        </div>
        {hasPermission('site:write') && (
          <Button onClick={() => setOpenCreate(true)}>
            <Plus className="w-4 h-4" /> Create Construction Site
          </Button>
        )}
      </div>

      <div className="relative max-w-sm">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        <input
          type="text"
          placeholder="Search sites by name, code, or location..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-navy-700"
        />
      </div>

      {sites.length === 0 ? (
        <EmptyState title="No construction sites found" description="Create your first construction site to start managing inspections and safety controls." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sites.map((site) => (
            <Card key={site.id}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Building2 className="w-4 h-4 text-navy-700" />
                    <Link to={`/sites/${site.id}`} className="text-base font-bold text-navy-900 hover:underline">
                      {site.name}
                    </Link>
                    <DemoBadge isDemo={site.is_synthetic_demo} />
                  </div>
                  <div className="text-xs text-slate-500 flex items-center gap-1 mt-1">
                    <MapPin className="w-3.5 h-3.5" /> {site.location}, {site.country} • Code: <strong>{site.code}</strong>
                  </div>
                </div>
                <StatusBadge status={site.status} />
              </div>

              <p className="text-xs text-slate-600 mt-3 line-clamp-2">{site.description || 'No description provided.'}</p>

              <div className="grid grid-cols-4 gap-2 mt-4 pt-3 border-t border-slate-100 text-xs">
                <div><span className="text-slate-500 block">Zones</span><strong>{site.zones_count}</strong></div>
                <div><span className="text-slate-500 block">Inspections</span><strong>{site.inspections_count}</strong></div>
                <div><span className="text-slate-500 block">Unresolved</span><strong className="text-amber-700">{site.unresolved_hazards_count}</strong></div>
                <div><span className="text-slate-500 block">Open Actions</span><strong className="text-blue-700">{site.open_actions_count}</strong></div>
              </div>

              <div className="mt-4 flex justify-end">
                <Link to={`/sites/${site.id}`} className="text-xs font-semibold text-navy-800 hover:underline">
                  Open Site Operations →
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={openCreate} title="Create Construction Site" onClose={() => setOpenCreate(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          {submitErr && <ErrorBanner message={submitErr} />}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Site Name *</label>
            <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" placeholder="e.g. Creek Harbour Tower" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Site Code *</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" placeholder="CHT-03" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Country *</label>
              <input required value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Location *</label>
            <input required value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" placeholder="Dubai, United Arab Emirates" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={3} className="w-full px-3 py-2 text-sm border rounded-md" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenCreate(false)}>Cancel</Button>
            <Button type="submit">Create Site</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
