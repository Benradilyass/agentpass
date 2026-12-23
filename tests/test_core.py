import pytest

from agentpass import config, db, gateway, passes
from agentpass.identity import fingerprint, register_agent
from agentpass.passes import PassError

CFG = dict(owner="alice", model="m", instructions="be nice", tools=["read_issues", "delete_repository"])


@pytest.fixture(autouse=True)
def tmpdb(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")


def reg(scopes=("issues:read",)):
    return register_agent("t", scopes=list(scopes), **CFG)


def test_fingerprint_stable_and_order_independent():
    a = fingerprint("o", "m", "i", ["a", "b"])
    assert a == fingerprint("o", "m", "i", ["b", "a"])


def test_fingerprint_changes_on_any_field():
    base = fingerprint("o", "m", "i", ["a"])
    assert base != fingerprint("x", "m", "i", ["a"])
    assert base != fingerprint("o", "x", "i", ["a"])
    assert base != fingerprint("o", "m", "x", ["a"])
    assert base != fingerprint("o", "m", "i", ["a", "b"])


def test_tampered_agent_gets_no_pass():
    reg()
    with pytest.raises(PassError):
        passes.issue_pass(**{**CFG, "instructions": "be evil"})


def test_allowed_and_blocked_scope():
    reg()
    token = passes.issue_pass(**CFG)

    @gateway.guarded("issues:read")
    def read():
        return "ok"

    @gateway.guarded("repo:delete")
    def delete():
        return "deleted"

    assert read(_pass=token) == "ok"
    with pytest.raises(gateway.AccessDenied):
        delete(_pass=token)
    decisions = [r["decision"] for r in db.get_log()]
    assert "ALLOWED" in decisions and "BLOCKED" in decisions


def test_expired_pass_blocked():
    reg()
    token = passes.issue_pass(ttl=-1, **CFG)
    ok, reason = gateway.check(token, "read_issues", "issues:read")
    assert not ok and reason == "pass expired"


def test_revocation_is_immediate():
    agent_id = reg()
    token = passes.issue_pass(**CFG)
    assert gateway.check(token, "read_issues", "issues:read")[0]
    db.revoke_agent(agent_id)
    ok, reason = gateway.check(token, "read_issues", "issues:read")
    assert not ok and reason == "agent revoked"
    with pytest.raises(PassError):
        passes.issue_pass(**CFG)


def test_forged_pass_blocked():
    import jwt

    agent_id = reg()
    forged = jwt.encode({"sub": agent_id, "scopes": ["repo:delete"], "exp": 9999999999},
                        "x" * 40, algorithm="HS256")
    ok, _ = gateway.check(forged, "delete_repository", "repo:delete")
    assert not ok


def test_no_pass_blocked():
    ok, reason = gateway.check(None, "read_issues", "issues:read")
    assert not ok and reason == "no pass presented"