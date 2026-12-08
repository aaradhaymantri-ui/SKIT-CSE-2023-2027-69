import React, { useState } from "react";
import { API_URL, authFetch } from "../auth/api";

export default function AdminBackupImport({ onStatus, onDataChanged }) {
  const [passphrase, setPassphrase] = useState("");
  const [importMode, setImportMode] = useState("merge");
  const [importFile, setImportFile] = useState(null);
  const [csvText, setCsvText] = useState("");
  const [restoreFile, setRestoreFile] = useState(null);
  const [restorePassphrase, setRestorePassphrase] = useState("");
  const [summary, setSummary] = useState(null);

  const exportEncryptedBackup = async () => {
    onStatus({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/backup/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(passphrase ? { passphrase } : {}),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to export encrypted backup.");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "ecoquest_encrypted_backup.json";
      a.click();
      URL.revokeObjectURL(url);
      onStatus({ message: "Encrypted backup exported (PBKDF2-HMAC-SHA256 + AES-256-GCM)." });
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  const handleImportProgress = async (e) => {
    e.preventDefault();
    onStatus({ error: "", message: "" });
    setSummary(null);
    try {
      let res;
      if (importFile) {
        const formData = new FormData();
        formData.append("file", importFile);
        formData.append("mode", importMode);
        if (passphrase) formData.append("passphrase", passphrase);
        res = await authFetch(`${API_URL}/admin/progress/import`, {
          method: "POST",
          body: formData,
        });
      } else {
        res = await authFetch(`${API_URL}/admin/progress/import`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ csv: csvText, mode: importMode }),
        });
      }
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Progress import failed.");
      setSummary(data);
      onStatus({ message: data.message || "Progress imported." });
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  const handleRestoreEncrypted = async (e) => {
    e.preventDefault();
    if (!restoreFile) return;
    onStatus({ error: "", message: "" });
    setSummary(null);
    try {
      const text = await restoreFile.text();
      const backup = JSON.parse(text);
      const res = await authFetch(`${API_URL}/admin/backup/restore`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          backup,
          mode: importMode,
          ...(restorePassphrase ? { passphrase: restorePassphrase } : {}),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Backup restore failed.");
      setSummary(data);
      onStatus({ message: data.message || "Encrypted backup restored." });
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  return (
    <div className="grid gap-6 md:grid-cols-2">
      <div className="space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
        <h3 className="text-lg font-bold text-emerald-300">Progress Import (CSV / JSON)</h3>
        <p className="text-xs text-slate-400">
          Import student progress with columns: <code>email,xp,eco_coins,passed_levels,badge_codes</code>.
        </p>
        <form onSubmit={handleImportProgress} className="space-y-3">
          <div className="flex items-center gap-3 text-sm">
            <label htmlFor="import-mode" className="text-slate-300">Mode:</label>
            <select
              id="import-mode"
              value={importMode}
              onChange={(e) => setImportMode(e.target.value)}
              className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
            >
              <option value="merge">Merge (keep highest XP/Coins)</option>
              <option value="overwrite">Overwrite XP/Coins</option>
            </select>
          </div>
          <input
            type="file"
            accept=".csv,.json"
            onChange={(e) => setImportFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-300"
          />
          <textarea
            rows={4}
            placeholder={"email,xp,eco_coins,passed_levels,badge_codes\nstudent@example.com,150,40,1;2,B01"}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            className="w-full rounded bg-slate-800 p-2.5 text-xs text-white"
          />
          <button
            type="submit"
            disabled={!importFile && !csvText.trim()}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40"
          >
            Import Progress
          </button>
        </form>
      </div>

      <div className="space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
        <h3 className="text-lg font-bold text-sky-300">Encrypted Backup &amp; Restore (AES-256-GCM)</h3>
        <p className="text-xs text-slate-400">
          Export or restore user progress encrypted with PBKDF2-HMAC-SHA256 + AES-256-GCM.
        </p>
        <div className="space-y-2 border-b border-slate-800 pb-4">
          <input
            type="password"
            placeholder="Optional encryption passphrase (min 8 chars)"
            value={passphrase}
            onChange={(e) => setPassphrase(e.target.value)}
            className="w-full rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <button
            type="button"
            onClick={exportEncryptedBackup}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white"
          >
            Download Encrypted Backup
          </button>
        </div>

        <form onSubmit={handleRestoreEncrypted} className="space-y-2 pt-1">
          <input
            type="file"
            accept=".json"
            onChange={(e) => setRestoreFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-300"
          />
          <input
            type="password"
            placeholder="Backup passphrase (if set during export)"
            value={restorePassphrase}
            onChange={(e) => setRestorePassphrase(e.target.value)}
            className="w-full rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <button
            type="submit"
            disabled={!restoreFile}
            className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40"
          >
            Restore Encrypted Backup
          </button>
        </form>
      </div>

      {summary && (
        <div className="md:col-span-2 rounded-xl border border-emerald-700 bg-emerald-950/50 p-4 text-sm">
          <p className="font-semibold text-emerald-300">{summary.message}</p>
          <p className="mt-1 text-xs text-slate-300">
            Updated users: {summary.updatedUsers} · Levels imported: {summary.levelsImported} · Badges awarded: {summary.badgesAwarded} · Skipped: {(summary.skipped || []).length}
          </p>
        </div>
      )}
    </div>
  );
}
