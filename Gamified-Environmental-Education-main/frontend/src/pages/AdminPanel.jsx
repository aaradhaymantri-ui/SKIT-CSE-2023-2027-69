import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AdminBackupImport from "../components/AdminBackupImport";
import AdminContentManager from "../components/AdminContentManager";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import CanvasAnalyticsCharts from "../components/CanvasAnalyticsCharts";
import ClassDashboardSection from "../components/ClassDashboardSection";
import CustomGameCreatorSection from "../components/CustomGameCreatorSection";
import TeacherDashboardSection from "../components/TeacherDashboardSection";
import { API_URL, authFetch } from "../auth/api";
import { useAuth } from "../auth/AuthContext";

export default function AdminPanel() {
  const navigate = useNavigate();
  const { user: currentUser, signOut: endSession } = useAuth();
  const [tab, setTab] = useState("users"); // 'users' | 'challenges' | 'analytics' | 'content' | 'backup'
  const [users, setUsers] = useState([]);
  const [userSearch, setUserSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState("name");
  const [sortOrder, setSortOrder] = useState("asc");
  const [submissions, setSubmissions] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [feedbacks, setFeedbacks] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadAll = useCallback(async () => {
    setError("");
    try {
      const userParams = new URLSearchParams({ sort: sortBy, order: sortOrder });
      if (userSearch.trim()) userParams.set("search", userSearch.trim());
      if (roleFilter !== "all") userParams.set("role", roleFilter);
      if (statusFilter !== "all") userParams.set("status", statusFilter);

      const [usersRes, chRes, anaRes] = await Promise.all([
        authFetch(`${API_URL}/admin/users?${userParams}`),
        authFetch(`${API_URL}/admin/challenges`),
        authFetch(`${API_URL}/analytics/admin`),
      ]);
      const [usersData, chData, anaData] = await Promise.all([
        usersRes.json(),
        chRes.json(),
        anaRes.json(),
      ]);
      if (!usersRes.ok) throw new Error(usersData.error || "Unable to load users.");
      setUsers(usersData.users || []);
      if (chRes.ok) setSubmissions(chData.submissions || []);
      if (anaRes.ok) setAnalytics(anaData);
    } catch (err) {
      setError(err.message || "Unable to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [userSearch, roleFilter, statusFilter, sortBy, sortOrder]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleChildStatus = useCallback(({ error: nextErr = "", message: nextMsg = "" }) => {
    if (nextErr !== undefined) setError(nextErr);
    if (nextMsg !== undefined) setMessage(nextMsg);
  }, []);

  const updateUser = async (userId, updates) => {
    setError("");
    setMessage("");
    try {
      const response = await authFetch(`${API_URL}/admin/users/${userId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "User update failed.");
      setMessage(`Updated ${data.user.name}.`);
      await loadAll();
    } catch (err) {
      setError(err.message || "User update failed.");
    }
  };

  const reviewSubmission = async (submissionId, action) => {
    setError("");
    setMessage("");
    try {
      const res = await authFetch(`${API_URL}/admin/challenges/${submissionId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, feedback: feedbacks[submissionId] || "" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to review challenge.");
      setMessage(`Challenge ${data.status}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const exportReport = async (format) => {
    try {
      const res = await authFetch(`${API_URL}/analytics/export?format=${format}`);
      if (!res.ok) throw new Error("Unable to export report.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ecoquest_admin_report.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  };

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
      <div className="relative z-10 mx-auto max-w-6xl">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm uppercase tracking-[0.2em] text-green-300">Admin panel</p>
            <h1 className="mt-1 text-3xl font-bold">Platform Management & Analytics</h1>
            {currentUser?.is_super_admin && (
              <p className="mt-1 text-sm text-amber-300">Top-level administrator</p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => exportReport("csv")} className="rounded-lg bg-emerald-700 px-3 py-2 text-sm font-semibold text-white">Export CSV</button>
            <button onClick={() => exportReport("xlsx")} className="rounded-lg bg-teal-700 px-3 py-2 text-sm font-semibold text-white">Export Excel</button>
            <button onClick={() => exportReport("pdf")} className="rounded-lg bg-rose-700 px-3 py-2 text-sm font-semibold text-white">Export PDF</button>
            <button onClick={() => exportReport("json")} className="rounded-lg bg-slate-700 px-3 py-2 text-sm font-semibold text-white">Export JSON</button>
            <button onClick={signOut} className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white">Sign out</button>
          </div>
        </div>

        <div className="mb-5 flex flex-wrap gap-2">
          {[
            ["users", `Users (${users.length})`],
            ["teacher", "Teacher Dashboard"],
            ["class", "Class Dashboard"],
            ["gameCreator", "Custom Game Creator"],
            ["challenges", `Challenges (${submissions.length})`],
            ["analytics", "Topic Analytics"],
            ["content", "Content Management"],
            ["backup", "Import & Backup"],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded-lg px-4 py-2 text-sm font-semibold ${tab === key ? "bg-emerald-600 text-white" : "bg-slate-800 text-slate-300"}`}
            >
              {label}
            </button>
          ))}
        </div>

        {error && <p className="mb-4 rounded bg-red-900/70 p-3 text-red-100">{error}</p>}
        {message && <p className="mb-4 rounded bg-emerald-900/70 p-3 text-emerald-100">{message}</p>}

        {loading ? (
          <p className="rounded bg-slate-800 p-4">Loading admin workspace…</p>
        ) : tab === "users" ? (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2 rounded-xl border border-slate-700 bg-slate-900/80 p-3">
              <input
                type="search"
                placeholder="Search name, email, or username…"
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                className="min-w-[200px] flex-1 rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
              />
              <select
                aria-label="Filter by role"
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value)}
                className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
              >
                <option value="all">All Roles</option>
                <option value="user">Students</option>
                <option value="teacher">Teachers</option>
                <option value="admin">Admins</option>
              </select>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
              >
                <option value="all">All Statuses</option>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
              <select
                aria-label="Sort users by"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
              >
                <option value="name">Sort: Name</option>
                <option value="xp">Sort: XP</option>
                <option value="eco_coins">Sort: Eco Coins</option>
                <option value="id">Sort: ID</option>
              </select>
              <button
                type="button"
                onClick={() => setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"))}
                className="rounded bg-slate-800 px-3 py-1.5 text-sm font-semibold text-slate-200"
              >
                {sortOrder === "asc" ? "↑ Asc" : "↓ Desc"}
              </button>
            </div>
            <div className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-900/80">
              <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-800 text-slate-200">
                <tr>
                  <th className="p-3">Name</th>
                  <th className="p-3">Email</th>
                  <th className="p-3">XP / Coins</th>
                  <th className="p-3">Account</th>
                  <th className="p-3">Role</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id} className="border-t border-slate-700">
                    <td className="p-3">{user.name}</td>
                    <td className="p-3">{user.email}</td>
                    <td className="p-3">{user.xp || 0} XP · {user.eco_coins || 0} 🪙</td>
                    <td className="p-3 capitalize">
                      <span>{user.account_type || (user.role === "user" ? "student" : "teacher")}</span>
                      {user.account_type === "teacher" && user.teacher_status === "pending" && (
                        <span className="ml-2 rounded-full bg-amber-900/70 px-2 py-0.5 text-xs font-semibold text-amber-200">
                          Pending
                        </span>
                      )}
                      {user.account_type === "teacher" && user.teacher_status === "rejected" && (
                        <span className="ml-2 rounded-full bg-rose-900/70 px-2 py-0.5 text-xs font-semibold text-rose-200">
                          Declined
                        </span>
                      )}
                    </td>
                    <td className="p-3 capitalize">{user.role === "user" ? "Student" : user.role}</td>
                    <td className="p-3">{user.is_active ? "Active" : "Inactive"}</td>
                    <td className="p-3">
                      <div className="flex flex-wrap gap-2">
                        <button
                          className="rounded bg-emerald-600 px-3 py-1 text-white disabled:opacity-40"
                          onClick={() => updateUser(user.id, { is_active: !user.is_active })}
                          disabled={user.is_super_admin || (user.role === "admin" && !currentUser?.is_super_admin)}
                        >
                          {user.is_active ? "Disable" : "Enable"}
                        </button>
                        {user.account_type === "teacher" && user.teacher_status === "pending" && (
                          <>
                            <button
                              className="rounded bg-teal-600 px-3 py-1 text-white"
                              onClick={() => updateUser(user.id, { teacher_status: "approved" })}
                            >
                              Approve Teacher
                            </button>
                            <button
                              className="rounded bg-rose-700 px-3 py-1 text-white"
                              onClick={() => updateUser(user.id, { teacher_status: "rejected" })}
                            >
                              Decline
                            </button>
                          </>
                        )}
                        {currentUser?.is_super_admin && !user.is_super_admin && (
                          <select
                            aria-label={`Role for ${user.name}`}
                            value={user.role}
                            onChange={(e) => updateUser(user.id, { role: e.target.value })}
                            className="rounded bg-sky-700 px-2.5 py-1 text-white"
                          >
                            <option value="user">Student</option>
                            <option value="teacher">Teacher</option>
                            <option value="admin">Admin</option>
                          </select>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : tab === "challenges" ? (
          <div className="space-y-3">
            {submissions.length === 0 ? (
              <p className="rounded-xl bg-slate-900 p-4 text-slate-400">No challenge submissions yet.</p>
            ) : (
              submissions.map((sub) => (
                <div key={sub.id} className="rounded-xl border border-slate-700 bg-slate-900/80 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <strong className="text-base">{sub.challengeTitle}</strong>
                      <p className="text-xs text-slate-400">{sub.userName} ({sub.userEmail}) · +{sub.xpReward} XP / +{sub.coinReward} Coins</p>
                    </div>
                    <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-bold uppercase">{sub.status}</span>
                  </div>
                  <p className="mt-2 text-sm text-slate-200">{sub.reflection}</p>
                  {sub.evidenceName && <p className="mt-1 text-xs text-emerald-300">Evidence file: {sub.evidenceName}</p>}
                  {sub.status !== "approved" && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      <input
                        type="text"
                        placeholder="Optional review feedback…"
                        value={feedbacks[sub.id] || ""}
                        onChange={(e) => setFeedbacks((prev) => ({ ...prev, [sub.id]: e.target.value }))}
                        className="flex-1 rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                      />
                      <button onClick={() => reviewSubmission(sub.id, "approve")} className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-semibold text-white">Approve</button>
                      <button onClick={() => reviewSubmission(sub.id, "reject")} className="rounded bg-rose-600 px-3 py-1.5 text-sm font-semibold text-white">Reject</button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        ) : tab === "analytics" ? (
          <div className="space-y-6">
            {analytics?.overview && (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                {[
                  ["Active Users", analytics.overview.activeUsers],
                  ["Quiz Attempts", analytics.overview.quizAttempts],
                  ["Pass Rate", `${analytics.overview.quizPassRate}%`],
                  ["Pending Challenges", analytics.overview.pendingChallenges],
                ].map(([label, val]) => (
                  <div key={label} className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-center">
                    <div className="text-2xl font-bold text-emerald-400">{val}</div>
                    <div className="text-xs text-slate-400">{label}</div>
                  </div>
                ))}
              </div>
            )}

            <CanvasAnalyticsCharts topics={analytics?.topics || []} forceDark />

            <div className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-900/80">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-slate-800 text-slate-200">
                  <tr>
                    <th className="p-3">Topic</th>
                    <th className="p-3">Attempts</th>
                    <th className="p-3">Accuracy</th>
                    <th className="p-3">Avg Score</th>
                    <th className="p-3">Passed</th>
                  </tr>
                </thead>
                <tbody>
                  {(analytics?.topics || []).map((t) => (
                    <tr key={t.category} className="border-t border-slate-700">
                      <td className="p-3">{t.categoryName}</td>
                      <td className="p-3">{t.attempts}</td>
                      <td className="p-3">{t.accuracy}%</td>
                      <td className="p-3">{t.avgScore}%</td>
                      <td className="p-3">{t.passedCount}</td>
                    </tr>
                  ))}
                  {(!analytics?.topics || analytics.topics.length === 0) && (
                    <tr><td colSpan={5} className="p-4 text-center text-slate-400">No quiz attempts recorded yet.</td></tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-900/80">
              <div className="border-b border-slate-700 px-4 py-3">
                <h2 className="text-base font-bold text-amber-300">Frequently-Incorrect Questions</h2>
              </div>
              <table className="min-w-full text-left text-sm">
                <thead className="bg-slate-800 text-slate-200">
                  <tr>
                    <th className="p-3">Question</th>
                    <th className="p-3">Category</th>
                    <th className="p-3">Attempts</th>
                    <th className="p-3">Incorrect</th>
                    <th className="p-3">Error Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {(analytics?.frequentlyIncorrectQuestions || []).map((q) => (
                    <tr key={q.questionId} className="border-t border-slate-700">
                      <td className="p-3">{q.question}</td>
                      <td className="p-3">{q.category}</td>
                      <td className="p-3">{q.attempts}</td>
                      <td className="p-3">{q.incorrectCount}</td>
                      <td className="p-3 text-rose-300">{q.errorRate}%</td>
                    </tr>
                  ))}
                  {(!analytics?.frequentlyIncorrectQuestions || analytics.frequentlyIncorrectQuestions.length === 0) && (
                    <tr><td colSpan={5} className="p-4 text-center text-slate-400">No incorrect answers recorded yet.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        ) : tab === "teacher" ? (
          <TeacherDashboardSection onStatus={handleChildStatus} />
        ) : tab === "class" ? (
          <ClassDashboardSection onStatus={handleChildStatus} />
        ) : tab === "gameCreator" ? (
          <CustomGameCreatorSection onStatus={handleChildStatus} />
        ) : tab === "content" ? (
          <AdminContentManager onStatus={handleChildStatus} />
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-700 bg-slate-900/80 px-4 py-3">
              <p className="text-xs text-slate-300">
                Dedicated Backup &amp; Restore Center is also available as a standalone screen.
              </p>
              <Link
                to="/admin/backup"
                className="rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
              >
                Open Dedicated Backup Screen →
              </Link>
            </div>
            <AdminBackupImport onStatus={handleChildStatus} onDataChanged={loadAll} />
          </div>
        )}
      </div>
    </div>
  );
}
