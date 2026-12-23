import hashlib
import json

from . import db


def fingerprint(owner, model, instructions, tools):
    """Deterministic agent ID. Any change to owner, model, instructions or tools changes it."""
    canonical = json.dumps(
        {"owner": owner, "model": model, "instructions": instructions, "tools": sorted(tools)},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def register_agent(name, owner, model, instructions, tools, scopes, repos=None):
    agent_id = fingerprint(owner, model, instructions, tools)
    db.add_agent(agent_id, name, owner, model, instructions, tools, scopes, repos)
    return agent_id