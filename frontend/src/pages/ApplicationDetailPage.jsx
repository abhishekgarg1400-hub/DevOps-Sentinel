import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Play } from "lucide-react";
import { ResponseTimeChart } from "../charts/TelemetryCharts";
import { ErrorState, LoadingState, MetricCard } from "../components/CommonStates";
import { AppStatusBadge, IncidentStatusBadge, SeverityBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime, formatMs, formatShortTime } from "../utils/formatters";

export default function ApplicationDetailPage() {
  const { id } = useParams();
  const { canOperate } = useAuth();
  const [app, setApp] = useState(null);
  const [history, setHistory] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [appRes, histRes, incRes] = await Promise.all([
        api.get(`/applications/${id}`),
        api.get(`/monitoring/applications/${id}?hours=24&limit=80`),
        api.get("/incidents", { params: { application_id: id, limit: 20 } }),
      ]);
      setApp(appRes.data);
      setHistory(histRes.data);
      setIncidents(incRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleCheck = async () => {
    setChecking(true);
    try {
      await api.post(`/applications/${id}/check`);
      await loadDetail();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setChecking(false);
    }
  };

  if (loading && !app) return <LoadingState />;
  if (error && !app) return <ErrorState message={error} onRetry={loadDetail} />;

  const chartData = history
    .filter((r) => r.response_time_ms != null)
    .map((r) => ({ timeLabel: formatShortTime(r.checked_at), avg_response_time_ms: r.response_time_ms }));

  return (
    <div className="space-y-6">
      <Link to="/applications" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-cyan-300">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Applications
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-50">{app.name}</h1>
            <AppStatusBadge status={app.status} />
          </div>
          <p className="mt-1 font-mono text-xs text-cyan-400">{app.target_url}</p>
          {app.description && <p className="mt-2 max-w-2xl text-sm text-slate-400">{app.description}</p>}
        </div>
        {canOperate && (
          <button type="button" onClick={handleCheck} disabled={checking} className="btn-primary">
            <Play className="h-4 w-4" />
            {checking ? "Probing..." : "Run Health Check"}
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard title="Environment" value={app.environment} subtitle={`Interval: ${app.check_interval_seconds}s`} />
        <MetricCard title="Last Latency" value={formatMs(app.last_response_time_ms)} subtitle={`Threshold: ${app.response_time_threshold_ms} ms`} />
        <MetricCard title="Last HTTP Status" value={app.last_status_code ?? "—"} subtitle={`Expected: ${app.expected_status_codes}`} />
        <MetricCard title="Open Incidents" value={app.open_incident_count} subtitle={`${app.total_incident_count} total`} accent={app.open_incident_count > 0 ? "rose" : "emerald"} />
      </div>

      {app.last_error_message && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 p-4 text-sm text-rose-200">
          <strong>Latest Error:</strong> {app.last_error_message}
        </div>
      )}

      <ResponseTimeChart data={chartData} title="Response Time Trend (Last 24h)" />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-xl p-5">
          <h2 className="mb-3 text-base font-semibold text-slate-100">Recent Health Checks</h2>
          <div className="max-h-80 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="pb-2">Time</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2">Code</th>
                  <th className="pb-2">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {[...history].reverse().slice(0, 25).map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 text-slate-400">{formatDateTime(r.checked_at)}</td>
                    <td className="py-2"><AppStatusBadge status={r.status} /></td>
                    <td className="py-2 font-mono text-slate-200">{r.http_status_code ?? "ERR"}</td>
                    <td className="py-2 font-mono text-slate-300">{formatMs(r.response_time_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="glass-card rounded-xl p-5">
          <h2 className="mb-3 text-base font-semibold text-slate-100">Application Incidents</h2>
          {incidents.length === 0 ? (
            <p className="text-sm text-slate-400">No incidents recorded for this application.</p>
          ) : (
            <div className="space-y-3">
              {incidents.map((inc) => (
                <Link key={inc.id} to={`/incidents/${inc.id}`} className="block rounded-lg border border-slate-800 bg-obsidian-950/60 p-3 hover:border-slate-700">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-100">{inc.title}</span>
                    <SeverityBadge severity={inc.severity} />
                  </div>
                  <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
                    <span>{formatDateTime(inc.detected_at)}</span>
                    <IncidentStatusBadge status={inc.status} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
