import { useEffect, useRef, useState, type FormEvent } from "react";
import { Html5Qrcode } from "html5-qrcode";
import {
  apiFetch,
  formatIST,
  sessionDurationHours,
  type AttendanceRecord,
  type CampInfo,
  type CertificateInfo,
  type SessionInfo,
} from "../lib/api";
import {
  cacheSessions,
  getCachedSessions,
  getPendingScans,
  removePendingScan,
  savePendingScan,
  type CachedSession,
  type PendingScan,
} from "../lib/db";

interface VolunteerViewProps {
  isOnline: boolean;
  onPendingCountChange: (count: number) => void;
}

export function VolunteerView({ isOnline, onPendingCountChange }: VolunteerViewProps) {
  const [sessions, setSessions] = useState<CachedSession[]>([]);
  const [pending, setPending] = useState<PendingScan[]>([]);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [certificates, setCertificates] = useState<CertificateInfo[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState<number>(0);
  const [qrInput, setQrInput] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);
  const scannerRef = useRef<Html5Qrcode | null>(null);

  async function refreshPending() {
    const items = await getPendingScans();
    setPending(items);
    onPendingCountChange(items.length);
    return items;
  }

  async function loadServerData() {
    if (!navigator.onLine) {
      const cached = await getCachedSessions();
      setSessions(cached);
      if (cached.length > 0 && !selectedSessionId) {
        setSelectedSessionId(cached[0].id);
      }
      return;
    }
    try {
      const camps = await apiFetch<CampInfo[]>("/camps");
      if (camps.length > 0) {
        const camp = camps[0];
        const serverSessions = await apiFetch<SessionInfo[]>(`/camps/${camp.id}/sessions`);
        await cacheSessions(serverSessions);
        setSessions(serverSessions);
        if (serverSessions.length > 0 && !selectedSessionId) {
          setSelectedSessionId(serverSessions[0].id);
        }
        const att = await apiFetch<AttendanceRecord[]>(`/camps/${camp.id}/attendance`);
        setRecords(att);
        const certs = await apiFetch<CertificateInfo[]>(`/camps/${camp.id}/certificates`);
        setCertificates(certs);
      }
    } catch {
      const cached = await getCachedSessions();
      setSessions(cached);
    }
  }

  async function syncNow() {
    const items = await getPendingScans();
    if (items.length === 0 || !navigator.onLine) return;
    setSyncing(true);
    setStatusMsg("");
    try {
      const res = await apiFetch<{
        results: Array<{ client_uuid: string; status: string; error?: string }>;
      }>("/attendance/sync", {
        method: "POST",
        body: JSON.stringify({
          scans: items.map((i) => ({
            session_id: i.session_id,
            code: i.code,
            scanned_at: i.scanned_at,
            client_uuid: i.client_uuid,
          })),
        }),
      });
      let createdCount = 0;
      let dupCount = 0;
      let errCount = 0;
      for (const r of res.results) {
        if (r.status === "created") {
          await removePendingScan(r.client_uuid);
          createdCount++;
        } else if (r.status === "duplicate") {
          await removePendingScan(r.client_uuid);
          dupCount++;
        } else if (r.status === "error") {
          errCount++;
          const orig = items.find((i) => i.client_uuid === r.client_uuid);
          if (orig) {
            await savePendingScan({ ...orig, status: "error", error: r.error || "Sync rejected" });
          }
        }
      }
      await refreshPending();
      await loadServerData();
      if (errCount > 0) {
        setStatusMsg(`Synced ${createdCount + dupCount}; ${errCount} failed (see reason below).`);
      } else {
        setStatusMsg("Sync completed.");
      }
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Sync failed; will retry.");
    } finally {
      setSyncing(false);
    }
  }

  useEffect(() => {
    refreshPending().then(() => {
      loadServerData();
      if (navigator.onLine) {
        syncNow();
      }
    });
  }, []);

  useEffect(() => {
    if (isOnline) {
      syncNow();
    }
  }, [isOnline]);

  async function processCode(rawValue: string) {
    if (!rawValue.trim()) return;
    let sessionId = selectedSessionId;
    let code = rawValue.trim().toUpperCase();
    if (code.includes("|")) {
      const [sid, rawCode] = code.split("|");
      const parsed = Number(sid);
      if (!Number.isNaN(parsed) && rawCode) {
        sessionId = parsed;
        code = rawCode.trim();
      }
    }
    if (!sessionId) return;

    const sessionTitle =
      sessions.find((s) => s.id === sessionId)?.title || `Session #${sessionId}`;

    const scan: PendingScan = {
      client_uuid: crypto.randomUUID(),
      session_id: sessionId,
      session_title: sessionTitle,
      code,
      scanned_at: new Date().toISOString(),
      status: "saved",
    };

    await savePendingScan(scan);
    setQrInput("");
    setStatusMsg("Saved on device (Not yet synced).");
    await refreshPending();

    if (navigator.onLine) {
      await syncNow();
    }
  }

  async function stopCamera() {
    if (scannerRef.current) {
      try {
        await scannerRef.current.stop();
        scannerRef.current.clear();
      } catch {
        // ignore if already stopped
      }
      scannerRef.current = null;
    }
    setCameraOpen(false);
  }

  function startCamera() {
    setStatusMsg("");
    setCameraOpen(true);
  }

  useEffect(() => {
    if (!cameraOpen) return;
    let cancelled = false;

    async function initScanner() {
      try {
        const scanner = new Html5Qrcode("qr-reader");
        scannerRef.current = scanner;
        const config = { fps: 10, qrbox: { width: 220, height: 220 } };
        const onScanSuccess = async (decodedText: string) => {
          await stopCamera();
          await processCode(decodedText);
        };
        try {
          await scanner.start({ facingMode: "environment" }, config, onScanSuccess, () => {});
        } catch {
          const cameras = await Html5Qrcode.getCameras();
          if (cameras.length === 0) throw new Error("No camera found on this device.");
          const backCam = cameras[cameras.length - 1];
          await scanner.start(backCam.id, config, onScanSuccess, () => {});
        }
        if (!cancelled) {
          setStatusMsg("Camera active — point at the Officer's QR code.");
        }
      } catch (err) {
        if (!cancelled) {
          setCameraOpen(false);
          setStatusMsg(
            err instanceof Error
              ? `Camera error: ${err.message}`
              : "Could not open camera."
          );
        }
      }
    }

    initScanner();
    return () => {
      cancelled = true;
      if (scannerRef.current) {
        scannerRef.current.stop().catch(() => {});
        scannerRef.current = null;
      }
    };
  }, [cameraOpen]);

  async function handleQrImageFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setStatusMsg("Reading QR from photo...");
    try {
      const scanner = new Html5Qrcode("qr-file-tmp");
      const decodedText = await scanner.scanFile(file, false);
      scanner.clear();
      await processCode(decodedText);
    } catch (err) {
      setStatusMsg(
        err instanceof Error
          ? `Could not read QR from photo: ${err.message}`
          : "No QR code found in photo."
      );
    }
  }

  async function handleSaveScan(e: FormEvent) {
    e.preventDefault();
    if (!selectedSessionId) {
      setStatusMsg("No active session selected.");
      return;
    }
    if (!qrInput.trim()) {
      setStatusMsg("Please scan the QR code above or type the 12-character code first.");
      return;
    }
    await processCode(qrInput);
  }

  return (
    <div>
      <div className="card">
        <h2>Mark Attendance</h2>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 14 }}>
          {!cameraOpen ? (
            <button
              type="button"
              className="btn"
              onClick={startCamera}
              disabled={sessions.length === 0}
            >
              Scan QR
            </button>
          ) : (
            <button type="button" className="btn btn-danger" onClick={stopCamera}>
              Stop Camera
            </button>
          )}
          <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
            Scan Photo
            <input
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleQrImageFile}
              style={{ display: "none" }}
              disabled={sessions.length === 0}
            />
          </label>
        </div>
        <div id="qr-file-tmp" style={{ display: "none" }} />
        {cameraOpen && (
          <div
            id="qr-reader"
            style={{
              width: "100%",
              maxWidth: 320,
              minHeight: 240,
              background: "#000",
              marginBottom: 12,
              borderRadius: 8,
              overflow: "hidden",
            }}
          />
        )}
        <form onSubmit={handleSaveScan}>
          <label>
            Session
            <select
              className="select"
              value={selectedSessionId}
              onChange={(e) => setSelectedSessionId(Number(e.target.value))}
            >
              {sessions.length === 0 && <option value={0}>No cached sessions</option>}
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            OR enter 12-character code manually
            <input
              className="input"
              value={qrInput}
              onChange={(e) => setQrInput(e.target.value)}
              placeholder="e.g. A1B2C3D4E5F6 or 1|A1B2C3D4E5F6"
            />
          </label>
          <button className="btn" type="submit" disabled={sessions.length === 0}>
            Save Attendance
          </button>
        </form>
        {statusMsg && <p style={{ fontSize: 14, marginTop: 8 }}>{statusMsg}</p>}
      </div>

      <div className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h3 style={{ margin: 0 }}>Offline Queue ({pending.length})</h3>
          <button
            className="btn btn-secondary"
            onClick={syncNow}
            disabled={!isOnline || syncing || pending.length === 0}
          >
            {syncing ? "Syncing..." : "Sync now"}
          </button>
        </div>
        {pending.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: 14 }}>All scans are synced.</p>
        ) : (
          <ul style={{ paddingLeft: 18 }}>
            {pending.map((p) => (
              <li key={p.client_uuid} style={{ marginBottom: 8 }}>
                <strong>{p.session_title}</strong> ({formatIST(p.scanned_at)}) —{" "}
                <span className={`badge ${p.status === "error" ? "badge-rejected" : "badge-saved"}`}>
                  {p.status === "error" ? "Sync Error" : "Saved (Not yet synced)"}
                </span>
                {p.error && (
                  <div style={{ color: "var(--danger)", fontSize: 13, marginTop: 2 }}>
                    {p.error}{" "}
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: "2px 8px", fontSize: 12, marginLeft: 6 }}
                      onClick={async () => {
                        await removePendingScan(p.client_uuid);
                        await refreshPending();
                      }}
                    >
                      Discard
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="card">
        <h3>My Synced Attendance</h3>
        {records.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: 14 }}>No synced records yet.</p>
        ) : (
          <ul style={{ paddingLeft: 18 }}>
            {records.map((r) => (
              <li key={r.id} style={{ marginBottom: 6 }}>
                <strong>{r.session_title}</strong> ({formatIST(r.scanned_at)}) —{" "}
                <span className={`badge badge-${r.status}`}>{r.status}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="card">
        <h3>My Certificates</h3>
        {certificates.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: 14 }}>No certificates issued yet.</p>
        ) : (
          <ul style={{ paddingLeft: 18 }}>
            {certificates.map((c) => (
              <li key={c.id} style={{ marginBottom: 6 }}>
                <strong>{c.camp_name}</strong> — Code:{" "}
                <code style={{ fontWeight: 700, background: "#f1f5f9", padding: "2px 6px", borderRadius: 4 }}>
                  {c.code}
                </code>{" "}
                ({c.hours} hrs)
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
