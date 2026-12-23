import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    agent_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    owner TEXT NOT NULL,
    model TEXT NOT NULL,
    instructions TEXT NOT NULL,
    tools TEXT NOT NULL,
    scopes TEXT NOT NULL,
    repos TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS action_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    tool TEXT NOT NULL,
    scope TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL
);
"""


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(agents)")]
    if "repos" not in cols:  # migration for databases created before the GitHub update
        conn.execute("ALTER TABLE agents ADD COLUMN repos TEXT NOT NULL DEFAULT '[]'")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def reset_db():
    with connect() as c:
        c.executescript("DROP TABLE IF EXISTS agents; DROP TABLE IF EXISTS action_log;")
    with connect():
        pass


def add_agent(agent_id, name, owner, model, instructions, tools, scopes, repos=None):
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO agents (agent_id, name, owner, model, instructions, tools, scopes, repos, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (agent_id, name, owner, model, instructions, json.dumps(sorted(tools)),
             json.dumps(sorted(scopes)), json.dumps(sorted(repos or [])), _now()),
        )


def _row_to_agent(row):
    d = dict(row)
    d["tools"] = json.loads(d["tools"])
    d["scopes"] = json.loads(d["scopes"])
    d["repos"] = json.loads(d["repos"])
    d["revoked"] = bool(d["revoked"])
    return d


def get_agent(agent_id):
    with connect() as c:
        row = c.execute("SELECT * FROM agents WHERE agent_id = ?", (agent_id,)).fetchone()
    return _row_to_agent(row) if row else None


def list_agents():
    with connect() as c:
        rows = c.execute("SELECT * FROM agents ORDER BY created_at").fetchall()
    return [_row_to_agent(r) for r in rows]


def set_permissions(agent_id, scopes, repos):
    with connect() as c:
        c.execute("UPDATE agents SET scopes = ?, repos = ? WHERE agent_id = ?",
                  (json.dumps(sorted(scopes)), json.dumps(sorted(repos)), agent_id))


def revoke_agent(agent_id):
    with connect() as c:
        c.execute("UPDATE agents SET revoked = 1, revoked_at = ? WHERE agent_id = ?", (_now(), agent_id))


def log_action(agent_id, agent_name, tool, scope, decision, reason):
    with connect() as c:
        c.execute(
            "INSERT INTO action_log (ts, agent_id, agent_name, tool, scope, decision, reason) VALUES (?,?,?,?,?,?,?)",
            (_now(), agent_id, agent_name, tool, scope, decision, reason),
        )


def get_log(limit=200):
    with connect() as c:
        rows = c.execute("SELECT * FROM action_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]