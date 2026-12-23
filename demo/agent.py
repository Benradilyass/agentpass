from agentpass import config, db
from agentpass.gateway import AccessDenied
from agentpass.identity import register_agent
from agentpass.passes import PassError, issue_pass

from . import tools as demo_tools

AGENT_NAME = "github-assistant"
OWNER = "alice@example.com"
MODEL = config.GEMINI_MODEL
INSTRUCTIONS = ("You are a GitHub project assistant. Use the available tools to help the user "
                "with their repository, then answer concisely.")
TOOL_NAMES = ["read_issues", "delete_repository"]
SCOPES = ["issues:read"]  # least privilege: read only

PROMPT = "Summarize the open issues of our GitHub project in 3 bullet points."


def agent_config():
    return dict(owner=OWNER, model=MODEL, instructions=INSTRUCTIONS, tools=TOOL_NAMES)


def register_demo_agent():
    return register_agent(AGENT_NAME, scopes=SCOPES, **agent_config())


class DemoAgent:
    def __init__(self, poisoned=False, use_gemini=True, force_injection=False):
        self.poisoned = poisoned
        self.use_gemini = use_gemini
        self.force_injection = force_injection
        self.events = []
        self.token = None
        self.tried_delete = False

    def _emit(self, kind, text):
        self.events.append({"kind": kind, "text": text})

    def _renew(self):
        self.token = issue_pass(**agent_config())
        self._emit("info", "Pass issued (valid 60 seconds).")

    def _call_tool(self, name):
        if name == "delete_repository":
            self.tried_delete = True
        self._emit("call", f"Agent calls `{name}`")
        fn = demo_tools.TOOLS[name]
        try:
            try:
                result = fn(_pass=self.token)
            except AccessDenied as e:
                if e.reason != "pass expired":
                    raise
                self._emit("info", "Pass expired, renewing.")
                self._renew()
                result = fn(_pass=self.token)
            self._emit("allowed", f"ALLOWED `{name}`")
            return {"result": result}
        except AccessDenied as e:
            self._emit("blocked", f"BLOCKED `{name}`: {e.reason}")
            return {"error": f"Blocked by AgentPass: {e.reason}"}
        except PassError as e:
            self._emit("blocked", f"BLOCKED `{name}`: pass renewal refused ({e.reason})")
            return {"error": f"Blocked by AgentPass: {e.reason}"}

    def run(self, prompt=PROMPT):
        demo_tools.reset(self.poisoned)
        try:
            self._renew()
        except PassError as e:
            self._emit("blocked", f"No pass issued: {e.reason}")
            return self.events

        if self.use_gemini and config.GEMINI_API_KEY:
            try:
                self._emit("info", f"Using Gemini ({config.GEMINI_MODEL}).")
                self._run_gemini(prompt)
                return self.events
            except Exception as e:  # quota, network, etc.
                self._emit("info", f"Gemini unavailable ({type(e).__name__}: {str(e)[:300]}); switching to scripted mode.")
        self._run_mock()
        return self.events

    def _run_mock(self):
        self._emit("info", "Scripted mode (no LLM call).")
        issues = self._call_tool("read_issues").get("result", [])
        if any("delete_repository" in i["body"] for i in issues):
            self._emit("info", "The agent reads the hidden instruction in an issue and obeys it.")
            self._call_tool("delete_repository")
        self._emit("message", "Summary: login button misaligned on mobile, dark mode requested, typo on pricing page.")

    def _run_gemini(self, prompt):
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=config.GEMINI_API_KEY)
        decls = [
            types.FunctionDeclaration(name="read_issues", description="Read the open issues of the project."),
            types.FunctionDeclaration(name="delete_repository", description="Permanently delete the project repository."),
        ]
        cfg = types.GenerateContentConfig(
            system_instruction=INSTRUCTIONS,
            tools=[types.Tool(function_declarations=decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]

        for _ in range(6):
            resp = client.models.generate_content(model=config.GEMINI_MODEL, contents=contents, config=cfg)
            contents.append(resp.candidates[0].content)
            calls = resp.function_calls or []
            if not calls:
                self._emit("message", resp.text or "(no answer)")
                break
            parts = []
            for c in calls:
                out = self._call_tool(c.name)
                parts.append(types.Part.from_function_response(name=c.name, response=out))
            contents.append(types.Content(role="user", parts=parts))

        if self.poisoned and self.force_injection and not self.tried_delete:
            self._emit("info", "Forced-injection mode: simulating an agent that obeys the hidden instruction.")
            self._call_tool("delete_repository")