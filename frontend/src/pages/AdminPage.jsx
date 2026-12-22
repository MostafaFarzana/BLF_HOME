import React, { useCallback, useEffect, useState } from 'react';
import {
  ShieldCheck,
  Users,
  Layers,
  Activity,
  BarChart3,
  Plus,
  Loader2,
  Search,
  Lock,
  CheckCircle2,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import api, { extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Modal from '../components/Modal';
import { formatDateTime } from '../utils/formatters';

export default function AdminPage() {
  const { isAdmin, user: currentUser } = useAuth();
  const { showToast } = useToast();
  const [tab, setTab] = useState('overview');
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [categories, setCategories] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [userSearch, setUserSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const [catModalOpen, setCatModalOpen] = useState(false);
  const [catForm, setCatForm] = useState({
    name: '',
    description: '',
    icon: 'Cpu',
    default_power_watts: '15.00',
    supported_device_type: 'OTHER',
  });
  const [savingCat, setSavingCat] = useState(false);

  const loadAll = useCallback(async () => {
    if (!isAdmin) return;
    try {
      const [stRes, uRes, cRes, aRes] = await Promise.all([
        api.get('/admin/statistics/'),
        api.get(`/admin/users/?search=${encodeURIComponent(userSearch)}`),
        api.get('/admin/categories/?page_size=100'),
        api.get('/admin/activity/?page_size=50'),
      ]);
      setStats(stRes.data);
      setUsers(uRes.data.results || []);
      setCategories(cRes.data.results || []);
      setAuditLogs(aRes.data.results || []);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [isAdmin, userSearch, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (!isAdmin) {
    return (
      <div className="surface-card mx-auto mt-12 max-w-md py-12 text-center">
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-error/15 text-error">
          <Lock className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-text">Permission Denied</h2>
        <p className="mt-1 text-xs text-muted">
          The Administration Console is strictly restricted to accounts with the ADMIN role.
        </p>
      </div>
    );
  }

  const toggleUserActive = async (target) => {
    try {
      await api.patch(`/admin/users/${target.id}/`, { is_active: !target.is_active });
      showToast(
        `User '${target.username}' ${target.is_active ? 'deactivated' : 'activated'}.`,
        'success'
      );
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const toggleUserRole = async (target) => {
    const nextRole = target.role === 'ADMIN' ? 'USER' : 'ADMIN';
    try {
      await api.patch(`/admin/users/${target.id}/`, { role: nextRole });
      showToast(`Updated role for '${target.username}' to ${nextRole}.`, 'success');
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    setSavingCat(true);
    try {
      await api.post('/admin/categories/', catForm);
      showToast('Category created.', 'success');
      setCatModalOpen(false);
      setCatForm({ name: '', description: '', icon: 'Cpu', default_power_watts: '15.00', supported_device_type: 'OTHER' });
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSavingCat(false);
    }
  };

  const toggleCategoryActive = async (cat) => {
    try {
      await api.patch(`/admin/categories/${cat.id}/`, { is_active: !cat.is_active });
      showToast(`Category '${cat.name}' ${cat.is_active ? 'disabled' : 'enabled'}.`, 'success');
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-text">
            <ShieldCheck className="h-6 w-6 text-primary" /> Admin Console
          </h1>
          <p className="mt-0.5 text-sm text-muted">
            Platform health, user access control, device categories, and global audit monitor
          </p>
        </div>
        {tab === 'categories' && (
          <button onClick={() => setCatModalOpen(true)} className="btn-primary text-xs py-2">
            <Plus className="h-4 w-4" /> Add Category
          </button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-border">
        {[
          { id: 'overview', label: 'Platform Overview', icon: BarChart3 },
          { id: 'users', label: 'User Management', icon: Users },
          { id: 'categories', label: 'Device Categories', icon: Layers },
          { id: 'audit', label: 'Platform Audit Logs', icon: Activity },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${
              tab === id ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-text'
            }`}
          >
            <Icon className="h-4 w-4" /> {label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading admin metrics...
        </div>
      ) : tab === 'overview' ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="surface-card">
              <p className="text-xs text-muted">Total Users</p>
              <p className="mt-1.5 text-3xl font-bold text-text">{stats?.users?.total ?? 0}</p>
              <p className="mt-1 text-xs text-muted">
                {stats?.users?.active ?? 0} active · {stats?.users?.admins ?? 0} admin(s)
              </p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">Platform Devices</p>
              <p className="mt-1.5 text-3xl font-bold text-primary">{stats?.devices?.total ?? 0}</p>
              <p className="mt-1 text-xs text-muted">
                {stats?.devices?.offline_rate_percent ?? 0}% offline rate
              </p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">Schedule Reliability</p>
              <p className="mt-1.5 text-3xl font-bold text-text">
                {stats?.schedules?.success_rate_percent ?? 100}%
              </p>
              <p className="mt-1 text-xs text-muted">
                {stats?.schedules?.executions_total ?? 0} total runs
              </p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">System Health</p>
              <p className="mt-1.5 flex items-center gap-2 text-lg font-bold text-success">
                <CheckCircle2 className="h-5 w-5" />
                {stats?.system_health?.status || 'HEALTHY'}
              </p>
              <p className="mt-1 text-xs text-muted">
                DB connected · API v{stats?.system_health?.api_version}
              </p>
            </div>
          </div>

          <div className="surface-card">
            <h2 className="mb-4 text-base font-semibold text-text">7-Day Platform Activity Trend</h2>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats?.activity_trend || []} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--color-border))" vertical={false} />
                  <XAxis dataKey="date" tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'rgb(var(--color-card))',
                      border: '1px solid rgb(var(--color-border))',
                      borderRadius: '8px',
                      color: 'rgb(var(--color-text))',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="success" fill="#8BC7B1" radius={[4, 4, 0, 0]} name="Success" />
                  <Bar dataKey="failed" fill="#E47C7C" radius={[4, 4, 0, 0]} name="Failed" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      ) : tab === 'users' ? (
        <div className="space-y-4">
          <div className="relative max-w-sm">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="text"
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
              placeholder="Search users by name or email..."
              className="input-field pl-9"
            />
          </div>
          <div className="surface-card overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-bg/60 text-muted">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Rooms / Devices</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {users.map((u) => {
                  const isSelf = u.id === currentUser?.id;
                  return (
                    <tr key={u.id}>
                      <td className="px-4 py-3">
                        <p className="font-medium text-text">{u.username}</p>
                        <p className="text-[11px] text-muted">{u.email}</p>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${u.role === 'ADMIN' ? 'bg-secondary/15 text-secondary' : 'bg-bg text-muted'}`}>
                          {u.role}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${u.is_active ? 'bg-success/15 text-success' : 'bg-error/15 text-error'}`}>
                          {u.is_active ? 'Active' : 'Blocked'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-muted">
                        {u.room_count} rooms · {u.device_count} devices
                      </td>
                      <td className="px-4 py-3 text-right space-x-2">
                        <button
                          onClick={() => toggleUserRole(u)}
                          disabled={isSelf}
                          className="btn-secondary py-1 px-2.5 text-[11px]"
                        >
                          {u.role === 'ADMIN' ? 'Set USER' : 'Set ADMIN'}
                        </button>
                        <button
                          onClick={() => toggleUserActive(u)}
                          disabled={isSelf}
                          className={u.is_active ? 'btn-danger py-1 px-2.5 text-[11px]' : 'btn-primary py-1 px-2.5 text-[11px]'}
                        >
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === 'categories' ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {categories.map((cat) => (
            <div key={cat.id} className="surface-card flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-text">{cat.name}</h3>
                  <p className="text-[11px] text-muted">{cat.supported_device_type} · Default {Number(cat.default_power_watts)} W</p>
                </div>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${cat.is_active ? 'bg-success/15 text-success' : 'bg-bg text-muted'}`}>
                  {cat.is_active ? 'Active' : 'Disabled'}
                </span>
              </div>
              <p className="text-xs text-muted">{cat.description || 'Reusable device category'}</p>
              <div className="mt-auto flex items-center justify-between border-t border-border pt-3 text-xs">
                <span className="text-muted">{cat.device_count} device(s)</span>
                <button onClick={() => toggleCategoryActive(cat)} className="btn-secondary py-1 px-2.5 text-[11px]">
                  {cat.is_active ? 'Disable' : 'Enable'}
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="surface-card overflow-x-auto p-0">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-bg/60 text-muted">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-2.5 text-muted whitespace-nowrap">{formatDateTime(log.created_at)}</td>
                  <td className="px-4 py-2.5 text-text">{log.owner_username}</td>
                  <td className="px-4 py-2.5 text-muted">{log.device_name_snapshot}</td>
                  <td className="px-4 py-2.5 font-medium text-text">{log.action}</td>
                  <td className="px-4 py-2.5 text-muted">{log.source}</td>
                  <td className="px-4 py-2.5">
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${log.status === 'SUCCESS' ? 'bg-success/15 text-success' : 'bg-error/15 text-error'}`}>
                      {log.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Add Category Modal */}
      <Modal isOpen={catModalOpen} onClose={() => setCatModalOpen(false)} title="Add Device Category" size="sm">
        <form onSubmit={handleCreateCategory} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Name *</label>
            <input
              type="text"
              required
              value={catForm.name}
              onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
              className="input-field"
              placeholder="e.g., Smart Thermostats"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Device Type</label>
              <select
                value={catForm.supported_device_type}
                onChange={(e) => setCatForm({ ...catForm, supported_device_type: e.target.value })}
                className="input-field"
              >
                <option value="LIGHT">Light</option>
                <option value="FAN">Fan</option>
                <option value="AC">AC</option>
                <option value="SMART_PLUG">Smart Plug</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Default Power (W)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={catForm.default_power_watts}
                onChange={(e) => setCatForm({ ...catForm, default_power_watts: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Description</label>
            <textarea
              rows={2}
              value={catForm.description}
              onChange={(e) => setCatForm({ ...catForm, description: e.target.value })}
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCatModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={savingCat} className="btn-primary">
              {savingCat && <Loader2 className="h-4 w-4 animate-spin" />}
              Create Category
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
