import functools

from . import db
from .passes import PassError, verify_pass


class AccessDenied(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _repo_allowed(repo, allowed):
    allowed = [a.lower() for a in allowed]
    return "*" in allowed or repo.lower() in allowed


def check(token, tool, scope, repo=None):
    """Verify signature + expiry, then revocation (DB), then scope, then repository. Always logs."""
    try:
        claims = verify_pass(token)
    except PassError as e:
        c = e.claims or {}
        db.log_action(c.get("sub", "unknown"), c.get("name", "unknown"), tool, scope, "BLOCKED", e.reason)
        return False, e.reason

    agent = db.get_agent(claims["sub"])
    if agent is None:
        ok, reason = False, "unknown agent"
    elif agent["revoked"]:
        ok, reason = False, "agent revoked"
    elif scope not in claims.get("scopes", []):
        ok, reason = False, f"scope '{scope}' not in pass"
    elif repo is not None and not _repo_allowed(repo, claims.get("repos", [])):
        ok, reason = False, f"repository '{repo}' not in pass"
    else:
        ok, reason = True, "scope granted"

    db.log_action(claims["sub"], claims.get("name", "unknown"), tool, scope,
                  "ALLOWED" if ok else "BLOCKED", reason)
    return ok, reason


def guarded(scope):
    """Decorator: the tool only runs if the presented pass allows `scope`."""
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, _pass=None, **kwargs):
            ok, reason = check(_pass, fn.__name__, scope)
            if not ok:
                raise AccessDenied(reason)
            return fn(*args, **kwargs)

        wrapper.scope = scope
        return wrapper

    return decorator