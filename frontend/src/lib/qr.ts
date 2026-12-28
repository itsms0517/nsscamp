const QR_STEP_SECONDS = 30;

function hexToBytes(hex: string): Uint8Array {
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < bytes.length; i++) {
    bytes[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return bytes;
}

export async function computeQrCode(
  qrSecretHex: string,
  sessionId: number,
  timestampMs: number = Date.now()
): Promise<string> {
  const step = Math.floor(timestampMs / 1000 / QR_STEP_SECONDS);
  const keyBytes = hexToBytes(qrSecretHex);
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes.buffer as ArrayBuffer,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const msg = new TextEncoder().encode(`${sessionId}:${step}`);
  const sig = await crypto.subtle.sign("HMAC", key, msg);
  const hex = Array.from(new Uint8Array(sig))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  return hex.slice(0, 12).toUpperCase();
}

export function secondsRemainingInWindow(timestampMs: number = Date.now()): number {
  const elapsed = Math.floor(timestampMs / 1000) % QR_STEP_SECONDS;
  return QR_STEP_SECONDS - elapsed;
}
