import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Search, Loader2, Power, PowerOff, CheckSquare, X } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import DeviceCard from '../components/DeviceCard';
import Modal from '../components/Modal';

export default function DevicesPage() {
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();

  const [devices, setDevices] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [search, setSearch] = useState('');
  const [roomFilter, setRoomFilter] = useState(searchParams.get('room') || '');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [connFilter, setConnFilter] = useState(searchParams.get('connection_status') || '');
  const [favOnly, setFavOnly] = useState(false);

  // Bulk selection
  const [selectedIds, setSelectedIds] = useState([]);
  const [bulkBusy, setBulkBusy] = useState(false);

  // Add Device modal
  const [addOpen, setAddOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: '',
    room: '',
    category: '',
    device_type: 'LIGHT',
    power_rating_watts: '12.00',
    is_favorite: false,
  });

  const loadMeta = useCallback(async () => {
    try {
      const [rRes, cRes] = await Promise.all([api.get('/rooms/'), api.get('/device-categories/')]);
      const rList = rRes.data.results || rRes.data || [];
      const cList = cRes.data.results || cRes.data || [];
      setRooms(rList);
      setCategories(cList);
      if (rList.length && !form.room) {
        setForm((prev) => ({
          ...prev,
          room: String(rList[0].id),
          category: cList[0]?.id ? String(cList[0].id) : prev.category,
          device_type: cList[0]?.supported_device_type || prev.device_type,
          power_rating_watts: cList[0]?.default_power_watts || prev.power_rating_watts,
        }));
      }
    } catch {
      // ignore
    }
  }, []);

  const loadDevices = useCallback(async () => {
    try {
      const params = new URLSearchParams({ page_size: '100' });
      if (search.trim()) params.set('search', search.trim());
      if (roomFilter) params.set('room', roomFilter);
      if (typeFilter) params.set('device_type', typeFilter);
      if (statusFilter === 'on') params.set('is_on', 'true');
      if (statusFilter === 'off') params.set('is_on', 'false');
      if (connFilter) params.set('connection_status', connFilter);
      if (favOnly) params.set('is_favorite', 'true');
      const res = await api.get(`/devices/?${params.toString()}`);
      setDevices(res.data.results || []);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [search, roomFilter, typeFilter, statusFilter, connFilter, favOnly, showToast]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    const t = setTimeout(loadDevices, 200);
    return () => clearTimeout(t);
  }, [loadDevices]);

  const toggleSelect = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleBulkAction = async (action) => {
    if (!selectedIds.length) return;
    setBulkBusy(true);
    try {
      const res = await api.post('/devices/bulk-control/', {
        device_ids: selectedIds,
        action,
      });
      const s = res.data.summary;
      showToast(
        `Bulk ${action.replace('_', ' ')}: ${s.succeeded} succeeded, ${s.failed} failed.`,
        s.failed > 0 ? 'warning' : 'success'
      );
      setSelectedIds([]);
      loadDevices();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBulkBusy(false);
    }
  };

  const handleCreateDevice = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/devices/', {
        ...form,
        room: Number(form.room),
        category: Number(form.category),
      });
      showToast('Device added successfully.', 'success');
      setAddOpen(false);
      loadDevices();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Devices</h1>
          <p className="mt-0.5 text-sm text-muted">
            Control, filter, and simulate connected devices across your home
          </p>
        </div>
        <button onClick={() => setAddOpen(true)} className="btn-primary text-xs py-2" disabled={rooms.length === 0}>
          <Plus className="h-4 w-4" /> Add Device
        </button>
      </div>

      {/* Filters Toolbar */}
      <div className="surface-card p-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search devices..."
            className="input-field pl-9"
          />
        </div>
        <select value={roomFilter} onChange={(e) => setRoomFilter(e.target.value)} className="input-field">
          <option value="">All Rooms</option>
          {rooms.map((r) => (
            <option key={r.id} value={r.id}>{r.name}</option>
          ))}
        </select>
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="input-field">
          <option value="">All Types</option>
          <option value="LIGHT">Light</option>
          <option value="FAN">Fan</option>
          <option value="AC">Air Conditioner</option>
          <option value="SMART_PLUG">Smart Plug</option>
          <option value="OTHER">Other</option>
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field">
          <option value="">Power: All</option>
          <option value="on">Active (On)</option>
          <option value="off">Standby (Off)</option>
        </select>
        <select value={connFilter} onChange={(e) => setConnFilter(e.target.value)} className="input-field">
          <option value="">Connection: All</option>
          <option value="ONLINE">Online</option>
          <option value="OFFLINE">Offline</option>
        </select>
      </div>

      {/* Sub-bar: Favorites toggle + Bulk toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <label className="inline-flex items-center gap-2 text-xs text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={favOnly}
              onChange={(e) => setFavOnly(e.target.checked)}
              className="accent-primary"
            />
            Favorites only
          </label>
          {devices.length > 0 && (
            <button
              onClick={() =>
                setSelectedIds(
                  selectedIds.length === devices.length ? [] : devices.map((d) => d.id)
                )
              }
              className="inline-flex items-center gap-1 text-xs text-muted hover:text-text"
            >
              <CheckSquare className="h-3.5 w-3.5" />
              {selectedIds.length === devices.length ? 'Deselect all' : 'Select all'}
            </button>
          )}
        </div>

        {selectedIds.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-primary/30 bg-primary/10 px-3 py-1.5">
            <span className="text-xs font-medium text-primary">
              {selectedIds.length} selected
            </span>
            <button
              onClick={() => handleBulkAction('TURN_ON')}
              disabled={bulkBusy}
              className="btn-secondary py-1 px-2.5 text-xs"
            >
              <Power className="h-3.5 w-3.5 text-primary" /> Turn On
            </button>
            <button
              onClick={() => handleBulkAction('TURN_OFF')}
              disabled={bulkBusy}
              className="btn-secondary py-1 px-2.5 text-xs"
            >
              <PowerOff className="h-3.5 w-3.5 text-muted" /> Turn Off
            </button>
            <button
              onClick={() => setSelectedIds([])}
              className="text-muted hover:text-text p-1"
              aria-label="Clear selection"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>

      {/* Device Grid */}
      {loading ? (
        <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading devices...
        </div>
      ) : devices.length === 0 ? (
        <div className="surface-card py-12 text-center text-sm text-muted">
          No devices match your current filters.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {devices.map((dev) => (
            <DeviceCard
              key={dev.id}
              device={dev}
              selectable
              selected={selectedIds.includes(dev.id)}
              onToggleSelect={toggleSelect}
              onUpdated={(updated) => {
                setDevices((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
              }}
            />
          ))}
        </div>
      )}

      {/* Add Device Modal */}
      <Modal isOpen={addOpen} onClose={() => setAddOpen(false)} title="Add Simulated Device" size="sm">
        <form onSubmit={handleCreateDevice} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Device Name *</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g., Desk Smart Lamp"
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Room *</label>
              <select
                required
                value={form.room}
                onChange={(e) => setForm({ ...form, room: e.target.value })}
                className="input-field"
              >
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Category *</label>
              <select
                required
                value={form.category}
                onChange={(e) => {
                  const cat = categories.find((c) => String(c.id) === e.target.value);
                  setForm({
                    ...form,
                    category: e.target.value,
                    device_type: cat?.supported_device_type || form.device_type,
                    power_rating_watts: cat?.default_power_watts || form.power_rating_watts,
                  });
                }}
                className="input-field"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Device Type</label>
              <select
                value={form.device_type}
                onChange={(e) => setForm({ ...form, device_type: e.target.value })}
                className="input-field"
              >
                <option value="LIGHT">Light</option>
                <option value="FAN">Fan</option>
                <option value="AC">Air Conditioner</option>
                <option value="SMART_PLUG">Smart Plug</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Power Rating (W)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={form.power_rating_watts}
                onChange={(e) => setForm({ ...form, power_rating_watts: e.target.value })}
                className="input-field"
              />
            </div>
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-muted cursor-pointer">
            <input
              type="checkbox"
              checked={form.is_favorite}
              onChange={(e) => setForm({ ...form, is_favorite: e.target.checked })}
              className="accent-primary"
            />
            Pin to dashboard favorites
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Add Device
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
