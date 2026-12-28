import { useEffect, useState } from "react";
import { apiFetch, setAuthToken, type UserInfo } from "./lib/api";
import { getMeta, getPendingScans, setMeta } from "./lib/db";
import { ChangePasswordView, LoginView } from "./components/LoginView";
import { OfficerView } from "./components/OfficerView";
import { VerifyView } from "./components/VerifyView";
import { VolunteerView } from "./components/VolunteerView";

export function App() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [pendingCount, setPendingCount] = useState(0);
  const [tab, setTab] = useState<"app" | "verify">("app");

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  useEffect(() => {
    getPendingScans().then((items) => setPendingCount(items.length));
    if (navigator.onLine) {
      apiFetch<UserInfo>("/auth/me")
        .then(async (u) => {
          setUser(u);
          await setMeta("user", u);
        })
        .catch(async () => {
          if (!navigator.onLine) {
            const cached = await getMeta<UserInfo>("user");
            if (cached) setUser(cached);
          } else {
            setAuthToken(null);
            await setMeta("user", null);
            setUser(null);
          }
        });
    } else {
      getMeta<UserInfo>("user").then((cached) => {
        if (cached) setUser(cached);
      });
    }
  }, []);

  async function handleLogout() {
    if (pendingCount > 0) {
      alert("You have unsynced attendance records. Please sync before logging out.");
      return;
    }
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore if offline
    }
    setAuthToken(null);
    await setMeta("user", null);
    setUser(null);
  }

  return (
    <div className="container">
      <header className="header">
        <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
          <strong style={{ fontSize: 16, whiteSpace: "nowrap" }}>NSS Camp Trail</strong>
          <span className={`badge ${isOnline ? "badge-online" : "badge-offline"}`}>
            {isOnline ? "Online" : "Offline"}
          </span>
        </div>
        <div className="row" style={{ flexWrap: "nowrap", gap: 6 }}>
          <button
            className="btn btn-sm btn-secondary"
            style={{ whiteSpace: "nowrap" }}
            onClick={() => setTab(tab === "app" ? "verify" : "app")}
          >
            {tab === "app" ? "Verify" : "Back"}
          </button>
          {user && (
            <button
              className="btn btn-sm btn-secondary"
              style={{ whiteSpace: "nowrap" }}
              onClick={handleLogout}
              disabled={pendingCount > 0}
              title={pendingCount > 0 ? "Sync pending records first" : "Sign out"}
            >
              Logout
            </button>
          )}
        </div>
      </header>

      {tab === "verify" ? (
        <VerifyView />
      ) : !user ? (
        <LoginView
          onSuccess={async (u) => {
            if (u.token) setAuthToken(u.token);
            setUser(u);
            await setMeta("user", u);
          }}
        />
      ) : user.must_change_password ? (
        <ChangePasswordView
          onSuccess={async (u) => {
            if (u.token) setAuthToken(u.token);
            setUser(u);
            await setMeta("user", u);
          }}
        />
      ) : user.role === "officer" || user.role === "admin" ? (
        <OfficerView isOnline={isOnline} />
      ) : (
        <VolunteerView isOnline={isOnline} onPendingCountChange={setPendingCount} />
      )}
    </div>
  );
}
