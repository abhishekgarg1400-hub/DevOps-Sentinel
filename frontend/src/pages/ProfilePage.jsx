import { useState } from "react";
import { Save } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api, extractErrorMessage } from "../services/api";

export default function ProfilePage() {
  const { user, refreshProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    setSaving(true);
    try {
      const payload = { full_name: fullName };
      if (newPassword) {
        payload.current_password = currentPassword;
        payload.new_password = newPassword;
      }
      await api.put("/auth/me", payload);
      await refreshProfile();
      setCurrentPassword("");
      setNewPassword("");
      setMessage("Profile updated successfully.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">User Profile</h1>
        <p className="text-sm text-slate-400">Manage your account details and password</p>
      </div>

      {message && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-sm text-emerald-200">{message}</div>}
      {error && <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-sm text-rose-200">{error}</div>}

      <form onSubmit={handleSubmit} className="glass-card space-y-4 rounded-xl p-6">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400">Email</label>
          <input disabled className="input-dark opacity-70" value={user?.email || ""} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-400">Role</label>
          <input disabled className="input-dark uppercase opacity-70" value={user?.role || ""} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-300">Full Name</label>
          <input required className="input-dark" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </div>

        <div className="space-y-3 border-t border-slate-800 pt-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Change Password (Optional)</p>
          <input
            type="password"
            className="input-dark"
            placeholder="Current password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
          />
          <input
            type="password"
            className="input-dark"
            placeholder="New strong password (8+ chars, Aa1!)"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
          />
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Update Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
