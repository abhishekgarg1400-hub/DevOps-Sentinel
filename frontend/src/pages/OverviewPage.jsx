import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Clock,
  Cpu,
  Gauge,
  HardDrive,
  Layers,
  RefreshCw,
  ServerCrash,
} from "lucide-react";
import {
  AvailabilityChart,
  CpuHistoryChart,
  ErrorRateChart,
  MemoryHistoryChart,
  NetworkTrafficChart,
  ResponseTimeChart,
} from "../charts/TelemetryCharts";
import { EmptyState, ErrorState, LoadingState, MetricCard } from "../components/CommonStates";
import { AppStatusBadge, IncidentStatusBadge, SeverityBadge } from "../components/StatusBadge";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime, formatMs, formatPercent, formatShortTime, formatUptime } from "../utils/formatters";

export default function OverviewPage() {
  const [summary, setSummary] = useState(null);
  const [sysHistory, setSysHistory] = useState([]);
  const [perfSeries, setPerfSeries] = useState([]);
  const [apps, setApps] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [ovRes, histRes, perfRes, appsRes, incRes] = await Promise.all([
        api.get("/monitoring/overview"),
        api.get("/monitoring/history?hours=6&limit=60"),
        api.get("/analytics/performance?range=24h"),
        api.get("/applications"),
        api.get("/incidents?limit=6"),
      ]);
      setSummary(ovRes.data);
      setSysHistory(
        histRes.data.map((row) => ({ ...row, timeLabel: formatShortTime(row.collected_at) }))
      );
      setPerfSeries(
        perfRes.data.map((pt) => ({ ...pt, timeLabel: pt.timestamp.slice(11) || pt.timestamp }))
      );
      setApps(appsRes.data);
      setIncidents(incRes.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load monitoring overview."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const timer = setInterval(() => loadData(true), 20000);
    const onWs = (e) => {
      const ev = e.detail?.event;
      if (["system_metrics", "monitoring_result", "incident_created", "incident_updated", "incident_resolved"].includes(ev)) {
        loadData(true);
      }
    };
    window.addEventListener("sentinel:ws", onWs);
    return () => {
      clearInterval(timer);
      window.removeEventListener("sentinel:ws", onWs);
    };
  }, [loadData]);

  if (loading && !summary) return <LoadingState label="Loading live dashboard telemetry..." />;
  if (error && !summary) return <ErrorState message={error} onRetry={() => loadData()} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Operational Overview</h1>
          <p className="text-sm text-slate-400">
            Real-time health of monitored applications and monitoring host{" "}
            <span className="font-mono text-cyan-300">{summary?.host_name || "collecting..."}</span>
          </p>
        </div>
        <button type="button" onClick={() => loadData(true)} className="btn-secondary">
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          Warning during background refresh: {error}
        </div>
      )}

      {/* Top 8 summary KPI cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard
          title="Total Applications"
          value={summary?.total_applications ?? 0}
          subtitle={`${summary?.apps_degraded ?? 0} degraded / ${summary?.apps_unknown ?? 0} pending`}
          icon={Layers}
          accent="cyan"
        />
        <MetricCard
          title="Applications UP"
          value={summary?.apps_up ?? 0}
          subtitle="Passing HTTP checks"
          icon={CheckCircle2}
          accent="emerald"
        />
        <MetricCard
          title="Applications DOWN"
          value={summary?.apps_down ?? 0}
          subtitle="Failure threshold reached"
          icon={ServerCrash}
          accent={summary?.apps_down > 0 ? "rose" : "emerald"}
        />
        <MetricCard
          title="Active Incidents"
          value={summary?.active_incidents ?? 0}
          subtitle={`${summary?.critical_incidents ?? 0} critical open`}
          icon={AlertOctagon}
          accent={summary?.active_incidents > 0 ? "rose" : "cyan"}
        />
        <MetricCard
          title="Avg Response Time"
          value={summary?.avg_response_time_ms != null ? formatMs(summary.avg_response_time_ms) : "—"}
          subtitle={`${summary?.total_checks_24h ?? 0} checks (24h)`}
          icon={Gauge}
          accent="indigo"
        />
        <MetricCard
          title="Host CPU Usage"
          value={formatPercent(summary?.host_cpu_percent)}
          subtitle="Monitoring agent host"
          icon={Cpu}
          accent={summary?.host_cpu_percent >= 85 ? "rose" : "cyan"}
        />
        <MetricCard
          title="Host Memory Usage"
          value={formatPercent(summary?.host_memory_percent)}
          subtitle={`Disk: ${formatPercent(summary?.host_disk_percent)}`}
          icon={HardDrive}
          accent={summary?.host_memory_percent >= 90 ? "rose" : "indigo"}
        />
        <MetricCard
          title="Host Uptime"
          value={formatUptime(summary?.host_uptime_seconds)}
          subtitle="Since last system boot"
          icon={Clock}
          accent="emerald"
        />
      </div>

      {/* Graphs */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <CpuHistoryChart data={sysHistory} />
        <MemoryHistoryChart data={sysHistory} />
        <ResponseTimeChart data={perfSeries} />
        <NetworkTrafficChart data={sysHistory} />
        <AvailabilityChart data={perfSeries} />
        <ErrorRateChart data={perfSeries} />
      </div>

      {/* Tables */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="glass-card rounded-xl p-5 xl:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-100">Monitored Applications</h2>
            <Link to="/applications" className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300">
              Manage all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {apps.length === 0 ? (
            <EmptyState
              icon={Activity}
              title="No applications registered yet"
              description="Register your first HTTP service endpoint to begin real health-check monitoring."
              action={
                <Link to="/applications" className="btn-primary text-xs">
                  Add Application
                </Link>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="pb-2.5 pr-3">Application</th>
                    <th className="pb-2.5 pr-3">Env</th>
                    <th className="pb-2.5 pr-3">Status</th>
                    <th className="pb-2.5 pr-3">Latency</th>
                    <th className="pb-2.5 pr-3">Last Checked</th>
                    <th className="pb-2.5 pr-3 text-center">Incidents</th>
                    <th className="pb-2.5 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {apps.map((app) => (
                    <tr key={app.id} className="hover:bg-slate-800/30">
                      <td className="py-3 pr-3 font-medium text-slate-100">{app.name}</td>
                      <td className="py-3 pr-3 text-xs text-slate-400">{app.environment}</td>
                      <td className="py-3 pr-3"><AppStatusBadge status={app.status} /></td>
                      <td className="py-3 pr-3 font-mono text-xs text-slate-300">{formatMs(app.last_response_time_ms)}</td>
                      <td className="py-3 pr-3 text-xs text-slate-400">{formatDateTime(app.last_checked_at)}</td>
                      <td className="py-3 pr-3 text-center font-mono text-xs text-slate-300">{app.open_incident_count}</td>
                      <td className="py-3 text-right">
                        <Link to={`/applications/${app.id}`} className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="glass-card rounded-xl p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-100">Recent Incidents</h2>
            <Link to="/incidents" className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300">
              All incidents <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {incidents.length === 0 ? (
            <EmptyState
              icon={CheckCircle2}
              title="All clear — no incidents recorded"
              description="Detected outages, latency spikes, and threshold breaches will appear here automatically."
            />
          ) : (
            <div className="space-y-3">
              {incidents.map((inc) => (
                <Link
                  key={inc.id}
                  to={`/incidents/${inc.id}`}
                  className="block rounded-lg border border-slate-800/80 bg-obsidian-950/60 p-3 transition hover:border-slate-700"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-slate-100">{inc.title}</p>
                    <SeverityBadge severity={inc.severity} />
                  </div>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                    <span>{inc.application_name || "Host System"}</span>
                    <IncidentStatusBadge status={inc.status} />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500">{formatDateTime(inc.detected_at)}</p>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
