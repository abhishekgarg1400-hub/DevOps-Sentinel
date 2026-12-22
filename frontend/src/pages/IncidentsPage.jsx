import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertOctagon, Plus, Search, X } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/CommonStates";
import { IncidentStatusBadge, SeverityBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime } from "../utils/formatters";

export default function IncidentsPage() {
  const { canOperate } = useAuth();
  const [incidents, setIncidents] = useState([]);
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    title: "",
    description: "",
    severity: "MEDIUM",
    application_id: "",
  });
  const [saving, setSaving] = useState(false);

  const loadIncidents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (search) params.search = search;
      if (severity) params.severity = severity;
      if (statusFilter) params.status = statusFilter;
      const [incRes, appsRes] = await Promise.all([
        api.get("/incidents", { params }),
        api.get("/applications"),
      ]);
      setIncidents(incRes.data);
      setApps(appsRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [search, severity, statusFilter]);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post("/incidents", {
        title: form.title,
        description: form.description,
        severity: form.severity,
        application_id: form.application_id ? Number(form.application_id) : null,
      });
      setShowCreate(false);
      setForm({ title: "", description: "", severity: "MEDIUM", application_id: "" });
      await loadIncidents();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Incidents</h1>
          <p className="text-sm text-slate-400">
            Deduplicated incidents created automatically by the detection engine or logged manually
          </p>
        </div>
        {canOperate && (
          <button type="button" onClick={() => setShowCreate(true)} className="btn-primary">
            <Plus className="h-4 w-4" /> Create Manual Incident
          </button>
        )}
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            className="input-dark pl-9"
            placeholder="Search incident title or description..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          aria-label="Filter by severity"
          className="input-dark w-40"
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>
        <select
          aria-label="Filter by status"
          className="input-dark w-44"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
          <option value="INVESTIGATING">INVESTIGATING</option>
          <option value="RESOLVED">RESOLVED</option>
        </select>
      </div>

      {error && <ErrorState message={error} onRetry={loadIncidents} />}
      {loading ? (
        <LoadingState />
      ) : incidents.length === 0 ? (
        <div className="glass-card rounded-xl p-6">
          <EmptyState
            icon={AlertOctagon}
            title="No matching incidents"
            description="Adjust your filters or wait for monitoring rules to detect an issue."
          />
        </div>
      ) : (
        <div className="glass-card overflow-x-auto rounded-xl p-4">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="pb-3 pr-4">ID</th>
                <th className="pb-3 pr-4">Incident</th>
                <th className="pb-3 pr-4">Target</th>
                <th className="pb-3 pr-4">Severity</th>
                <th className="pb-3 pr-4">Status</th>
                <th className="pb-3 pr-4">Occurrences</th>
                <th className="pb-3 pr-4">Detected</th>
                <th className="pb-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {incidents.map((inc) => (
                <tr key={inc.id} className="hover:bg-slate-800/30">
                  <td className="py-3 pr-4 font-mono text-xs text-slate-400">#{inc.id}</td>
                  <td className="py-3 pr-4">
                    <Link to={`/incidents/${inc.id}`} className="font-semibold text-slate-100 hover:text-cyan-300">
                      {inc.title}
                    </Link>
                    <p className="line-clamp-1 text-xs text-slate-400">{inc.description}</p>
                  </td>
                  <td className="py-3 pr-4 text-xs text-slate-300">{inc.application_name || "Host System"}</td>
                  <td className="py-3 pr-4"><SeverityBadge severity={inc.severity} /></td>
                  <td className="py-3 pr-4"><IncidentStatusBadge status={inc.status} /></td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-300">{inc.occurrence_count}x</td>
                  <td className="py-3 pr-4 text-xs text-slate-400">{formatDateTime(inc.detected_at)}</td>
                  <td className="py-3 text-right">
                    <Link to={`/incidents/${inc.id}`} className="rounded-md border border-slate-700 px-2.5 py-1 text-xs text-cyan-300 hover:bg-cyan-500/10">
                      Investigate
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="glass-card w-full max-w-lg rounded-2xl p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-50">Create Manual Incident</h2>
              <button type="button" onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-slate-200">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Title</label>
                <input
                  required
                  minLength={3}
                  className="input-dark"
                  placeholder="Checkout latency spike test"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Description</label>
                <textarea
                  required
                  minLength={5}
                  rows={3}
                  className="input-dark"
                  placeholder="Describe the observed symptom or test scenario..."
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Severity</label>
                  <select
                    className="input-dark"
                    value={form.severity}
                    onChange={(e) => setForm({ ...form, severity: e.target.value })}
                  >
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-300">Related Application</label>
                  <select
                    className="input-dark"
                    value={form.application_id}
                    onChange={(e) => setForm({ ...form, application_id: e.target.value })}
                  >
                    <option value="">Host / Unassigned</option>
                    {apps.map((a) => (
                      <option key={a.id} value={a.id}>{a.name}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">Cancel</button>
                <button type="submit" disabled={saving} className="btn-primary">{saving ? "Creating..." : "Create Incident"}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
