import { useCallback, useEffect, useState } from "react";
import { Download, Info } from "lucide-react";
import {
  AvailabilityChart,
  ErrorRateChart,
  ResponseTimeChart,
} from "../charts/TelemetryCharts";
import { ErrorState, LoadingState, MetricCard } from "../components/CommonStates";
import { api, downloadCsvEndpoint, extractErrorMessage } from "../services/api";
import { formatDurationSeconds, formatMs } from "../utils/formatters";

export default function AnalyticsPage() {
  const [range, setRange] = useState("24h");
  const [overview, setOverview] = useState(null);
  const [series, setSeries] = useState([]);
  const [incStats, setIncStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ovRes, upRes, incRes] = await Promise.all([
        api.get("/analytics/overview", { params: { range } }),
        api.get("/analytics/uptime", { params: { range } }),
        api.get("/analytics/incidents", { params: { range } }),
      ]);
      setOverview(ovRes.data);
      setSeries(upRes.data.map((pt) => ({ ...pt, timeLabel: pt.timestamp.slice(range === "24h" ? 11 : 5) })));
      setIncStats(incRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [range]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  if (loading && !overview) return <LoadingState label="Computing analytics from database records..." />;
  if (error && !overview) return <ErrorState message={error} onRetry={loadAnalytics} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Analytics &amp; Reports</h1>
          <p className="text-sm text-slate-400">Uptime, latency percentiles, MTTA/MTTR, and CSV exports</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {["24h", "7d", "30d"].map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                range === r ? "bg-cyan-500 text-slate-950" : "border border-slate-700 bg-obsidian-900 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {r === "24h" ? "Last 24h" : r === "7d" ? "Last 7d" : "Last 30d"}
            </button>
          ))}
          <button
            type="button"
            onClick={() => downloadCsvEndpoint(`/analytics/export/incidents.csv?range=${range}`, `incidents-${range}.csv`)}
            className="btn-secondary text-xs"
          >
            <Download className="h-3.5 w-3.5" /> Incidents CSV
          </button>
          <button
            type="button"
            onClick={() => downloadCsvEndpoint(`/analytics/export/monitoring.csv?range=${range}`, `monitoring-${range}.csv`)}
            className="btn-secondary text-xs"
          >
            <Download className="h-3.5 w-3.5" /> Monitoring CSV
          </button>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-slate-700/60 bg-slate-900/70 p-3.5 text-xs text-slate-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
        <p>{overview.availability_methodology}</p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard
          title="Uptime Percentage"
          value={overview.uptime_pct != null ? `${overview.uptime_pct.toFixed(2)}%` : "Insufficient Data"}
          subtitle={`${overview.successful_checks} / ${overview.total_checks} checks succeeded`}
          accent="emerald"
        />
        <MetricCard
          title="Avg / P95 Latency"
          value={overview.avg_response_time_ms != null ? formatMs(overview.avg_response_time_ms) : "—"}
          subtitle={`P95: ${overview.p95_response_time_ms != null ? formatMs(overview.p95_response_time_ms) : "—"}`}
          accent="cyan"
        />
        <MetricCard
          title="Total / Critical Incidents"
          value={overview.total_incidents}
          subtitle={`${overview.critical_incidents} critical • ${overview.open_incidents} open`}
          accent={overview.critical_incidents > 0 ? "rose" : "indigo"}
        />
        <MetricCard
          title="MTTA / MTTR"
          value={formatDurationSeconds(overview.mtta_seconds)}
          subtitle={`MTTR: ${formatDurationSeconds(overview.mttr_seconds)}`}
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AvailabilityChart data={series} />
        <ResponseTimeChart data={series} />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <ErrorRateChart data={series} />
        <div className="glass-card rounded-xl p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-100">Incident Breakdown ({range})</h3>
          {incStats && (
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <p className="mb-2 font-semibold uppercase tracking-wider text-slate-400">By Severity</p>
                {Object.entries(incStats.by_severity).map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b border-slate-800/60 py-1.5">
                    <span className="text-slate-300">{k}</span>
                    <span className="font-mono text-slate-100">{v}</span>
                  </div>
                ))}
              </div>
              <div>
                <p className="mb-2 font-semibold uppercase tracking-wider text-slate-400">By Status</p>
                {Object.entries(incStats.by_status).map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b border-slate-800/60 py-1.5">
                    <span className="text-slate-300">{k}</span>
                    <span className="font-mono text-slate-100">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
