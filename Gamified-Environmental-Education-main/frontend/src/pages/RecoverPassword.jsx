import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL } from "../auth/api";
import "../styles/Signin.css";

export default function RecoverPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [mode, setMode] = useState("question"); // 'question' | 'backup'
  const [question, setQuestion] = useState("");
  const [recoveryAnswer, setRecoveryAnswer] = useState("");
  const [backupCode, setBackupCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const lookupQuestion = async () => {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/auth/recovery/question`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Recovery question not found.");
      setQuestion(data.recoveryQuestion);
    } catch (err) {
      setQuestion("");
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/auth/recovery/reset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          newPassword,
          recoveryAnswer: mode === "question" ? recoveryAnswer : undefined,
          backupCode: mode === "backup" ? backupCode : undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Password reset failed.");
      setMessage(data.message);
      setTimeout(() => navigate("/signin", { replace: true }), 1500);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="signin-container">
      <AnimatedBackground />
      <form className="signin-form" onSubmit={handleReset}>
        <h2>Recover Account</h2>
        {message && <p className="mb-3 rounded bg-emerald-100 p-2 text-sm text-emerald-900">{message}</p>}
        {error && <p role="alert" className="mb-3 rounded bg-red-100 p-2 text-sm text-red-800">{error}</p>}

        <div className="mb-3 flex gap-2">
          <button type="button" onClick={() => setMode("question")} className={`flex-1 rounded py-1.5 text-xs font-semibold ${mode === "question" ? "bg-emerald-700 text-white" : "bg-slate-200 text-slate-800"}`}>
            Recovery Question
          </button>
          <button type="button" onClick={() => setMode("backup")} className={`flex-1 rounded py-1.5 text-xs font-semibold ${mode === "backup" ? "bg-emerald-700 text-white" : "bg-slate-200 text-slate-800"}`}>
            Backup Code
          </button>
        </div>

        <label>Email</label>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Enter your email" required />

        {mode === "question" ? (
          <>
            <button type="button" onClick={lookupQuestion} disabled={busy || !email.trim()} className="mb-3 w-full rounded bg-slate-700 py-2 text-sm font-semibold text-white">
              Load My Recovery Question
            </button>
            {question && <p className="mb-2 text-sm font-semibold text-emerald-700">Question: {question}</p>}
            <label>Recovery Answer</label>
            <input type="text" value={recoveryAnswer} onChange={(e) => setRecoveryAnswer(e.target.value)} placeholder="Enter recovery answer" required />
          </>
        ) : (
          <>
            <label>Backup Code</label>
            <input type="text" value={backupCode} onChange={(e) => setBackupCode(e.target.value)} placeholder="e.g. ECO-A1B2-C3D4" required />
          </>
        )}

        <label>New Password (8–128 characters)</label>
        <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} minLength={8} maxLength={128} placeholder="Enter new password" required />

        <button type="submit" disabled={busy}>{busy ? "Resetting…" : "Reset Password"}</button>
        <p className="link-text"><Link to="/signin">Back to Sign In</Link></p>
      </form>
    </div>
  );
}
