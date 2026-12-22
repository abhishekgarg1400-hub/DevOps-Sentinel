import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/CommonStates";
import { SeverityBadge } from "../components/StatusBadge";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime } from "../utils/formatters";

export default function NotificationsPage() {
  const [items, setItems] = useState([]);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/notifications", { params: { unread_only: unreadOnly } });
      setItems(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const markRead = async (id) => {
    try {
      await api.put(`/notifications/${id}/read`);
      await loadNotifications();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const markAllRead = async () => {
    try {
      await api.post("/notifications/mark-all-read");
      await loadNotifications();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Notifications</h1>
          <p className="text-sm text-slate-400">Deduplicated in-app and optional SMTP email alert history</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setUnreadOnly((v) => !v)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              unreadOnly ? "bg-cyan-500 text-slate-950" : "border border-slate-700 text-slate-300"
            }`}
          >
            {unreadOnly ? "Showing Unread" : "Unread Only"}
          </button>
          <button type="button" onClick={markAllRead} className="btn-secondary text-xs">
            <CheckCheck className="h-3.5 w-3.5" /> Mark All Read
          </button>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={loadNotifications} />}
      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <div className="glass-card rounded-xl p-6">
          <EmptyState icon={Bell} title="No notifications" description="Alerts triggered by outages, recovery, or resource thresholds will appear here." />
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className={`glass-card flex flex-wrap items-start justify-between gap-4 rounded-xl p-4 ${
                n.is_read ? "opacity-75" : "border-cyan-500/40"
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  {!n.is_read && <span className="h-2 w-2 rounded-full bg-cyan-400" />}
                  <span className="text-sm font-semibold text-slate-100">{n.title}</span>
                  <SeverityBadge severity={n.severity} />
                  <span className="font-mono text-[10px] text-slate-500">{n.notification_type}</span>
                </div>
                <p className="text-xs text-slate-300">{n.message}</p>
                <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-500">
                  <span>{formatDateTime(n.created_at)}</span>
                  <span>Email: {n.email_sent ? "Sent" : "In-app only"}</span>
                  {n.incident_id && (
                    <Link to={`/incidents/${n.incident_id}`} className="font-medium text-cyan-400 hover:text-cyan-300">
                      View Incident #{n.incident_id}
                    </Link>
                  )}
                </div>
              </div>
              {!n.is_read && (
                <button type="button" onClick={() => markRead(n.id)} className="btn-secondary text-xs">
                  Mark Read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
