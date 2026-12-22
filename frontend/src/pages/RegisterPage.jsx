import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Home, Eye, EyeOff, Loader2, AlertCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../services/api';

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    phone_number: '',
    password: '',
    password_confirm: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const update = (field) => (e) => setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.password_confirm) {
      setError('Passwords do not match.');
      return;
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    setSubmitting(true);
    try {
      await register(form);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, 'Registration failed. Please check your inputs.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-md liquid-spring-in">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary text-white shadow-glow-primary">
            <Home className="h-7 w-7 stroke-[2.2]" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Create Account</h1>
          <p className="mt-1 text-sm text-muted">Join SmartHome to automate your space</p>
        </div>

        <div className="rounded-3xl liquid-glass-elevated p-6 sm:p-7">
          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-error/40 bg-error/10 px-3 py-2.5 text-xs text-error">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-text">First Name</label>
                <input
                  type="text"
                  value={form.first_name}
                  onChange={update('first_name')}
                  placeholder="Alex"
                  className="input-field"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-text">Last Name</label>
                <input
                  type="text"
                  value={form.last_name}
                  onChange={update('last_name')}
                  placeholder="Rahman"
                  className="input-field"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-text">Username *</label>
              <input
                type="text"
                required
                value={form.username}
                onChange={update('username')}
                placeholder="alex_home"
                className="input-field"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-text">Email *</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={update('email')}
                placeholder="alex@example.com"
                className="input-field"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-text">Phone Number</label>
              <input
                type="text"
                value={form.phone_number}
                onChange={update('phone_number')}
                placeholder="+1-555-0142"
                className="input-field"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-text">Password *</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={form.password}
                  onChange={update('password')}
                  placeholder="Minimum 8 characters"
                  className="input-field pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-text"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-text">Confirm Password *</label>
              <input
                type={showPassword ? 'text' : 'password'}
                required
                value={form.password_confirm}
                onChange={update('password_confirm')}
                placeholder="Re-enter password"
                className="input-field"
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5 mt-2">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              {submitting ? 'Creating account...' : 'Create Account'}
            </button>
          </form>
        </div>

        <p className="mt-5 text-center text-xs text-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
