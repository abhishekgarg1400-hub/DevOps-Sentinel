import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Bot, CheckCircle2, Clock, ShieldAlert, Sparkles, UserPlus } from "lucide-react";
import { ErrorState, LoadingState } from "../components/CommonStates";
import { IncidentStatusBadge, SeverityBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime } from "../utils/formatters";

export default function IncidentDetailPage() {
  const { id } = useParams();
  const { canOperate } = useAuth();
  const [incident, setIncident] = useState(null);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notes, setNotes] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [analyzing, setAnalyzing] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [incRes, usrRes] = await Promise.all([
        api.get(`/incidents/${id}`),
        api.get("/users"),
      ]);
      setIncident(incRes.data);
      setUsers(usrRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleAck = async () => {
    try {
      const res = await api.post(`/incidents/${id}/acknowledge`, { notes });
      setIncident(res.data);
      setNotes("");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleResolve = async () => {
    try {
      const res = await api.post(`/incidents/${id}/resolve`, { notes });
      setIncident(res.data);
      setNotes("");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAssign = async () => {
    if (!assigneeId) return;
    try {
      const res = await api.post(`/incidents/${id}/assign`, { user_id: Number(assigneeId) });
      setIncident(res.data);
      setAssigneeId("");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAnalyze = async (forceLocal = false) => {
    setAnalyzing(true);
    setError("");
    try {
      await api.post("/ai/analyze-incident", { incident_id: Number(id), force_local: forceLocal });
      await loadDetail();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading && !incident) return <LoadingState />;
  if (error && !incident) return <ErrorState message={error} onRetry={loadDetail} />;

  return (
    <div className="space-y-6">
      <Link to="/incidents" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-cyan-300">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Incidents
      </Link>

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-200">{error}</div>
      )}

      <div className="glass-card rounded-xl p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="font-mono text-sm text-slate-400">#{incident.id}</span>
              <SeverityBadge severity={incident.severity} />
              <IncidentStatusBadge status={incident.status} />
              {incident.auto_resolved && (
                <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs text-emerald-300">
                  Auto-recovered
                </span>
              )}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-slate-50">{incident.title}</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-300">{incident.description}</p>
            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-400">
              <span>Target: <strong className="text-slate-200">{incident.application_name}</strong></span>
              <span>Rule: <code className="text-cyan-300">{incident.detection_rule}</code></span>
              <span>Occurrences: <strong className="text-slate-200">{incident.occurrence_count}x</strong></span>
              <span>Detected: {formatDateTime(incident.detected_at)}</span>
            </div>
          </div>

          {canOperate && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleAnalyze(false)}
                disabled={analyzing}
                className="btn-primary"
              >
                <Sparkles className="h-4 w-4" />
                {analyzing ? "Analyzing..." : "Run AI / RCA Analysis"}
              </button>
              <button
                type="button"
                onClick={() => handleAnalyze(true)}
                disabled={analyzing}
                className="btn-secondary"
              >
                <Bot className="h-4 w-4" /> Local Rules
              </button>
            </div>
          )}
        </div>

        {canOperate && incident.status !== "RESOLVED" && (
          <div className="mt-6 grid grid-cols-1 gap-4 border-t border-slate-800 pt-5 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <label className="mb-1 block text-xs font-medium text-slate-400">Action / Resolution Notes</label>
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  className="input-dark flex-1"
                  placeholder="Optional investigation or resolution notes..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                {incident.status === "OPEN" && (
                  <button type="button" onClick={handleAck} className="btn-secondary">
                    <ShieldAlert className="h-4 w-4 text-amber-400" /> Acknowledge
                  </button>
                )}
                <button type="button" onClick={handleResolve} className="btn-secondary border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10">
                  <CheckCircle2 className="h-4 w-4" /> Resolve
                </button>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Assign Responder</label>
              <div className="flex gap-2">
                <select className="input-dark flex-1" value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)}>
                  <option value="">Select user...</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>{u.full_name} ({u.role})</option>
                  ))}
                </select>
                <button type="button" onClick={handleAssign} className="btn-secondary">
                  <UserPlus className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        )}

        {incident.assignments?.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-400">
            <span>Assigned to:</span>
            {incident.assignments.map((a) => (
              <span key={a.id} className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 text-slate-200">
                {a.user_name || a.user_email}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* AI / Rule-based Root Cause Analysis History */}
      <div className="glass-card rounded-xl p-6">
        <div className="mb-4 flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-cyan-400" />
          <h2 className="text-lg font-semibold text-slate-100">Root Cause Analysis &amp; AI Suggestions</h2>
        </div>

        {incident.ai_analyses?.length === 0 ? (
          <p className="text-sm text-slate-400">
            No analysis generated yet. Click &ldquo;Run AI / RCA Analysis&rdquo; to generate troubleshooting guidance (uses Gemini when configured, otherwise the deterministic local rule engine).
          </p>
        ) : (
          <div className="space-y-4">
            {incident.ai_analyses.map((a) => (
              <div key={a.id} className="rounded-xl border border-slate-800 bg-obsidian-950/70 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                        a.is_ai_generated
                          ? "border-indigo-500/40 bg-indigo-500/15 text-indigo-300"
                          : "border-cyan-500/40 bg-cyan-500/15 text-cyan-300"
                      }`}
                    >
                      {a.is_ai_generated ? "AI-Generated Suggestion" : "Local Rule-Based Analysis"}
                    </span>
                    <span className="font-mono text-[11px] text-slate-400">{a.provider} / {a.model_name}</span>
                  </div>
                  <span className="text-[11px] text-slate-500">{formatDateTime(a.created_at)}</span>
                </div>
                {a.raw_error && (
                  <p className="rounded border border-amber-500/30 bg-amber-500/10 px-2.5 py-1.5 text-[11px] text-amber-200">
                    {a.raw_error}
                  </p>
                )}
                <p className="text-sm font-medium text-slate-100">{a.summary}</p>
                <div className="grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
                  <div className="rounded-lg bg-slate-900/70 p-3">
                    <p className="font-semibold text-cyan-300">Possible Root Cause (Hypothesis)</p>
                    <p className="mt-1 whitespace-pre-line text-slate-300">{a.possible_root_cause}</p>
                  </div>
                  <div className="rounded-lg bg-slate-900/70 p-3">
                    <p className="font-semibold text-amber-300">Severity &amp; Availability Impact</p>
                    <p className="mt-1 text-slate-300">{a.severity_assessment}</p>
                    <p className="mt-1 text-slate-400">{a.availability_impact}</p>
                  </div>
                  <div className="rounded-lg bg-slate-900/70 p-3">
                    <p className="font-semibold text-emerald-300">Troubleshooting Steps</p>
                    <p className="mt-1 whitespace-pre-line text-slate-300">{a.troubleshooting_steps}</p>
                  </div>
                  <div className="rounded-lg bg-slate-900/70 p-3">
                    <p className="font-semibold text-indigo-300">Preventive Suggestions</p>
                    <p className="mt-1 whitespace-pre-line text-slate-300">{a.preventive_suggestions}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Incident Timeline */}
      <div className="glass-card rounded-xl p-6">
        <div className="mb-4 flex items-center gap-2">
          <Clock className="h-5 w-5 text-slate-400" />
          <h2 className="text-lg font-semibold text-slate-100">Incident Timeline</h2>
        </div>
        <ol className="space-y-3 border-l border-slate-800 pl-4">
          {incident.timeline?.map((t) => (
            <li key={t.id} className="relative">
              <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-cyan-400 ring-4 ring-obsidian-900" />
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-mono font-semibold text-cyan-300">{t.event_type}</span>
                <span className="text-slate-500">• {formatDateTime(t.created_at)}</span>
                {t.user_email && <span className="text-slate-500">• {t.user_email}</span>}
              </div>
              <p className="mt-1 text-sm text-slate-300">{t.message}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
