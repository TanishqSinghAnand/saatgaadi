"""Small SQLite store: bookings, onboarded vehicles, pending voice/SMS confirmations and an activity log.
The pooled plan itself is recomputed from bookings, so it is kept in memory."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS bookings (id TEXT PRIMARY KEY, data TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS vehicles (id TEXT PRIMARY KEY, data TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS pending (caller TEXT PRIMARY KEY, data TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kind TEXT, text TEXT, sub TEXT);
            CREATE TABLE IF NOT EXISTS callers (caller TEXT PRIMARY KEY, data TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS recurring (id TEXT PRIMARY KEY, data TEXT NOT NULL, created REAL NOT NULL);
        """)
        self._db.commit()

    def _put(self, table: str, key_col: str, key: str, data: dict) -> None:
        with self._lock:
            self._db.execute(f"INSERT OR REPLACE INTO {table} ({key_col}, data, created) VALUES (?, ?, ?)",
                             (key, json.dumps(data, ensure_ascii=False), time.time()))
            self._db.commit()

    def _all(self, table: str) -> list[dict]:
        with self._lock:
            return [json.loads(r[0]) for r in self._db.execute(f"SELECT data FROM {table} ORDER BY created")]

    # bookings
    def add_booking(self, b: dict) -> None:
        self._put("bookings", "id", b["id"], b)

    def bookings(self) -> list[dict]:
        return self._all("bookings")

    def booking(self, bid: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM bookings WHERE id = ?", (bid,)).fetchone()
        return json.loads(row[0]) if row else None

    def delete_booking(self, bid: str) -> bool:
        with self._lock:
            n = self._db.execute("DELETE FROM bookings WHERE id = ?", (bid,)).rowcount
            self._db.commit()
        return n > 0

    # recurring orders (a farmer's repeat shipment pattern)
    def put_recurring(self, o: dict) -> None:
        with self._lock:  # keep the original created time so the list order stays stable after edits
            row = self._db.execute("SELECT created FROM recurring WHERE id = ?", (o["id"],)).fetchone()
            self._db.execute("INSERT OR REPLACE INTO recurring (id, data, created) VALUES (?, ?, ?)",
                             (o["id"], json.dumps(o, ensure_ascii=False), row[0] if row else time.time()))
            self._db.commit()

    def recurring(self) -> list[dict]:
        return self._all("recurring")

    def get_recurring(self, oid: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM recurring WHERE id = ?", (oid,)).fetchone()
        return json.loads(row[0]) if row else None

    # vehicles onboarded through the API
    def add_vehicle(self, v: dict) -> None:
        self._put("vehicles", "id", v["id"], v)

    def vehicles(self) -> list[dict]:
        return self._all("vehicles")

    # a booking read back to a caller and waiting for "haan"
    def set_pending(self, caller: str, data: dict) -> None:
        self._put("pending", "caller", caller, data)

    def pop_pending(self, caller: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM pending WHERE caller = ?", (caller,)).fetchone()
            self._db.execute("DELETE FROM pending WHERE caller = ?", (caller,))
            self._db.commit()
        return json.loads(row[0]) if row else None

    def get_pending(self, caller: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM pending WHERE caller = ?", (caller,)).fetchone()
        return json.loads(row[0]) if row else None

    # language each caller speaks, learnt on their first voice note
    def set_caller_lang(self, caller: str, lang: str) -> None:
        self._put("callers", "caller", caller, {"lang": lang})

    def caller_lang(self, caller: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM callers WHERE caller = ?", (caller,)).fetchone()
        return json.loads(row[0])["lang"] if row else None

    # activity log
    def log(self, kind: str, text: str, sub: str = "") -> None:
        with self._lock:
            self._db.execute("INSERT INTO events (ts, kind, text, sub) VALUES (?, ?, ?, ?)", (time.time(), kind, text, sub))
            self._db.commit()

    def events(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT ts, kind, text, sub FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"ts": r[0], "kind": r[1], "text": r[2], "sub": r[3]} for r in rows]

    def reset(self) -> None:
        with self._lock:
            self._db.executescript("DELETE FROM bookings; DELETE FROM vehicles; DELETE FROM pending; DELETE FROM events; DELETE FROM callers; DELETE FROM recurring;")
            self._db.commit()
