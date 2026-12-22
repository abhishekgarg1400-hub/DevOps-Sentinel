import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { ErrorState, LoadingState } from "../components/CommonStates";
import { api, extractErrorMessage } from "../services/api";

export default function SettingsPage() {
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/settings")
      .then((res) => setForm(res.data))
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const res = await api.put("/settings", {
        cpu_threshold: Number(form.cpu_threshold),
        memory_threshold: Number(form.memory_threshold),
        disk_threshold: Number(form.disk_threshold),
        response_time_threshold_ms: Number(form.response_time_threshold_ms),
        error_rate_threshold_pct: Number(form.error_rate_threshold_pct),
        system_collection_interval_seconds: Number(form.system_collection_interval_seconds),
        metric_retention_days: Number(form.metric_retention_days),
        anomaly_zscore_enabled: form.anomaly_zscore_enabled,
        in_app_notifications_enabled: form.in_app_notifications_enabled,
        email_notifications_enabled: form.email_notifications_enabled,
        notify_severities: form.notify_severities,
      });
      setForm(res.data);
      setMessage("Settings saved and active for subsequent detection ticks.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState />;
  if (!form) return <ErrorState message={error} />;

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">Detection &amp; Alert Settings</h1>
        <p className="text-sm text-slate-400">Configure rule thresholds, retention, and notification preferences</p>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-200">{message}</div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">{error}</div>
      )}

      <form onSubmit={handleSave} className="glass-card space-y-6 rounded-xl p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">CPU Alert Threshold (%)</label>
            <input type="number" min={10} max={100} className="input-dark" value={form.cpu_threshold} onChange={(e) => setForm({ ...form, cpu_threshold: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Memory Alert Threshold (%)</label>
            <input type="number" min={10} max={100} className="input-dark" value={form.memory_threshold} onChange={(e) => setForm({ ...form, memory_threshold: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Disk Alert Threshold (%)</label>
            <input type="number" min={10} max={100} className="input-dark" value={form.disk_threshold} onChange={(e) => setForm({ ...form, disk_threshold: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Response Time Threshold (ms)</label>
            <input type="number" min={100} max={60000} className="input-dark" value={form.response_time_threshold_ms} onChange={(e) => setForm({ ...form, response_time_threshold_ms: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Error Rate Threshold (%)</label>
            <input type="number" min={1} max={100} className="input-dark" value={form.error_rate_threshold_pct} onChange={(e) => setForm({ ...form, error_rate_threshold_pct: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Metric Retention (days)</label>
            <input type="number" min={1} max={365} className="input-dark" value={form.metric_retention_days} onChange={(e) => setForm({ ...form, metric_retention_days: e.target.value })} />
          </div>
        </div>

        <div className="space-y-3 border-t border-slate-800 pt-4 text-sm">
          <label className="flex items-center gap-3">
            <input type="checkbox" checked={form.anomaly_zscore_enabled} onChange={(e) => setForm({ ...form, anomaly_zscore_enabled: e.target.checked })} className="h-4 w-4 rounded accent-cyan-500" />
            <span className="text-slate-200">Enable rolling Z-score statistical latency outlier detection</span>
          </label>
          <label className="flex items-center gap-3">
            <input type="checkbox" checked={form.in_app_notifications_enabled} onChange={(e) => setForm({ ...form, in_app_notifications_enabled: e.target.checked })} className="h-4 w-4 rounded accent-cyan-500" />
            <span className="text-slate-200">Enable in-app notifications</span>
          </label>
          <label className="flex items-center gap-3">
            <input type="checkbox" checked={form.email_notifications_enabled} onChange={(e) => setForm({ ...form, email_notifications_enabled: e.target.checked })} className="h-4 w-4 rounded accent-cyan-500" />
            <span className="text-slate-200">
              Enable email notifications ({form.smtp_configured ? "SMTP configured" : "SMTP not configured in .env"})
            </span>
          </label>
        </div>

        <div className="grid grid-cols-1 gap-3 border-t border-slate-800 pt-4 text-xs text-slate-400 sm:grid-cols-2">
          <div>AI Provider Mode: <strong className="text-cyan-300">{form.ai_provider_mode}</strong></div>
          <div>Gemini API Key: <strong className={form.gemini_configured ? "text-emerald-300" : "text-amber-300"}>{form.gemini_configured ? "Configured" : "Not set (local rules active)"}</strong></div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>
    </div>
  );
}
