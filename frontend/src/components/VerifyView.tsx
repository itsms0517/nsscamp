import { useState, type FormEvent } from "react";
import { apiFetch } from "../lib/api";

interface VerifyResult {
  valid: boolean;
  code: string;
  name: string;
  camp: string;
  village: string;
  start_date: string;
  end_date: string;
  hours: number;
}

export function VerifyView() {
  const [code, setCode] = useState("");
  const [result, setResult] = useState<VerifyResult | null>(null);
  const [error, setError] = useState("");

  async function handleVerify(e: FormEvent) {
    e.preventDefault();
    setError("");
    setResult(null);
    try {
      const data = await apiFetch<VerifyResult>(`/verify/${encodeURIComponent(code.trim())}`);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Certificate not found");
    }
  }

  return (
    <div className="card">
      <h2>Verify NSS Certificate</h2>
      <form onSubmit={handleVerify}>
        <label>
          Certificate Code
          <input
            className="input"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="e.g. NSS-A1B2C3D4"
            required
          />
        </label>
        <button className="btn" type="submit">
          Verify
        </button>
      </form>
      {error && <p style={{ color: "var(--danger)", marginTop: 12 }}>{error}</p>}
      {result && (
        <div style={{ marginTop: 16, padding: 12, background: "#f8fafc", borderRadius: 8 }}>
          <p>
            <strong>Status:</strong>{" "}
            <span className={`badge ${result.valid ? "badge-approved" : "badge-rejected"}`}>
              {result.valid ? "Valid" : "Revoked"}
            </span>
          </p>
          <p><strong>Volunteer:</strong> {result.name}</p>
          <p><strong>Camp:</strong> {result.camp} ({result.village})</p>
          <p><strong>Dates:</strong> {result.start_date} to {result.end_date}</p>
          <p><strong>Hours:</strong> {result.hours}</p>
        </div>
      )}
    </div>
  );
}
