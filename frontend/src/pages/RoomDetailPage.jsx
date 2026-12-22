import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2, Zap } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import DeviceCard from '../components/DeviceCard';
import { getRoomIcon } from '../utils/formatters';

export default function RoomDetailPage() {
  const { id } = useParams();
  const { showToast } = useToast();
  const [room, setRoom] = useState(null);
  const [devices, setDevices] = useState([]);
  const [roomEnergy, setRoomEnergy] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    try {
      const [roomRes, devRes, energyRes] = await Promise.all([
        api.get(`/rooms/${id}/`),
        api.get(`/devices/?room=${id}&page_size=100`),
        api.get('/energy/summary/?period=weekly'),
      ]);
      setRoom(roomRes.data);
      setDevices(devRes.data.results || []);
      const found = (energyRes.data.by_room || []).find(
        (r) => r.room_name === roomRes.data.name
      );
      setRoomEnergy({
        ...(found || { energy_kwh: 0, estimated_cost: 0 }),
        currency: energyRes.data.currency_symbol || '$',
      });
    } catch (err) {
      showToast(extractErrorMessage(err, 'Failed to load room details.'), 'error');
    } finally {
      setLoading(false);
    }
  }, [id, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) {
    return (
      <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
        <Loader2 className="h-5 w-5 animate-spin text-primary" /> Loading room...
      </div>
    );
  }

  if (!room) {
    return (
      <div className="surface-card text-center py-10">
        <p className="text-sm text-muted">Room not found.</p>
        <Link to="/rooms" className="btn-secondary mt-4 text-xs">Back to Rooms</Link>
      </div>
    );
  }

  const RoomIcon = getRoomIcon(room.icon, room.room_type);

  return (
    <div className="space-y-6">
      <Link to="/rooms" className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-primary">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Rooms
      </Link>

      <div className="surface-card flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-secondary/15 text-secondary">
            <RoomIcon className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-text">{room.name}</h1>
            <p className="text-xs text-muted">
              {room.floor} · {room.room_type.replace('_', ' ')} · {room.device_count} devices ({room.active_device_count} active)
            </p>
          </div>
        </div>
        {roomEnergy && (
          <div className="flex items-center gap-2 rounded-lg border border-border bg-bg px-4 py-2.5 text-xs">
            <Zap className="h-4 w-4 text-primary" />
            <div>
              <p className="font-semibold text-text">
                {Number(roomEnergy.energy_kwh).toFixed(2)} kWh ({roomEnergy.currency}
                {Number(roomEnergy.estimated_cost).toFixed(2)})
              </p>
              <p className="text-[10px] text-muted">Est. 7-day simulated usage</p>
            </div>
          </div>
        )}
      </div>

      {devices.length === 0 ? (
        <div className="surface-card text-center py-10 text-sm text-muted">
          No devices assigned to this room yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {devices.map((dev) => (
            <DeviceCard
              key={dev.id}
              device={dev}
              onUpdated={(updated) => {
                setDevices((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
