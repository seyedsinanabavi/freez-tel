from future import annotations

import time

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, username TEXT,
    credits INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT, phone TEXT,
    api_id INTEGER NOT NULL, api_hash TEXT NOT NULL,
    session TEXT NOT NULL, proxy TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    health TEXT NOT NULL DEFAULT 'unknown',
    trust TEXT NOT NULL DEFAULT 'fresh',
    reports_sent INTEGER NOT NULL DEFAULT 0,
    day_reports INTEGER NOT NULL DEFAULT 0,
    day_stamp TEXT,
    last_used INTEGER, created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    value TEXT NOT NULL, kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued', result TEXT,
    requested_by INTEGER, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_id INTEGER NOT NULL, session_id INTEGER NOT NULL,
    ok INTEGER NOT NULL, error TEXT, created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_target ON reports(target_id);

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_id INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'running',
    cycle INTEGER NOT NULL DEFAULT 0, reports_ok INTEGER NOT NULL DEFAULT 0,
    tier TEXT, started_at INTEGER NOT NULL, finished_at INTEGER
);
"""


class DB:
    def init(self, path: str) -> None:
        self.path = path

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(SCHEMA)
            await db.commit()

    # ---------- users ----------
    async def ensure_user(self, user_id: int, username: str | None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT OR IGNORE INTO users (user_id, username, created_at) VALUES (?,?,?)",
                (user_id, username, int(time.time())),
            )
            await db.commit()

    async def get_user(self, user_id: int) -> dict | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def add_credits(self, user_id: int, amount: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE users SET credits=credits+? WHERE user_id=?", (amount, user_id)
            )
            await db.commit()

    async def spend_credits(self, user_id: int, amount: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "UPDATE users SET credits=credits-? WHERE user_id=? AND credits>=?",
                (amount, user_id, amount),
            )
            await db.commit()
            return cur.rowcount > 0

    # ---------- sessions ----------
    async def add_session(self, label, phone, api_id, api_hash, session, proxy) -> int:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO sessions (label,phone,api_id,api_hash,session,proxy,created_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (label, phone, api_id, api_hash, session, proxy, int(time.time())),
            )
            await db.commit()
            return cur.lastrowid

    async def list_sessions(self, limit: int = 100) -> list[dict]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [dict(r) for r in await cur.fetchall()]
async def get_session(self, sid: int) -> dict | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM sessions WHERE id=?", (sid,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def set_session_status(self, sid: int, status: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE sessions SET status=? WHERE id=?", (status, sid))
            await db.commit()

    async def mark_health(self, sid: int, health: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE sessions SET health=? WHERE id=?", (health, sid))
            await db.commit()

    async def mark_trust(self, sid: int, trust: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE sessions SET trust=? WHERE id=?", (trust, sid))
            await db.commit()

    async def touch(self, sid: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE sessions SET last_used=? WHERE id=?", (int(time.time()), sid))
            await db.commit()

    async def mark_used(self, sid: int) -> None:
        today = time.strftime("%Y-%m-%d")
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE sessions SET reports_sent=reports_sent+1,"
                " day_reports=CASE WHEN day_stamp=? THEN day_reports+1 ELSE 1 END,"
                " day_stamp=?, last_used=? WHERE id=?",
                (today, today, int(time.time()), sid),
            )
            await db.commit()

    async def delete_session(self, sid: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM sessions WHERE id=?", (sid,))
            await db.commit()

    async def pick_healthy(self, limit: int, exclude_campaign: int = 0) -> list[dict]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            if exclude_campaign:
                cur = await db.execute(
                    "SELECT * FROM sessions WHERE health='ok' AND status='active'"
                    " AND id NOT IN (SELECT r.session_id FROM reports r"
                    "   JOIN campaigns c ON c.target_id=r.target_id WHERE c.id=?)"
                    " ORDER BY CASE trust WHEN 'aged' THEN 0 WHEN 'warm' THEN 1 ELSE 2 END,"
                    " reports_sent ASC, RANDOM() LIMIT ?",
                    (exclude_campaign, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM sessions WHERE health='ok' AND status='active'"
                    " ORDER BY CASE trust WHEN 'aged' THEN 0 WHEN 'warm' THEN 1 ELSE 2 END,"
                    " reports_sent ASC, RANDOM() LIMIT ?",
                    (limit,),
                )
            return [dict(r) for r in await cur.fetchall()]

    async def pool_size(self) -> dict:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT health, COUNT(*) FROM sessions GROUP BY health"
            )
            return {h: n for h, n in await cur.fetchall()}

    # ---------- targets ----------
    async def create_target(self, value: str, kind: str, by: int) -> int:
        now = int(time.time())
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO targets (value,kind,requested_by,created_at,updated_at)"
                " VALUES (?,?,?,?,?)",
                (value, kind, by, now, now),
            )
            await db.commit()
            return cur.lastrowid
async def get_target(self, tid: int) -> dict | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM targets WHERE id=?", (tid,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def update_target(self, tid: int, status: str, result: str | None = None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE targets SET status=?, result=COALESCE(?,result), updated_at=? WHERE id=?",
                (status, result, int(time.time()), tid),
            )
            await db.commit()

    # ---------- reports / campaigns ----------
    async def add_report(self, tid: int, sid: int, ok: bool, error: str | None) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO reports (target_id,session_id,ok,error,created_at) VALUES (?,?,?,?,?)",
                (tid, sid, int(ok), error, int(time.time())),
            )
            await db.commit()

    async def create_campaign(self, tid: int) -> int:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO campaigns (target_id,started_at) VALUES (?,?)",
                (tid, int(time.time())),
            )
            await db.commit()
            return cur.lastrowid

    async def bump_campaign(self, cid: int, ok: int, tier: str | None, cycle: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE campaigns SET reports_ok=reports_ok+?, tier=COALESCE(?,tier), cycle=?"
                " WHERE id=?",
                (ok, tier, cycle, cid),
            )
            await db.commit()

    async def finish_campaign(self, cid: int, state: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE campaigns SET state=?, finished_at=? WHERE id=?",
                (state, int(time.time()), cid),
            )
            await db.commit()

    async def month_frozen(self) -> int:
        since = int(time.time()) - 30 * 86400
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM campaigns WHERE state='frozen' AND finished_at>?",
                (since,),
            )
            (n,) = await cur.fetchone()
            return n

    async def stats(self) -> dict:
        async with aiosqlite.connect(self.path) as db:
            out = {}
            for key, sql in {
                "users": "SELECT COUNT(*) FROM users",
                "sessions": "SELECT COUNT(*) FROM sessions WHERE health='ok'",
                "targets": "SELECT COUNT(*) FROM targets",
                "reports": "SELECT COUNT(*) FROM reports",
                "frozen": "SELECT COUNT(*) FROM campaigns WHERE state='frozen'",
            }.items():
                cur = await db.execute(sql)
                (out[key],) = await cur.fetchone()
            return out
