import hashlib
import hmac
from datetime import datetime


QR_STEP_SECONDS = 30


def compute_qr_code(qr_secret: str, session_id: int, timestamp_seconds: float) -> str:
    """Compute a deterministic 12-char uppercase HMAC code for a 30s time window."""
    step = int(timestamp_seconds // QR_STEP_SECONDS)
    key = bytes.fromhex(qr_secret)
    msg = f"{session_id}:{step}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:12].upper()


def verify_qr_code(qr_secret: str, session_id: int, code: str, scanned_at: datetime) -> bool:
    """Verify code against scanned_at time window with +-1 step (30s) tolerance."""
    normalized = (code or "").strip().upper()
    if not normalized:
        return False
    ts = scanned_at.timestamp()
    for offset in (-QR_STEP_SECONDS, 0, QR_STEP_SECONDS):
        expected = compute_qr_code(qr_secret, session_id, ts + offset)
        if hmac.compare_digest(expected, normalized):
            return True
    return False
