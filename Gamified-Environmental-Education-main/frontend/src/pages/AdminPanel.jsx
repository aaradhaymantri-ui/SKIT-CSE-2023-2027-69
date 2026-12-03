import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL, authFetch } from "../auth/api";
import { useAuth } from "../auth/AuthContext";

export default function AdminPanel() {
  const navigate = useNavigate();
  const { user: currentUser, signOut: endSession } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadUsers = async () => {
    setError("");
    try {
      const response = await authFetch(`${API_URL}/admin/users`);
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Unable to load users.");
      }
      setUsers(data.users || []);
    } catch (err) {
      setError(err.message || "Unable to load users.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const updateUser = async (userId, updates) => {
    try {
      const response = await authFetch(`${API_URL}/admin/users/${userId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "User update failed.");
      }
      setMessage(`Updated ${data.user.name}.`);
      await loadUsers();
    } catch (err) {
      setError(err.message || "User update failed.");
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
        <div className="mb-6 flex items-center justify-between gap-4">
          <div>
            <p className="text-sm uppercase tracking-[0.2em] text-green-300">Admin panel</p>
            <h1 className="mt-2 text-3xl font-bold">User management</h1>
            {currentUser?.is_super_admin && (
              <p className="mt-1 text-sm text-amber-300">Top-level administrator</p>
            )}
          </div>
          <button onClick={signOut} className="rounded-lg bg-red-600 px-4 py-2 font-semibold text-white">
            Sign out
          </button>
        </div>

        {error && <p className="mb-4 rounded bg-red-900/70 p-3 text-red-100">{error}</p>}
        {message && <p className="mb-4 rounded bg-emerald-900/70 p-3 text-emerald-100">{message}</p>}

        {loading ? (
          <p className="rounded bg-slate-800 p-4">Loading users…</p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-900/80">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-800 text-slate-200">
                <tr>
                  <th className="p-3">Name</th>
                  <th className="p-3">Email</th>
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
                    <td className="p-3 capitalize">{user.role}</td>
                    <td className="p-3">{user.is_active ? "Active" : "Inactive"}</td>
                    <td className="p-3">
                      <div className="flex gap-2">
                        <button
                          className="rounded bg-emerald-600 px-3 py-1 text-white"
                          onClick={() => updateUser(user.id, { is_active: !user.is_active })}
                          disabled={user.is_super_admin || (user.role === "admin" && !currentUser?.is_super_admin)}
                        >
                          {user.is_active ? "Disable" : "Enable"}
                        </button>
                        {currentUser?.is_super_admin && !user.is_super_admin && (
                          <button
                            className="rounded bg-sky-600 px-3 py-1 text-white"
                            onClick={() => updateUser(user.id, { role: user.role === "admin" ? "user" : "admin" })}
                          >
                            {user.role === "admin" ? "Demote" : "Promote"}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
