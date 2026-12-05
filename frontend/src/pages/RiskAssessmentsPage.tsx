import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Info } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { HazardItem } from '@/types';
import { Button, Card, ErrorBanner, LoadingState, Modal, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const RiskAssessmentsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<HazardItem | null>(null);
  const [factors, setFactors] = useState({ likelihood: 4, consequence: 4, exposure: 1.5, existing_controls_factor: 1.0 });
  const [toast, setToast] = useState<string | null>(null);

  const { data: hazards = [], isLoading, error, refetch } = useQuery({
    queryKey: ['hazards'],
    queryFn: () => apiRequest<HazardItem[]>('/hazards'),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  const assessed = hazards.filter((h) => Boolean(h.risk_assessment));

  const saveReassess = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    await apiRequest(`/hazards/${editing.id}/reassess`, { method: 'POST', body: JSON.stringify(factors) });
    setToast(`Recalculated deterministic risk score for ${editing.hazard_code}.`);
    setEditing(null);
    await qc.invalidateQueries({ queryKey: ['hazards'] });
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Deterministic Risk Assessments</h1>
        <p className="text-xs text-slate-500">Transparent Python-calculated scoring: Score = Likelihood × Consequence × Exposure × Controls.</p>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900 flex items-center gap-2">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          <strong>Demonstration Matrix Notice:</strong> Default risk thresholds and SLA hours are configurable demonstration defaults for decision support, not an officially certified statutory safety standard.
        </span>
      </div>

      <ToastSuccess message={toast} />

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500 uppercase">
              <tr>
                <th className="py-2.5 pr-3">Hazard</th>
                <th className="py-2.5 pr-3">L × C</th>
                <th className="py-2.5 pr-3">Exposure</th>
                <th className="py-2.5 pr-3">Controls</th>
                <th className="py-2.5 pr-3">Final Score</th>
                <th className="py-2.5 pr-3">Severity</th>
                <th className="py-2.5 text-right">Adjust</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {assessed.map((h) => {
                const ra = h.risk_assessment!;
                return (
                  <tr key={h.id}>
                    <td className="py-3 pr-3">
                      <Link to={`/hazards/${h.id}`} className="font-semibold text-navy-900 hover:underline">
                        {h.hazard_code} — {h.title}
                      </Link>
                      <div className="text-slate-500">{h.site_name}</div>
                    </td>
                    <td className="py-3 pr-3">{ra.likelihood} × {ra.consequence} = {ra.raw_score}</td>
                    <td className="py-3 pr-3">{ra.exposure}x</td>
                    <td className="py-3 pr-3">{ra.existing_controls_factor}x</td>
                    <td className="py-3 pr-3 font-bold text-slate-900">{ra.final_score}</td>
                    <td className="py-3 pr-3"><StatusBadge status={ra.severity_level} /></td>
                    <td className="py-3 text-right">
                      {hasPermission('hazard:review') && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            setEditing(h);
                            setFactors({
                              likelihood: ra.likelihood,
                              consequence: ra.consequence,
                              exposure: ra.exposure,
                              existing_controls_factor: ra.existing_controls_factor,
                            });
                          }}
                        >
                          Recalculate
                        </Button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={Boolean(editing)} title={`Recalculate Risk — ${editing?.hazard_code}`} onClose={() => setEditing(null)}>
        <form onSubmit={saveReassess} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold mb-1">Likelihood (1–5)</label>
              <input type="number" min={1} max={5} value={factors.likelihood} onChange={(e) => setFactors({ ...factors, likelihood: Number(e.target.value) })} className="w-full px-3 py-2 border rounded" />
            </div>
            <div>
              <label className="block font-semibold mb-1">Consequence (1–5)</label>
              <input type="number" min={1} max={5} value={factors.consequence} onChange={(e) => setFactors({ ...factors, consequence: Number(e.target.value) })} className="w-full px-3 py-2 border rounded" />
            </div>
            <div>
              <label className="block font-semibold mb-1">Exposure (0.5–2.0)</label>
              <select value={factors.exposure} onChange={(e) => setFactors({ ...factors, exposure: Number(e.target.value) })} className="w-full px-3 py-2 border rounded">
                <option value={0.5}>0.5 (Infrequent)</option>
                <option value={1.0}>1.0 (Occasional)</option>
                <option value={1.5}>1.5 (Frequent)</option>
                <option value={2.0}>2.0 (Continuous)</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Controls Factor (0.5–1.0)</label>
              <select value={factors.existing_controls_factor} onChange={(e) => setFactors({ ...factors, existing_controls_factor: Number(e.target.value) })} className="w-full px-3 py-2 border rounded">
                <option value={0.5}>0.5 (Strong Engineering)</option>
                <option value={0.75}>0.75 (Partial Admin)</option>
                <option value={1.0}>1.0 (No Controls)</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button type="submit">Apply Deterministic Calculation</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
