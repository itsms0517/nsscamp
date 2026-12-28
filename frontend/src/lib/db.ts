import { openDB, type DBSchema } from "idb";

export interface PendingScan {
  client_uuid: string;
  session_id: number;
  session_title: string;
  code: string;
  scanned_at: string;
  status: "saved" | "error";
  error?: string;
}

export interface CachedSession {
  id: number;
  camp: number;
  title: string;
  starts_at: string;
  ends_at: string;
  qr_secret?: string;
}

interface NSSDB extends DBSchema {
  pending_scans: {
    key: string;
    value: PendingScan;
  };
  cached_sessions: {
    key: number;
    value: CachedSession;
  };
  meta: {
    key: string;
    value: unknown;
  };
}

const dbPromise = openDB<NSSDB>("nss-camp-trail", 1, {
  upgrade(db) {
    if (!db.objectStoreNames.contains("pending_scans")) {
      db.createObjectStore("pending_scans", { keyPath: "client_uuid" });
    }
    if (!db.objectStoreNames.contains("cached_sessions")) {
      db.createObjectStore("cached_sessions", { keyPath: "id" });
    }
    if (!db.objectStoreNames.contains("meta")) {
      db.createObjectStore("meta");
    }
  },
});

export async function savePendingScan(scan: PendingScan): Promise<void> {
  const db = await dbPromise;
  await db.put("pending_scans", scan);
}

export async function getPendingScans(): Promise<PendingScan[]> {
  const db = await dbPromise;
  return db.getAll("pending_scans");
}

export async function removePendingScan(clientUuid: string): Promise<void> {
  const db = await dbPromise;
  await db.delete("pending_scans", clientUuid);
}

export async function cacheSessions(sessions: CachedSession[]): Promise<void> {
  const db = await dbPromise;
  const tx = db.transaction("cached_sessions", "readwrite");
  await tx.store.clear();
  for (const s of sessions) {
    await tx.store.put(s);
  }
  await tx.done;
}

export async function getCachedSessions(): Promise<CachedSession[]> {
  const db = await dbPromise;
  return db.getAll("cached_sessions");
}

export async function setMeta<T>(key: string, value: T): Promise<void> {
  const db = await dbPromise;
  await db.put("meta", value, key);
}

export async function getMeta<T>(key: string): Promise<T | undefined> {
  const db = await dbPromise;
  return db.get("meta", key) as Promise<T | undefined>;
}
