import { useCallback, useEffect, useState } from "react";
import { Cpu, HardDrive, Info, MemoryStick, Network, RefreshCw, Server } from "lucide-react";
import { CpuHistoryChart, MemoryHistoryChart, NetworkTrafficChart } from "../charts/TelemetryCharts";
import { ErrorState, LoadingState, MetricCard } from "../components/CommonStates";
import { api, extractErrorMessage } from "../services/api";
import { formatBytesToMB, formatPercent, formatShortTime, formatUptime } from "../utils/formatters";

export default function SystemMonitoringPage() {
  const [live, setLive] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadSystem = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [liveRes, histRes] = await Promise.all([
        api.get("/monitoring/system"),
        api.get("/monitoring/history?hours=6&limit=90"),
      ]);
      setLive(liveRes.data);
      setHistory(
        histRes.data.map((row) => ({ ...row, timeLabel: formatShortTime(row.collected_at) }))
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSystem();
    const timer = setInterval(() => loadSystem(true), 10000);
    return () => clearInterval(timer);
  }, [loadSystem]);

  if (loading && !live) return <LoadingState label="Collecting host system metrics via psutil..." />;
  if (error && !live) return <ErrorState message={error} onRetry={() => loadSystem()} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">System Resource Monitoring</h1>
          <p className="text-sm text-slate-400">
            Host: <span className="font-mono text-cyan-300">{live.host_name}</span> • {live.os_info}
          </p>
        </div>
        <button type="button" onClick={() => loadSystem(true)} className="btn-secondary">
          <RefreshCw className="h-4 w-4" /> Sample Now
        </button>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-4 text-xs text-cyan-100">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
        <div>
          <strong>Monitoring Scope Transparency:</strong> {live.scope_note} Remote servers require installing a separate authorized monitoring agent.
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard
          title="CPU Usage"
          value={formatPercent(live.cpu_percent)}
          subtitle={`${live.cpu_physical_cores} physical / ${live.cpu_cores} logical cores`}
          icon={Cpu}
          accent={live.cpu_percent >= 85 ? "rose" : "cyan"}
        />
        <MetricCard
          title="Memory Usage"
          value={formatPercent(live.memory_percent)}
          subtitle={`${formatBytesToMB(live.memory_used_mb)} / ${formatBytesToMB(live.memory_total_mb)}`}
          icon={MemoryStick}
          accent={live.memory_percent >= 90 ? "rose" : "indigo"}
        />
        <MetricCard
          title="Disk Usage"
          value={formatPercent(live.disk_percent)}
          subtitle={`${live.disk_used_gb.toFixed(1)} GB / ${live.disk_total_gb.toFixed(1)} GB`}
          icon={HardDrive}
          accent={live.disk_percent >= 90 ? "rose" : "amber"}
        />
        <MetricCard
          title="Processes & Uptime"
          value={live.process_count}
          subtitle={`Uptime: ${formatUptime(live.uptime_seconds)}`}
          icon={Server}
          accent="emerald"
        />
      </div>

      {/* Per-core CPU usage bars */}
      {live.cpu_per_core?.length > 0 && (
        <div className="glass-card rounded-xl p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-100">Per-Core CPU Utilization</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
            {live.cpu_per_core.map((pct, idx) => (
              <div key={idx} className="rounded-lg border border-slate-800 bg-obsidian-950/70 p-2.5">
                <div className="mb-1 flex items-center justify-between text-[11px] text-slate-400">
                  <span>Core {idx}</span>
                  <span className="font-mono text-slate-200">{pct.toFixed(0)}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full ${pct >= 85 ? "bg-rose-500" : pct >= 60 ? "bg-amber-400" : "bg-cyan-400"}`}
                    style={{ width: `${Math.min(pct, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <CpuHistoryChart data={history} />
        <MemoryHistoryChart data={history} />
      </div>

      <NetworkTrafficChart data={history} />

      <div className="glass-card rounded-xl p-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
          <Network className="h-4 w-4 text-emerald-400" />
          Cumulative Network Counters
        </div>
        <div className="mt-3 grid grid-cols-2 gap-4 text-xs sm:grid-cols-4">
          <div>
            <p className="text-slate-400">Total Sent</p>
            <p className="mt-1 font-mono text-sm text-slate-100">{(live.net_bytes_sent / (1024 * 1024)).toFixed(2)} MB</p>
          </div>
          <div>
            <p className="text-slate-400">Total Received</p>
            <p className="mt-1 font-mono text-sm text-slate-100">{(live.net_bytes_recv / (1024 * 1024)).toFixed(2)} MB</p>
          </div>
          <div>
            <p className="text-slate-400">Send Throughput</p>
            <p className="mt-1 font-mono text-sm text-amber-300">{live.net_send_rate_kbps.toFixed(2)} KB/s</p>
          </div>
          <div>
            <p className="text-slate-400">Recv Throughput</p>
            <p className="mt-1 font-mono text-sm text-emerald-300">{live.net_recv_rate_kbps.toFixed(2)} KB/s</p>
          </div>
        </div>
      </div>
    </div>
  );
}
