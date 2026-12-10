import React, { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import CustomGameCreatorSection from "../components/CustomGameCreatorSection";

export default function CustomGameCreator() {
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const handleStatus = useCallback(({ error: nextErr = "", message: nextMsg = "" }) => {
    setError(nextErr);
    setMessage(nextMsg);
  }, []);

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
            <Link to="/admin" className="rounded-lg bg-slate-800 px-3 py-2 text-xs font-semibold text-white">← Admin Panel</Link>
            <Link to="/teacher-dashboard" className="rounded-lg bg-emerald-700 px-3 py-2 text-xs font-semibold text-white">Teacher Dashboard</Link>
            <Link to="/class-dashboard" className="rounded-lg bg-sky-700 px-3 py-2 text-xs font-semibold text-white">Class Dashboard</Link>
          </div>
        </div>
        {error && <p className="rounded bg-red-900/70 p-3 text-sm text-red-100">{error}</p>}
        {message && <p className="rounded bg-emerald-900/70 p-3 text-sm text-emerald-100">{message}</p>}
        <CustomGameCreatorSection onStatus={handleStatus} />
      </div>
    </div>
  );
}
