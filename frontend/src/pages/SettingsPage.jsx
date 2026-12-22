import React, { useState } from 'react';
import { Save, Loader2, Sun, Moon, Shield, Bell, User as UserIcon } from 'lucide-react';
import api, { extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const TIMEZONES = ['UTC', 'Asia/Dhaka', 'America/New_York', 'America/Los_Angeles', 'Europe/London', 'Asia/Tokyo'];

export default function SettingsPage() {
  const { user, setUser, settings, setSettings } = useAuth();
  const { showToast } = useToast();

  const [profile, setProfile] = useState({
    first_name: user?.first_name || '',
    last_name: user?.last_name || '',
    email: user?.email || '',
    phone_number: user?.phone_number || '',
  });
  const [savingProfile, setSavingProfile] = useState(false);

  const [prefs, setPrefs] = useState({
    theme: settings?.theme || 'dark',
    timezone: settings?.timezone || 'UTC',
    temperature_unit: settings?.temperature_unit || 'C',
    currency_symbol: settings?.currency_symbol || '$',
    electricity_tariff_per_kwh: settings?.electricity_tariff_per_kwh || '0.1500',
    notify_schedule_runs: settings?.notify_schedule_runs ?? true,
    notify_offline_alerts: settings?.notify_offline_alerts ?? true,
    notify_security_events: settings?.notify_security_events ?? true,
  });
  const [savingPrefs, setSavingPrefs] = useState(false);

  const [pwForm, setPwForm] = useState({
    current_password: '',
    new_password: '',
    new_password_confirm: '',
  });
  const [savingPw, setSavingPw] = useState(false);

  const saveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const res = await api.patch('/auth/profile/', profile);
      setUser(res.data);
      showToast('Profile updated successfully.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSavingProfile(false);
    }
  };

  const savePreferences = async (e) => {
    e.preventDefault();
    setSavingPrefs(true);
    try {
      const res = await api.patch('/settings/', prefs);
      setSettings(res.data);
      showToast('Preferences saved.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSavingPrefs(false);
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    if (pwForm.new_password !== pwForm.new_password_confirm) {
      showToast('New passwords do not match.', 'error');
      return;
    }
    setSavingPw(true);
    try {
      await api.post('/auth/change-password/', pwForm);
      setPwForm({ current_password: '', new_password: '', new_password_confirm: '' });
      showToast('Password updated successfully.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-text">Settings &amp; Profile</h1>
        <p className="mt-0.5 text-sm text-muted">
          Manage your personal profile, appearance theme, regional units, and security
        </p>
      </div>

      {/* Profile */}
      <form onSubmit={saveProfile} className="surface-card space-y-4">
        <h2 className="flex items-center gap-2 text-base font-semibold text-text">
          <UserIcon className="h-4 w-4 text-primary" /> Profile Information
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">First Name</label>
            <input
              type="text"
              value={profile.first_name}
              onChange={(e) => setProfile({ ...profile, first_name: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Last Name</label>
            <input
              type="text"
              value={profile.last_name}
              onChange={(e) => setProfile({ ...profile, last_name: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Email</label>
            <input
              type="email"
              value={profile.email}
              onChange={(e) => setProfile({ ...profile, email: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Phone Number</label>
            <input
              type="text"
              value={profile.phone_number}
              onChange={(e) => setProfile({ ...profile, phone_number: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="submit" disabled={savingProfile} className="btn-primary text-xs">
            {savingProfile ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Profile
          </button>
        </div>
      </form>

      {/* Appearance & Regional */}
      <form onSubmit={savePreferences} className="surface-card space-y-5">
        <h2 className="flex items-center gap-2 text-base font-semibold text-text">
          <Sun className="h-4 w-4 text-primary" /> Appearance &amp; Regional Units
        </h2>

        <div>
          <label className="mb-2 block text-xs font-medium text-text">Theme</label>
          <div className="grid grid-cols-2 gap-3 max-w-sm">
            <button
              type="button"
              onClick={() => setPrefs({ ...prefs, theme: 'dark' })}
              className={`flex items-center justify-center gap-2 rounded-lg border px-4 py-2.5 text-xs font-medium transition ${
                prefs.theme === 'dark' ? 'border-primary bg-primary/15 text-primary' : 'border-border bg-bg text-muted'
              }`}
            >
              <Moon className="h-4 w-4" /> Dark Theme
            </button>
            <button
              type="button"
              onClick={() => setPrefs({ ...prefs, theme: 'light' })}
              className={`flex items-center justify-center gap-2 rounded-lg border px-4 py-2.5 text-xs font-medium transition ${
                prefs.theme === 'light' ? 'border-primary bg-primary/15 text-primary' : 'border-border bg-bg text-muted'
              }`}
            >
              <Sun className="h-4 w-4" /> Light Theme
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Timezone</label>
            <select
              value={prefs.timezone}
              onChange={(e) => setPrefs({ ...prefs, timezone: e.target.value })}
              className="input-field"
            >
              {TIMEZONES.map((tz) => <option key={tz} value={tz}>{tz}</option>)}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Temperature Unit</label>
            <select
              value={prefs.temperature_unit}
              onChange={(e) => setPrefs({ ...prefs, temperature_unit: e.target.value })}
              className="input-field"
            >
              <option value="C">Celsius (°C)</option>
              <option value="F">Fahrenheit (°F)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Currency Symbol</label>
            <input
              type="text"
              maxLength={8}
              value={prefs.currency_symbol}
              onChange={(e) => setPrefs({ ...prefs, currency_symbol: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Tariff / kWh</label>
            <input
              type="number"
              step="0.0001"
              min="0"
              value={prefs.electricity_tariff_per_kwh}
              onChange={(e) => setPrefs({ ...prefs, electricity_tariff_per_kwh: e.target.value })}
              className="input-field"
            />
          </div>
        </div>

        <div className="border-t border-border pt-4 space-y-2.5">
          <p className="flex items-center gap-2 text-xs font-semibold text-text">
            <Bell className="h-3.5 w-3.5 text-secondary" /> Notification Preferences
          </p>
          {[
            { key: 'notify_schedule_runs', label: 'Schedule execution outcomes' },
            { key: 'notify_offline_alerts', label: 'Offline device alerts' },
            { key: 'notify_security_events', label: 'Security & account status events' },
          ].map(({ key, label }) => (
            <label key={key} className="flex items-center gap-2.5 text-xs text-muted cursor-pointer">
              <input
                type="checkbox"
                checked={prefs[key]}
                onChange={(e) => setPrefs({ ...prefs, [key]: e.target.checked })}
                className="accent-primary"
              />
              {label}
            </label>
          ))}
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={savingPrefs} className="btn-primary text-xs">
            {savingPrefs ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Preferences
          </button>
        </div>
      </form>

      {/* Security / Change Password */}
      <form onSubmit={changePassword} className="surface-card space-y-4">
        <h2 className="flex items-center gap-2 text-base font-semibold text-text">
          <Shield className="h-4 w-4 text-primary" /> Change Password
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Current Password</label>
            <input
              type="password"
              required
              value={pwForm.current_password}
              onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={pwForm.new_password}
              onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-text">Confirm New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={pwForm.new_password_confirm}
              onChange={(e) => setPwForm({ ...pwForm, new_password_confirm: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="submit" disabled={savingPw} className="btn-secondary text-xs">
            {savingPw && <Loader2 className="h-4 w-4 animate-spin" />}
            Update Password
          </button>
        </div>
      </form>
    </div>
  );
}
