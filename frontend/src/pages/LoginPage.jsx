import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Home, Eye, EyeOff, Loader2, Shield, User as UserIcon, AlertCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../services/api';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/dashboard';

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!username.trim() || !password) {
      setError('Please enter both your username/email and password.');
      return;
    }
    setSubmitting(true);
    try {
      const user = await login(username.trim(), password);
      navigate(user.role === 'ADMIN' && from === '/dashboard' ? '/dashboard' : from, { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, 'Invalid credentials. Please try again.'));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemoUser = () => {
    setUsername('demo_user');
    setPassword('User@12345');
    setError('');
  };

  const fillDemoAdmin = () => {
    setUsername('admin');
    setPassword('Admin@12345');
    setError('');
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-md liquid-spring-in">
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary text-white shadow-glow-primary">
            <Home className="h-7 w-7 stroke-[2.2]" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-text">SmartHome</h1>
          <p className="mt-1 text-sm text-muted">
            Intelligent Home Automation & Device Management
          </p>
        </div>

        <div className="rounded-3xl liquid-glass-elevated p-6 sm:p-7">
          <h2 className="text-lg font-semibold text-text">Sign in to your account</h2>
          <p className="mt-1 text-xs text-muted">
            Control simulated devices, schedules, and energy analytics.
          </p>

          {error && (
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-error/40 bg-error/10 px-3 py-2.5 text-xs text-error">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-text">
                Username or Email
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="demo_user or user@smarthome.com"
                className="input-field"
                autoComplete="username"
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="block text-xs font-medium text-text">Password</label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-primary hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="input-field pr-10"
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-text"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          {/* One-click Demo Helpers for Live Defense */}
          <div className="mt-5 border-t border-border pt-4">
            <p className="mb-2.5 text-[11px] font-medium uppercase tracking-wider text-muted text-center">
              Quick Demo Credentials
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={fillDemoUser}
                className="btn-secondary py-1.5 text-xs"
              >
                <UserIcon className="h-3.5 w-3.5 text-primary" />
                Fill Demo User
              </button>
              <button
                type="button"
                onClick={fillDemoAdmin}
                className="btn-secondary py-1.5 text-xs"
              >
                <Shield className="h-3.5 w-3.5 text-secondary" />
                Fill Demo Admin
              </button>
            </div>
          </div>
        </div>

        <p className="mt-5 text-center text-xs text-muted">
          Don&apos;t have an account?{' '}
          <Link to="/register" className="font-medium text-primary hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
