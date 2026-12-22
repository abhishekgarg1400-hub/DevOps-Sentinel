import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Loader2, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(fullName, email, password);
      navigate("/");
    } catch (err) {
      setError(extractErrorMessage(err, "Registration failed. Check password requirements."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-obsidian-950 px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/30">
            <ShieldCheck className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Create Account</h1>
          <p className="mt-1 text-sm text-slate-400">
            First registered user automatically receives Administrator privileges
          </p>
        </div>

        <form onSubmit={handleSubmit} className="glass-card space-y-4 rounded-2xl p-6 shadow-2xl">
          {error && (
            <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200">
              {error}
            </div>
          )}

          <div>
            <label htmlFor="fullName" className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-slate-300">
              Full Name
            </label>
            <input
              id="fullName"
              type="text"
              required
              minLength={2}
              className="input-dark"
              placeholder="Jane Doe"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="regEmail" className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-slate-300">
              Email Address
            </label>
            <input
              id="regEmail"
              type="email"
              required
              autoComplete="email"
              className="input-dark"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="regPassword" className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-slate-300">
              Password
            </label>
            <input
              id="regPassword"
              type="password"
              required
              autoComplete="new-password"
              className="input-dark"
              placeholder="Strong password (8+ chars, Aa1!)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <p className="mt-1.5 text-[11px] text-slate-400">
              At least 8 characters including uppercase, lowercase, number, and symbol.
            </p>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Create Account
          </button>

          <p className="text-center text-xs text-slate-400">
            Already have an account?{" "}
            <Link to="/login" className="font-semibold text-cyan-400 hover:text-cyan-300">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
