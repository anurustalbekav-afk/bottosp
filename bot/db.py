"""SQLite storage (aiosqlite) for users, mods, orders."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from time import time
from typing import List, Optional

import aiosqlite


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    created_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS mods (
    slug        TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price       REAL NOT NULL,
    currency    TEXT NOT NULL DEFAULT 'RUB',
    entry       TEXT NOT NULL DEFAULT 'gamemode.pwn',
    enabled     INTEGER NOT NULL DEFAULT 1,
    created_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    mod_slug      TEXT NOT NULL,
    ip_address    TEXT NOT NULL,
    amount        REAL NOT NULL,
    currency      TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending',  -- pending|paid|failed|delivered|cancelled
    payment_id    TEXT,                              -- Platega transaction id
    payment_url   TEXT,
    archive_path  TEXT,
    created_at    INTEGER NOT NULL,
    updated_at    INTEGER NOT NULL,
    FOREIGN KEY (mod_slug) REFERENCES mods(slug)
);

CREATE INDEX IF NOT EXISTS idx_orders_user      ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_payment   ON orders(payment_id);
CREATE INDEX IF NOT EXISTS idx_orders_status    ON orders(status);
"""


@dataclass
class Mod:
    slug: str
    title: str
    description: str
    price: float
    currency: str
    entry: str
    enabled: bool
    created_at: int


@dataclass
class Order:
    id: int
    user_id: int
    mod_slug: str
    ip_address: str
    amount: float
    currency: str
    status: str
    payment_id: Optional[str]
    payment_url: Optional[str]
    archive_path: Optional[str]
    created_at: int
    updated_at: int


class Database:
    def __init__(self, path: Path):
        self.path = path

    async def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(SCHEMA)
            await db.commit()

    # ---- users ----
    async def upsert_user(self, user_id: int, username: Optional[str], first_name: Optional[str]) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users(user_id, username, first_name, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name
                """,
                (user_id, username, first_name, int(time())),
            )
            await db.commit()

    # ---- mods ----
    async def upsert_mod(self, mod: Mod) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO mods(slug, title, description, price, currency, entry, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title       = excluded.title,
                    description = excluded.description,
                    price       = excluded.price,
                    currency    = excluded.currency,
                    entry       = excluded.entry,
                    enabled     = excluded.enabled
                """,
                (
                    mod.slug, mod.title, mod.description, mod.price, mod.currency,
                    mod.entry, 1 if mod.enabled else 0, mod.created_at,
                ),
            )
            await db.commit()

    async def list_mods(self, only_enabled: bool = True) -> List[Mod]:
        q = "SELECT slug,title,description,price,currency,entry,enabled,created_at FROM mods"
        if only_enabled:
            q += " WHERE enabled=1"
        q += " ORDER BY created_at DESC"
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(q) as cur:
                rows = await cur.fetchall()
        return [Mod(r[0], r[1], r[2], r[3], r[4], r[5], bool(r[6]), r[7]) for r in rows]

    async def get_mod(self, slug: str) -> Optional[Mod]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT slug,title,description,price,currency,entry,enabled,created_at FROM mods WHERE slug=?",
                (slug,),
            ) as cur:
                r = await cur.fetchone()
        if not r:
            return None
        return Mod(r[0], r[1], r[2], r[3], r[4], r[5], bool(r[6]), r[7])

    async def delete_mod(self, slug: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM mods WHERE slug=?", (slug,))
            await db.commit()

    async def set_mod_enabled(self, slug: str, enabled: bool) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE mods SET enabled=? WHERE slug=?", (1 if enabled else 0, slug))
            await db.commit()

    # ---- orders ----
    async def create_order(
        self,
        user_id: int,
        mod_slug: str,
        ip_address: str,
        amount: float,
        currency: str,
    ) -> int:
        now = int(time())
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                """
                INSERT INTO orders(user_id, mod_slug, ip_address, amount, currency, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (user_id, mod_slug, ip_address, amount, currency, now, now),
            )
            await db.commit()
            return cur.lastrowid  # type: ignore[return-value]

    async def attach_payment(self, order_id: int, payment_id: str, payment_url: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE orders SET payment_id=?, payment_url=?, updated_at=? WHERE id=?",
                (payment_id, payment_url, int(time()), order_id),
            )
            await db.commit()

    async def set_order_status(self, order_id: int, status: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE orders SET status=?, updated_at=? WHERE id=?",
                (status, int(time()), order_id),
            )
            await db.commit()

    async def set_order_archive(self, order_id: int, archive_path: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE orders SET archive_path=?, updated_at=? WHERE id=?",
                (archive_path, int(time()), order_id),
            )
            await db.commit()

    async def get_order(self, order_id: int) -> Optional[Order]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT id,user_id,mod_slug,ip_address,amount,currency,status,payment_id,payment_url,archive_path,created_at,updated_at "
                "FROM orders WHERE id=?",
                (order_id,),
            ) as cur:
                r = await cur.fetchone()
        return Order(*r) if r else None

    async def get_order_by_payment_id(self, payment_id: str) -> Optional[Order]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT id,user_id,mod_slug,ip_address,amount,currency,status,payment_id,payment_url,archive_path,created_at,updated_at "
                "FROM orders WHERE payment_id=?",
                (payment_id,),
            ) as cur:
                r = await cur.fetchone()
        return Order(*r) if r else None

    async def list_user_paid_orders(self, user_id: int) -> List[Order]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT id,user_id,mod_slug,ip_address,amount,currency,status,payment_id,payment_url,archive_path,created_at,updated_at "
                "FROM orders WHERE user_id=? AND status IN ('paid','delivered') ORDER BY created_at DESC",
                (user_id,),
            ) as cur:
                rows = await cur.fetchall()
        return [Order(*r) for r in rows]


def load_mod_json(mod_dir: Path) -> Mod:
    """Load mod metadata from <mod_dir>/mod.json."""
    meta_path = mod_dir / "mod.json"
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    return Mod(
        slug=data["slug"],
        title=data["title"],
        description=data.get("description", ""),
        price=float(data["price"]),
        currency=data.get("currency", "RUB"),
        entry=data.get("entry", "gamemode.pwn"),
        enabled=bool(data.get("enabled", True)),
        created_at=int(time()),
    )


async def sync_mods_from_disk(db: Database, mods_dir: Path) -> int:
    """Scan mods_dir and upsert mods from each subdirectory's mod.json. Returns count."""
    count = 0
    if not mods_dir.exists():
        return 0
    for entry in sorted(mods_dir.iterdir()):
        if not entry.is_dir():
            continue
        meta = entry / "mod.json"
        if not meta.exists():
            continue
        try:
            mod = load_mod_json(entry)
            await db.upsert_mod(mod)
            count += 1
        except Exception:
            continue
    return count
