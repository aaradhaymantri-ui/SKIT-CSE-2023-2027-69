import React, { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AdminBackupImport from "../components/AdminBackupImport";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { useAuth } from "../auth/AuthContext";

export default function AdminBackupPage() {
  const navigate = useNavigate();
  const { signOut: endSession } = useAuth();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const handleStatus = useCallback(({ error: nextErr = "", message: nextMsg = "" }) => {
    if (nextErr !== undefined) setError(nextErr);
    if (nextMsg !== undefined) setMessage(nextMsg);
  }, []);

  const signOut = async () => {
    try {
      await endSession();
      navigate("/signin", { replace: true });
    } catch (err) {
      setError(err.message || "Unable to sign out.");
    }
  };

  return (
    <div className="min-h-screen p-6" style={{ background: "#0f172a", color: "#e2e8f0" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm uppercase tracking-[0.2em] text-sky-300">
              S5 · Backup, Security &amp; Data
            </p>
            <h1 className="mt-1 text-3xl font-bold">Encrypted Backup &amp; Restore Center</h1>
            <p className="mt-1 text-sm text-slate-400">
              Export encrypted snapshots, inspect backup envelopes, and restore student progress safely.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/admin"
              className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-semibold text-slate-200 hover:bg-slate-700"
            >
              ← Back to Admin Panel
            </Link>
            <button
              type="button"
              onClick={signOut}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-500"
            >
              Sign out
            </button>
          </div>
        </header>

        {error && <p role="alert" className="rounded-lg bg-red-900/70 p-3 text-sm text-red-100">{error}</p>}
        {message && <p role="status" className="rounded-lg bg-emerald-900/70 p-3 text-sm text-emerald-100">{message}</p>}

        <AdminBackupImport onStatus={handleStatus} />
      </div>
    </div>
  );
}
