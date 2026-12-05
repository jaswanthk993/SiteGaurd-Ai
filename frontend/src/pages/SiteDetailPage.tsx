import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import { Button, Card, DemoBadge, ErrorBanner, LoadingState, Modal, StatusBadge } from '@/components/ui/Primitives';

interface SiteDetailResponse {
  site: { id: string; name: string; code: string; location: string; country: string; description: string; status: string; is_synthetic_demo: boolean };
  zones: Array<{ id: string; name: string; level_or_area: string; ppe_required: string; risk_profile: string }>;
  contractors: Array<{ id: string; company_name: string; trade_specialty: string; contact_name: string; contact_phone: string }>;
  inspections: Array<{ id: string; reference_code: string; inspection_type: string; status: string; inspected_at: string }>;
  hazards: Array<{ id: string; hazard_code: string; title: string; category: string; review_status: string }>;
  corrective_actions: Array<{ id: string; action_code: string; title: string; priority: string; status: string; due_date: string }>;
}

export const SiteDetailPage: React.FC = () => {
  const { siteId } = useParams<{ siteId: string }>();
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [zoneModal, setZoneModal] = useState(false);
  const [contractorModal, setContractorModal] = useState(false);
  const [zoneForm, setZoneForm] = useState({ name: '', level_or_area: '', ppe_required: 'Hard hat, Safety vest, Safety footwear', risk_profile: 'moderate' });
  const [contForm, setContForm] = useState({ company_name: '', trade_specialty: 'Civil Works', contact_name: '', contact_phone: '' });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['site-detail', siteId],
    queryFn: () => apiRequest<SiteDetailResponse>(`/sites/${siteId}`),
    enabled: Boolean(siteId),
  });

  if (isLoading) return <LoadingState />;
  if (error || !data) return <ErrorBanner message={(error as Error)?.message || 'Site not found'} onRetry={() => refetch()} />;

  const addZone = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest(`/sites/${siteId}/zones`, { method: 'POST', body: JSON.stringify(zoneForm) });
    setZoneModal(false);
    setZoneForm({ name: '', level_or_area: '', ppe_required: 'Hard hat, Safety vest, Safety footwear', risk_profile: 'moderate' });
    await qc.invalidateQueries({ queryKey: ['site-detail', siteId] });
  };

  const addContractor = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest(`/sites/${siteId}/contractors`, { method: 'POST', body: JSON.stringify(contForm) });
    setContractorModal(false);
    setContForm({ company_name: '', trade_specialty: 'Civil Works', contact_name: '', contact_phone: '' });
    await qc.invalidateQueries({ queryKey: ['site-detail', siteId] });
  };

  const { site } = data;
  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">{site.name}</h1>
            <DemoBadge isDemo={site.is_synthetic_demo} />
            <StatusBadge status={site.status} />
          </div>
          <p className="text-xs text-slate-500 mt-0.5">{site.location}, {site.country} • Code: {site.code}</p>
        </div>
        <div className="flex gap-2">
          {hasPermission('inspection:write') && (
            <Link to={`/inspections/new?siteId=${site.id}`} className="px-3 py-2 rounded-md bg-navy-800 text-white text-xs font-medium">
              Start Inspection Here
            </Link>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card
          title={`Construction Zones (${data.zones.length})`}
          action={
            hasPermission('site:write') && (
              <Button size="sm" variant="secondary" onClick={() => setZoneModal(true)}>
                <Plus className="w-3.5 h-3.5" /> Add Zone
              </Button>
            )
          }
        >
          <div className="space-y-2.5">
            {data.zones.length === 0 ? (
              <p className="text-xs text-slate-500">No zones registered yet.</p>
            ) : (
              data.zones.map((z) => (
                <div key={z.id} className="p-3 rounded border border-slate-200 text-xs">
                  <div className="flex items-center justify-between font-semibold text-slate-900">
                    <span>{z.name} ({z.level_or_area || 'General'})</span>
                    <StatusBadge status={z.risk_profile} />
                  </div>
                  <div className="text-slate-600 mt-1">Mandatory PPE: {z.ppe_required}</div>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card
          title={`Contractors (${data.contractors.length})`}
          action={
            hasPermission('site:write') && (
              <Button size="sm" variant="secondary" onClick={() => setContractorModal(true)}>
                <Plus className="w-3.5 h-3.5" /> Add Contractor
              </Button>
            )
          }
        >
          <div className="space-y-2.5">
            {data.contractors.length === 0 ? (
              <p className="text-xs text-slate-500">No contractors associated yet.</p>
            ) : (
              data.contractors.map((c) => (
                <div key={c.id} className="p-3 rounded border border-slate-200 text-xs">
                  <div className="font-semibold text-slate-900">{c.company_name}</div>
                  <div className="text-slate-600 mt-0.5">{c.trade_specialty} • Contact: {c.contact_name || 'N/A'} {c.contact_phone}</div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card title={`Recent Inspections (${data.inspections.length})`}>
          <div className="space-y-2">
            {data.inspections.map((i) => (
              <div key={i.id} className="p-2.5 rounded border border-slate-100 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold text-slate-900">{i.reference_code}</div>
                  <div className="text-slate-500">{i.inspection_type}</div>
                </div>
                <StatusBadge status={i.status} />
              </div>
            ))}
          </div>
        </Card>

        <Card title={`Hazards (${data.hazards.length})`}>
          <div className="space-y-2">
            {data.hazards.map((h) => (
              <Link key={h.id} to={`/hazards/${h.id}`} className="block p-2.5 rounded border border-slate-100 hover:bg-slate-50 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-navy-800">{h.hazard_code}</span>
                  <StatusBadge status={h.review_status} />
                </div>
                <div className="text-slate-700 mt-1 truncate">{h.title}</div>
              </Link>
            ))}
          </div>
        </Card>

        <Card title={`Corrective Actions (${data.corrective_actions.length})`}>
          <div className="space-y-2">
            {data.corrective_actions.map((a) => (
              <Link key={a.id} to={`/actions/${a.id}`} className="block p-2.5 rounded border border-slate-100 hover:bg-slate-50 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-navy-800">{a.action_code}</span>
                  <StatusBadge status={a.status} />
                </div>
                <div className="text-slate-700 mt-1 truncate">{a.title}</div>
              </Link>
            ))}
          </div>
        </Card>
      </div>

      <Modal open={zoneModal} title="Add Construction Zone" onClose={() => setZoneModal(false)}>
        <form onSubmit={addZone} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Zone Name *</label>
            <input required value={zoneForm.name} onChange={(e) => setZoneForm({ ...zoneForm, name: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" placeholder="Zone C, Roof Slab" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Level / Area</label>
            <input value={zoneForm.level_or_area} onChange={(e) => setZoneForm({ ...zoneForm, level_or_area: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Required PPE</label>
            <input value={zoneForm.ppe_required} onChange={(e) => setZoneForm({ ...zoneForm, ppe_required: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Risk Profile</label>
            <select value={zoneForm.risk_profile} onChange={(e) => setZoneForm({ ...zoneForm, risk_profile: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md">
              <option value="low">Low</option>
              <option value="moderate">Moderate</option>
              <option value="high">High</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setZoneModal(false)}>Cancel</Button>
            <Button type="submit">Add Zone</Button>
          </div>
        </form>
      </Modal>

      <Modal open={contractorModal} title="Associate Contractor" onClose={() => setContractorModal(false)}>
        <form onSubmit={addContractor} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Company Name *</label>
            <input required value={contForm.company_name} onChange={(e) => setContForm({ ...contForm, company_name: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Trade Specialty</label>
            <input value={contForm.trade_specialty} onChange={(e) => setContForm({ ...contForm, trade_specialty: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Contact Name</label>
              <input value={contForm.contact_name} onChange={(e) => setContForm({ ...contForm, contact_name: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Contact Phone</label>
              <input value={contForm.contact_phone} onChange={(e) => setContForm({ ...contForm, contact_phone: e.target.value })} className="w-full px-3 py-2 text-sm border rounded-md" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setContractorModal(false)}>Cancel</Button>
            <Button type="submit">Save Contractor</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
