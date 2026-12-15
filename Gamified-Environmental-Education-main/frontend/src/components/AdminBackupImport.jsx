import React, { useEffect, useState } from "react";
import { API_URL, authFetch } from "../auth/api";

const STATUS_BADGE = {
  covered: "bg-emerald-900/70 text-emerald-200 border-emerald-700",
  partial: "bg-amber-900/70 text-amber-200 border-amber-700",
  planned: "bg-sky-900/70 text-sky-200 border-sky-700",
  excluded_security: "bg-rose-900/70 text-rose-200 border-rose-700",
  excluded_ephemeral: "bg-slate-800 text-slate-300 border-slate-600",
};

const SAMPLE_CSV =
  "email,xp,eco_coins,passed_levels,badge_codes\nstudent@example.com,150,40,1;2,B01";

export default function AdminBackupImport({ onStatus, onDataChanged }) {
  const [screen, setScreen] = useState("backup"); // 'backup' | 'restore' | 'import' | 'schema'
  const [schemaInfo, setSchemaInfo] = useState(null);
  const [schemaLoading, setSchemaLoading] = useState(true);
  const [schemaFilter, setSchemaFilter] = useState("all");

  // Backup export state
  const [passphrase, setPassphrase] = useState("");
  const [lastExportMeta, setLastExportMeta] = useState(null);
  const [exporting, setExporting] = useState(false);

  // Restore state
  const [importMode, setImportMode] = useState("merge");
  const [restoreFile, setRestoreFile] = useState(null);
  const [restorePreview, setRestorePreview] = useState(null);
  const [restoreParseError, setRestoreParseError] = useState("");
  const [restorePassphrase, setRestorePassphrase] = useState("");
  const [confirmOverwrite, setConfirmOverwrite] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verifiedPreview, setVerifiedPreview] = useState(null);
  const [restoring, setRestoring] = useState(false);

  // CSV / JSON progress import state
  const [importFile, setImportFile] = useState(null);
  const [csvText, setCsvText] = useState("");
  const [importing, setImporting] = useState(false);

  // Shared result summary
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setSchemaLoading(true);
    authFetch(`${API_URL}/admin/backup/schema`)
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Unable to load backup schema.");
        return data;
      })
      .then((data) => {
        if (!cancelled) setSchemaInfo(data);
      })
      .catch(() => {
        // Non-blocking: backup/restore forms still operate if schema inspection fails.
      })
      .finally(() => {
        if (!cancelled) setSchemaLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const exportEncryptedBackup = async () => {
    onStatus({ error: "", message: "" });
    setExporting(true);
    try {
      const trimmed = passphrase.trim();
      if (trimmed && trimmed.length < 8) {
        throw new Error("Passphrase must be at least 8 characters (or leave blank to use server key).");
      }
      const res = await authFetch(`${API_URL}/admin/backup/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(trimmed ? { passphrase: trimmed } : {}),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to export encrypted backup.");

      setLastExportMeta({
        format: data.format,
        schemaVersion: data.schemaVersion || 1,
        algorithm: data.algorithm,
        checksum: data.checksum || "",
        createdAt: data.createdAt,
      });

      const stamp = new Date().toISOString().slice(0, 10);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ecoquest_encrypted_backup_${stamp}.json`;
      a.click();
      URL.revokeObjectURL(url);
      onStatus({ message: "Encrypted backup exported with SHA-256 integrity checksum." });
    } catch (err) {
      onStatus({ error: err.message });
    } finally {
      setExporting(false);
    }
  };

  const handleRestoreFileSelect = async (file) => {
    setRestoreFile(file);
    setRestorePreview(null);
    setRestoreParseError("");
    setVerifiedPreview(null);
    setSummary(null);
    if (!file) return;

    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      if (!parsed || typeof parsed !== "object" || !parsed.format || !parsed.ciphertext) {
        setRestoreParseError("Selected file does not match the encrypted EcoQuest backup envelope.");
        return;
      }
      setRestorePreview({
        fileName: file.name,
        fileSizeKb: Math.max(1, Math.round(file.size / 1024)),
        format: parsed.format,
        schemaVersion: parsed.schemaVersion || 1,
        algorithm: parsed.algorithm || "PBKDF2-HMAC-SHA256+AES-256-GCM",
        checksum: parsed.checksum || "",
        createdAt: parsed.createdAt || "",
      });
    } catch {
      setRestoreParseError("Could not parse JSON file. Select a valid .json encrypted backup.");
    }
  };

  const handleVerifyBackup = async () => {
    if (!restoreFile || restoreParseError) return;
    onStatus({ error: "", message: "" });
    setVerifiedPreview(null);
    setVerifying(true);
    try {
      const text = await restoreFile.text();
      const backup = JSON.parse(text);
      const res = await authFetch(`${API_URL}/admin/backup/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          backup,
          mode: importMode,
          ...(restorePassphrase.trim() ? { passphrase: restorePassphrase.trim() } : {}),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Backup verification failed.");
      setVerifiedPreview(data);
      onStatus({ message: data.message || "Backup verified cleanly (dry run, no changes applied)." });
    } catch (err) {
      onStatus({ error: err.message });
    } finally {
      setVerifying(false);
    }
  };

  const handleRestoreEncrypted = async (e) => {
    e.preventDefault();
    if (!restoreFile) return;
    if (importMode === "overwrite" && !confirmOverwrite) {
      onStatus({ error: "Confirm overwrite mode before restoring to prevent unintended XP/Coin changes." });
      return;
    }
    onStatus({ error: "", message: "" });
    setSummary(null);
    setRestoring(true);
    try {
      const text = await restoreFile.text();
      const backup = JSON.parse(text);
      const res = await authFetch(`${API_URL}/admin/backup/restore`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          backup,
          mode: importMode,
          ...(restorePassphrase.trim() ? { passphrase: restorePassphrase.trim() } : {}),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Backup restore failed.");
      setSummary(data);
      onStatus({ message: data.message || "Encrypted backup restored." });
      if (onDataChanged) await onDataChanged();
    } catch (err) {
      onStatus({ error: err.message });
    } finally {
      setRestoring(false);
    }
  };

  const handleImportProgress = async (e) => {
    e.preventDefault();
    onStatus({ error: "", message: "" });
    setSummary(null);
    setImporting(true);
    try {
      let res;
      if (importFile) {
        const formData = new FormData();
        formData.append("file", importFile);
        formData.append("mode", importMode);
        if (passphrase.trim()) formData.append("passphrase", passphrase.trim());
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
    } finally {
      setImporting(false);
    }
  };

  const models = schemaInfo?.models || [];
  const filteredModels = models.filter((m) =>
    schemaFilter === "all" ? true : m.status === schemaFilter
  );

  return (
    <div className="space-y-6">
      {/* Security & Encryption Policy Banner */}
      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Envelope Format</p>
          <p className="mt-1 text-sm font-bold text-sky-300">
            {schemaInfo?.format || "ecoquest-encrypted-backup-v1"}
          </p>
        </div>
        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Encryption</p>
          <p className="mt-1 text-sm font-bold text-emerald-300">
            {schemaInfo?.algorithm || "PBKDF2-HMAC-SHA256+AES-256-GCM"}
          </p>
        </div>
        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Schema &amp; Integrity</p>
          <p className="mt-1 text-sm font-bold text-amber-300">
            Schema v{schemaInfo?.schemaVersion || 1} · SHA-256 Checksum
          </p>
        </div>
        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4">
          <p className="text-xs uppercase tracking-wider text-slate-400">Secret Exclusion Policy</p>
          <p className="mt-1 text-xs text-rose-300">
            {(schemaInfo?.sensitiveFieldsExcluded || ["password_hash", "recovery_answer_hash", "backup_code_hash"]).join(", ")}
          </p>
        </div>
      </section>

      {/* Screen Switcher Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3" role="tablist" aria-label="Backup and Restore Screens">
        {[
          ["backup", "1. Backup Screen"],
          ["restore", "2. Restore Screen"],
          ["import", "3. CSV / JSON Import"],
          ["schema", `4. Data Model Schema (${models.length || 19})`],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={screen === key}
            onClick={() => setScreen(key)}
            className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
              screen === key
                ? "bg-sky-600 text-white shadow"
                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Screen 1: Backup Export Screen */}
      {screen === "backup" && (
        <div className="grid gap-6 lg:grid-cols-5">
          <section className="lg:col-span-3 space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
            <div>
              <h3 className="text-lg font-bold text-sky-300">Create Encrypted Snapshot</h3>
              <p className="mt-1 text-xs text-slate-400">
                Generates a password-protected JSON envelope containing user progress, categories, badges, challenges, and facts/tips.
                Authentication secrets and active sessions are never exported.
              </p>
            </div>

            <div className="space-y-2">
              <label htmlFor="backup-export-passphrase" className="block text-xs font-semibold text-slate-300">
                Encryption Passphrase (optional, minimum 8 characters)
              </label>
              <input
                id="backup-export-passphrase"
                type="password"
                placeholder="Leave blank to use server BACKUP_ENCRYPTION_KEY"
                value={passphrase}
                onChange={(e) => setPassphrase(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white"
              />
              {passphrase.trim().length > 0 && passphrase.trim().length < 8 && (
                <p className="text-xs text-amber-300">Passphrase must be at least 8 characters.</p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                disabled={exporting || (passphrase.trim().length > 0 && passphrase.trim().length < 8)}
                onClick={exportEncryptedBackup}
                className="rounded-lg bg-sky-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-40"
              >
                {exporting ? "Encrypting Snapshot…" : "⬇ Download Encrypted Backup"}
              </button>
              <button
                type="button"
                onClick={() => setScreen("restore")}
                className="rounded-lg border border-slate-600 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-slate-800"
              >
                Go to Restore Screen →
              </button>
            </div>
          </section>

          <aside className="lg:col-span-2 space-y-3 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
            <h4 className="text-sm font-bold text-emerald-300">Snapshot Verification Checklist</h4>
            <ul className="space-y-2 text-xs text-slate-300">
              <li>✅ AES-256-GCM authenticated encryption with 100,000 PBKDF2 iterations</li>
              <li>✅ Canonical JSON SHA-256 integrity checksum attached</li>
              <li>✅ Schema version tag (<code className="text-sky-300">schemaVersion: {schemaInfo?.schemaVersion || 1}</code>)</li>
              <li>🔒 Excludes password hashes, recovery answers, backup codes, and sessions</li>
            </ul>

            {lastExportMeta && (
              <div className="mt-3 rounded-lg border border-emerald-700/70 bg-emerald-950/40 p-3 text-xs space-y-1">
                <p className="font-bold text-emerald-300">Last Exported Envelope</p>
                <p className="text-slate-300">Schema: v{lastExportMeta.schemaVersion}</p>
                <p className="text-slate-300 break-all">
                  Checksum: <code>{lastExportMeta.checksum ? `${lastExportMeta.checksum.slice(0, 24)}…` : "N/A"}</code>
                </p>
                <p className="text-slate-400">
                  Created: {lastExportMeta.createdAt ? new Date(lastExportMeta.createdAt).toLocaleString() : "Now"}
                </p>
              </div>
            )}
          </aside>
        </div>
      )}

      {/* Screen 2: Restore Backup Screen */}
      {screen === "restore" && (
        <div className="grid gap-6 lg:grid-cols-5">
          <form onSubmit={handleRestoreEncrypted} className="lg:col-span-3 space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
            <div>
              <h3 className="text-lg font-bold text-amber-300">Restore from Encrypted Backup</h3>
              <p className="mt-1 text-xs text-slate-400">
                Select a <code className="text-slate-200">.json</code> backup envelope to inspect its metadata, verify the SHA-256 checksum server-side, and apply user progress records.
              </p>
            </div>

            <div className="space-y-1">
              <label htmlFor="restore-backup-file" className="block text-xs font-semibold text-slate-300">
                Encrypted Backup File (.json)
              </label>
              <input
                id="restore-backup-file"
                type="file"
                accept=".json"
                onChange={(e) => handleRestoreFileSelect(e.target.files?.[0] || null)}
                className="block w-full rounded-lg border border-slate-700 bg-slate-800 p-2 text-xs text-slate-200"
              />
              {restoreParseError && <p role="alert" className="text-xs text-rose-300">{restoreParseError}</p>}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="restore-mode-select" className="block text-xs font-semibold text-slate-300 mb-1">
                  Restore Mode
                </label>
                <select
                  id="restore-mode-select"
                  value={importMode}
                  onChange={(e) => {
                    setImportMode(e.target.value);
                    setVerifiedPreview(null);
                    if (e.target.value !== "overwrite") setConfirmOverwrite(false);
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white"
                >
                  <option value="merge">Merge (keep highest XP / Coins)</option>
                  <option value="overwrite">Overwrite XP / Coins</option>
                </select>
              </div>
              <div>
                <label htmlFor="restore-passphrase" className="block text-xs font-semibold text-slate-300 mb-1">
                  Backup Passphrase (if set at export)
                </label>
                <input
                  id="restore-passphrase"
                  type="password"
                  placeholder="Enter backup passphrase"
                  value={restorePassphrase}
                  onChange={(e) => {
                    setRestorePassphrase(e.target.value);
                    setVerifiedPreview(null);
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            {importMode === "overwrite" && (
              <label className="flex items-start gap-2 rounded-lg border border-amber-700/70 bg-amber-950/40 p-3 text-xs text-amber-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmOverwrite}
                  onChange={(e) => setConfirmOverwrite(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  I understand <strong>Overwrite</strong> mode replaces existing student XP and Eco Coin balances with values from the backup snapshot.
                </span>
              </label>
            )}

            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                disabled={!restoreFile || !!restoreParseError || verifying || restoring}
                onClick={handleVerifyBackup}
                className="rounded-lg border border-sky-600 bg-sky-900/50 px-4 py-2.5 text-sm font-semibold text-sky-200 hover:bg-sky-900 disabled:opacity-40"
              >
                {verifying ? "Verifying Envelope…" : "Verify & Preview (Dry Run)"}
              </button>
              <button
                type="submit"
                disabled={!restoreFile || !!restoreParseError || restoring || verifying || (importMode === "overwrite" && !confirmOverwrite)}
                className="rounded-lg bg-amber-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-amber-500 disabled:opacity-40"
              >
                {restoring ? "Verifying & Restoring…" : "Restore Encrypted Backup"}
              </button>
            </div>
          </form>

          <aside className="lg:col-span-2 rounded-xl border border-slate-700 bg-slate-900/80 p-5 space-y-3">
            <h4 className="text-sm font-bold text-sky-300">Pre-Restore Envelope Inspection</h4>
            {!restorePreview ? (
              <p className="text-xs text-slate-400">
                Choose a backup <code className="text-slate-200">.json</code> file to preview its format, schema version, encryption cipher, and SHA-256 digest before restoring.
              </p>
            ) : (
              <dl className="space-y-2 text-xs">
                <div className="flex justify-between gap-2 border-b border-slate-800 pb-1.5">
                  <dt className="text-slate-400">File</dt>
                  <dd className="font-semibold text-slate-200 truncate">{restorePreview.fileName} ({restorePreview.fileSizeKb} KB)</dd>
                </div>
                <div className="flex justify-between gap-2 border-b border-slate-800 pb-1.5">
                  <dt className="text-slate-400">Format</dt>
                  <dd className="font-mono text-sky-300">{restorePreview.format}</dd>
                </div>
                <div className="flex justify-between gap-2 border-b border-slate-800 pb-1.5">
                  <dt className="text-slate-400">Schema Version</dt>
                  <dd className="font-semibold text-emerald-300">v{restorePreview.schemaVersion}</dd>
                </div>
                <div className="flex justify-between gap-2 border-b border-slate-800 pb-1.5">
                  <dt className="text-slate-400">Cipher</dt>
                  <dd className="text-slate-200">{restorePreview.algorithm}</dd>
                </div>
                <div className="flex justify-between gap-2 border-b border-slate-800 pb-1.5">
                  <dt className="text-slate-400">SHA-256 Checksum</dt>
                  <dd className="font-mono text-amber-300">
                    {restorePreview.checksum ? `${restorePreview.checksum.slice(0, 16)}…` : "Legacy (no checksum)"}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-400">Created At</dt>
                  <dd className="text-slate-300">
                    {restorePreview.createdAt ? new Date(restorePreview.createdAt).toLocaleString() : "Unknown"}
                  </dd>
                </div>
              </dl>
            )}

            {verifiedPreview?.preview && (
              <div className="mt-3 rounded-lg border border-emerald-700/70 bg-emerald-950/40 p-3 text-xs space-y-1.5">
                <p className="font-bold text-emerald-300">✅ Decryption &amp; Integrity Verified</p>
                <p className="text-slate-200">
                  Records: {verifiedPreview.preview.totalRecords} · Matched users: {verifiedPreview.preview.matchedUsers} · Unknown skipped: {verifiedPreview.preview.unmatchedUsers}
                </p>
                <p className="text-slate-300">
                  XP changes in <span className="font-semibold">{verifiedPreview.mode}</span> mode: {verifiedPreview.preview.xpChanges}
                </p>
                <p className="text-slate-400">
                  Catalog items: {verifiedPreview.preview.catalogCounts?.categories || 0} categories, {verifiedPreview.preview.catalogCounts?.badges || 0} badges, {verifiedPreview.preview.catalogCounts?.challenges || 0} challenges
                </p>
              </div>
            )}
          </aside>
        </div>
      )}

      {/* Screen 3: CSV / JSON Progress Import */}
      {screen === "import" && (
        <div className="space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-lg font-bold text-emerald-300">Progress Import (CSV / JSON)</h3>
              <p className="text-xs text-slate-400">
                Import student progress with columns: <code>email,xp,eco_coins,passed_levels,badge_codes</code>.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setCsvText(SAMPLE_CSV)}
              className="rounded-lg border border-slate-600 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
            >
              Load Sample CSV
            </button>
          </div>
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
              placeholder={SAMPLE_CSV}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              className="w-full rounded bg-slate-800 p-2.5 text-xs text-white"
            />
            <button
              type="submit"
              disabled={importing || (!importFile && !csvText.trim())}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40"
            >
              {importing ? "Importing…" : "Import Progress"}
            </button>
          </form>
        </div>
      )}

      {/* Screen 4: Data Model Schema & Security Coverage */}
      {screen === "schema" && (
        <div className="space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-lg font-bold text-emerald-300">Backup Schema &amp; Model Coverage</h3>
              <p className="text-xs text-slate-400">
                Reviewed coverage across EcoQuest SQLAlchemy models from <code>GET /admin/backup/schema</code>.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                ["all", "All"],
                ["covered", "Covered"],
                ["partial", "Partial"],
                ["planned", "Planned"],
                ["excluded_security", "Security Excluded"],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setSchemaFilter(key)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    schemaFilter === key ? "bg-emerald-600 text-white" : "bg-slate-800 text-slate-300"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {schemaLoading ? (
            <p className="text-sm text-slate-400">Loading backup model matrix…</p>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-800">
              <table className="min-w-full text-left text-xs">
                <thead className="bg-slate-800 text-slate-200">
                  <tr>
                    <th className="p-3">Model</th>
                    <th className="p-3">Table</th>
                    <th className="p-3">Module</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Design Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredModels.map((m) => (
                    <tr key={m.model} className="border-t border-slate-800">
                      <td className="p-3 font-semibold text-white">{m.model}</td>
                      <td className="p-3 font-mono text-slate-300">{m.table}</td>
                      <td className="p-3 text-slate-400">{m.module}</td>
                      <td className="p-3">
                        <span
                          className={`inline-block rounded-full border px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                            STATUS_BADGE[m.status] || "bg-slate-800 text-slate-300 border-slate-600"
                          }`}
                        >
                          {m.status.replace("_", " ")}
                        </span>
                      </td>
                      <td className="p-3 text-slate-300">{m.notes}</td>
                    </tr>
                  ))}
                  {filteredModels.length === 0 && (
                    <tr>
                      <td colSpan={5} className="p-4 text-center text-slate-400">
                        No models match the selected filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {schemaInfo?.gamificationBackupFields?.length > 0 && (
        <div className="md:col-span-2 rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-xs text-slate-300">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-bold text-emerald-300">
              Gamification Data Included in Backups (Schema v{schemaInfo.schemaVersion})
            </h4>
            <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
              {schemaInfo.algorithm}
            </span>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {schemaInfo.gamificationBackupFields.map((field) => (
              <div key={field.key} className="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5">
                <div className="font-semibold text-white">{field.label}</div>
                <div className="mt-1 text-[11px] text-slate-400">
                  Sources: {(field.sources || []).join(", ")}
                </div>
                <div className="mt-1 text-[11px] text-emerald-300">{field.restorePolicy}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Result Summary Banner */}
      {summary && (
        <div className="rounded-xl border border-emerald-700 bg-emerald-950/50 p-4 text-sm space-y-2">
          <p className="font-semibold text-emerald-300">{summary.message}</p>
          <p className="text-xs text-slate-300">
            Updated users: {summary.updatedUsers} · Levels imported: {summary.levelsImported} · Badges awarded: {summary.badgesAwarded} · Skipped: {(summary.skipped || []).length}
          </p>
          {Array.isArray(summary.skipped) && summary.skipped.length > 0 && (
            <ul className="list-disc pl-5 text-xs text-amber-200 space-y-0.5">
              {summary.skipped.slice(0, 8).map((item, idx) => (
                <li key={idx}>
                  {item.email || `Row ${item.index ?? idx}`}: {item.reason}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
