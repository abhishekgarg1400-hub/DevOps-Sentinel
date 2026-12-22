import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink, Layers, Play, Plus, Search, Trash2, X } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/CommonStates";
import { AppStatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime, formatMs } from "../utils/formatters";

const INITIAL_FORM = {
  name: "",
  description: "",
  target_url: "https://",
  environment: "Production",
  check_interval_seconds: 30,
  timeout_seconds: 10,
  failure_threshold: 3,
  max_retries: 2,
  response_time_threshold_ms: 2000,
  expected_status_codes: "200,201,204,301,302",
};

export default function ApplicationsPage() {
  const { canOperate } = useAuth();
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [checkingId, setCheckingId] = useState(null);

  const loadApps = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/applications", { params: search ? { search } : {} });
      setApps(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    loadApps();
  }, [loadApps]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setFormError("");
    setSaving(true);
    try {
      await api.post("/applications", {
        ...form,
        check_interval_seconds: Number(form.check_interval_seconds),
        timeout_seconds: Number(form.timeout_seconds),
        failure_threshold: Number(form.failure_threshold),
        max_retries: Number(form.max_retries),
        response_time_threshold_ms: Number(form.response_time_threshold_ms),
      });
      setShowModal(false);
      setForm(INITIAL_FORM);
      await loadApps();
    } catch (err) {
      setFormError(extractErrorMessage(err, "Failed to register application."));
    } finally {
      setSaving(false);
    }
  };

  const handleCheckNow = async (id) => {
    setCheckingId(id);
    try {
      await api.post(`/applications/${id}/check`);
      await loadApps();
    } catch (err) {
      setError(extractErrorMessage(err, "Manual health check failed."));
    } finally {
      setCheckingId(null);
    }
  };

  const handleDelete = async (app) => {
    if (!window.confirm(`Delete monitored application "${app.name}" and its history?`)) return;
    try {
      await api.delete(`/applications/${app.id}`);
      await loadApps();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Monitored Applications</h1>
          <p className="text-sm text-slate-400">
            HTTP endpoints continuously checked with SSRF protection, timeouts, and retry rules
          </p>
        </div>
        {canOperate && (
          <button type="button" onClick={() => setShowModal(true)} className="btn-primary">
            <Plus className="h-4 w-4" />
            Register Application
          </button>
        )}
      </div>

      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
        <input
          type="text"
          className="input-dark pl-9"
          placeholder="Search by name or URL..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {error && <ErrorState message={error} onRetry={loadApps} />}
      {loading ? (
        <LoadingState />
      ) : apps.length === 0 ? (
        <div className="glass-card rounded-xl p-6">
          <EmptyState
            icon={Layers}
            title="No monitored applications found"
            description="Add an HTTP/HTTPS application URL to start real-time health monitoring and incident detection."
          />
        </div>
      ) : (
        <div className="glass-card overflow-x-auto rounded-xl p-4">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="pb-3 pr-4">Application</th>
                <th className="pb-3 pr-4">Environment</th>
                <th className="pb-3 pr-4">Status</th>
                <th className="pb-3 pr-4">Response Time</th>
                <th className="pb-3 pr-4">Interval</th>
                <th className="pb-3 pr-4">Last Checked</th>
                <th className="pb-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {apps.map((app) => (
                <tr key={app.id} className="hover:bg-slate-800/30">
                  <td className="py-3 pr-4">
                    <Link to={`/applications/${app.id}`} className="font-semibold text-slate-100 hover:text-cyan-300">
                      {app.name}
                    </Link>
                    <p className="flex items-center gap-1 truncate font-mono text-[11px] text-slate-400">
                      {app.target_url} <ExternalLink className="h-3 w-3 shrink-0" />
                    </p>
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-300">{app.environment}</td>
                  <td className="py-3 pr-4"><AppStatusBadge status={app.status} /></td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-200">{formatMs(app.last_response_time_ms)}</td>
                  <td className="py-3 pr-4 text-xs text-slate-400">{app.check_interval_seconds}s</td>
                  <td className="py-3 pr-4 text-xs text-slate-400">{formatDateTime(app.last_checked_at)}</td>
                  <td className="py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      {canOperate && (
                        <button
                          type="button"
                          onClick={() => handleCheckNow(app.id)}
                          disabled={checkingId === app.id}
                          className="rounded-md border border-slate-700 px-2.5 py-1 text-xs text-cyan-300 hover:bg-cyan-500/10 disabled:opacity-50"
                        >
                          <Play className="inline h-3 w-3 mr-1" />
                          {checkingId === app.id ? "Checking..." : "Check"}
                        </button>
                      )}
                      <Link
                        to={`/applications/${app.id}`}
                        className="rounded-md border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                      >
                        Details
                      </Link>
                      {canOperate && (
                        <button
                          type="button"
                          onClick={() => handleDelete(app)}
                          className="rounded-md border border-slate-800 p-1.5 text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
                          aria-label={`Delete ${app.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="glass-card w-full max-w-xl rounded-2xl p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-50">Register Monitored Application</h2>
              <button type="button" onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-200">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4">
              {formError && (
                <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                  {formError}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Application Name</label>
                  <input
                    required
                    className="input-dark"
                    placeholder="Payments API"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Environment</label>
                  <select
                    className="input-dark"
                    value={form.environment}
                    onChange={(e) => setForm({ ...form, environment: e.target.value })}
                  >
                    <option value="Production">Production</option>
                    <option value="Testing">Testing</option>
                    <option value="Development">Development</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Target URL</label>
                <input
                  required
                  className="input-dark font-mono text-xs"
                  placeholder="https://api.example.com/health"
                  value={form.target_url}
                  onChange={(e) => setForm({ ...form, target_url: e.target.value })}
                />
                <p className="mt-1 text-[11px] text-slate-500">
                  Private/internal IPs are blocked by SSRF guard unless explicitly allowed in backend env config.
                </p>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Description</label>
                <textarea
                  rows={2}
                  className="input-dark"
                  placeholder="Core checkout service health endpoint"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">Interval (s)</label>
                  <input
                    type="number"
                    min={10}
                    max={3600}
                    className="input-dark"
                    value={form.check_interval_seconds}
                    onChange={(e) => setForm({ ...form, check_interval_seconds: e.target.value })}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">Timeout (s)</label>
                  <input
                    type="number"
                    min={2}
                    max={60}
                    className="input-dark"
                    value={form.timeout_seconds}
                    onChange={(e) => setForm({ ...form, timeout_seconds: e.target.value })}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">Fail Threshold</label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    className="input-dark"
                    value={form.failure_threshold}
                    onChange={(e) => setForm({ ...form, failure_threshold: e.target.value })}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">Latency (ms)</label>
                  <input
                    type="number"
                    min={100}
                    max={60000}
                    className="input-dark"
                    value={form.response_time_threshold_ms}
                    onChange={(e) => setForm({ ...form, response_time_threshold_ms: e.target.value })}
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? "Registering..." : "Save Application"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
