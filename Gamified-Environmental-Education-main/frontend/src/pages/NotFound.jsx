import React from "react";
import { Link } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";

export default function NotFound() {
  return (
    <div
      className="min-h-screen flex items-center justify-center px-4 py-12 relative"
      style={{ background: "var(--bg)", color: "var(--text)" }}
    >
      <AnimatedBackground />
      <main
        className="relative z-10 w-full max-w-lg rounded-3xl p-8 text-center shadow-2xl"
        style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
      >
        <div className="text-6xl mb-3 animate-bounce" aria-hidden="true">🌿</div>
        <p className="text-sm font-bold uppercase tracking-widest" style={{ color: "var(--primary)" }}>
          Error 404
        </p>
        <h1 className="mt-2 text-3xl sm:text-4xl font-extrabold">Page Not Found</h1>
        <p className="mt-3 text-sm sm:text-base" style={{ color: "var(--muted)" }}>
          This trail hasn&apos;t been planted yet. Let&apos;s guide you back to EcoQuest so your streak stays green.
        </p>

        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link to="/" className="btn btn-primary">
            Back to Home
          </Link>
          <Link to="/dashboard" className="btn btn-ghost">
            Open Dashboard
          </Link>
          <Link to="/quiz" className="btn btn-ghost">
            Quiz &amp; Levels
          </Link>
        </div>
      </main>
    </div>
  );
}
