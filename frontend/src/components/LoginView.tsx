import { useState, type FormEvent } from "react";
import { apiFetch, type UserInfo } from "../lib/api";

interface LoginViewProps {
  onSuccess: (user: UserInfo) => void;
}

export function LoginView({ onSuccess }: LoginViewProps) {
  const [rollNo, setRollNo] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await apiFetch<UserInfo>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ roll_no: rollNo, password }),
      });
      onSuccess(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card">
      <h2>Sign in to NSS Camp Trail</h2>
      <p style={{ color: "var(--muted)", fontSize: 14 }}>
        Log in once before going to the camp site so your schedule is cached offline.
      </p>
      <form onSubmit={handleSubmit}>
        <label>
          Roll No / Officer ID
          <input
            className="input"
            value={rollNo}
            onChange={(e) => setRollNo(e.target.value)}
            placeholder="e.g. NSS101"
            required
          />
        </label>
        <label>
          Password
          <input
            className="input"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error && <p style={{ color: "var(--danger)", fontSize: 14 }}>{error}</p>}
        <button className="btn" type="submit" disabled={loading}>
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}

export function ChangePasswordView({ onSuccess }: LoginViewProps) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const user = await apiFetch<UserInfo>("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      onSuccess(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update password");
    }
  }

  return (
    <div className="card">
      <h2>Change Initial Password</h2>
      <p style={{ color: "var(--muted)", fontSize: 14 }}>
        You must set a new password before continuing.
      </p>
      <form onSubmit={handleSubmit}>
        <label>
          Current Password
          <input
            className="input"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
        </label>
        <label>
          New Password (min 6 chars)
          <input
            className="input"
            type="password"
            minLength={6}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
        </label>
        {error && <p style={{ color: "var(--danger)", fontSize: 14 }}>{error}</p>}
        <button className="btn" type="submit">
          Update Password
        </button>
      </form>
    </div>
  );
}
