import React, { useCallback, useEffect, useState } from 'react';
import { Download, Info, Loader2, TrendingDown, TrendingUp, Zap, ChevronDown, ChevronUp } from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import api, { extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { downloadBlob } from '../utils/formatters';

const PIE_COLORS = ['#8BC7B1', '#A7B7E8', '#E6B66B', '#6EB39A', '#E47C7C', '#7C93C3'];

export default function EnergyPage() {
  const { showToast } = useToast();
  const [period, setPeriod] = useState('weekly');
  const [summary, setSummary] = useState(null);
  const [series, setSeries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showFormula, setShowFormula] = useState(false);

  const loadEnergy = useCallback(async () => {
    setLoading(true);
    try {
      const days = period === 'daily' ? 1 : period === 'monthly' ? 30 : 7;
      const [sumRes, dailyRes] = await Promise.all([
        api.get(`/energy/summary/?period=${period}`),
        api.get(`/energy/daily/?days=${days}`),
      ]);
      setSummary(sumRes.data);
      setSeries(dailyRes.data.series || []);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [period, showToast]);

  useEffect(() => {
    loadEnergy();
  }, [loadEnergy]);

  const exportCsv = async () => {
    try {
      const res = await api.get('/energy/export-csv/', { responseType: 'blob' });
      downloadBlob(res.data, 'smarthome_energy_estimates.csv');
      showToast('CSV exported.', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const currency = summary?.currency_symbol || '$';
  const totals = summary?.totals || {};
  const changePct = totals.period_change_percent || 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text">Energy Analytics</h1>
          <p className="mt-0.5 text-sm text-muted">
            Estimated Consumption (Simulated) · Tariff: {currency}
            {Number(summary?.tariff_per_kwh ?? 0.15).toFixed(4)} / kWh
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-border bg-card p-1">
            {['daily', 'weekly', 'monthly'].map((p) => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                className={`rounded-md px-3 py-1 text-xs font-medium capitalize transition ${
                  period === p ? 'bg-primary text-[#101318]' : 'text-muted hover:text-text'
                }`}
              >
                {p}
              </button>
            ))}
          </div>
          <button onClick={exportCsv} className="btn-secondary text-xs py-2">
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        </div>
      </div>

      {/* Collapsible Formula Disclosure */}
      <div className="rounded-xl border border-secondary/30 bg-secondary/5 overflow-hidden">
        <button
          onClick={() => setShowFormula((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-3 text-xs font-medium text-secondary"
        >
          <span className="inline-flex items-center gap-2">
            <Info className="h-4 w-4" />
            How Estimates Are Calculated (Simulated — Not Physical Meter Telemetry)
          </span>
          {showFormula ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {showFormula && (
          <div className="border-t border-secondary/20 px-4 py-3 text-xs text-muted space-y-1">
            <p className="font-mono text-text">
              Estimated energy (kWh) = Power (W) × Operating time (hours) ÷ 1,000
            </p>
            <p className="font-mono text-text">
              Estimated cost = Estimated energy (kWh) × Electricity tariff per kWh
            </p>
            <p>
              Ongoing active devices are included in live totals based on elapsed time since{' '}
              <code>last_turned_on_at</code>.
            </p>
          </div>
        )}
      </div>

      {loading ? (
        <div className="flex h-48 items-center justify-center text-sm text-muted gap-2">
          <Loader2 className="h-5 w-5 animate-spin text-primary" /> Calculating energy estimates...
        </div>
      ) : (
        <>
          {/* KPIs */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="surface-card">
              <p className="text-xs text-muted">Estimated Energy</p>
              <p className="mt-1.5 text-2xl font-bold text-text">
                {Number(totals.energy_kwh ?? 0).toFixed(2)}{' '}
                <span className="text-sm font-medium text-muted">kWh</span>
              </p>
              <p className="mt-1 text-xs text-muted">
                {Number(totals.duration_hours ?? 0).toFixed(1)} operating hrs
              </p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">Estimated Cost</p>
              <p className="mt-1.5 text-2xl font-bold text-primary">
                {currency}
                {Number(totals.estimated_cost ?? 0).toFixed(2)}
              </p>
              <p className="mt-1 text-xs text-muted">At user tariff rate</p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">Highest Consumer</p>
              <p className="mt-1.5 truncate text-lg font-bold text-text">
                {summary?.highest_consumer?.device_name || '—'}
              </p>
              <p className="mt-1 text-xs text-muted">
                {summary?.highest_consumer
                  ? `${Number(summary.highest_consumer.energy_kwh).toFixed(2)} kWh`
                  : 'No records'}
              </p>
            </div>
            <div className="surface-card">
              <p className="text-xs text-muted">vs. Previous Period</p>
              <p
                className={`mt-1.5 flex items-center gap-1.5 text-2xl font-bold ${
                  changePct > 0 ? 'text-warning' : 'text-success'
                }`}
              >
                {changePct > 0 ? <TrendingUp className="h-5 w-5" /> : <TrendingDown className="h-5 w-5" />}
                {changePct > 0 ? `+${changePct}%` : `${changePct}%`}
              </p>
              <p className="mt-1 text-xs text-muted">
                Prev: {Number(totals.previous_period_kwh ?? 0).toFixed(2)} kWh
              </p>
            </div>
          </div>

          {/* Insights */}
          {summary?.insights?.length > 0 && (
            <div className="surface-card py-4">
              <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold text-text">
                <Zap className="h-4 w-4 text-primary" /> Energy Insights
              </h2>
              <ul className="space-y-1 text-xs text-muted list-disc pl-5">
                {summary.insights.map((ins, i) => (
                  <li key={i}>{ins}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Trend Chart */}
          <div className="surface-card">
            <h2 className="mb-4 text-base font-semibold text-text">Consumption Trend (kWh)</h2>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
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
                    formatter={(val) => [`${Number(val).toFixed(3)} kWh`, 'Estimated']}
                  />
                  <Area type="monotone" dataKey="energy_kwh" stroke="#8BC7B1" strokeWidth={2} fill="url(#trendGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Room BarChart + Category Donut */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <div className="surface-card">
              <h2 className="mb-4 text-base font-semibold text-text">Breakdown by Room</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary?.by_room || []} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--color-border))" vertical={false} />
                    <XAxis dataKey="room_name" tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fill: 'rgb(var(--color-muted))', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgb(var(--color-card))',
                        border: '1px solid rgb(var(--color-border))',
                        borderRadius: '8px',
                        color: 'rgb(var(--color-text))',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="energy_kwh" fill="#A7B7E8" radius={[6, 6, 0, 0]} name="Est. kWh" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="surface-card">
              <h2 className="mb-4 text-base font-semibold text-text">Breakdown by Category</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={summary?.by_category || []}
                      dataKey="energy_kwh"
                      nameKey="category_name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={90}
                      paddingAngle={2}
                    >
                      {(summary?.by_category || []).map((_, idx) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'rgb(var(--color-card))',
                        border: '1px solid rgb(var(--color-border))',
                        borderRadius: '8px',
                        color: 'rgb(var(--color-text))',
                        fontSize: '12px',
                      }}
                      formatter={(val) => [`${Number(val).toFixed(2)} kWh`, 'Estimated']}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap justify-center gap-3 text-[11px] text-muted">
                {(summary?.by_category || []).map((c, idx) => (
                  <span key={c.category_name} className="inline-flex items-center gap-1.5">
                    <span
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                    />
                    {c.category_name}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
