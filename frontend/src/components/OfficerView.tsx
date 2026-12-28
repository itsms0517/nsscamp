import { useEffect, useState, type FormEvent } from "react";
import QRCode from "qrcode";
import {
  apiFetch,
  formatIST,
  sessionDurationHours,
  type AttendanceRecord,
  type CampInfo,
  type CertificateInfo,
  type SessionInfo,
} from "../lib/api";
import { cacheSessions, getCachedSessions, type CachedSession } from "../lib/db";
import { computeQrCode, secondsRemainingInWindow } from "../lib/qr";

export function OfficerView({ isOnline }: { isOnline: boolean }) {
  const [camps, setCamps] = useState<CampInfo[]>([]);
  const [selectedCampId, setSelectedCampId] = useState<number>(0);
  const [sessions, setSessions] = useState<CachedSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number>(0);
  const [qrDataUrl, setQrDataUrl] = useState("");
  const [qrCodeText, setQrCodeText] = useState("");
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [attendance, setAttendance] = useState<AttendanceRecord[]>([]);
  const [certificates, setCertificates] = useState<CertificateInfo[]>([]);
  const [minPercent, setMinPercent] = useState<number>(75);
  const [csvText, setCsvText] = useState("");
  const [importMsg, setImportMsg] = useState("");
  const [officerTab, setOfficerTab] = useState<"qr" | "attendance" | "setup">("qr");
  const apiBase = "/api/v1";
  const [message, setMessage] = useState("");

  // Create camp form
  const [campName, setCampName] = useState("");
  const [village, setVillage] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  // Create session form
  const [sessionTitle, setSessionTitle] = useState("");
  const [sessionDate, setSessionDate] = useState("");
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("11:00");

  async function loadCamps() {
    if (!navigator.onLine) {
      const cached = await getCachedSessions();
      setSessions(cached);
      if (cached.length > 0 && !activeSessionId) setActiveSessionId(cached[0].id);
      return;
    }
    try {
      const list = await apiFetch<CampInfo[]>("/camps");
      setCamps(list);
      if (list.length > 0 && !selectedCampId) {
        setSelectedCampId(list[0].id);
      } else if (list.length === 0) {
        setOfficerTab("setup");
      }
    } catch {
      const cached = await getCachedSessions();
      setSessions(cached);
    }
  }

  async function loadCampDetails(campId: number) {
    if (!campId || !navigator.onLine) return;
    const sess = await apiFetch<SessionInfo[]>(`/camps/${campId}/sessions`);
    await cacheSessions(sess);
    setSessions(sess);
    if (sess.length > 0 && !activeSessionId) {
      setActiveSessionId(sess[0].id);
    }
    const att = await apiFetch<AttendanceRecord[]>(`/camps/${campId}/attendance`);
    setAttendance(att);
    const certs = await apiFetch<CertificateInfo[]>(`/camps/${campId}/certificates`);
    setCertificates(certs);
  }

  useEffect(() => {
    loadCamps();
  }, []);

  useEffect(() => {
    if (selectedCampId) loadCampDetails(selectedCampId);
  }, [selectedCampId]);

  useEffect(() => {
    const sess = sessions.find((s) => s.id === activeSessionId);
    if (!sess || !sess.qr_secret) {
      setQrDataUrl("");
      setQrCodeText("");
      return;
    }
    let cancelled = false;
    async function tick() {
      if (!sess?.qr_secret) return;
      const now = Date.now();
      const code = await computeQrCode(sess.qr_secret, sess.id, now);
      const payload = `${sess.id}|${code}`;
      const url = await QRCode.toDataURL(payload, { width: 220, margin: 2 });
      if (!cancelled) {
        setQrCodeText(code);
        setQrDataUrl(url);
        setSecondsLeft(secondsRemainingInWindow(now));
      }
    }
    tick();
    const timer = setInterval(tick, 1000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [activeSessionId, sessions]);

  async function handleCreateCamp(e: FormEvent) {
    e.preventDefault();
    setMessage("");
    try {
      const created = await apiFetch<CampInfo>("/camps", {
        method: "POST",
        body: JSON.stringify({
          name: campName,
          village,
          start_date: startDate,
          end_date: endDate,
        }),
      });
      setCamps((prev) => [created, ...prev]);
      setSelectedCampId(created.id);
      setCampName("");
      setVillage("");
      setMessage(`Camp "${created.name}" created.`);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to create camp");
    }
  }

  async function handleCreateSession(e: FormEvent) {
    e.preventDefault();
    if (!selectedCampId || !sessionDate || !startTime || !endTime) return;
    try {
      const startsAtIso = new Date(`${sessionDate}T${startTime}`).toISOString();
      const endsAtIso = new Date(`${sessionDate}T${endTime}`).toISOString();
      await apiFetch(`/camps/${selectedCampId}/sessions`, {
        method: "POST",
        body: JSON.stringify({
          title: sessionTitle,
          starts_at: startsAtIso,
          ends_at: endsAtIso,
        }),
      });
      setSessionTitle("");
      await loadCampDetails(selectedCampId);
      setMessage("Session created and secret cached for offline QR.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to create session");
    }
  }

  async function handleImportCsv(e: FormEvent) {
    e.preventDefault();
    setImportMsg("");
    if (!selectedCampId) {
      setImportMsg("Please create a camp first (see Create Camp below) before importing students.");
      return;
    }
    if (!csvText.trim()) {
      setImportMsg("Please paste CSV rows or upload a .csv file first.");
      return;
    }
    try {
      setImportMsg("Importing students...");
      const res = await apiFetch<{ created: number; updated: number; errors: Array<{ row: number; error: string }> }>(
        `/camps/${selectedCampId}/members/import`,
        {
          method: "POST",
          body: JSON.stringify({ csv: csvText }),
        }
      );
      const errNote = res.errors.length > 0 ? ` (${res.errors.length} row errors)` : "";
      const summary = `Imported: ${res.created} created, ${res.updated} updated${errNote}.`;
      setImportMsg(summary);
      setMessage(summary);
      setCsvText("");
    } catch (err) {
      const errText = err instanceof Error ? err.message : "Import failed";
      setImportMsg(errText);
      setMessage(errText);
    }
  }

  async function handleApprove(recordId: number, newStatus: "approved" | "rejected") {
    try {
      await apiFetch(`/attendance/${recordId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: newStatus }),
      });
      if (selectedCampId) await loadCampDetails(selectedCampId);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function handleIssueCertificates() {
    if (!selectedCampId) return;
    try {
      const res = await apiFetch<{ issued_count: number; certificates: CertificateInfo[] }>(
        `/camps/${selectedCampId}/certificates`,
        {
          method: "POST",
          body: JSON.stringify({ min_attendance_percent: minPercent }),
        }
      );
      setCertificates(res.certificates);
      setMessage(`Issued ${res.issued_count} certificates.`);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Certificate issuance failed");
    }
  }

  return (
    <div>
      {message && (
        <div className="card" style={{ borderColor: "var(--primary)" }}>
          {message}
        </div>
      )}

      {isOnline && (
        <div className="card">
          <label>
            <strong>Active Camp</strong>
            <select
              className="select"
              value={selectedCampId}
              onChange={(e) => setSelectedCampId(Number(e.target.value))}
            >
              {camps.length === 0 && <option value={0}>No camps yet — create one below</option>}
              {camps.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.village})
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      <div className="tabs">
        <button
          type="button"
          className={`tab-btn ${officerTab === "qr" ? "active" : ""}`}
          onClick={() => setOfficerTab("qr")}
        >
          Live QR
        </button>
        <button
          type="button"
          className={`tab-btn ${officerTab === "attendance" ? "active" : ""}`}
          onClick={() => setOfficerTab("attendance")}
        >
          Attendance ({attendance.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${officerTab === "setup" ? "active" : ""}`}
          onClick={() => setOfficerTab("setup")}
        >
          Setup & Import
        </button>
      </div>

      {officerTab === "qr" && (
        <div className="card">
          <h2>Live Session QR (Works Offline)</h2>
          <label>
            Select Session
            <select
              className="select"
              value={activeSessionId}
              onChange={(e) => setActiveSessionId(Number(e.target.value))}
            >
              {sessions.length === 0 && <option value={0}>No sessions</option>}
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title}
                </option>
              ))}
            </select>
          </label>
          {qrDataUrl && (
            <div className="qr-box">
              <img src={qrDataUrl} alt="Session QR" style={{ maxWidth: "100%", height: "auto" }} />
              <p style={{ fontSize: 20, fontWeight: 700, letterSpacing: 2, margin: "10px 0 4px" }}>
                {qrCodeText}
              </p>
              <p style={{ color: "var(--muted)", fontSize: 13, margin: 0 }}>
                Refreshes in {secondsLeft}s
              </p>
            </div>
          )}
        </div>
      )}

      {isOnline && officerTab === "attendance" && (
        <>
          <div className="card">
            <h3>Attendance Approval & Export</h3>
            {selectedCampId > 0 && (
              <div className="row" style={{ marginBottom: 12 }}>
                <a
                  className="btn btn-sm btn-secondary"
                  href={`${apiBase}/camps/${selectedCampId}/reports/attendance?format=csv`}
                >
                  Export CSV
                </a>
                <a
                  className="btn btn-sm btn-secondary"
                  href={`${apiBase}/camps/${selectedCampId}/reports/attendance?format=xlsx`}
                >
                  Export Excel
                </a>
                <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
                  Min %
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={minPercent}
                    onChange={(e) => setMinPercent(Number(e.target.value))}
                    style={{ width: 64, padding: "6px 8px", borderRadius: 6, border: "1px solid var(--border)" }}
                  />
                </label>
                <button className="btn btn-sm" onClick={handleIssueCertificates}>
                  Issue Certificates ({minPercent}%+)
                </button>
              </div>
            )}
            {attendance.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: 14 }}>No attendance records yet.</p>
            ) : (
              attendance.map((a) => (
                <div key={a.id} className="list-item">
                  <div>
                    <strong>{a.roll_no}</strong> {a.user_name} ({a.session_title}){" "}
                    <span className={`badge badge-${a.status}`}>{a.status}</span>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>
                      Scanned: {formatIST(a.scanned_at)}
                    </div>
                  </div>
                  <div className="row">
                    <button
                      className="btn btn-sm btn-success"
                      onClick={() => handleApprove(a.id, "approved")}
                    >
                      Approve
                    </button>
                    <button
                      className="btn btn-sm btn-danger"
                      onClick={() => handleApprove(a.id, "rejected")}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h3>Issued Certificates ({certificates.length})</h3>
            {certificates.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: 14 }}>No certificates issued yet.</p>
            ) : (
              <div>
                {certificates.map((c) => (
                  <div key={c.id} className="list-item">
                    <div>
                      <strong>{c.roll_no}</strong> {c.user_name}
                      <div style={{ fontSize: 12, color: "var(--muted)" }}>
                        {c.hours} hrs · Issued {formatIST(c.issued_at)}
                      </div>
                    </div>
                    <code style={{ fontWeight: 700, background: "#f1f5f9", padding: "4px 8px", borderRadius: 6 }}>
                      {c.code}
                    </code>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      {isOnline && officerTab === "setup" && (
        <>

          <div className="card">
            <h3>Import Students (CSV)</h3>
            <p style={{ color: "var(--muted)", fontSize: 13, marginTop: 4 }}>
              Required columns: <code>roll_no</code>, <code>name</code>. Optional:{" "}
              <code>phone</code>, <code>group</code>, <code>role</code> (<code>volunteer</code> or{" "}
              <code>group_leader</code>), <code>photo_consent</code> (<code>yes</code>/<code>no</code>),{" "}
              <code>password</code> (defaults to <code>roll_no</code>).
            </p>
            <div className="row" style={{ marginBottom: 8 }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() =>
                  setCsvText(
                    "roll_no,name,phone,group,role,photo_consent\nNSS101,Aarav Patil,9876543210,Group A,volunteer,yes\nNSS102,Meera Joshi,9876543211,Group A,group_leader,yes"
                  )
                }
              >
                Load Sample CSV
              </button>
              <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
                Upload .csv File
                <input
                  type="file"
                  accept=".csv,text/csv"
                  style={{ display: "none" }}
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    e.target.value = "";
                    if (file) setCsvText(await file.text());
                  }}
                />
              </label>
            </div>
            <form onSubmit={handleImportCsv}>
              <textarea
                className="textarea"
                rows={5}
                placeholder={"roll_no,name,phone,group,role,photo_consent\nNSS101,Aarav Patil,9876543210,Group A,volunteer,yes"}
                value={csvText}
                onChange={(e) => setCsvText(e.target.value)}
              />
              <button className="btn" type="submit">
                Import Students
              </button>
              {importMsg && <p style={{ fontSize: 14, marginTop: 8 }}>{importMsg}</p>}
            </form>
          </div>

          <div className="card">
            <h3>Sessions Schedule ({sessions.length})</h3>
            {sessions.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: 14 }}>No sessions scheduled yet.</p>
            ) : (
              <ul style={{ paddingLeft: 18, margin: 0 }}>
                {sessions.map((s) => (
                  <li key={s.id} style={{ marginBottom: 6 }}>
                    <strong>{s.title}</strong> — {formatIST(s.starts_at)} to {formatIST(s.ends_at)}{" "}
                    <span className="badge badge-synced">
                      {sessionDurationHours(s.starts_at, s.ends_at)} hrs
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="card">
            <h3>Create Session</h3>
            <form onSubmit={handleCreateSession}>
              <label>
                Title
                <input
                  className="input"
                  value={sessionTitle}
                  onChange={(e) => setSessionTitle(e.target.value)}
                  required
                />
              </label>
              <label>
                Date
                <input
                  className="input"
                  type="date"
                  value={sessionDate}
                  onChange={(e) => setSessionDate(e.target.value)}
                  required
                />
              </label>
              <div className="row">
                <label style={{ flex: 1 }}>
                  Start Time
                  <input
                    className="input"
                    type="time"
                    value={startTime}
                    onChange={(e) => setStartTime(e.target.value)}
                    required
                  />
                </label>
                <label style={{ flex: 1 }}>
                  End Time
                  <input
                    className="input"
                    type="time"
                    value={endTime}
                    onChange={(e) => setEndTime(e.target.value)}
                    required
                  />
                </label>
              </div>
              <button className="btn" type="submit">
                Add Session
              </button>
            </form>
          </div>

          <div className="card">
            <h3>Create Camp</h3>
            <form onSubmit={handleCreateCamp}>
              <label>
                Camp Name
                <input
                  className="input"
                  value={campName}
                  onChange={(e) => setCampName(e.target.value)}
                  required
                />
              </label>
              <label>
                Village
                <input
                  className="input"
                  value={village}
                  onChange={(e) => setVillage(e.target.value)}
                  required
                />
              </label>
              <div className="row">
                <label style={{ flex: 1 }}>
                  Start Date
                  <input
                    className="input"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    required
                  />
                </label>
                <label style={{ flex: 1 }}>
                  End Date
                  <input
                    className="input"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    required
                  />
                </label>
              </div>
              <button className="btn" type="submit">
                Create Camp
              </button>
            </form>
          </div>
        </>
      )}
    </div>
  );
}
