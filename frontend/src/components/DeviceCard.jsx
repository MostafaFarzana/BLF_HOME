import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Power,
  Star,
  Wifi,
  WifiOff,
  Loader2,
  Zap,
  AlertTriangle,
  Minus,
  Plus,
  ExternalLink,
  RotateCw,
} from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { formatRelativeTime, formatTemperature, getDeviceIcon } from '../utils/formatters';

const AC_MODES = ['cool', 'heat', 'dry', 'fan', 'auto'];
const AC_FAN_SPEEDS = ['low', 'medium', 'high', 'auto'];
const COLOR_PRESETS = ['#FFFFFF', '#FFD8A8', '#FFE8B6', '#A7B7E8', '#8BC7B1'];

export default function DeviceCard({
  device,
  onUpdated,
  selected = false,
  onToggleSelect,
  selectable = false,
  compact = false,
}) {
  const { settings } = useAuth();
  const { showToast } = useToast();
  const [busy, setBusy] = useState(false);
  const [offlineMsg, setOfflineMsg] = useState('');
  const [localBrightness, setLocalBrightness] = useState(device.current_state?.brightness ?? 80);
  const [localColorTemp, setLocalColorTemp] = useState(device.current_state?.color_temp ?? 4000);

  useEffect(() => {
    setLocalBrightness(device.current_state?.brightness ?? 80);
    setLocalColorTemp(device.current_state?.color_temp ?? 4000);
  }, [device.current_state?.brightness, device.current_state?.color_temp]);

  const Icon = getDeviceIcon(device.device_type);
  const isOffline = device.connection_status === 'OFFLINE';
  const tempUnit = settings?.temperature_unit || 'C';

  const sendControl = async (payload) => {
    setBusy(true);
    setOfflineMsg('');
    try {
      const res = await api.post(`/devices/${device.id}/control/`, payload);
      onUpdated?.(res.data.device);
      showToast(`${device.name} updated.`, 'success', 2000);
    } catch (err) {
      const msg = extractErrorMessage(err, 'Failed to control device.');
      if (err?.response?.status === 409) {
        setOfflineMsg(msg);
      }
      showToast(msg, 'error');
    } finally {
      setBusy(false);
    }
  };

  const toggleFavorite = async () => {
    try {
      const res = await api.patch(`/devices/${device.id}/`, {
        is_favorite: !device.is_favorite,
      });
      onUpdated?.(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const toggleConnection = async () => {
    setBusy(true);
    setOfflineMsg('');
    try {
      const res = await api.post(`/devices/${device.id}/simulate-connection/`);
      onUpdated?.(res.data.device);
      showToast(
        `${device.name} is now simulated ${res.data.device.connection_status}.`,
        res.data.device.connection_status === 'ONLINE' ? 'success' : 'warning'
      );
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className={`liquid-glass rounded-3xl transition-all duration-300 ease-spring hover:-translate-y-0.5 ${
        isOffline
          ? 'border-warning/45 shadow-[0_14px_40px_-10px_rgba(0,0,0,0.42),0_0_24px_-8px_rgb(var(--color-warning)/0.35)]'
          : device.is_on
          ? 'border-primary/45 shadow-[0_14px_40px_-10px_rgba(0,0,0,0.42),0_0_28px_-8px_rgb(var(--color-primary)/0.38)]'
          : ''
      } p-4 sm:p-5 flex flex-col gap-3`}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-3 min-w-0">
          {selectable && (
            <input
              type="checkbox"
              checked={selected}
              onChange={() => onToggleSelect?.(device.id)}
              className="mt-1 h-4 w-4 rounded border-border accent-primary cursor-pointer"
              aria-label={`Select ${device.name}`}
            />
          )}
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl transition-all duration-300 ${
              isOffline
                ? 'bg-warning/20 text-warning shadow-[0_0_16px_-4px_rgb(var(--color-warning)/0.5)]'
                : device.is_on
                ? 'bg-primary/20 text-primary shadow-[0_0_18px_-4px_rgb(var(--color-primary)/0.55)]'
                : 'bg-white/10 text-muted'
            }`}
          >
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <Link
              to={`/devices/${device.id}`}
              className="inline-flex items-center gap-1 truncate text-sm font-semibold text-text hover:text-primary"
            >
              <span className="truncate">{device.name}</span>
              <ExternalLink className="h-3 w-3 shrink-0 opacity-60" />
            </Link>
            <p className="truncate text-xs text-muted">{device.room_name}</p>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <button
            onClick={toggleFavorite}
            className={`rounded-lg p-1.5 transition hover:bg-card-hover ${
              device.is_favorite ? 'text-warning' : 'text-muted'
            }`}
            title={device.is_favorite ? 'Unpin favorite' : 'Pin to favorites'}
          >
            <Star className={`h-4 w-4 ${device.is_favorite ? 'fill-warning' : ''}`} />
          </button>
          <button
            onClick={() => sendControl({ is_on: !device.is_on })}
            disabled={busy}
            className={`liquid-button flex h-9 w-9 items-center justify-center rounded-full border ${
              device.is_on && !isOffline
                ? 'border-primary/60 bg-primary text-[#0a1018] shadow-glow-primary'
                : 'border-white/15 bg-white/10 text-muted hover:border-primary/40 hover:text-text'
            }`}
            title={device.is_on ? 'Turn Off' : 'Turn On'}
            aria-label={`Toggle power for ${device.name}`}
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Power className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Status Badges */}
      <div className="flex flex-wrap items-center gap-2 text-[11px]">
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
            isOffline
              ? 'bg-warning/15 text-warning'
              : device.is_on
              ? 'bg-primary/15 text-primary'
              : 'bg-bg text-muted'
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isOffline ? 'bg-warning' : device.is_on ? 'bg-primary' : 'bg-muted'
            }`}
          />
          {isOffline ? 'Offline' : device.is_on ? 'Active' : 'Standby'}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full bg-bg px-2 py-0.5 text-muted">
          <Zap className="h-3 w-3" /> {Number(device.power_rating_watts)} W
        </span>
        <button
          onClick={toggleConnection}
          disabled={busy}
          className="ml-auto inline-flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-[11px] text-muted hover:border-secondary/60 hover:text-text"
          title="Toggle simulated ONLINE / OFFLINE connection status"
        >
          {isOffline ? <WifiOff className="h-3 w-3 text-warning" /> : <Wifi className="h-3 w-3 text-success" />}
          {isOffline ? 'Set Online' : 'Set Offline'}
        </button>
      </div>

      {/* Offline Rejection Banner */}
      {(isOffline || offlineMsg) && (
        <div className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
          <span>
            {offlineMsg || 'Simulated offline — control commands are rejected until reconnected.'}
          </span>
        </div>
      )}

      {/* Type-Specific Interactive Controls */}
      {!compact && device.device_type === 'LIGHT' && (
        <div className="space-y-3 border-t border-border pt-3">
          <div>
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="text-muted">Brightness</span>
              <span className="font-medium text-text">{localBrightness}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              value={localBrightness}
              onChange={(e) => setLocalBrightness(Number(e.target.value))}
              onMouseUp={() => sendControl({ brightness: localBrightness })}
              onTouchEnd={() => sendControl({ brightness: localBrightness })}
              onKeyUp={() => sendControl({ brightness: localBrightness })}
              disabled={busy}
              className="w-full cursor-pointer"
            />
          </div>
          <div>
            <div className="mb-1 flex items-center justify-between text-xs">
              <span className="text-muted">Color Temp</span>
              <span className="font-medium text-text">{localColorTemp} K</span>
            </div>
            <input
              type="range"
              min={2000}
              max={6500}
              step={100}
              value={localColorTemp}
              onChange={(e) => setLocalColorTemp(Number(e.target.value))}
              onMouseUp={() => sendControl({ color_temp: localColorTemp })}
              onTouchEnd={() => sendControl({ color_temp: localColorTemp })}
              disabled={busy}
              className="w-full cursor-pointer"
            />
          </div>
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted">Preset</span>
            <div className="flex items-center gap-1.5">
              {COLOR_PRESETS.map((hex) => (
                <button
                  key={hex}
                  onClick={() => sendControl({ color: hex })}
                  disabled={busy}
                  className={`h-5 w-5 rounded-full border transition ${
                    (device.current_state?.color || '').toUpperCase() === hex
                      ? 'border-primary ring-2 ring-primary/40'
                      : 'border-border'
                  }`}
                  style={{ backgroundColor: hex }}
                  title={`Set color ${hex}`}
                />
              ))}
            </div>
          </div>
        </div>
      )}

      {!compact && device.device_type === 'FAN' && (
        <div className="space-y-3 border-t border-border pt-3">
          <div>
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="text-muted">Fan Speed</span>
              <span className="font-medium text-text">Level {device.current_state?.speed ?? 1} / 5</span>
            </div>
            <div className="grid grid-cols-5 gap-1.5">
              {[1, 2, 3, 4, 5].map((spd) => (
                <button
                  key={spd}
                  onClick={() => sendControl({ speed: spd })}
                  disabled={busy}
                  className={`rounded-md py-1.5 text-xs font-medium border transition ${
                    device.current_state?.speed === spd
                      ? 'border-primary bg-primary/15 text-primary'
                      : 'border-border bg-bg text-muted hover:text-text'
                  }`}
                >
                  {spd}
                </button>
              ))}
            </div>
          </div>
          <div className="flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-1.5 text-muted">
              <RotateCw className="h-3.5 w-3.5" /> Oscillation
            </span>
            <button
              onClick={() => sendControl({ oscillation: !device.current_state?.oscillation })}
              disabled={busy}
              className={`rounded-full px-3 py-1 font-medium transition ${
                device.current_state?.oscillation
                  ? 'bg-primary/15 text-primary'
                  : 'bg-bg text-muted border border-border'
              }`}
            >
              {device.current_state?.oscillation ? 'On' : 'Off'}
            </button>
          </div>
        </div>
      )}

      {!compact && device.device_type === 'AC' && (
        <div className="space-y-3 border-t border-border pt-3">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted">Target Temp</span>
            <div className="flex items-center gap-2">
              <button
                onClick={() =>
                  sendControl({
                    temperature: Math.max(16, (device.current_state?.temperature ?? 22) - 1),
                  })
                }
                disabled={busy}
                className="flex h-7 w-7 items-center justify-center rounded-md border border-border bg-bg text-text hover:bg-card-hover"
                aria-label="Decrease temperature"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-[52px] text-center text-sm font-semibold text-text">
                {formatTemperature(device.current_state?.temperature ?? 22, tempUnit)}
              </span>
              <button
                onClick={() =>
                  sendControl({
                    temperature: Math.min(30, (device.current_state?.temperature ?? 22) + 1),
                  })
                }
                disabled={busy}
                className="flex h-7 w-7 items-center justify-center rounded-md border border-border bg-bg text-text hover:bg-card-hover"
                aria-label="Increase temperature"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
          <div>
            <p className="mb-1 text-xs text-muted">Mode</p>
            <div className="grid grid-cols-5 gap-1">
              {AC_MODES.map((m) => (
                <button
                  key={m}
                  onClick={() => sendControl({ mode: m })}
                  disabled={busy}
                  className={`rounded-md py-1 text-[11px] font-medium capitalize border transition ${
                    device.current_state?.mode === m
                      ? 'border-secondary bg-secondary/15 text-secondary'
                      : 'border-border bg-bg text-muted hover:text-text'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="text-muted">Fan</span>
            <select
              value={device.current_state?.fan_speed || 'auto'}
              onChange={(e) => sendControl({ fan_speed: e.target.value })}
              disabled={busy}
              className="rounded-md border border-border bg-bg px-2 py-1 text-xs text-text focus:border-primary focus:outline-none"
            >
              {AC_FAN_SPEEDS.map((fs) => (
                <option key={fs} value={fs}>
                  {fs.charAt(0).toUpperCase() + fs.slice(1)}
                </option>
              ))}
            </select>
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="mt-auto flex items-center justify-between border-t border-border/60 pt-2 text-[11px] text-muted">
        <span className="capitalize">{device.device_type.replace('_', ' ').toLowerCase()}</span>
        <span>Updated {formatRelativeTime(device.last_updated_at)}</span>
      </div>
    </div>
  );
}
