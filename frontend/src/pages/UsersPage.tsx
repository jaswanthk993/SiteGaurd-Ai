import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Shield } from 'lucide-react';
import { apiRequest } from '@/services/api';
import { useAuth } from '@/context/AuthContext';
import type { UserSummary } from '@/types';
import { Button, Card, ErrorBanner, LoadingState, Modal, StatusBadge, ToastSuccess } from '@/components/ui/Primitives';

interface RoleInfo {
  id: string;
  name: string;
  description: string;
  permissions: string[];
}

export const UsersPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const qc = useQueryClient();
  const [openCreate, setOpenCreate] = useState(false);
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role_name: 'Site Inspector', job_title: '' });
  const [err, setErr] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const { data: users = [], isLoading, error, refetch } = useQuery({
    queryKey: ['users'],
    queryFn: () => apiRequest<UserSummary[]>('/users'),
  });

  const { data: roles = [] } = useQuery({
    queryKey: ['roles'],
    queryFn: () => apiRequest<RoleInfo[]>('/roles'),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await apiRequest('/users', { method: 'POST', body: JSON.stringify(form) });
      setOpenCreate(false);
      setForm({ email: '', full_name: '', password: '', role_name: 'Site Inspector', job_title: '' });
      setToast('User account created.');
      await qc.invalidateQueries({ queryKey: ['users'] });
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  const toggleActive = async (u: UserSummary) => {
    await apiRequest(`/users/${u.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !u.is_active }) });
    setToast(`Updated status for ${u.full_name}.`);
    await qc.invalidateQueries({ queryKey: ['users'] });
  };

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner message={(error as Error).message} onRetry={() => refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">User &amp; Role-Based Access Management</h1>
          <p className="text-xs text-slate-500">Enforces separation of duties: Supervisors cannot self-approve closures; Inspectors cannot manage RBAC.</p>
        </div>
        {hasPermission('user:write') && (
          <Button onClick={() => setOpenCreate(true)}>
            <Plus className="w-4 h-4" /> Create User
          </Button>
        )}
      </div>

      <ToastSuccess message={toast} />

      <Card title={`Registered Users (${users.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500 uppercase">
              <tr>
                <th className="py-2.5 pr-3">Name</th>
                <th className="py-2.5 pr-3">Email</th>
                <th className="py-2.5 pr-3">Role</th>
                <th className="py-2.5 pr-3">Title</th>
                <th className="py-2.5 pr-3">Status</th>
                <th className="py-2.5 text-right">Manage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-3 pr-3 font-semibold text-slate-900">{u.full_name}</td>
                  <td className="py-3 pr-3 text-slate-600">{u.email}</td>
                  <td className="py-3 pr-3 font-medium text-navy-800">{u.role}</td>
                  <td className="py-3 pr-3 text-slate-600">{u.job_title}</td>
                  <td className="py-3 pr-3"><StatusBadge status={u.is_active ? 'active' : 'inactive'} /></td>
                  <td className="py-3 text-right">
                    {hasPermission('role:manage') && (
                      <Button size="sm" variant="secondary" onClick={() => toggleActive(u)}>
                        {u.is_active ? 'Disable' : 'Enable'}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="RBAC Roles &amp; Permission Matrix">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {roles.map((r) => (
            <div key={r.id} className="p-3 rounded border border-slate-200">
              <div className="flex items-center gap-1.5 font-bold text-navy-900">
                <Shield className="w-4 h-4" /> {r.name}
              </div>
              <p className="text-slate-600 mt-1">{r.description}</p>
              <div className="flex flex-wrap gap-1 mt-2">
                {r.permissions.map((p) => (
                  <span key={p} className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]">
                    {p}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Modal open={openCreate} title="Create Platform User" onClose={() => setOpenCreate(false)}>
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          {err && <ErrorBanner message={err} />}
          <div>
            <label className="block font-semibold mb-1">Full Name *</label>
            <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full px-3 py-2 border rounded" />
          </div>
          <div>
            <label className="block font-semibold mb-1">Email *</label>
            <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 border rounded" />
          </div>
          <div>
            <label className="block font-semibold mb-1">Password (min 8 chars) *</label>
            <input required minLength={8} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full px-3 py-2 border rounded" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-semibold mb-1">Role *</label>
              <select value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })} className="w-full px-3 py-2 border rounded bg-white">
                {roles.map((r) => (
                  <option key={r.id} value={r.name}>{r.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Job Title</label>
              <input value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} className="w-full px-3 py-2 border rounded" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setOpenCreate(false)}>Cancel</Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
