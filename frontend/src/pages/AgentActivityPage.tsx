import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, ChevronDown, ChevronRight, RefreshCw, Wrench } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { AgentExecutionItem } from '@/types';
import { Button, Card, EmptyState, ErrorBanner, LoadingState, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

interface AgentMetrics {
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  execution_success_rate_pct: number;
  mean_duration_ms: number | null;
  total_retries: number;
  total_tool_invocations: number;
  tool_success_rate_pct: number;
  unauthorized_tool_blocks: number;
}

export const AgentActivityPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [agentFilter, setAgentFilter] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [toast, setToast] = useState<string | null>(null);

  const { data: metrics } = useQuery({
    queryKey: ['agent-metrics'],
    queryFn: () => apiRequest<AgentMetrics>('/agents/metrics'),
  });

  const { data: executions = [], isLoading, error, refetch } = useQuery({
    queryKey: ['agent-executions', agentFilter],
    queryFn: () => apiRequest<AgentExecutionItem[]>(`/agents/executions${agentFilter ? `?agent_name=${encodeURIComponent(agentFilter)}` : ''}`),
  });

  const handleRetry = async (id: string) => {
    await apiRequest(`/agents/executions/${id}/retry`, { method: 'POST' });
    setToast('Failed execution retried and recovered.');
    await qc.invalidateQueries({ queryKey: ['agent-executions'] });
  };

  const toggleExpand = (id: string) => setExpanded((prev) => ({ ...prev, [id]: !prev[id] }));

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Multi-Agent Orchestration &amp; Tool Observability</h1>
          <p className="text-xs text-slate-500">
            Inspect CoordinatorAgent handoffs, execution IDs, parent links, durations, structured I/O payloads, and permission-checked tool invocations.
          </p>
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

      {metrics && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Executions</div>
            <div className="text-xl font-bold text-navy-900 mt-1">{metrics.total_executions}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Success Rate</div>
            <div className="text-xl font-bold text-emerald-700 mt-1">{metrics.execution_success_rate_pct}%</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Mean Duration</div>
            <div className="text-xl font-bold text-slate-800 mt-1">{metrics.mean_duration_ms !== null ? `${metrics.mean_duration_ms}ms` : 'N/A'}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Tool Calls</div>
            <div className="text-xl font-bold text-blue-700 mt-1">{metrics.total_tool_invocations}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Tool Success</div>
            <div className="text-xl font-bold text-emerald-700 mt-1">{metrics.tool_success_rate_pct}%</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-slate-500">Blocked / Retries</div>
            <div className="text-xl font-bold text-amber-700 mt-1">{metrics.unauthorized_tool_blocks} / {metrics.total_retries}</div>
          </div>
        </div>
      )}

      {executions.length === 0 ? (
        <EmptyState title="No agent executions yet" description="Submit an inspection or review a hazard to observe live multi-agent orchestration." />
      ) : (
        <div className="space-y-3">
          {executions.map((ex) => {
            const isOpen = Boolean(expanded[ex.id]);
            return (
              <Card key={ex.id}>
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Activity className="w-4 h-4 text-navy-700" />
                    <span className="text-sm font-bold text-slate-900">{ex.agent_name}</span>
                    <span className="text-xs text-slate-500">• {ex.trigger_type}</span>
                    <StatusBadge status={ex.status} />
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500 flex-wrap">
                    <span className="font-mono">Exec: {ex.id.slice(0, 8)}</span>
                    {ex.parent_execution_id && <span className="font-mono">• Parent: {ex.parent_execution_id.slice(0, 8)}</span>}
                    <span>• Workflow: {ex.workflow_id.slice(0, 8)}</span>
                    <span>• Duration: {ex.duration_ms !== null && ex.duration_ms !== undefined ? `${ex.duration_ms}ms` : 'n/a'}</span>
                    <span>• Retries: {ex.retry_count}</span>
                    <button
                      onClick={() => toggleExpand(ex.id)}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium"
                    >
                      {isOpen ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                      <span>I/O Details</span>
                    </button>
                    {ex.status === 'failed' && hasPermission('agent:retry') && (
                      <Button size="sm" variant="secondary" onClick={() => handleRetry(ex.id)}>
                        <RefreshCw className="w-3 h-3" /> Retry
                      </Button>
                    )}
                  </div>
                </div>

                {ex.started_at && (
                  <div className="text-[11px] text-slate-400 mt-1">
                    Started: {new Date(ex.started_at).toLocaleString()}
                    {ex.completed_at ? ` • Completed: ${new Date(ex.completed_at).toLocaleString()}` : ''}
                  </div>
                )}

                {ex.error_message && (
                  <div className="mt-2 p-2 rounded bg-red-50 border border-red-200 text-xs text-red-800">{ex.error_message}</div>
                )}

                {isOpen && (
                  <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px] pt-2 border-t border-slate-100">
                    <div>
                      <div className="font-semibold text-slate-600 mb-1">Input Payload</div>
                      <pre className="bg-slate-50 border rounded p-2 overflow-x-auto">{JSON.stringify(ex.input_payload, null, 2)}</pre>
                    </div>
                    <div>
                      <div className="font-semibold text-slate-600 mb-1">Output Payload</div>
                      <pre className="bg-slate-50 border rounded p-2 overflow-x-auto">{JSON.stringify(ex.output_payload, null, 2)}</pre>
                    </div>
                  </div>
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
            );
          })}
        </div>
      )}
    </div>
  );
};
