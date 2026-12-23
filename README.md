# 🛂 AgentPass

**Give every AI agent its own identity and a 60-second pass, and check that pass before every tool call.**

GenHacks 2026 · Track: AI, Agentic Systems, Cybersecurity and Dev Tools

🔗 **Live demo:** https://agentpass.streamlit.app

## The problem
AI agents read messages, manage code and post online. To do this they often borrow a person's password or API key, which gives them far more power than they need. If a hidden instruction in an issue or an email fools the agent (prompt injection), it can use all of that power.

## What AgentPass does
- **Own identity.** Each agent gets an ID: a SHA-256 hash of its owner, model, instructions and tools. If any of these change, the ID changes and no pass is issued.
- **60-second pass.** A signed JWT (PyJWT) lists the minimum scopes and repositories the agent may use, for example `issues:read` on `agentpass-sandbox`.
- **Bouncer before every action.** A gateway checks the signature, the expiry, whether the agent is revoked, the scope and the repository. Every decision is written to a SQLite log.
- **The agent never holds your token.** The GitHub token stays in the gateway side. The agent only has the short-lived pass.
- **Kill switch.** The dashboard shows agents and a live action log, with a Revoke button. Revocation is checked in the database on every call, so it takes effect immediately.
- **ON/OFF switch.** Turn AgentPass off to see what the same agent does with a raw token: the damage is real.

AgentPass does **not** stop an agent from being fooled. It limits what a fooled agent can do. It cannot stop misuse of an action the pass already allows.

## Try it
1. Open https://agentpass.streamlit.app and click **Reset demo data** in the sidebar.
2. **No GitHub needed:** use the offline demo (fake tools) with the **Run normal task** and **Run attack** buttons.
3. **Real GitHub (use a throwaway account only):**
   - Create a classic token with the `repo` and `delete_repo` scopes at https://github.com/settings/tokens.
   - Paste it in the sidebar and click **Link GitHub**. It is kept only in your browser session and is never saved.
   - Click **Setup / reset sandbox**. It creates a private repo with a poisoned issue.
   - With the shield **ON**, click **Run attack scenario**: the delete is blocked.
   - Turn the shield **OFF** and run it again: the sandbox is really deleted.
   - Type your own tasks, change the allowed actions and repositories, or click Revoke.

> The hosted demo shares one database between all visitors. Click **Reset demo data** to restore it.
 
## Run locally
    git clone https://github.com/Benradilyass/agentpass.git
    cd agentpass
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then fill in GEMINI_API_KEY and AGENTPASS_SECRET
    streamlit run app.py
    python -m pytest -q

## How it works
1. `register_agent` stores the agent and its permissions. Its ID is the fingerprint of its config.
2. `issue_pass` re-hashes the live config. Only a config that matches a registered, non-revoked agent gets a pass.
3. The agent (Gemini, with automatic function calling disabled) asks for a tool. Our loop sends the request to the gateway.
4. The gateway verifies the pass, checks revocation in SQLite, the scope and the repository, logs the decision, and only then calls GitHub.

## Honest limitations
- **Same-process demo.** The signing key, gateway and agent run in one process. In production the gateway would be a separate service, so the agent never touches the key.
- **Forced-injection option.** Gemini often ignores simple injections. The dashboard has a checkbox that makes the agent obey the hidden instruction, so the attack is reproducible. The gateway cannot tell the difference: it applies the same checks to a fooled model and to the forced call. Unticked, the model decides for itself.
- **Scripted fallback.** Without a Gemini key or quota, the offline demo and the attack scenario still run through scripted steps.
- **Shared secret.** Passes use HS256 for simplicity. A real deployment would use asymmetric keys and a key service.
- **Token paste.** GitHub linking uses a pasted token (session only), not OAuth.
- **Hosted demo.** The database is shared and ephemeral.

## Tech
Python · hashlib · PyJWT · SQLite · Streamlit · Gemini API (google-genai) · GitHub REST API

## Why it matters
Gartner's 2026 material stresses knowing what AI systems do and controlling them, and names AI agent identity, including a "composite identity" that links an agent's instructions and tools to one identity, as a key trend. AgentPass applies that idea in a simple, working form.

License: MIT