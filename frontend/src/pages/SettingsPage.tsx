import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Cpu, Globe, Plus, Settings2 } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import { useI18n } from '@/context/I18nContext';
import type { SiteSummary } from '@/types';
import { Button, Card, ErrorBanner, LoadingState, Modal, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

interface RuleConfig {
  id: string;
  site_id: string | null;
  name: string;
  version: string;
  is_active: boolean;
  disclaimer_text: string;
  risk_matrix_json: Record<string, unknown>;
  inspection_categories_json: string[];
}

export const SettingsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const { lang, setLang } = useI18n();
  const qc = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState('');
  const [siteId, setSiteId] = useState('');
  const [highMax, setHighMax] = useState(19.99);
  const [toast, setToast] = useState<string | null>(null);

  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: () => apiRequest<{ status: string; database: string; vision: Record<string, unknown> }>('/health'),
  });

  const { data: rules = [], isLoading, error, refetch } = useQuery({
    queryKey: ['safety-rules'],
    queryFn: () => apiRequest<RuleConfig[]>('/rules'),
  });

  const { data: sites = [] } = useQuery({ queryKey: ['sites'], queryFn: () => apiRequest<SiteSummary[]>('/sites') });

  const createRule = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/rules', {
      method: 'POST',
      body: JSON.stringify({
        site_id: siteId || null,
        name,
        version: '1.0.0',
        risk_matrix_json: {
          formula: 'final_score = round(likelihood * consequence * exposure * existing_controls_factor, 2)',
          severity_thresholds: {
            low: { max: 5.0, sla_hours: 168 },
            moderate: { max: 11.99, sla_hours: 72 },
            high: { max: Number(highMax), sla_hours: 24 },
            critical: { min: Number(highMax) + 0.01, sla_hours: 4 },
          },
        },
        inspection_categories_json: ['PPE Compliance', 'Working at Height', 'Scaffolding', 'Electrical Safety', 'Housekeeping'],
      }),
    });
    setModalOpen(false);
    setName('');
    setToast('Safety rule configuration saved.');
    await qc.invalidateQueries({ queryKey: ['safety-rules'] });
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Safety Rules, CV Pipeline &amp; Language Settings</h1>
          <p className="text-xs text-slate-500">Configure deterministic risk matrices, inspect active Computer Vision adapter status, and set interface language.</p>
        </div>
        {hasPermission('rule:write') && (
          <Button onClick={() => setModalOpen(true)}>
            <Plus className="w-4 h-4" /> New Rule Configuration
          </Button>
        )}
      </div>

      <ToastSuccess message={toast} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Computer Vision Adapter Status" subtitle="Local-only OpenCV + optional ONNX weights (no runtime downloads)">
          <div className="flex items-start gap-3 text-xs">
            <Cpu className="w-5 h-5 text-navy-700 shrink-0 mt-0.5" />
            <div className="space-y-1.5">
              <div><strong>Mode:</strong> <StatusBadge status={String(health?.vision?.mode || 'checking')} /></div>
              <div><strong>Model:</strong> {String(health?.vision?.model_name || '')} (v{String(health?.vision?.model_version || '')})</div>
              <div><strong>License:</strong> {String(health?.vision?.license || '')}</div>
              <div><strong>Weights Installed:</strong> {health?.vision?.weights_installed ? 'Yes' : 'No (Honest Fallback Active)'}</div>
              {Boolean(health?.vision?.note) && (
                <p className="text-slate-600 bg-slate-50 p-2 rounded border">{String(health?.vision?.note)}</p>
              )}
            </div>
          </div>
        </Card>

        <Card title="Interface Language &amp; Accessibility" subtitle="Multilingual support for frontline workers and safety officers">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <Globe className="w-5 h-5 text-navy-700" />
              <div>
                <div className="font-semibold text-slate-900">Active Interface Language</div>
                <div className="text-slate-500">Supports LTR English and RTL Arabic</div>
              </div>
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant={lang === 'en' ? 'primary' : 'secondary'} onClick={() => setLang('en')}>English (EN)</Button>
              <Button size="sm" variant={lang === 'ar' ? 'primary' : 'secondary'} onClick={() => setLang('ar')}>العربية (AR)</Button>
            </div>
          </div>
        </Card>
      </div>

      <Card title={`Active Safety Rule Configurations (${rules.length})`}>
        <div className="space-y-3">
          {rules.map((r) => (
            <div key={r.id} className="p-3.5 rounded border border-slate-200 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-bold text-slate-900">
                  <Settings2 className="w-4 h-4 text-navy-700" />
                  <span>{r.name} (v{r.version})</span>
                </div>
                <StatusBadge status={r.is_active ? 'active' : 'inactive'} />
              </div>
              <p className="text-slate-600">{r.disclaimer_text}</p>
              <div className="text-slate-500">Categories: {r.inspection_categories_json.join(', ')}</div>
            </div>
          ))}
        </div>
      </Card>

      <Modal open={modalOpen} title="Create Safety Rule Configuration" onClose={() => setModalOpen(false)}>
        <form onSubmit={createRule} className="space-y-3 text-xs">
          <div>
            <label className="block font-semibold mb-1">Configuration Name *</label>
            <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full px-3 py-2 border rounded" placeholder="Dubai Tower High-Rise PPE Matrix" />
          </div>
          <div>
            <label className="block font-semibold mb-1">Scope (Global or Site-Specific)</label>
            <select value={siteId} onChange={(e) => setSiteId(e.target.value)} className="w-full px-3 py-2 border rounded bg-white">
              <option value="">Global Default</option>
              {sites.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-semibold mb-1">High Severity Max Score Threshold</label>
            <input type="number" step="0.5" value={highMax} onChange={(e) => setHighMax(Number(e.target.value))} className="w-full px-3 py-2 border rounded" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit">Save Rule Configuration</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
