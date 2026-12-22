import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const tooltipStyle = {
  backgroundColor: "#0f172a",
  border: "1px solid rgba(71, 85, 105, 0.7)",
  borderRadius: "8px",
  fontSize: "12px",
  color: "#f8fafc",
};

function ChartCard({ title, subtitle, children, empty }) {
  return (
    <div className="glass-card rounded-xl p-4">
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        {subtitle && <p className="text-xs text-slate-400">{subtitle}</p>}
      </div>
      {empty ? (
        <div className="flex h-52 items-center justify-center rounded-lg border border-dashed border-slate-700/60 text-xs text-slate-500">
          Waiting for real monitoring samples...
        </div>
      ) : (
        <div className="h-52 w-full">{children}</div>
      )}
    </div>
  );
}

export function CpuHistoryChart({ data }) {
  return (
    <ChartCard
      title="Host CPU Usage (%)"
      subtitle="Live psutil readings from monitoring agent host"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="cpuGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} unit="%" tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Area type="monotone" dataKey="cpu_percent" name="CPU %" stroke="#22d3ee" strokeWidth={2} fill="url(#cpuGrad)" />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function MemoryHistoryChart({ data }) {
  return (
    <ChartCard
      title="Host Memory Usage (%)"
      subtitle="RAM utilization collected from monitoring host"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="memGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#818cf8" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#818cf8" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} unit="%" tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Area type="monotone" dataKey="memory_percent" name="Memory %" stroke="#818cf8" strokeWidth={2} fill="url(#memGrad)" />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function NetworkTrafficChart({ data }) {
  return (
    <ChartCard
      title="Host Network Throughput (KB/s)"
      subtitle="Send / receive transfer rate delta"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis stroke="#64748b" fontSize={11} tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <Line type="monotone" dataKey="net_recv_rate_kbps" name="Recv KB/s" stroke="#34d399" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="net_send_rate_kbps" name="Send KB/s" stroke="#fbbf24" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function ResponseTimeChart({ data, title = "Application Response Time (ms)" }) {
  return (
    <ChartCard
      title={title}
      subtitle="Average HTTP probe latency"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis stroke="#64748b" fontSize={11} unit="ms" tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Line
            type="monotone"
            dataKey="avg_response_time_ms"
            name="Latency (ms)"
            stroke="#38bdf8"
            strokeWidth={2}
            dot={{ r: 2 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function AvailabilityChart({ data }) {
  return (
    <ChartCard
      title="Application Availability (%)"
      subtitle="Calculated strictly from recorded HTTP checks"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} unit="%" tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Bar dataKey="uptime_pct" name="Uptime %" fill="#10b981" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function ErrorRateChart({ data }) {
  return (
    <ChartCard
      title="Error Rate Over Time (%)"
      subtitle="Failed HTTP checks divided by total checks per bucket"
      empty={!data?.length}
    >
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id="errGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#f43f5e" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="timeLabel" stroke="#64748b" fontSize={11} tickLine={false} />
          <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} unit="%" tickLine={false} />
          <Tooltip contentStyle={tooltipStyle} />
          <Area type="monotone" dataKey="error_rate_pct" name="Error Rate %" stroke="#fb7185" strokeWidth={2} fill="url(#errGrad)" />
        </AreaChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
