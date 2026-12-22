import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Pencil, Trash2, Loader2, ArrowRight, AlertTriangle } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import Modal from '../components/Modal';
import { getRoomIcon } from '../utils/formatters';

const ROOM_TYPES = [
  { value: 'LIVING_ROOM', label: 'Living Room', icon: 'Sofa' },
  { value: 'BEDROOM', label: 'Bedroom', icon: 'Bed' },
  { value: 'KITCHEN', label: 'Kitchen', icon: 'Utensils' },
  { value: 'BATHROOM', label: 'Bathroom', icon: 'Bath' },
  { value: 'OFFICE', label: 'Office', icon: 'Laptop' },
  { value: 'GARAGE', label: 'Garage', icon: 'Car' },
  { value: 'OUTDOOR', label: 'Outdoor', icon: 'Trees' },
  { value: 'OTHER', label: 'Other', icon: 'Home' },
];

export default function RoomsPage() {
  const { showToast } = useToast();
  const [rooms, setRooms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('');

  // Create / Edit modal
  const [formOpen, setFormOpen] = useState(false);
  const [editingRoom, setEditingRoom] = useState(null);
  const [form, setForm] = useState({ name: '', description: '', room_type: 'LIVING_ROOM', icon: 'Sofa', floor: 'Ground Floor' });
  const [saving, setSaving] = useState(false);

  // Safe delete dialog
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteMode, setDeleteMode] = useState('reassign');
  const [targetRoomId, setTargetRoomId] = useState('');
  const [deleting, setDeleting] = useState(false);

  const loadRooms = useCallback(async () => {
    try {
      const url = typeFilter ? `/rooms/?room_type=${typeFilter}` : '/rooms/';
      const res = await api.get(url);
      setRooms(res.data.results || res.data || []);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [typeFilter, showToast]);

  useEffect(() => {
    loadRooms();
  }, [loadRooms]);

  const openCreate = () => {
    setEditingRoom(null);
    setForm({ name: '', description: '', room_type: 'LIVING_ROOM', icon: 'Sofa', floor: 'Ground Floor' });
    setFormOpen(true);
  };

  const openEdit = (room) => {
    setEditingRoom(room);
    setForm({
      name: room.name,
      description: room.description || '',
      room_type: room.room_type,
      icon: room.icon || 'Home',
      floor: room.floor || 'Ground Floor',
    });
    setFormOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingRoom) {
        await api.patch(`/rooms/${editingRoom.id}/`, form);
        showToast('Room updated.', 'success');
      } else {
        await api.post('/rooms/', form);
        showToast('Room created.', 'success');
      }
      setFormOpen(false);
      loadRooms();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  const openDelete = (room) => {
    setDeleteTarget(room);
    const others = rooms.filter((r) => r.id !== room.id);
    setDeleteMode(others.length > 0 ? 'reassign' : 'cascade');
    setTargetRoomId(others[0]?.id ? String(others[0].id) : '');
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      if (deleteTarget.device_count > 0) {
        const query =
          deleteMode === 'reassign'
            ? `?mode=reassign&target_room_id=${targetRoomId}`
            : '?mode=cascade';
        await api.delete(`/rooms/${deleteTarget.id}/${query}`);
      } else {
        await api.delete(`/rooms/${deleteTarget.id}/`);
      }
      showToast(`Deleted room '${deleteTarget.name}'.`, 'success');
      setDeleteTarget(null);
      loadRooms();
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setDeleting(false);
    }
  };

  const otherRoomsForDelete = rooms.filter((r) => r.id !== deleteTarget?.id);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Rooms</h1>
          <p className="mt-0.5 text-sm text-muted">Organize your smart devices by room and floor</p>
        </div>
        <button onClick={openCreate} className="btn-primary text-xs py-2">
          <Plus className="h-4 w-4" /> Add Room
        </button>
      </div>

      {/* Room type filter */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => setTypeFilter('')}
          className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
            !typeFilter ? 'border-primary bg-primary/15 text-primary' : 'border-border bg-card text-muted hover:text-text'
          }`}
        >
          All Types
        </button>
        {ROOM_TYPES.map((rt) => (
          <button
            key={rt.value}
            onClick={() => setTypeFilter(rt.value)}
            className={`rounded-full px-3 py-1.5 text-xs font-medium border transition ${
              typeFilter === rt.value
                ? 'border-primary bg-primary/15 text-primary'
                : 'border-border bg-card text-muted hover:text-text'
            }`}
          >
            {rt.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading rooms...
        </div>
      ) : rooms.length === 0 ? (
        <div className="surface-card py-12 text-center">
          <p className="text-sm text-muted">No rooms found. Create your first room to get started.</p>
          <button onClick={openCreate} className="btn-primary mt-4 text-xs">
            <Plus className="h-4 w-4" /> Create Room
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {rooms.map((room) => {
            const Icon = getRoomIcon(room.icon, room.room_type);
            return (
              <div key={room.id} className="surface-card flex flex-col gap-4 transition hover:border-primary/40">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-secondary/15 text-secondary">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <h3 className="truncate text-base font-semibold text-text">{room.name}</h3>
                      <p className="text-xs text-muted">
                        {room.floor} · {room.room_type.replace('_', ' ')}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      onClick={() => openEdit(room)}
                      className="rounded-lg p-1.5 text-muted hover:bg-card-hover hover:text-text"
                      title="Edit room"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => openDelete(room)}
                      className="rounded-lg p-1.5 text-muted hover:bg-error/10 hover:text-error"
                      title="Delete room"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                {room.description && (
                  <p className="text-xs text-muted line-clamp-2">{room.description}</p>
                )}

                <div className="grid grid-cols-3 gap-2 rounded-lg border border-border bg-bg p-3 text-center">
                  <div>
                    <p className="text-lg font-bold text-text">{room.device_count ?? 0}</p>
                    <p className="text-[10px] text-muted">Total</p>
                  </div>
                  <div>
                    <p className="text-lg font-bold text-primary">{room.active_device_count ?? 0}</p>
                    <p className="text-[10px] text-muted">Active</p>
                  </div>
                  <div>
                    <p className={`text-lg font-bold ${(room.offline_device_count ?? 0) > 0 ? 'text-warning' : 'text-muted'}`}>
                      {room.offline_device_count ?? 0}
                    </p>
                    <p className="text-[10px] text-muted">Offline</p>
                  </div>
                </div>

                <Link
                  to={`/rooms/${room.id}`}
                  className="mt-auto inline-flex items-center justify-between rounded-lg border border-border bg-bg px-3 py-2 text-xs font-medium text-text transition hover:border-primary/40 hover:text-primary"
                >
                  Open Room Devices
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit Room Modal */}
      <Modal
        isOpen={formOpen}
        onClose={() => setFormOpen(false)}
        title={editingRoom ? 'Edit Room' : 'Add Room'}
        size="sm"
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Room Name *</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g., Living Room"
              className="input-field"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Room Type</label>
              <select
                value={form.room_type}
                onChange={(e) => {
                  const chosen = ROOM_TYPES.find((r) => r.value === e.target.value);
                  setForm({ ...form, room_type: e.target.value, icon: chosen?.icon || 'Home' });
                }}
                className="input-field"
              >
                {ROOM_TYPES.map((rt) => (
                  <option key={rt.value} value={rt.value}>{rt.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-text">Floor</label>
              <input
                type="text"
                value={form.floor}
                onChange={(e) => setForm({ ...form, floor: e.target.value })}
                placeholder="Ground Floor"
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Optional description..."
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setFormOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              {editingRoom ? 'Save Changes' : 'Create Room'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Safe Delete Room Modal */}
      <Modal
        isOpen={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title={`Delete Room: ${deleteTarget?.name || ''}`}
        size="sm"
      >
        {deleteTarget && (
          <div className="space-y-4">
            {deleteTarget.device_count > 0 ? (
              <>
                <div className="flex items-start gap-2.5 rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-warning">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>
                    This room currently contains <strong>{deleteTarget.device_count}</strong> device(s).
                    Choose how to handle them before deleting (deletion policy enforcement).
                  </span>
                </div>
                <div className="space-y-2">
                  {otherRoomsForDelete.length > 0 && (
                    <label className="flex items-start gap-2.5 rounded-lg border border-border bg-bg p-3 text-xs cursor-pointer">
                      <input
                        type="radio"
                        name="deleteMode"
                        checked={deleteMode === 'reassign'}
                        onChange={() => setDeleteMode('reassign')}
                        className="mt-0.5 accent-primary"
                      />
                      <div className="flex-1">
                        <p className="font-medium text-text">Reassign devices to another room</p>
                        <select
                          value={targetRoomId}
                          onChange={(e) => setTargetRoomId(e.target.value)}
                          disabled={deleteMode !== 'reassign'}
                          className="input-field mt-2"
                        >
                          {otherRoomsForDelete.map((r) => (
                            <option key={r.id} value={r.id}>{r.name}</option>
                          ))}
                        </select>
                      </div>
                    </label>
                  )}
                  <label className="flex items-start gap-2.5 rounded-lg border border-error/30 bg-error/5 p-3 text-xs cursor-pointer">
                    <input
                      type="radio"
                      name="deleteMode"
                      checked={deleteMode === 'cascade'}
                      onChange={() => setDeleteMode('cascade')}
                      className="mt-0.5 accent-error"
                    />
                    <div>
                      <p className="font-medium text-error">Cascade delete devices</p>
                      <p className="text-muted mt-0.5">
                        Removes devices in this room. Historical DeviceLog audit records are preserved.
                      </p>
                    </div>
                  </label>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted">
                This room has no devices. Are you sure you want to permanently delete{' '}
                <strong className="text-text">{deleteTarget.name}</strong>?
              </p>
            )}
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setDeleteTarget(null)} className="btn-secondary">
                Cancel
              </button>
              <button onClick={handleConfirmDelete} disabled={deleting} className="btn-danger">
                {deleting && <Loader2 className="h-4 w-4 animate-spin" />}
                Confirm Delete
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
