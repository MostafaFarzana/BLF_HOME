import React, { useCallback, useEffect, useState } from 'react';
import {
  Plus,
  Play,
  Trash2,
  CalendarClock,
  Sparkles,
  History,
  Loader2,
  Power,
} from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import Modal from '../components/Modal';
import { formatDateTime } from '../utils/formatters';

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export default function SchedulesPage() {
  const { showToast } = useToast();
  const [tab, setTab] = useState('schedules');
  const [schedules, setSchedules] = useState([]);
  const [routines, setRoutines] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);

  // Schedule modal
  const [schedModalOpen, setSchedModalOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [schedForm, setSchedForm] = useState({
    name: '',
    device: '',
    action: 'TURN_ON',
    recurrence_type: 'DAILY',
    days_of_week: [0, 1, 2, 3, 4],
    scheduled_time: '07:00',
    timezone: 'UTC',
    start_date: new Date().toISOString().slice(0, 10),
    end_date: '',
    brightness: 80,
    speed: 3,
    temperature: 22,
    mode: 'cool',
  });

  // Routine modal
  const [routineModalOpen, setRoutineModalOpen] = useState(false);
  const [routineForm, setRoutineForm] = useState({
    name: '',
    description: '',
    icon: 'Sparkles',
    actions: [],
  });

  const loadAll = useCallback(async () => {
    try {
      const [sRes, rRes, eRes, dRes] = await Promise.all([
        api.get('/schedules/?page_size=100'),
        api.get('/routines/?page_size=100'),
        api.get('/schedules/executions/?page_size=50'),
        api.get('/devices/?page_size=100'),
      ]);
      setSchedules(sRes.data.results || []);
      setRoutines(rRes.data.results || []);
      setExecutions(eRes.data.results || []);
      const dList = dRes.data.results || [];
      setDevices(dList);
      if (dList.length && !schedForm.device) {
        setSchedForm((p) => ({ ...p, device: String(dList[0].id) }));
      }
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const selectedDevice = devices.find((d) => String(d.id) === String(schedForm.device));

  const handleCreateSchedule = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const params = {};
      if (schedForm.action === 'SET_STATE' && selectedDevice) {
        params.is_on = true;
        if (selectedDevice.device_type === 'LIGHT') params.brightness = Number(schedForm.brightness);
        if (selectedDevice.device_type === 'FAN') params.speed = Number(schedForm.speed);
        if (selectedDevice.device_type === 'AC') {
          params.temperature = Number(schedForm.temperature);
          params.mode = schedForm.mode;
        }
      }
      await api.post('/schedules/', {
        name: schedForm.name,
        device: Number(schedForm.device),
        action: schedForm.action,
        action_parameters: params,
        recurrence_type: schedForm.recurrence_type,
        days_of_week: schedForm.recurrence_type === 'WEEKLY' ? schedForm.days_of_week : [],
        scheduled_time: `${schedForm.scheduled_time}:00`,
        timezone: schedForm.timezone,
        start_date: schedForm.start_date,
        end_date: schedForm.end_date || null,
        is_enabled: true,
      });
      showToast('Schedule created.', 'success');
      setSchedModalOpen(false);
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  const toggleSchedule = async (sched) => {
    try {
      await api.post(`/schedules/${sched.id}/toggle/`);
      showToast(`Schedule ${sched.is_enabled ? 'disabled' : 'enabled'}.`, 'success');
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const runScheduleNow = async (sched) => {
    try {
      const res = await api.post(`/schedules/${sched.id}/execute/`);
      const st = res.data.execution?.status;
      showToast(
        `Schedule '${sched.name}' executed: ${st}.`,
        st === 'SUCCESS' ? 'success' : 'warning'
      );
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const deleteSchedule = async (sched) => {
    if (!window.confirm(`Delete schedule '${sched.name}'?`)) return;
    try {
      await api.delete(`/schedules/${sched.id}/`);
      showToast('Schedule deleted.', 'success');
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const runRoutine = async (routine) => {
    try {
      const res = await api.post(`/routines/${routine.id}/execute/`);
      const s = res.data.summary;
      showToast(
        `Routine '${routine.name}' ran: ${s.succeeded} succeeded, ${s.failed} failed.`,
        s.failed > 0 ? 'warning' : 'success'
      );
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const deleteRoutine = async (routine) => {
    if (!window.confirm(`Delete routine '${routine.name}'?`)) return;
    try {
      await api.delete(`/routines/${routine.id}/`);
      showToast('Routine deleted.', 'success');
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleCreateRoutine = async (e) => {
    e.preventDefault();
    if (!routineForm.actions.length) {
      showToast('Add at least one device action to the routine.', 'warning');
      return;
    }
    setSaving(true);
    try {
      await api.post('/routines/', {
        ...routineForm,
        actions: routineForm.actions.map((a, idx) => ({
          device: Number(a.device),
          action: a.action,
          order: idx,
          action_parameters: {},
        })),
      });
      showToast('Smart routine created.', 'success');
      setRoutineModalOpen(false);
      setRoutineForm({ name: '', description: '', icon: 'Sparkles', actions: [] });
      loadAll();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  const addRoutineActionRow = () => {
    if (!devices.length) return;
    setRoutineForm((p) => ({
      ...p,
      actions: [...p.actions, { device: String(devices[0].id), action: 'TURN_ON' }],
    }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Automation &amp; Schedules</h1>
          <p className="mt-0.5 text-sm text-muted">
            Automate devices on time-based schedules or multi-device smart routines
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => {
              if (!routineForm.actions.length && devices.length) {
                setRoutineForm((p) => ({ ...p, actions: [{ device: String(devices[0].id), action: 'TURN_ON' }] }));
              }
              setRoutineModalOpen(true);
            }}
            className="btn-secondary text-xs py-2"
          >
            <Sparkles className="h-3.5 w-3.5" /> New Routine
          </button>
          <button onClick={() => setSchedModalOpen(true)} className="btn-primary text-xs py-2">
            <Plus className="h-4 w-4" /> New Schedule
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-border">
        {[
          { id: 'schedules', label: 'Schedules', icon: CalendarClock, count: schedules.length },
          { id: 'routines', label: 'Smart Routines', icon: Sparkles, count: routines.length },
          { id: 'history', label: 'Execution History', icon: History, count: executions.length },
        ].map(({ id, label, icon: Icon, count }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-xs font-medium transition ${
              tab === id
                ? 'border-primary text-primary'
                : 'border-transparent text-muted hover:text-text'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
            <span className="rounded-full bg-card px-1.5 py-0.5 text-[10px] text-muted">{count}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading automation...
        </div>
      ) : tab === 'schedules' ? (
        schedules.length === 0 ? (
          <div className="surface-card py-10 text-center text-sm text-muted">
            No schedules created yet.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {schedules.map((sched) => (
              <div key={sched.id} className="surface-card flex flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-semibold text-text">{sched.name}</h3>
                    <p className="text-xs text-muted">
                      {sched.device_name} ({sched.room_name}) · {sched.action}
                    </p>
                  </div>
                  <button
                    onClick={() => toggleSchedule(sched)}
                    className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                      sched.is_enabled
                        ? 'bg-primary/15 text-primary'
                        : 'bg-bg text-muted border border-border'
                    }`}
                  >
                    <Power className="inline h-3 w-3 mr-1" />
                    {sched.is_enabled ? 'Enabled' : 'Disabled'}
                  </button>
                </div>

                <div className="flex flex-wrap gap-2 text-[11px]">
                  <span className="rounded-md bg-bg px-2 py-1 text-text">
                    {sched.scheduled_time.slice(0, 5)} {sched.timezone}
                  </span>
                  <span className="rounded-md bg-secondary/15 px-2 py-1 text-secondary">
                    {sched.recurrence_type}
                  </span>
                  {sched.next_execution_at && (
                    <span className="rounded-md bg-bg px-2 py-1 text-muted">
                      Next: {formatDateTime(sched.next_execution_at)}
                    </span>
                  )}
                </div>

                <div className="mt-auto flex items-center justify-between border-t border-border pt-3">
                  <span className="text-[11px] text-muted">
                    Last run: {formatDateTime(sched.last_execution_at)}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => runScheduleNow(sched)}
                      className="btn-secondary py-1 px-2.5 text-xs"
                    >
                      <Play className="h-3 w-3 text-primary" /> Run Now
                    </button>
                    <button
                      onClick={() => deleteSchedule(sched)}
                      className="rounded-lg p-1.5 text-muted hover:bg-error/10 hover:text-error"
                      title="Delete schedule"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )
      ) : tab === 'routines' ? (
        routines.length === 0 ? (
          <div className="surface-card py-10 text-center text-sm text-muted">
            No smart routines created yet.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {routines.map((routine) => (
              <div key={routine.id} className="surface-card flex flex-col gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold text-text">{routine.name}</h3>
                    <p className="text-xs text-muted mt-0.5">{routine.description || 'Multi-device routine'}</p>
                  </div>
                  <button
                    onClick={() => deleteRoutine(routine)}
                    className="rounded-lg p-1.5 text-muted hover:bg-error/10 hover:text-error"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <div className="space-y-1.5 rounded-lg border border-border bg-bg p-3 text-xs">
                  {(routine.actions || []).map((act) => (
                    <div key={act.id} className="flex items-center justify-between">
                      <span className="text-text">{act.device_name}</span>
                      <span className="text-secondary font-medium">{act.action}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-auto flex items-center justify-between pt-2">
                  <span className="text-[11px] text-muted">
                    Last run: {formatDateTime(routine.last_run_at)}
                  </span>
                  <button onClick={() => runRoutine(routine)} className="btn-primary py-1.5 px-3 text-xs">
                    <Play className="h-3.5 w-3.5" /> Execute Routine
                  </button>
                </div>
              </div>
            ))}
          </div>
        )
      ) : (
        <div className="surface-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border text-muted">
              <tr>
                <th className="py-2 pr-3">Started</th>
                <th className="py-2 pr-3">Schedule</th>
                <th className="py-2 pr-3">Device</th>
                <th className="py-2 pr-3">Trigger</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Result</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {executions.map((ex) => (
                <tr key={ex.id}>
                  <td className="py-2.5 pr-3 text-muted whitespace-nowrap">{formatDateTime(ex.started_at)}</td>
                  <td className="py-2.5 pr-3 font-medium text-text">{ex.schedule_name}</td>
                  <td className="py-2.5 pr-3 text-muted">{ex.device_name}</td>
                  <td className="py-2.5 pr-3 text-muted">{ex.triggered_by}</td>
                  <td className="py-2.5 pr-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                        ex.status === 'SUCCESS'
                          ? 'bg-success/15 text-success'
                          : ex.status === 'FAILED'
                          ? 'bg-error/15 text-error'
                          : 'bg-warning/15 text-warning'
                      }`}
                    >
                      {ex.status}
                    </span>
                  </td>
                  <td className="py-2.5 text-muted">{ex.result_details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Create Schedule Modal */}
      <Modal isOpen={schedModalOpen} onClose={() => setSchedModalOpen(false)} title="Create Schedule" size="md">
        <form onSubmit={handleCreateSchedule} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Schedule Name *</label>
            <input
              type="text"
              required
              value={schedForm.name}
              onChange={(e) => setSchedForm({ ...schedForm, name: e.target.value })}
              placeholder="e.g., Evening Living Light"
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Target Device *</label>
              <select
                required
                value={schedForm.device}
                onChange={(e) => setSchedForm({ ...schedForm, device: e.target.value })}
                className="input-field"
              >
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>{d.name} ({d.room_name})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Action</label>
              <select
                value={schedForm.action}
                onChange={(e) => setSchedForm({ ...schedForm, action: e.target.value })}
                className="input-field"
              >
                <option value="TURN_ON">Turn On</option>
                <option value="TURN_OFF">Turn Off</option>
                <option value="TOGGLE">Toggle Power</option>
                <option value="SET_STATE">Set State Parameters</option>
              </select>
            </div>
          </div>

          {schedForm.action === 'SET_STATE' && selectedDevice && (
            <div className="rounded-lg border border-border bg-bg p-3 space-y-3 text-xs">
              {selectedDevice.device_type === 'LIGHT' && (
                <div>
                  <label className="mb-1 block text-muted">Brightness ({schedForm.brightness}%)</label>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={schedForm.brightness}
                    onChange={(e) => setSchedForm({ ...schedForm, brightness: e.target.value })}
                    className="w-full"
                  />
                </div>
              )}
              {selectedDevice.device_type === 'FAN' && (
                <div>
                  <label className="mb-1 block text-muted">Speed (1–5)</label>
                  <input
                    type="number"
                    min={1}
                    max={5}
                    value={schedForm.speed}
                    onChange={(e) => setSchedForm({ ...schedForm, speed: e.target.value })}
                    className="input-field"
                  />
                </div>
              )}
              {selectedDevice.device_type === 'AC' && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-muted">Temperature (16–30°C)</label>
                    <input
                      type="number"
                      min={16}
                      max={30}
                      value={schedForm.temperature}
                      onChange={(e) => setSchedForm({ ...schedForm, temperature: e.target.value })}
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-muted">Mode</label>
                    <select
                      value={schedForm.mode}
                      onChange={(e) => setSchedForm({ ...schedForm, mode: e.target.value })}
                      className="input-field"
                    >
                      <option value="cool">Cool</option>
                      <option value="heat">Heat</option>
                      <option value="dry">Dry</option>
                      <option value="fan">Fan</option>
                      <option value="auto">Auto</option>
                    </select>
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Time *</label>
              <input
                type="time"
                required
                value={schedForm.scheduled_time}
                onChange={(e) => setSchedForm({ ...schedForm, scheduled_time: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Recurrence</label>
              <select
                value={schedForm.recurrence_type}
                onChange={(e) => setSchedForm({ ...schedForm, recurrence_type: e.target.value })}
                className="input-field"
              >
                <option value="ONCE">Once</option>
                <option value="DAILY">Daily</option>
                <option value="WEEKDAYS">Weekdays</option>
                <option value="WEEKENDS">Weekends</option>
                <option value="WEEKLY">Weekly (Custom Days)</option>
              </select>
            </div>
          </div>

          {schedForm.recurrence_type === 'WEEKLY' && (
            <div className="flex flex-wrap gap-1.5">
              {WEEKDAYS.map((day, idx) => {
                const active = schedForm.days_of_week.includes(idx);
                return (
                  <button
                    key={day}
                    type="button"
                    onClick={() =>
                      setSchedForm((p) => ({
                        ...p,
                        days_of_week: active
                          ? p.days_of_week.filter((d) => d !== idx)
                          : [...p.days_of_week, idx].sort(),
                      }))
                    }
                    className={`rounded-md px-2.5 py-1 text-xs border ${
                      active ? 'border-primary bg-primary/15 text-primary' : 'border-border bg-bg text-muted'
                    }`}
                  >
                    {day}
                  </button>
                );
              })}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Start Date *</label>
              <input
                type="date"
                required
                value={schedForm.start_date}
                onChange={(e) => setSchedForm({ ...schedForm, start_date: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">End Date (optional)</label>
              <input
                type="date"
                value={schedForm.end_date}
                onChange={(e) => setSchedForm({ ...schedForm, end_date: e.target.value })}
                className="input-field"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSchedModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Save Schedule
            </button>
          </div>
        </form>
      </Modal>

      {/* Create Routine Modal */}
      <Modal isOpen={routineModalOpen} onClose={() => setRoutineModalOpen(false)} title="Create Smart Routine" size="md">
        <form onSubmit={handleCreateRoutine} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Routine Name *</label>
            <input
              type="text"
              required
              value={routineForm.name}
              onChange={(e) => setRoutineForm({ ...routineForm, name: e.target.value })}
              placeholder="e.g., Leave Home"
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Description</label>
            <input
              type="text"
              value={routineForm.description}
              onChange={(e) => setRoutineForm({ ...routineForm, description: e.target.value })}
              placeholder="Turn off lights and office strip"
              className="input-field"
            />
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-text">Device Actions</label>
              <button type="button" onClick={addRoutineActionRow} className="text-xs font-medium text-primary hover:underline">
                + Add Action
              </button>
            </div>
            {routineForm.actions.map((row, idx) => (
              <div key={idx} className="flex items-center gap-2">
                <select
                  value={row.device}
                  onChange={(e) => {
                    const next = [...routineForm.actions];
                    next[idx].device = e.target.value;
                    setRoutineForm({ ...routineForm, actions: next });
                  }}
                  className="input-field flex-1"
                >
                  {devices.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
                <select
                  value={row.action}
                  onChange={(e) => {
                    const next = [...routineForm.actions];
                    next[idx].action = e.target.value;
                    setRoutineForm({ ...routineForm, actions: next });
                  }}
                  className="input-field w-36"
                >
                  <option value="TURN_ON">Turn On</option>
                  <option value="TURN_OFF">Turn Off</option>
                  <option value="TOGGLE">Toggle</option>
                </select>
                <button
                  type="button"
                  onClick={() =>
                    setRoutineForm((p) => ({
                      ...p,
                      actions: p.actions.filter((_, i) => i !== idx),
                    }))
                  }
                  className="p-2 text-muted hover:text-error"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRoutineModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Create Routine
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
