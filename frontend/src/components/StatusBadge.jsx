const APP_STYLES = {
  UP: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  DOWN: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  DEGRADED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  UNKNOWN: "bg-slate-500/15 text-slate-300 border-slate-500/30",
};

const SEV_STYLES = {
  CRITICAL: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  HIGH: "bg-orange-500/15 text-orange-300 border-orange-500/35",
  MEDIUM: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  LOW: "bg-sky-500/15 text-sky-300 border-sky-500/30",
};

const INC_STATUS_STYLES = {
  OPEN: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  ACKNOWLEDGED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  INVESTIGATING: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  RESOLVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
};

const LOG_STYLES = {
  DEBUG: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  INFO: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  WARNING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  ERROR: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  CRITICAL: "bg-red-600/25 text-red-200 border-red-500/50",
};

function Pill({ label, classes, dot }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${classes}`}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {label}
    </span>
  );
}

export function AppStatusBadge({ status }) {
  const key = (status || "UNKNOWN").toUpperCase();
  return <Pill label={key} classes={APP_STYLES[key] || APP_STYLES.UNKNOWN} dot />;
}

export function SeverityBadge({ severity }) {
  const key = (severity || "MEDIUM").toUpperCase();
  return <Pill label={key} classes={SEV_STYLES[key] || SEV_STYLES.MEDIUM} />;
}

export function IncidentStatusBadge({ status }) {
  const key = (status || "OPEN").toUpperCase();
  return <Pill label={key} classes={INC_STATUS_STYLES[key] || INC_STATUS_STYLES.OPEN} dot />;
}

export function LogLevelBadge({ level }) {
  const key = (level || "INFO").toUpperCase();
  return <Pill label={key} classes={LOG_STYLES[key] || LOG_STYLES.INFO} />;
}
