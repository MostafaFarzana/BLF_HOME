import React, { useCallback, useEffect, useState } from 'react';
import { Download, Search, Loader2, ChevronDown, ChevronRight, ChevronLeft } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { downloadBlob, formatDateTime } from '../utils/formatters';

export default function HistoryPage() {
  const { showToast } = useToast();
  const [logs, setLogs] = useState([]);
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);

  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState({
    search: '',
    device: '',
    source: '',
    status: '',
    date_from: '',
    date_to: '',
  });

  useEffect(() => {
    api.get('/devices/?page_size=100').then((res) => setDevices(res.data.results || [])).catch(() => {});
  }, []);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '15' });
      Object.entries(filters).forEach(([k, v]) => {
        if (v) params.set(k, v);
      });
      const res = await api.get(`/history/?${params.toString()}`);
      setLogs(res.data.results || []);
      setCount(res.data.count || 0);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [page, filters, showToast]);

  useEffect(() => {
    const t = setTimeout(loadHistory, 200);
    return () => clearTimeout(t);
  }, [loadHistory]);

  const exportCsv = async () => {
    try {
      const params = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v) params.set(k, v);
      });
      const res = await api.get(`/history/export-csv/?${params.toString()}`, { responseType: 'blob' });
      downloadBlob(res.data, 'smarthome_activity_history.csv');
      showToast('History CSV exported.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const totalPages = Math.max(1, Math.ceil(count / 15));

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Activity History</h1>
          <p className="mt-0.5 text-sm text-muted">
            Audit trail of device controls, schedule runs, and security events
          </p>
        </div>
        <button onClick={exportCsv} className="btn-secondary text-xs py-2">
          <Download className="h-3.5 w-3.5" /> Export CSV
        </button>
      </div>

      {/* Filters */}
      <div className="surface-card p-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            type="text"
            value={filters.search}
            onChange={(e) => { setPage(1); setFilters({ ...filters, search: e.target.value }); }}
            placeholder="Search action, device, error..."
            className="input-field pl-9"
          />
        </div>
        <select
          value={filters.device}
          onChange={(e) => { setPage(1); setFilters({ ...filters, device: e.target.value }); }}
          className="input-field"
        >
          <option value="">All Devices</option>
          {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select
          value={filters.source}
          onChange={(e) => { setPage(1); setFilters({ ...filters, source: e.target.value }); }}
          className="input-field"
        >
          <option value="">All Sources</option>
          <option value="WEB_MANUAL">Web Manual</option>
          <option value="SCHEDULE">Schedule</option>
          <option value="ROUTINE">Smart Routine</option>
          <option value="BULK_CONTROL">Bulk Control</option>
          <option value="SIMULATION">Simulation</option>
          <option value="AUTH">Auth</option>
          <option value="ADMIN">Admin</option>
        </select>
        <select
          value={filters.status}
          onChange={(e) => { setPage(1); setFilters({ ...filters, status: e.target.value }); }}
          className="input-field"
        >
          <option value="">All Status</option>
          <option value="SUCCESS">Success</option>
          <option value="FAILED">Failed</option>
        </select>
        <input
          type="date"
          value={filters.date_from}
          onChange={(e) => { setPage(1); setFilters({ ...filters, date_from: e.target.value }); }}
          className="input-field"
          title="From date"
        />
      </div>

      {/* Table */}
      <div className="surface-card overflow-x-auto p-0">
        {loading ? (
          <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
            <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading activity logs...
          </div>
        ) : logs.length === 0 ? (
          <div className="py-12 text-center text-sm text-muted">
            No activity records match your filters.
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-bg/60 text-muted">
              <tr>
                <th className="w-8 px-3 py-3" />
                <th className="px-3 py-3">Timestamp</th>
                <th className="px-3 py-3">Device / Entity</th>
                <th className="px-3 py-3">Action</th>
                <th className="px-3 py-3">Source</th>
                <th className="px-3 py-3">Status</th>
                <th className="px-3 py-3">Actor</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {logs.map((log) => {
                const expanded = expandedId === log.id;
                return (
                  <React.Fragment key={log.id}>
                    <tr
                      onClick={() => setExpandedId(expanded ? null : log.id)}
                      className="cursor-pointer transition hover:bg-card-hover"
                    >
                      <td className="px-3 py-3 text-muted">
                        {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                      </td>
                      <td className="px-3 py-3 text-muted whitespace-nowrap">
                        {formatDateTime(log.created_at)}
                      </td>
                      <td className="px-3 py-3">
                        <p className="font-medium text-text">{log.device_name_snapshot}</p>
                        <p className="text-[11px] text-muted">{log.room_name_snapshot}</p>
                      </td>
                      <td className="px-3 py-3 font-medium text-text">{log.action}</td>
                      <td className="px-3 py-3 text-muted">{log.source}</td>
                      <td className="px-3 py-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                            log.status === 'SUCCESS'
                              ? 'bg-success/15 text-success'
                              : 'bg-error/15 text-error'
                          }`}
                        >
                          {log.status}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-muted">{log.actor_username || 'System'}</td>
                    </tr>
                    {expanded && (
                      <tr className="bg-bg/50">
                        <td colSpan={7} className="px-6 py-4">
                          {log.error_detail && (
                            <p className="mb-3 rounded-lg border border-error/30 bg-error/10 px-3 py-2 text-xs text-error">
                              Error: {log.error_detail}
                            </p>
                          )}
                          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                            <div>
                              <p className="mb-1 text-[11px] font-semibold uppercase text-muted">Previous State</p>
                              <pre className="rounded-lg border border-border bg-card p-3 text-[11px] text-text overflow-x-auto">
                                {JSON.stringify(log.previous_state || {}, null, 2)}
                              </pre>
                            </div>
                            <div>
                              <p className="mb-1 text-[11px] font-semibold uppercase text-muted">New State</p>
                              <pre className="rounded-lg border border-border bg-card p-3 text-[11px] text-primary overflow-x-auto">
                                {JSON.stringify(log.new_state || {}, null, 2)}
                              </pre>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-muted">
        <span>Showing page {page} of {totalPages} ({count} total events)</span>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page <= 1}
            className="btn-secondary py-1.5 px-2.5 text-xs"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Prev
          </button>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page >= totalPages}
            className="btn-secondary py-1.5 px-2.5 text-xs"
          >
            Next <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
