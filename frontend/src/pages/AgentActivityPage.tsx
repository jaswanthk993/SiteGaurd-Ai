import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, RefreshCw, Wrench } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { AgentExecutionItem } from '@/types';
import { Button, Card, EmptyState, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

export const AgentActivityPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [agentFilter, setAgentFilter] = useState('');
  const [toast, setToast] = useState<string | null>(null);

  const { data: executions = [], isLoading, error, refetch } = useQuery({
    queryKey: ['agent-executions', agentFilter],
    queryFn: () => apiRequest<AgentExecutionItem[]>(`/agents/executions${agentFilter ? `?agent_name=${encodeURIComponent(agentFilter)}` : ''}`),
  });

  const handleRetry = async (id: string) => {
    await apiRequest(`/agents/executions/${id}/retry`, { method: 'POST' });
    setToast('Failed execution retried and recovered.');
    await qc.invalidateQueries({ queryKey: ['agent-executions'] });
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Multi-Agent Orchestration &amp; Tool Observability</h1>
          <p className="text-xs text-slate-500">Inspect CoordinatorAgent transitions, specialized agent I/O contracts, and permission-controlled tool invocations.</p>
        </div>
        <select value={agentFilter} onChange={(e) => setAgentFilter(e.target.value)} className="px-3 py-2 text-sm bg-white border border-slate-300 rounded-md">
          <option value="">All Agents</option>
          <option value="CoordinatorAgent">CoordinatorAgent</option>
          <option value="InspectionAgent">InspectionAgent</option>
          <option value="HazardIntelligenceAgent">HazardIntelligenceAgent</option>
          <option value="RiskAssessmentAgent">RiskAssessmentAgent</option>
          <option value="CorrectiveActionAgent">CorrectiveActionAgent</option>
          <option value="VerificationAgent">VerificationAgent</option>
        </select>
      </div>

      <ToastSuccess message={toast} />

      {executions.length === 0 ? (
        <EmptyState title="No agent executions yet" description="Submit an inspection or review a hazard to observe live multi-agent orchestration." />
      ) : (
        <div className="space-y-3">
          {executions.map((ex) => (
            <Card key={ex.id}>
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <Activity className="w-4 h-4 text-navy-700" />
                  <span className="text-sm font-bold text-slate-900">{ex.agent_name}</span>
                  <span className="text-xs text-slate-500">• {ex.trigger_type}</span>
                  <StatusBadge status={ex.status} />
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <span>Workflow: {ex.workflow_id.slice(0, 8)}</span>
                  <span>• Retries: {ex.retry_count}</span>
                  {ex.status === 'failed' && hasPermission('agent:retry') && (
                    <Button size="sm" variant="secondary" onClick={() => handleRetry(ex.id)}>
                      <RefreshCw className="w-3 h-3" /> Retry
                    </Button>
                  )}
                </div>
              </div>

              {ex.error_message && (
                <div className="mt-2 p-2 rounded bg-red-50 border border-red-200 text-xs text-red-800">{ex.error_message}</div>
              )}

              {ex.tool_invocations.length > 0 && (
                <div className="mt-3 pt-3 border-t border-slate-100 space-y-1.5">
                  <div className="text-[11px] font-semibold text-slate-500 uppercase flex items-center gap-1">
                    <Wrench className="w-3 h-3" /> Controlled Tool Invocations ({ex.tool_invocations.length})
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {ex.tool_invocations.map((t) => (
                      <div key={t.id} className="p-2 rounded bg-slate-50 border border-slate-200 text-xs flex items-center justify-between">
                        <span className="font-mono text-slate-800">{t.tool_name}</span>
                        <div className="flex items-center gap-2">
                          <span className="text-slate-500">{t.duration_ms}ms</span>
                          <StatusBadge status={t.status} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
