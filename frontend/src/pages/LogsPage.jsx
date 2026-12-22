import { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, FileText, Info, Search } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/CommonStates";
import { LogLevelBadge } from "../components/StatusBadge";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime } from "../utils/formatters";

export default function LogsPage() {
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [apps, setApps] = useState([]);
  const [level, setLevel] = useState("");
  const [applicationId, setApplicationId] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { page, page_size: 25 };
      if (level) params.level = level;
      if (applicationId) params.application_id = applicationId;
      if (search) params.search = search;
      const [logRes, appRes] = await Promise.all([
        api.get("/logs", { params }),
        api.get("/applications"),
      ]);
      setData(logRes.data);
      setApps(appRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, level, applicationId, search]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">Log Management</h1>
        <p className="text-sm text-slate-400">
          Search backend events and logs ingested from authorized applications
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-slate-700/60 bg-slate-900/70 p-3.5 text-xs text-slate-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
        <p>
          External application logs are ingested securely via{" "}
          <code className="text-cyan-300">POST /api/logs/ingest</code> using an{" "}
          <code className="text-cyan-300">X-API-Key</code> header (<code className="text-slate-400">LOG_INGEST_API_KEY</code>) or operator Bearer token.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            className="input-dark pl-9"
            placeholder="Search log message or source..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
        </div>
        <select
          className="input-dark w-36"
          value={level}
          onChange={(e) => {
            setPage(1);
            setLevel(e.target.value);
          }}
        >
          <option value="">All Levels</option>
          <option value="DEBUG">DEBUG</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>
        <select
          className="input-dark w-48"
          value={applicationId}
          onChange={(e) => {
            setPage(1);
            setApplicationId(e.target.value);
          }}
        >
          <option value="">All Sources</option>
          {apps.map((a) => (
            <option key={a.id} value={a.id}>{a.name}</option>
          ))}
        </select>
      </div>

      {error && <ErrorState message={error} onRetry={loadLogs} />}
      {loading ? (
        <LoadingState />
      ) : data.items.length === 0 ? (
        <div className="glass-card rounded-xl p-6">
          <EmptyState icon={FileText} title="No logs found" description="No log entries match your current filter criteria." />
        </div>
      ) : (
        <div className="glass-card overflow-x-auto rounded-xl p-4">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 uppercase tracking-wider text-slate-400">
              <tr>
                <th className="pb-2.5 pr-3">Timestamp</th>
                <th className="pb-2.5 pr-3">Level</th>
                <th className="pb-2.5 pr-3">Source</th>
                <th className="pb-2.5">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono">
              {data.items.map((log) => (
                <tr key={log.id} className="hover:bg-slate-800/30">
                  <td className="whitespace-nowrap py-2.5 pr-3 text-slate-400">{formatDateTime(log.timestamp)}</td>
                  <td className="py-2.5 pr-3 font-sans"><LogLevelBadge level={log.level} /></td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-cyan-300">{log.application_name || log.source}</td>
                  <td className="py-2.5 text-slate-200">{log.message}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="mt-4 flex items-center justify-between border-t border-slate-800 pt-3 text-xs text-slate-400">
            <span>
              Total: <strong className="text-slate-200">{data.total}</strong> entries (Page {data.page} of {data.total_pages})
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="btn-secondary px-2.5 py-1 text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-secondary px-2.5 py-1 text-xs"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
