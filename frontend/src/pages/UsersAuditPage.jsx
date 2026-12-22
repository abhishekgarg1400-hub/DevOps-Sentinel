import { useCallback, useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { ErrorState, LoadingState } from "../components/CommonStates";
import { api, extractErrorMessage } from "../services/api";
import { formatDateTime } from "../utils/formatters";

export default function UsersAuditPage() {
  const [users, setUsers] = useState([]);
  const [audit, setAudit] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [uRes, aRes] = await Promise.all([api.get("/users"), api.get("/audit?limit=40")]);
      setUsers(uRes.data);
      setAudit(aRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const updateRole = async (id, role) => {
    try {
      await api.put(`/users/${id}`, { role });
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState />;
  if (error && users.length === 0) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Shield className="h-6 w-6 text-cyan-400" />
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">User Management &amp; Audit Trail</h1>
          <p className="text-sm text-slate-400">Administrator RBAC controls and immutable security log</p>
        </div>
      </div>

      {error && <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-200">{error}</div>}

      <div className="glass-card overflow-x-auto rounded-xl p-5">
        <h2 className="mb-3 text-base font-semibold text-slate-100">Registered Users</h2>
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
            <tr>
              <th className="pb-2 pr-4">Name</th>
              <th className="pb-2 pr-4">Email</th>
              <th className="pb-2 pr-4">Role</th>
              <th className="pb-2">Created</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-2.5 pr-4 text-slate-100">{u.full_name}</td>
                <td className="py-2.5 pr-4 font-mono text-xs text-slate-300">{u.email}</td>
                <td className="py-2.5 pr-4">
                  <select
                    className="input-dark w-36 py-1 text-xs"
                    value={u.role}
                    onChange={(e) => updateRole(u.id, e.target.value)}
                  >
                    <option value="admin">admin</option>
                    <option value="developer">developer</option>
                    <option value="viewer">viewer</option>
                  </select>
                </td>
                <td className="py-2.5 text-xs text-slate-400">{formatDateTime(u.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="glass-card overflow-x-auto rounded-xl p-5">
        <h2 className="mb-3 text-base font-semibold text-slate-100">Recent Audit Records</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 uppercase text-slate-400">
            <tr>
              <th className="pb-2 pr-3">Time</th>
              <th className="pb-2 pr-3">Actor</th>
              <th className="pb-2 pr-3">Action</th>
              <th className="pb-2">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {audit.map((a) => (
              <tr key={a.id}>
                <td className="whitespace-nowrap py-2 pr-3 text-slate-400">{formatDateTime(a.created_at)}</td>
                <td className="py-2 pr-3 font-mono text-cyan-300">{a.user_email}</td>
                <td className="py-2 pr-3 font-mono text-slate-200">{a.action}</td>
                <td className="py-2 text-slate-300">{a.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
