import React from "react";
import { Link } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";

export default function ServerError({ onReset }) {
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
        <div className="text-6xl mb-3" aria-hidden="true">⚡</div>
        <p className="text-sm font-bold uppercase tracking-widest text-rose-600">
          Error 500
        </p>
        <h1 className="mt-2 text-3xl sm:text-4xl font-extrabold">Something Went Wrong</h1>
        <p className="mt-3 text-sm sm:text-base" style={{ color: "var(--muted)" }}>
          An unexpected server or rendering issue interrupted your session. You can retry or return to safety below.
        </p>

        <div className="mt-7 flex flex-wrap justify-center gap-3">
          {onReset ? (
            <button type="button" onClick={onReset} className="btn btn-primary">
              Try Again
            </button>
          ) : (
            <button type="button" onClick={() => window.location.reload()} className="btn btn-primary">
              Reload Page
            </button>
          )}
          <Link to="/" onClick={() => onReset?.()} className="btn btn-ghost">
            Back to Home
          </Link>
        </div>
      </main>
    </div>
  );
}
