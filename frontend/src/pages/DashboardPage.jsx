import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Cpu,
  Power,
  AlertTriangle,
  Zap,
  SlidersHorizontal,
  Play,
  ArrowRight,
  CheckCircle2,
  Clock,
  Activity,
  Loader2,
  Eye,
  EyeOff,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import api, { extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import DeviceCard from '../components/DeviceCard';
import Modal from '../components/Modal';
import { ICON_MAP, formatDateTime, formatRelativeTime, getRoomIcon } from '../utils/formatters';

const DEFAULT_WIDGETS = [
  { id: 'kpis', label: 'KPI Summary Cards', visible: true, order: 0 },
  { id: 'health', label: 'Home Health & Alerts', visible: true, order: 1 },
  { id: 'routines', label: 'Smart Routines', visible: true, order: 2 },
  { id: 'favorites', label: 'Favorite Devices', visible: true, order: 3 },
  { id: 'rooms', label: 'Room Overview', visible: true, order: 4 },
  { id: 'energy', label: '7-Day Energy Snapshot', visible: true, order: 5 },
  { id: 'activity', label: 'Recent Activity Feed', visible: true, order: 6 },
];

export default function DashboardPage() {
  const { user, settings, setSettings } = useAuth();
  const { showToast } = useToast();
  const [summary, setSummary] = useState(null);
  const [energySeries, setEnergySeries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [runningRoutineId, setRunningRoutineId] = useState(null);
  const [customModalOpen, setCustomModalOpen] = useState(false);

  const widgets = settings?.dashboard_preferences?.widgets?.length
    ? [...settings.dashboard_preferences.widgets].sort((a, b) => (a.order ?? 0) - (b.order ?? 0))
    : DEFAULT_WIDGETS;

  const isVisible = (id) => {
    const found = widgets.find((w) => w.id === id);
    return found ? found.visible !== false : true;
  };

  const loadDashboard = useCallback(async () => {
    try {
      const [sumRes, energyRes] = await Promise.all([
        api.get('/dashboard/summary/'),
        api.get('/energy/daily/?days=7'),
      ]);
      setSummary(sumRes.data);
      setEnergySeries(energyRes.data.series || []);
    } catch (err) {
      showToast(extractErrorMessage(err, 'Failed to load dashboard summary.'), 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleRunRoutine = async (routine) => {
    setRunningRoutineId(routine.id);
    try {
      const res = await api.post(`/routines/${routine.id}/execute/`);
      const s = res.data.summary;
      showToast(
        `Routine '${routine.name}' ran: ${s.succeeded} succeeded, ${s.failed} failed.`,
        s.failed > 0 ? 'warning' : 'success'
      );
      loadDashboard();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setRunningRoutineId(null);
    }
  };

  const toggleWidget = async (id) => {
    const updated = widgets.map((w) => (w.id === id ? { ...w, visible: !w.visible } : w));
    try {
      const res = await api.patch('/settings/', {
        dashboard_preferences: { widgets: updated },
      });
      setSettings(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDeviceUpdated = (updatedDevice) => {
    setSummary((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        favorite_devices: prev.favorite_devices.map((d) =>
          d.id === updatedDevice.id ? updatedDevice : d
        ),
      };
    });
    loadDashboard();
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-muted gap-2 text-sm">
        <Loader2 className="h-5 w-5 animate-spin text-primary" />
        Loading your smart home...
      </div>
    );
  }

  const kpis = summary?.kpis || {};
  const health = summary?.home_health || { status: 'HEALTHY', alerts: [] };
  const currency = kpis.currency_symbol || '$';
  const todayFormatted = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">
            Welcome back, {user?.first_name || user?.username}
          </h1>
          <p className="mt-0.5 text-sm text-muted">{todayFormatted}</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setCustomModalOpen(true)}
            className="btn-secondary text-xs py-2"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Customize View
          </button>
          <Link to="/devices" className="btn-primary text-xs py-2">
            Manage Devices <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* KPI Summary Cards */}
      {isVisible('kpis') && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="surface-card flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted">Total Devices</p>
              <p className="mt-1.5 text-3xl font-bold text-text">{kpis.total_devices ?? 0}</p>
              <p className="mt-1 text-xs text-muted">Across {kpis.total_rooms ?? 0} rooms</p>
            </div>
            <div className="rounded-lg bg-secondary/15 p-2.5 text-secondary">
              <Cpu className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-card flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted">Active Now</p>
              <p className="mt-1.5 text-3xl font-bold text-primary">{kpis.active_devices ?? 0}</p>
              <p className="mt-1 text-xs text-muted">{kpis.standby_devices ?? 0} on standby</p>
            </div>
            <div className="rounded-lg bg-primary/15 p-2.5 text-primary">
              <Power className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-card flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted">Attention Needed</p>
              <p
                className={`mt-1.5 text-3xl font-bold ${
                  (kpis.offline_devices ?? 0) > 0 ? 'text-warning' : 'text-text'
                }`}
              >
                {kpis.offline_devices ?? 0}
              </p>
              <p className="mt-1 text-xs text-muted">Simulated offline nodes</p>
            </div>
            <div className="rounded-lg bg-warning/15 p-2.5 text-warning">
              <AlertTriangle className="h-5 w-5" />
            </div>
          </div>

          <div className="surface-card flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted">Today&apos;s Est. Energy</p>
              <p className="mt-1.5 text-3xl font-bold text-text">
                {Number(kpis.today_energy_kwh ?? 0).toFixed(2)}{' '}
                <span className="text-base font-medium text-muted">kWh</span>
              </p>
              <p className="mt-1 text-xs text-muted">
                Est. {currency}
                {Number(kpis.today_estimated_cost ?? 0).toFixed(2)} (Simulated)
              </p>
            </div>
            <div className="rounded-lg bg-primary/15 p-2.5 text-primary">
              <Zap className="h-5 w-5" />
            </div>
          </div>
        </div>
      )}

      {/* Home Health & Alerts */}
      {isVisible('health') && (
        <div
          className={`rounded-xl border p-4 ${
            health.status === 'HEALTHY'
              ? 'border-success/30 bg-success/5'
              : 'border-warning/40 bg-warning/5'
          }`}
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              {health.status === 'HEALTHY' ? (
                <CheckCircle2 className="h-5 w-5 text-success shrink-0 mt-0.5" />
              ) : (
                <AlertTriangle className="h-5 w-5 text-warning shrink-0 mt-0.5" />
              )}
              <div>
                <h2 className="text-sm font-semibold text-text">
                  Home Health:{' '}
                  {health.status === 'HEALTHY' ? 'All Systems Nominal' : 'Attention Needed'}
                </h2>
                <p className="text-xs text-muted">
                  {health.online_devices} online, {health.offline_devices} offline &middot;{' '}
                  {kpis.enabled_schedules ?? 0} active schedules running
                </p>
              </div>
            </div>
            {health.alerts?.length > 0 && (
              <Link to="/devices?connection_status=OFFLINE" className="btn-secondary text-xs py-1.5">
                Inspect Offline Devices
              </Link>
            )}
          </div>
          {health.alerts?.length > 0 && (
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {health.alerts.slice(0, 4).map((alert, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-warning/25 bg-card/80 px-3 py-2 text-xs"
                >
                  <p className="font-medium text-warning">{alert.title}</p>
                  <p className="text-muted mt-0.5">{alert.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Smart Routines Quick Runner Bar */}
      {isVisible('routines') && (summary?.routines?.length ?? 0) > 0 && (
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-text">Smart Routines</h2>
            <Link to="/schedules" className="text-xs font-medium text-primary hover:underline">
              Manage routines
            </Link>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {summary.routines.map((routine) => {
              const Icon = ICON_MAP[routine.icon] || Play;
              const isRunning = runningRoutineId === routine.id;
              return (
                <button
                  key={routine.id}
                  onClick={() => handleRunRoutine(routine)}
                  disabled={isRunning}
                  className="flex items-center gap-3 rounded-xl border border-border bg-card p-4 text-left transition hover:border-primary/40 hover:bg-card-hover disabled:opacity-60"
                >
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary">
                    {isRunning ? <Loader2 className="h-5 w-5 animate-spin" /> : <Icon className="h-5 w-5" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-text">{routine.name}</p>
                    <p className="truncate text-xs text-muted">
                      {routine.actions?.length || 0} device actions
                    </p>
                  </div>
                  <Play className="h-4 w-4 text-primary shrink-0" />
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* Pinned Favorite Devices */}
      {isVisible('favorites') && (
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold text-text">Favorite Devices</h2>
            <Link to="/devices" className="text-xs font-medium text-primary hover:underline">
              View all devices
            </Link>
          </div>
          {summary?.favorite_devices?.length ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {summary.favorite_devices.map((dev) => (
                <DeviceCard key={dev.id} device={dev} onUpdated={handleDeviceUpdated} />
              ))}
            </div>
          ) : (
            <div className="surface-card text-center text-sm text-muted py-8">
              Star devices on the Devices page to pin quick controls here.
            </div>
          )}
        </section>
      )}

      {/* Energy Snapshot + Room Overview */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {isVisible('energy') && (
          <div className="surface-card xl:col-span-2">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-text">7-Day Energy Snapshot</h2>
                <p className="text-xs text-muted">Estimated consumption (Simulated kWh)</p>
              </div>
              <Link to="/energy" className="text-xs font-medium text-primary hover:underline">
                Full Analytics
              </Link>
            </div>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={energySeries} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="energyFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#8BC7B1" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#8BC7B1" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--color-border))" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'rgb(var(--color-card))',
                      border: '1px solid rgb(var(--color-border))',
                      borderRadius: '8px',
                      color: 'rgb(var(--color-text))',
                      fontSize: '12px',
                    }}
                    formatter={(val) => [`${Number(val).toFixed(2)} kWh`, 'Estimated Usage']}
                  />
                  <Area
                    type="monotone"
                    dataKey="energy_kwh"
                    stroke="#8BC7B1"
                    strokeWidth={2}
                    fill="url(#energyFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {isVisible('rooms') && (
          <div className="surface-card">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-text">Room Overview</h2>
              <Link to="/rooms" className="text-xs font-medium text-primary hover:underline">
                View all
              </Link>
            </div>
            <div className="space-y-2.5">
              {(summary?.rooms || []).slice(0, 6).map((room) => {
                const RoomIcon = getRoomIcon(room.icon, room.room_type);
                return (
                  <Link
                    key={room.id}
                    to={`/rooms/${room.id}`}
                    className="flex items-center justify-between rounded-lg border border-border bg-bg px-3 py-2.5 transition hover:border-primary/40 hover:bg-card-hover"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-secondary/15 text-secondary">
                        <RoomIcon className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-text">{room.name}</p>
                        <p className="text-[11px] text-muted">{room.floor}</p>
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <p className="text-xs font-semibold text-primary">
                        {room.active_device_count}/{room.device_count}
                      </p>
                      <p className="text-[10px] text-muted">active</p>
                    </div>
                  </Link>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* Recent Activity & Upcoming Schedules */}
      {isVisible('activity') && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <div className="surface-card">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-text">
                <Activity className="h-4 w-4 text-primary" /> Recent Activity
              </h2>
              <Link to="/history" className="text-xs font-medium text-primary hover:underline">
                Full Log
              </Link>
            </div>
            <div className="divide-y divide-border">
              {(summary?.recent_activity || []).slice(0, 6).map((log) => (
                <div key={log.id} className="flex items-start justify-between gap-3 py-2.5 text-xs">
                  <div className="min-w-0">
                    <p className="font-medium text-text truncate">
                      {log.device_name_snapshot}{' '}
                      <span className="font-normal text-muted">· {log.action}</span>
                    </p>
                    <p className="text-[11px] text-muted">
                      {log.room_name_snapshot} · {log.source}
                    </p>
                  </div>
                  <div className="text-right shrink-0">
                    <span
                      className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-medium ${
                        log.status === 'SUCCESS'
                          ? 'bg-success/15 text-success'
                          : 'bg-error/15 text-error'
                      }`}
                    >
                      {log.status}
                    </span>
                    <p className="mt-0.5 text-[10px] text-muted">
                      {formatRelativeTime(log.created_at)}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="surface-card">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-text">
                <Clock className="h-4 w-4 text-secondary" /> Upcoming Schedules
              </h2>
              <Link to="/schedules" className="text-xs font-medium text-primary hover:underline">
                Automation
              </Link>
            </div>
            {summary?.upcoming_schedules?.length ? (
              <div className="divide-y divide-border">
                {summary.upcoming_schedules.map((sched) => (
                  <div key={sched.id} className="flex items-center justify-between gap-3 py-2.5 text-xs">
                    <div className="min-w-0">
                      <p className="font-medium text-text truncate">{sched.name}</p>
                      <p className="text-[11px] text-muted">
                        {sched.device_name} · {sched.action} · {sched.recurrence_type}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-md bg-bg px-2 py-1 text-[11px] text-secondary">
                      {formatDateTime(sched.next_execution_at)}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-6 text-center text-xs text-muted">No upcoming schedules enabled.</p>
            )}
          </div>
        </div>
      )}

      {/* Customize Dashboard Modal */}
      <Modal
        isOpen={customModalOpen}
        onClose={() => setCustomModalOpen(false)}
        title="Customize Dashboard"
        subtitle="Toggle visible sections — saved persistently to your account settings."
        size="sm"
      >
        <div className="space-y-2">
          {widgets.map((w) => (
            <button
              key={w.id}
              onClick={() => toggleWidget(w.id)}
              className="flex w-full items-center justify-between rounded-lg border border-border bg-bg px-3 py-2.5 text-sm transition hover:bg-card-hover"
            >
              <span className="text-text">{w.label}</span>
              {w.visible ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-primary">
                  <Eye className="h-4 w-4" /> Visible
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs text-muted">
                  <EyeOff className="h-4 w-4" /> Hidden
                </span>
              )}
            </button>
          ))}
        </div>
      </Modal>
    </div>
  );
}
