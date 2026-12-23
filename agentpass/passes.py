import time
import uuid

import jwt

from . import config, db
from .identity import fingerprint


class PassError(Exception):
    def __init__(self, reason, claims=None):
        super().__init__(reason)
        self.reason = reason
        self.claims = claims


def issue_pass(owner, model, instructions, tools, ttl=None):
    """Re-hash the agent's LIVE config. Only a config that matches a registered agent gets a pass."""
    agent_id = fingerprint(owner, model, instructions, tools)
    agent = db.get_agent(agent_id)
    if agent is None:
        db.log_action(agent_id, "unknown", "(pass request)", "-", "BLOCKED",
                      "identity does not match any registered agent (config changed?)")
        raise PassError("identity does not match any registered agent (config changed?)")
    if agent["revoked"]:
        db.log_action(agent_id, agent["name"], "(pass request)", "-", "BLOCKED", "agent revoked")
        raise PassError("agent revoked")

    now = int(time.time())
    ttl = config.PASS_TTL_SECONDS if ttl is None else ttl
    payload = {
        "sub": agent_id,
        "name": agent["name"],
        "scopes": agent["scopes"],
        "repos": agent["repos"],
        "iat": now,
        "exp": now + ttl,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, config.SECRET, algorithm=config.ALGORITHM)


def verify_pass(token):
    if not token:
        raise PassError("no pass presented")
    try:
        return jwt.decode(token, config.SECRET, algorithms=[config.ALGORITHM],
                          options={"require": ["exp", "sub"]})
    except jwt.ExpiredSignatureError:
        claims = jwt.decode(token, config.SECRET, algorithms=[config.ALGORITHM],
                            options={"verify_exp": False})
        raise PassError("pass expired", claims)
    except jwt.InvalidTokenError as e:
        raise PassError(f"invalid pass: {e}")