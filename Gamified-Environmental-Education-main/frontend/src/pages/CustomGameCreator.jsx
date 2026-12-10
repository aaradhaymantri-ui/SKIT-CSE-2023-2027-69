import React, { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import CustomGameCreatorSection from "../components/CustomGameCreatorSection";
import { useAuth } from "../auth/AuthContext";

export default function CustomGameCreator() {
  const navigate = useNavigate();
  const { user, signOut } = useAuth();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const handleStatus = useCallback(({ error: nextErr = "", message: nextMsg = "" }) => {
    setError(nextErr);
    setMessage(nextMsg);
  }, []);

  const handleSignOut = async () => {
    await signOut();
    navigate("/signin", { replace: true });
  };

  return (
    <div className="min-h-screen p-6" style={{ background: "#0f172a", color: "#e2e8f0" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-emerald-300">Educator Workspace</p>
            <h1 className="text-3xl font-bold">Custom Game Creator</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            {user?.role === "admin" && (
              <Link to="/admin" className="rounded-lg bg-slate-800 px-3 py-2 text-xs font-semibold text-white">← Admin Panel</Link>
            )}
            <Link to="/teacher-dashboard" className="rounded-lg bg-emerald-700 px-3 py-2 text-xs font-semibold text-white">Teacher Dashboard</Link>
            <Link to="/class-dashboard" className="rounded-lg bg-sky-700 px-3 py-2 text-xs font-semibold text-white">Class Dashboard</Link>
            <button type="button" onClick={handleSignOut} className="rounded-lg bg-red-600 px-3 py-2 text-xs font-semibold text-white">Sign out</button>
          </div>
        </div>
        {error && <p className="rounded bg-red-900/70 p-3 text-sm text-red-100">{error}</p>}
        {message && <p className="rounded bg-emerald-900/70 p-3 text-sm text-emerald-100">{message}</p>}
        <CustomGameCreatorSection onStatus={handleStatus} />
      </div>
    </div>
  );
}
