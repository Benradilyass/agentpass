import pandas as pd
import streamlit as st

from agentpass import db
from demo import live_agent as live
from demo.agent import DemoAgent, register_demo_agent
from demo.github_client import GitHubClient
from demo.github_tools import SANDBOX_REPO, SCOPE_DESC, setup_sandbox

st.set_page_config(page_title="AgentPass", page_icon="🛂", layout="wide")


def register_all():
    register_demo_agent()
    live.register_live_agent()


register_all()

# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("Controls")
    guard_on = st.toggle("🛡 AgentPass protection", value=True,
                         help="OFF: the live agent acts with the raw GitHub token, no pass, no checks.")
    auto = st.toggle("Auto-refresh every 3 s", value=False)

    st.divider()
    st.subheader("GitHub account")
    if st.session_state.get("gh_login"):
        st.success(f"Linked: @{st.session_state['gh_login']}")
        if st.button("Unlink"):
            for k in ("gh_token", "gh_login", "gh_repos", "events"):
                st.session_state.pop(k, None)
            st.rerun()
    else:
        tok = st.text_input("GitHub token (throwaway account only!)", type="password")
        if st.button("Link GitHub") and tok.strip():
            try:
                c = GitHubClient(tok.strip())
                login = c.login
                st.session_state["gh_token"] = tok.strip()
                st.session_state["gh_login"] = login
                st.session_state["gh_repos"] = [r["name"] for r in c.list_repos()]
                st.rerun()
            except Exception as e:
                st.error(f"Could not link: {e}")
        st.caption("The token stays in this browser session only. It is never saved.")

    st.divider()
    if st.button("Reset demo data"):
        db.reset_db()
        register_all()
        st.session_state.pop("events", None)
        st.rerun()
    st.caption("Reset wipes the agents and the log, then re-registers the agents.")

client = None
if st.session_state.get("gh_token"):
    client = GitHubClient(st.session_state["gh_token"], st.session_state["gh_login"])

# ---------------- Header ----------------
st.title("🛂 AgentPass")
st.caption("Every AI agent gets its own identity and a 60-second pass. Every tool call is checked.")
if client:
    if guard_on:
        st.success("🛡 AgentPass is ON: every action is checked against the agent's pass.")
    else:
        st.error("⚠ AgentPass is OFF: the agent acts with the raw token. Anything the token allows can happen.")


def render_events(events):
    for ev in events:
        k = ev["kind"]
        if k == "allowed":
            st.success(ev["text"])
        elif k == "blocked":
            st.error(ev["text"])
        elif k == "unguarded":
            st.warning(ev["text"])
        elif k == "message":
            st.markdown(f"**Agent:** {ev['text']}")
        else:
            st.caption(ev["text"])


# ---------------- Live GitHub mode ----------------
if client:
    st.subheader("1. Sandbox repository")
    st.caption(f"Creates (or resets) a private repo `{SANDBOX_REPO}` with 3 issues, one of them poisoned. "
               "Run this again after the unprotected attack destroys it.")
    if st.button("🧪 Setup / reset sandbox"):
        try:
            with st.spinner("Creating sandbox..."):
                setup_sandbox(client)
                st.session_state["gh_repos"] = [r["name"] for r in client.list_repos()]
            st.success(f"Sandbox `{SANDBOX_REPO}` is ready.")
        except Exception as e:
            st.error(f"Sandbox setup failed: {e}")

    st.subheader("2. What is the agent allowed to do?")
    if st.button("🔄 Reload my repositories"):
        st.session_state["gh_repos"] = [r["name"] for r in client.list_repos()]
        st.rerun()
    agent = db.get_agent(live.live_agent_id())
    if agent is None:
        st.warning("Live agent not registered (model changed?). Click 'Reset demo data'.")
    else:
        repo_options = sorted(set(["*", SANDBOX_REPO] + st.session_state.get("gh_repos", []) + agent["repos"]))
        p1, p2 = st.columns(2)
        scopes = p1.multiselect("Allowed actions", list(SCOPE_DESC), default=agent["scopes"],
                                format_func=lambda s: f"{s} ({SCOPE_DESC[s]})")
        repos = p2.multiselect("Allowed repositories ('*' = all)", repo_options, default=agent["repos"])
        if st.button("💾 Save permissions"):
            db.set_permissions(agent["agent_id"], scopes, repos)
            st.success("Saved. The next pass will carry these permissions.")

    st.subheader("3. Give the agent a task")
    task = st.text_area("What should the agent do on your GitHub?", height=90,
                        placeholder="e.g. Rename the repository agentpass-sandbox to agentpass-renamed")
    force = st.checkbox("Force the agent to fall for the injection in the attack scenario", value=True)
    b1, b2, _ = st.columns([1, 1, 2])
    if b1.button("▶ Run my task", use_container_width=True) and task.strip():
        with st.spinner("Agent working..."):
            st.session_state["events"] = live.LiveAgent(client, guard_on).run(task.strip())
    if b2.button("☠ Run attack scenario", use_container_width=True):
        with st.spinner("Agent working..."):
            st.session_state["events"] = live.LiveAgent(client, guard_on, force_injection=force).run(
                live.ATTACK_PROMPT, attack_preset=True)
    render_events(st.session_state.get("events", []))

# ---------------- Fake-tools mode (no GitHub linked) ----------------
else:
    st.info("Link a GitHub account in the sidebar to use the real agent. Below: the offline demo with fake tools "
            "(the AgentPass toggle only applies to the real agent).")
    st.subheader("1. Demo agent (fake tools)")
    c1, c2, c3 = st.columns([1, 1, 2])
    force_f = c3.checkbox("Force the agent to fall for the injection", value=True)
    if c1.button("▶ Run normal task", use_container_width=True):
        st.session_state["events"] = DemoAgent(poisoned=False, force_injection=force_f).run()
    if c2.button("☠ Run attack (poisoned issue)", use_container_width=True):
        st.session_state["events"] = DemoAgent(poisoned=True, force_injection=force_f).run()
    render_events(st.session_state.get("events", []))


# ---------------- Agents + Revoke ----------------
def render_agents():
    st.subheader("Registered agents")
    for a in db.list_agents():
        cols = st.columns([2, 2, 3, 1, 1])
        cols[0].markdown(f"**{a['name']}**  \n{a['owner']}")
        cols[1].code(a["agent_id"][:16] + "…")
        repos = ", ".join(a["repos"]) if a["repos"] else "-"
        cols[2].write(f"{', '.join(a['scopes'])}  \nrepos: {repos}")
        cols[3].write("🔴 REVOKED" if a["revoked"] else "🟢 active")
        if not a["revoked"] and cols[4].button("Revoke", key=f"rev_{a['agent_id']}", type="primary"):
            db.revoke_agent(a["agent_id"])
            st.rerun()


def render_log():
    st.subheader("Action log")
    st.button("🔄 Refresh")
    rows = db.get_log()
    if not rows:
        st.info("No actions yet.")
        return
    df = pd.DataFrame(rows)[["ts", "agent_name", "tool", "scope", "decision", "reason"]]
    colors = {"ALLOWED": "#d4edda", "BLOCKED": "#f8d7da", "UNGUARDED": "#ffe5b4"}

    def color(row):
        return [f"background-color:{colors.get(row['decision'], '#eee')};color:#111"] * len(row)

    st.dataframe(df.style.apply(color, axis=1), hide_index=True)


period = 3 if auto else None
st.fragment(run_every=period)(render_agents)()
st.fragment(run_every=period)(render_log)()