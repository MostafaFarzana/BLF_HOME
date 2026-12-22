import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Trash2, Loader2, History } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import DeviceCard from '../components/DeviceCard';
import { formatDateTime } from '../utils/formatters';

export default function DeviceDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [device, setDevice] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    try {
      const [devRes, logRes] = await Promise.all([
        api.get(`/devices/${id}/`),
        api.get(`/devices/${id}/history/?page_size=20`),
      ]);
      setDevice(devRes.data);
      setLogs(logRes.data.results || []);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [id, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDelete = async () => {
    if (!window.confirm(`Delete '${device.name}'? Historical audit logs will be preserved.`)) return;
    try {
      await api.delete(`/devices/${id}/`);
      showToast('Device deleted.', 'success');
      navigate('/devices');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) {
    return (
      <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading device...
      </div>
    );
  }

  if (!device) {
    return (
      <div className="surface-card text-center py-10">
        <p className="text-sm text-muted">Device not found.</p>
        <Link to="/devices" className="btn-secondary mt-4 text-xs">Back to Devices</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/devices" className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-primary">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Devices
        </Link>
        <button onClick={handleDelete} className="btn-danger text-xs py-1.5">
          <Trash2 className="h-3.5 w-3.5" /> Delete Device
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-1">
          <DeviceCard
            device={device}
            onUpdated={(updated) => {
              setDevice(updated);
              loadData();
            }}
          />
          <div className="surface-card mt-4 space-y-2 text-xs">
            <h3 className="text-sm font-semibold text-text mb-2">Metadata</h3>
            <div className="flex justify-between">
              <span className="text-muted">Category</span>
              <span className="text-text">{device.category_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Power Rating</span>
              <span className="text-text">{Number(device.power_rating_watts)} W</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Simulated Mode</span>
              <span className="text-secondary">Enabled</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted">Created</span>
              <span className="text-text">{formatDateTime(device.created_at)}</span>
            </div>
          </div>
        </div>

        <div className="surface-card lg:col-span-2">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-text">
            <History className="h-4 w-4 text-primary" /> Device Activity History
          </h2>
          {logs.length === 0 ? (
            <p className="py-8 text-center text-xs text-muted">No activity recorded for this device yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-muted">
                  <tr>
                    <th className="py-2 pr-3">Time</th>
                    <th className="py-2 pr-3">Action</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {logs.map((log) => (
                    <tr key={log.id}>
                      <td className="py-2.5 pr-3 text-muted whitespace-nowrap">
                        {formatDateTime(log.created_at)}
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-text">{log.action}</td>
                      <td className="py-2.5 pr-3 text-muted">{log.source}</td>
                      <td className="py-2.5 pr-3">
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
                      <td className="py-2.5 text-muted">
                        {log.error_detail || JSON.stringify(log.new_state || {})}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
