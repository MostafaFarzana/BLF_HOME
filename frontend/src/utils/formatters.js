import {
  Sofa,
  Bed,
  Utensils,
  Bath,
  Laptop,
  Car,
  Trees,
  Home,
  Lightbulb,
  Fan,
  AirVent,
  Plug,
  ShieldCheck,
  Cpu,
  Sunrise,
  Moon,
  Sparkles,
  Power,
} from 'lucide-react';

export const ICON_MAP = {
  Sofa,
  Bed,
  Utensils,
  Bath,
  Laptop,
  Car,
  Trees,
  Home,
  Lightbulb,
  Fan,
  AirVent,
  Plug,
  ShieldCheck,
  Cpu,
  Sunrise,
  Moon,
  Sparkles,
  Power,
};

export function getRoomIcon(iconName, roomType) {
  if (iconName && ICON_MAP[iconName]) return ICON_MAP[iconName];
  const fallback = {
    LIVING_ROOM: Sofa,
    BEDROOM: Bed,
    KITCHEN: Utensils,
    BATHROOM: Bath,
    OFFICE: Laptop,
    GARAGE: Car,
    OUTDOOR: Trees,
    OTHER: Home,
  };
  return fallback[roomType] || Home;
}

export function getDeviceIcon(deviceType) {
  const map = {
    LIGHT: Lightbulb,
    FAN: Fan,
    AC: AirVent,
    SMART_PLUG: Plug,
    OTHER: Cpu,
  };
  return map[deviceType] || Cpu;
}

export function formatTemperature(tempC, unit = 'C') {
  if (tempC === null || tempC === undefined) return '—';
  const num = Number(tempC);
  if (unit === 'F') {
    return `${Math.round((num * 9) / 5 + 32)}°F`;
  }
  return `${num}°C`;
}

export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return isoString;
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelativeTime(isoString) {
  if (!isoString) return 'Never';
  const diffSec = Math.floor((Date.now() - new Date(isoString).getTime()) / 1000);
  if (diffSec < 60) return 'Just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

export function downloadBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
