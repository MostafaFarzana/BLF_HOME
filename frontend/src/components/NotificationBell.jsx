import React, { useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck, AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-react';
import api from '../services/api';
import { formatRelativeTime } from '../utils/formatters';

export default function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef(null);

  const fetchNotifications = async () => {
    setLoading(true);
    try {
      const res = await api.get('/notifications/?page_size=12');
      setItems(res.data.results || []);
      setUnread(res.data.unread_count || 0);
    } catch {
      // silent
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications();
    const interval = setInterval(fetchNotifications, 45000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const markRead = async (id) => {
    try {
      await api.post(`/notifications/${id}/read/`);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      setUnread((prev) => Math.max(0, prev - 1));
    } catch {
      // ignore
    }
  };

  const markAllRead = async () => {
    try {
      await api.post('/notifications/read-all/');
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnread(0);
    } catch {
      // ignore
    }
  };

  const levelIcon = (level) => {
    switch (level) {
      case 'WARNING':
        return <AlertTriangle className="h-4 w-4 text-warning shrink-0" />;
      case 'ERROR':
        return <XCircle className="h-4 w-4 text-error shrink-0" />;
      case 'SUCCESS':
        return <CheckCircle2 className="h-4 w-4 text-success shrink-0" />;
      default:
        return <Info className="h-4 w-4 text-secondary shrink-0" />;
    }
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) fetchNotifications();
        }}
        className="liquid-button relative rounded-full border border-white/15 bg-white/10 p-2 text-muted hover:bg-white/20 hover:text-text"
        aria-label="Notifications"
      >
        <Bell className="h-4 w-4" />
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-warning px-1 text-[10px] font-bold text-[#101318]">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-3 w-80 sm:w-96 rounded-3xl liquid-glass-elevated z-50 overflow-hidden liquid-spring-in">
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
            <div>
              <h3 className="text-sm font-semibold text-text">Notifications</h3>
              <p className="text-xs text-muted">{unread} unread alert{unread === 1 ? '' : 's'}</p>
            </div>
            {unread > 0 && (
              <button
                onClick={markAllRead}
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
              >
                <CheckCheck className="h-3.5 w-3.5" /> Mark all read
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto divide-y divide-border">
            {loading && items.length === 0 ? (
              <div className="p-6 text-center text-xs text-muted">Loading alerts...</div>
            ) : items.length === 0 ? (
              <div className="p-6 text-center text-xs text-muted">No notifications yet.</div>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  onClick={() => !n.is_read && markRead(n.id)}
                  className={`flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-card-hover ${
                    n.is_read ? 'opacity-70' : 'bg-primary/5'
                  }`}
                >
                  <div className="mt-0.5">{levelIcon(n.level)}</div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-text">{n.title}</p>
                      <span className="text-[11px] text-muted shrink-0">
                        {formatRelativeTime(n.created_at)}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-muted line-clamp-2">{n.message}</p>
                  </div>
                  {!n.is_read && (
                    <span className="mt-1.5 h-2 w-2 rounded-full bg-primary shrink-0" />
                  )}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
