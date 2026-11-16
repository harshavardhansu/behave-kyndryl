"""Draws the report's diagrams as plain SVG: black lines on white, one red accent for human gates and governed change.

    python3 docs/report/diagrams.py      -> docs/report/diagrams/*.svg
"""
from pathlib import Path
from html import escape

OUT = Path(__file__).parent / "diagrams"
INK, MUTED, LINE, RED, TINT = "#111111", "#4a4a4a", "#d0d0d0", "#e5341d", "#fff1ee"
FONT = "Inter, 'Helvetica Neue', Arial, sans-serif"


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=13, weight=400, fill=INK, anchor="start", italic=False):
        style = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{style}>{escape(s)}</text>')

    def lines(self, x, y, rows, size=12, gap=None, fill=MUTED, anchor="start", weight=400):
        gap = gap or size * 1.35
        for i, row in enumerate(rows):
            self.text(x, y + i * gap, row, size, weight, fill, anchor)

    def rect(self, x, y, w, h, stroke=INK, fill="#fff", sw=1.4, dash=None, r=3):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def box(self, x, y, w, h, title, sub=(), stroke=INK, fill="#fff", tsize=14, ssize=11.5, sw=1.4, dash=None, center=False):
        self.rect(x, y, w, h, stroke, fill, sw, dash)
        n = 1 + len(sub)
        block = tsize + (n - 1) * ssize * 1.4
        top = y + (h - block) / 2 + tsize * 0.8
        if center:
            self.text(x + w / 2, top, title, tsize, 600, anchor="middle")
            self.lines(x + w / 2, top + ssize * 1.55, sub, ssize, ssize * 1.4, anchor="middle")
        else:
            self.text(x + 14, top, title, tsize, 600)
            self.lines(x + 14, top + ssize * 1.55, sub, ssize, ssize * 1.4)

    def arrow(self, pts, color=INK, sw=1.4, dash=None, head=True, label=None, lx=None, ly=None, lanchor="start"):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        mk = f' marker-end="url(#ah{"r" if color == RED else ""})"' if head else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds}{mk}/>')
        if label:
            self.text(lx, ly, label, 10.5, 500, color if color == RED else MUTED, lanchor)

    def num(self, x, y, n, color=INK):
        self.add(f'<circle cx="{x}" cy="{y}" r="10" fill="{color}"/>')
        self.text(x, y + 4, str(n), 11, 700, "#fff", "middle")

    def save(self, name):
        defs = (f'<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>'
                f'<marker id="ahr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="{RED}"/></marker></defs>')
        body = "\n".join(self.parts)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" font-family="{FONT}" '
               f'style="width:100%;height:auto;display:block">{defs}\n{body}\n</svg>\n')
        OUT.mkdir(exist_ok=True)
        (OUT / f"{name}.svg").write_text(svg)


def architecture():
    s = Svg(1000, 1160)
    s.box(300, 10, 400, 66, "People, in eight roles", ["Incident manager · change approver · engineer · knowledge owner"], center=True)
    s.arrow([(500, 76), (500, 112)])
    s.num(530, 94, 1)
    s.box(40, 112, 920, 50, "Microsoft Entra ID  ·  Easy Auth", ["Sign-in before any page or API is reached. Only the health check is open."], tsize=13, ssize=11)
    s.arrow([(330, 162), (330, 196)])
    s.num(360, 179, 2)
    s.rect(40, 196, 620, 586, INK, "#fafafa", 1.8)
    s.text(60, 224, "Azure Container Apps  ·  one container, one revision at a time", 13, 700)
    s.box(64, 240, 572, 56, "Web app", ["React 19 · TypeScript · Vite · War Room, gates, reports"])
    s.arrow([(350, 296), (350, 316)])
    s.box(64, 316, 572, 56, "REST API  /api/v1", ["FastAPI · strict schemas · role permissions · CSRF · idempotency keys"])
    s.arrow([(350, 372), (350, 392)])
    s.box(64, 392, 572, 66, "Mission engine", ["Runs the Orchestrator's plan · executes the agents' tool calls · pauses at every human gate"])
    s.arrow([(200, 458), (200, 478)], RED, 1.8)
    s.arrow([(500, 458), (500, 478)])
    s.box(64, 478, 276, 96, "Tool Gateway", ["The only way out for a change", "Re-checks approval + SHA-256", "Runs each approved action once"], stroke=RED, fill=TINT, sw=2)
    s.box(360, 478, 276, 96, "Error intelligence", ["Fingerprints repeated errors", "Links stack frames to the", "exact line in the code"])
    s.box(64, 594, 276, 96, "Read-only connectors", ["GitHub snapshots, uploads, ZIPs", "inspected in memory", "Uploaded code is never run"])
    s.box(360, 594, 276, 96, "Knowledge search", ["Approved resolutions, matched", "by error fingerprint; local", "fallback, clearly labelled"])
    s.box(360, 704, 276, 64, "Store + audit trail", ["Append-only record of every decision"], tsize=13, ssize=11)
    # Azure AI side
    s.rect(690, 196, 270, 300, INK, "#fff", 1.8)
    s.text(706, 224, "Azure AI Foundry", 13, 700)
    s.text(706, 241, "Agent Service", 13, 700)
    s.lines(706, 268, ["Orchestrator + 13 specialists,", "each a versioned Foundry agent", "Models: advanced reasoning (6 agents)", "and fast (8), Azure OpenAI", "Agents may only ask for", "read tools on their own list.", "They have no write tools at all."], 11.5, 16.5, MUTED)
    s.box(706, 406, 238, 74, "Every answer checked", ["JSON schema · evidence IDs", "confidence score · one retry"], tsize=12.5, ssize=11)
    s.arrow([(636, 425), (690, 425)])
    s.num(663, 410, 3)
    s.box(690, 594, 270, 96, "Azure AI Search", ["Organizational memory:", "resolutions a second person", "approved, searchable"])
    s.arrow([(636, 642), (690, 642)])
    s.num(663, 627, 4)
    s.box(690, 704, 270, 64, "Azure Files", ["Database and backups, durable"], tsize=13, ssize=11)
    s.arrow([(636, 736), (690, 736)])
    s.num(663, 721, 5)
    # platform row (leaves the left lane free for the arrows to GitHub)
    s.text(350, 818, "Platform services, reached with a managed identity: no keys in code", 12, 600)
    for i, (t, sub) in enumerate([("Managed identity", ["Keyless access to", "every Azure service"]), ("Key Vault", ["Sign-in secret and", "tracing connection"]),
                                  ("Application Insights", ["OpenTelemetry traces:", "agents, tools, gateway"]), ("Container Registry", ["Images built by CI,", "pulled with the identity"])]):
        s.box(250 + i * 180, 832, 170, 74, t, sub, tsize=12.5, ssize=11)
    s.arrow([(335, 782), (335, 832)], dash="5 4", head=False)
    s.text(40, 946 - 14, "Outside Azure", 12, 600)
    s.box(40, 946, 290, 96, "GitHub repositories", ["Read as cached snapshots", "Fixes arrive as a pull request", "on a new branch, never merged"])
    s.box(355, 946, 290, 96, "Payment API sandbox", ["Approved configuration applied,", "then 50 concurrent requests", "re-measure the failure rate"])
    s.box(670, 946, 290, 96, "GitHub Actions", ["Tests every push; on main builds", "the image and rolls out a new", "revision (OIDC, no stored password)"])
    s.arrow([(64, 526), (24, 526), (24, 1070), (185, 1070), (185, 1042)], RED, 1.8, label="pull request", lx=30, ly=1088)
    s.arrow([(24, 1070), (500, 1070), (500, 1042)], RED, 1.8, label="sandbox change", lx=420, ly=1088)
    s.num(24, 800, 6, RED)
    s.arrow([(150, 690), (150, 946)], label="read", lx=158, ly=930)
    s.arrow([(875, 946), (875, 906)], label="image", lx=883, ly=930)
    y = 1132
    s.add(f'<line x1="40" y1="{y}" x2="80" y2="{y}" stroke="{INK}" stroke-width="1.4"/>')
    s.text(88, y + 4, "data and reads", 11, 400, MUTED)
    s.add(f'<line x1="220" y1="{y}" x2="260" y2="{y}" stroke="{RED}" stroke-width="1.8"/>')
    s.text(268, y + 4, "governed change: only after human approval, only through the Tool Gateway", 11, 400, MUTED)
    s.add(f'<line x1="760" y1="{y}" x2="800" y2="{y}" stroke="{INK}" stroke-width="1.4" stroke-dasharray="5 4"/>')
    s.text(808, y + 4, "managed identity", 11, 400, MUTED)
    s.save("architecture")


def workflow():
    cols = {"P": (30, 300), "A": (350, 300), "G": (670, 300)}
    rows = [
        ("P", "1  Report the incident", "Logs, a file, a project ZIP or a GitHub repo", False),
        ("A", "2  Error intelligence", "Repeated errors grouped, linked to code lines", False),
        ("A", "3  Orchestrator picks the team", "Only the specialists needed, each choice explained", False),
        ("P", "Gate 1 · Approve the team", "Add or remove specialists before work starts", True),
        ("A", "4  Investigate in parallel", "13 read-only tools; every call is recorded", False),
        ("A", "5  Name the root cause", "Evidence IDs + confidence. Below 0.6 it stops.", False),
        ("P", "Gate 2 · Approve the root cause", "Or reject it with a reason and iterate", True),
        ("A", "6  Write the exact fix", "Edits must match the real file exactly once", False),
        ("P", "Gate 3 · A different person approves", "The mission starter is blocked from approving", True),
        ("G", "7  Tool Gateway re-checks", "Stored approval, approver, SHA-256 of the change", False),
        ("G", "8  Change runs once, then is measured", "Pull request, or sandbox change + load test", False),
        ("P", "Gate 4 · Decide the outcome", "Resolve (only if measured), hand over or iterate", True),
        ("G", "9  Report and memory", "PDF report; resolution indexed in Azure AI Search", False),
    ]
    top, step, bh = 74, 78, 56
    s = Svg(1000, top + step * len(rows) + 10)
    for key, title in (("P", "People decide"), ("A", "AI agents reason (read-only)"), ("G", "Gateway and systems act")):
        x, w = cols[key]
        s.rect(x - 10, 6, w + 20, top + step * len(rows) - 6, LINE, "#fafafa" if key == "A" else "#fff", 1, r=4)
        s.text(x + w / 2, 36, title, 14, 700, RED if key == "P" else INK, "middle")
    prev = None
    for i, (key, title, sub, gate) in enumerate(rows):
        x, w = cols[key]
        y = top + i * step
        s.box(x, y, w, bh, title, [sub], stroke=RED if gate else INK, fill=TINT if gate else "#fff", tsize=13.5, ssize=11.2, sw=2 if gate else 1.4)
        if prev:
            px, py, pw = prev
            if px == x:
                s.arrow([(x + w / 2, py + bh), (x + w / 2, y)])
            else:
                sx = px + pw if px < x else px
                ex = x + w / 2
                s.arrow([(sx, py + bh / 2), (ex, py + bh / 2), (ex, y)])
        prev = (x, y, w)
    # iterate loop: from Gate 4 back to step 3
    g4y = top + 11 * step + bh / 2
    s3y = top + 2 * step + bh / 2
    s.arrow([(30, g4y), (14, g4y), (14, s3y - 14), (350, s3y - 14)], RED, 1.4, "5 4")
    s.text(40, s3y - 20, "iterate with what was learned", 10.5, 600, RED)
    s.save("workflow")


def squads():
    s = Svg(1000, 470)
    s.box(330, 10, 340, 84, "Orchestrator", ["Reads the incident, picks the squads, plans the work,", "checks results against five review criteria"], tsize=16, center=True, sw=2)
    sq = [
        ("Investigate", ["Intake and classification", "Log analysis", "Observability correlation", "Repository analysis"]),
        ("Diagnose", ["Knowledge retrieval", "Root-cause analysis"]),
        ("Remediate and validate", ["Remediation", "Test engineering", "Security analysis", "Validation"]),
        ("Govern and release", ["Change risk", "Release coordination", "Incident summary"]),
    ]
    w, gap, y = 224, 28, 170
    for i, (name, agents) in enumerate(sq):
        x = 10 + i * (w + gap)
        s.arrow([(500, 94), (500, 130), (x + w / 2, 130), (x + w / 2, y)])
        s.rect(x, y, w, 200, INK, "#fff", 1.6)
        s.text(x + 14, y + 28, name, 14, 700)
        s.add(f'<line x1="{x + 14}" y1="{y + 40}" x2="{x + w - 14}" y2="{y + 40}" stroke="{LINE}"/>')
        for j, a in enumerate(agents):
            s.text(x + 14, y + 66 + j * 30, a, 12.5, 400)
    s.lines(10, 410, ["Each squad is called only when the incident needs it. The ones left out are listed at the team gate with a reason,",
                      "so a person can add them back. Every specialist runs as its own versioned agent in Azure AI Foundry."], 12, 18, MUTED)
    s.save("squads")


def boundary():
    s = Svg(1000, 330)
    cols = [
        (10, 290, "AI reasoning", INK, ["Orchestrator and 13 specialists", "13 read-only tools, redacted output", "Tickets, logs and code treated", "as untrusted data", "Output: findings, a root cause,", "exact edits. Nothing runs."]),
        (355, 290, "People decide", RED, ["Approve the team", "Approve the root cause", "A different person approves the fix", "Decide the outcome", "", "Every decision: who, when, why"]),
        (700, 290, "Controlled execution", INK, ["Tool Gateway checks the stored", "approval, the approver and the", "SHA-256 of the change", "Runs it once. Refusals are logged.", "PR on a new branch, never main", "Sandbox change, then re-measured"]),
    ]
    for x, w, title, color, rows in cols:
        s.rect(x, 10, w, 250, color, TINT if color == RED else "#fff", 2 if color == RED else 1.6)
        s.text(x + 16, 40, title, 15, 700, color)
        s.lines(x + 16, 72, rows, 12.2, 26, INK if color == RED else MUTED)
    s.arrow([(300, 135), (355, 135)], label="", lx=0, ly=0)
    s.arrow([(645, 135), (700, 135)], RED, 2)
    s.text(500, 296, "Agents can read. They cannot write, run or deploy anything.", 14, 700, INK, "middle")
    s.text(500, 318, "A change exists only after people approve it, and only the Tool Gateway can carry it out.", 12.5, 400, MUTED, "middle")
    s.save("boundary")


def scaling():
    s = Svg(1000, 440)
    s.text(10, 24, "Today: the deployed proof of concept", 14, 700)
    s.text(530, 24, "At scale: the same code, split into services", 14, 700)
    s.box(10, 44, 440, 92, "1 Container App replica", ["Web app + API + mission engine in one process", "Up to 4 agents in parallel per mission step"])
    s.arrow([(230, 136), (230, 170)])
    s.box(10, 170, 210, 78, "SQLite", ["on Azure Files"], tsize=13)
    s.box(240, 170, 210, 78, "AI Search", ["free tier"], tsize=13)
    s.box(10, 270, 440, 70, "Foundry: daily agent-run budget", ["Caps model spend for the whole workspace"], tsize=13)
    s.text(10, 372, "About $70 a month, model tokens excluded.", 12, 600)
    s.text(10, 392, "Enough for a team-sized pilot.", 12, 400, MUTED)
    s.add(f'<line x1="485" y1="40" x2="485" y2="400" stroke="{LINE}" stroke-width="1.4"/>')
    s.box(530, 44, 460, 62, "API replicas, autoscaled", ["Stateless; sessions and data already in the database"], tsize=13)
    s.arrow([(760, 106), (760, 130)])
    s.box(530, 130, 460, 62, "Azure Service Bus queue", ["Missions become messages instead of in-process tasks"], tsize=13)
    s.arrow([(760, 192), (760, 216)])
    s.box(530, 216, 460, 62, "Mission workers (Container Apps jobs)", ["Scale with queue length; also run tests in isolation"], tsize=13)
    s.arrow([(640, 278), (640, 302)])
    s.arrow([(880, 278), (880, 302)])
    s.box(530, 302, 220, 70, "Azure Database", ["for PostgreSQL", "(already supported)"], tsize=13, ssize=11)
    s.box(770, 302, 220, 70, "AI Search Standard", ["+ Foundry capacity", "per client tenant"], tsize=13, ssize=11)
    s.text(530, 400, "Each step is a configuration change or an Azure service, not a rewrite.", 12, 600)
    s.save("scaling")


def pipeline():
    steps = [("Push to main", ["GitHub"]), ("Test job", ["186 backend tests", "lint · types · build"]), ("Build image", ["az acr build", "tagged with the commit"]),
             ("New revision", ["Container Apps", "update"]), ("Health check", ["/api/v1/health", "must answer"]), ("Live", ["100% traffic;", "old revision kept"])]
    w, gap = 148, 22
    s = Svg(1000, 110)
    for i, (t, sub) in enumerate(steps):
        x = 4 + i * (w + gap)
        s.box(x, 10, w, 86, t, sub, tsize=13, ssize=11, center=True, stroke=RED if t == "Health check" else INK, sw=2 if t == "Health check" else 1.4)
        if i:
            s.arrow([(x - gap, 53), (x, 53)])
    s.save("pipeline")


def agentloop():
    s = Svg(1000, 150)
    items = [("Agent on Foundry", ["asks for a tool"]), ("Allow-list check", ["is this tool on", "this agent's list?"]), ("App runs the read tool", ["output redacted,", "call recorded"]),
             ("Result back to agent", ["up to 6 rounds,", "10 tool calls"]), ("Answer validated", ["JSON schema, evidence", "IDs, one retry"])]
    w, gap = 168, 35
    for i, (t, sub) in enumerate(items):
        x = 4 + i * (w + gap)
        s.box(x, 10, w, 92, t, sub, tsize=13, ssize=11, center=True)
        if i:
            s.arrow([(x - gap, 56), (x, 56)])
    s.arrow([(4 + 3 * (w + gap) + w / 2, 102), (4 + 3 * (w + gap) + w / 2, 128), (4 + w / 2, 128), (4 + w / 2, 102)], dash="5 4")
    s.text(500, 143, "loop until the agent answers", 10.5, 500, MUTED, "middle")
    s.save("agentloop")


def layers():
    """The agentic layers as built, each with the agents that do it and what it did on the recorded incident."""
    s = Svg(1300, 520)
    cols = [(150, 190, "Layer"), (350, 250, "Agents"), (610, 330, "What they do"), (950, 340, "On the recorded incident")]
    s.rect(10, 10, 120, 500, INK, TINT, 2)
    s.text(70, 230, "Orchestrator", 15, 700, INK, "middle")
    s.lines(70, 256, ["picks the team,", "plans the work,", "reviews results"], 11.5, 16, MUTED, "middle")
    s.add(f'<rect x="22" y="330" width="96" height="44" rx="3" fill="#fff" stroke="{RED}" stroke-width="1.6"/>')
    s.text(70, 350, "Gate 1", 11.5, 700, RED, "middle")
    s.text(70, 366, "team", 11, 400, INK, "middle")
    for x, w, h in cols:
        s.text(x, 34, h, 12, 700, MUTED)
    rows = [
        ("Perceive", "understand and observe", ["Intake and classification", "Log analysis · Observability", "Repository analysis"],
         ["Normalise the ticket, group repeated", "errors, read the logs, code and", "recent changes"], ["Crash log grouped into one error;", "stack trace linked to app.js line 49"], None),
        ("Reason", "analyse and correlate", ["Knowledge retrieval", "Root-cause analysis"],
         ["Weigh hypotheses against evidence,", "recall approved fixes, score", "confidence (below 0.6 it stops)"], ["Unhandled CastError on an invalid", "post ID · confidence 0.95"], "Gate 2"),
        ("Plan", "strategy and decision", ["Remediation · Test engineering", "Security analysis · Validation"],
         ["Exact edits checked against the real", "file, tests that fail before and pass", "after, acceptance criteria"], ["Diff: validate the ID and return 404", "instead of crashing"], "Gate 3"),
        ("Act", "execute safely", ["People approve; Tool Gateway", "runs it (Change risk, Release)"],
         ["Gateway re-checks approval and the", "SHA-256 of the change, runs it once:", "pull request or sandbox change"], ["Pool setting applied to the sandbox:", "failed requests 10% → 0%"], "Gate 4"),
        ("Learn", "improve and remember", ["Incident summary", "Azure AI Search memory"],
         ["Report and resolution record; a", "second person approves; indexed", "as organisational memory"], ["Same error a week later matched", "to the approved earlier fix"], None),
    ]
    y0, rh = 46, 92
    for i, (name, sub, agents, does, example, gate) in enumerate(rows):
        y = y0 + i * rh
        s.add(f'<line x1="140" y1="{y}" x2="1290" y2="{y}" stroke="{INK if i == 0 else LINE}" stroke-width="{1.6 if i == 0 else 1}"/>')
        s.text(150, y + 34, name, 17, 700)
        s.text(150, y + 54, sub, 11.5, 400, MUTED)
        s.lines(350, y + 30, agents, 12.5, 19, INK)
        s.lines(610, y + 26, does, 12, 18, MUTED)
        s.lines(950, y + 30, example, 12.5, 19, INK)
        if gate:
            s.add(f'<rect x="1222" y="{y + 18}" width="62" height="26" rx="3" fill="{TINT}" stroke="{RED}" stroke-width="1.6"/>')
            s.text(1253, y + 36, gate, 11.5, 700, RED, "middle")
        s.arrow([(130, y + 46), (142, y + 46)], head=True)
    s.add(f'<line x1="140" y1="{y0 + 5 * rh}" x2="1290" y2="{y0 + 5 * rh}" stroke="{INK}" stroke-width="1.6"/>')
    s.save("layers")


def dataflow():
    """Where evidence comes from, what happens to it inside, and where results go."""
    s = Svg(1300, 566)
    s.text(20, 26, "Evidence in", 13, 700)
    s.text(1010, 26, "Results out", 13, 700)
    srcs = [("Incident tickets", "typed in, or JSON/CSV import"), ("Logs and error files", "uploaded, secrets redacted"),
            ("Source code", "a file, a project ZIP or GitHub"), ("Approved knowledge", "Azure AI Search"), ("Service telemetry", "Payment API sandbox load test")]
    for i, (t, sub) in enumerate(srcs):
        y = 40 + i * 78
        s.box(20, y, 250, 62, t, [sub], tsize=13, ssize=11)
        s.arrow([(270, y + 31), (330, y + 31)])
    s.box(20, 438, 250, 62, "Next: ServiceNow, Jira,", ["Log Analytics, Splunk connectors"], tsize=12.5, ssize=11, dash="5 4", stroke=MUTED)
    s.rect(330, 40, 640, 460, INK, "#fafafa", 1.8)
    s.text(350, 66, "BEHAVE Kyndryl on Azure Container Apps", 13, 700)
    steps = [("Intake and redaction", "files checked in memory, never run", INK),
             ("Error intelligence", "fingerprints, stack frame to code line", INK),
             ("Orchestrator + specialist agents", "Azure AI Foundry · 13 read-only tools", INK),
             ("Human gates", "team · root cause · fix (2nd person) · outcome", RED),
             ("Tool Gateway", "re-checks the approval, runs each change once", RED)]
    for i, (t, sub, c) in enumerate(steps):
        y = 82 + i * 82
        s.box(360, y, 580, 60, t, [sub], tsize=13.5, ssize=11.2, stroke=c, fill=TINT if c == RED else "#fff", sw=2 if c == RED else 1.4)
        if i:
            s.arrow([(650, y - 22), (650, y)], RED if c == RED else INK)
    outs = [("Pull request in GitHub", "new branch, never merged", RED), ("Sandbox change", "applied, then re-measured", RED),
            ("Incident report", "preview and PDF", INK), ("Knowledge record", "approved, indexed in AI Search", INK), ("Audit trail and traces", "every decision · App Insights", INK)]
    for i, (t, sub, c) in enumerate(outs):
        y = 40 + i * 78
        s.box(1010, y, 270, 62, t, [sub], tsize=13, ssize=11, stroke=c, sw=2 if c == RED else 1.4)
        s.arrow([(970, y + 31), (1010, y + 31)], c, 1.8 if c == RED else 1.4)
    s.arrow([(1280, 305), (1292, 305), (1292, 530), (8, 530), (8, 305), (20, 305)], dash="5 4")
    s.text(650, 552, "learning loop: every approved resolution becomes evidence for the next incident", 11.5, 600, MUTED, "middle")
    s.save("dataflow")


def architecture_wide():
    """The deployed architecture in a landscape frame, for slides."""
    s = Svg(1300, 720)
    s.box(20, 20, 200, 66, "People, 8 roles", ["engineers and approvers"], tsize=13.5, ssize=11)
    s.arrow([(120, 86), (120, 126)])
    s.box(20, 126, 200, 76, "Microsoft Entra ID", ["sign-in, then a role"], tsize=13.5, ssize=11)
    s.arrow([(220, 164), (260, 164)])
    s.rect(260, 20, 620, 520, INK, "#fafafa", 1.8)
    s.text(280, 46, "Azure Container Apps  ·  one container", 13, 700)
    s.box(280, 60, 580, 50, "Web app", ["React 19 · TypeScript · War Room, gates, reports"], tsize=13, ssize=11)
    s.arrow([(570, 110), (570, 124)])
    s.box(280, 124, 580, 50, "REST API  /api/v1", ["FastAPI · strict schemas · roles · CSRF · idempotency"], tsize=13, ssize=11)
    s.arrow([(570, 174), (570, 188)])
    s.box(280, 188, 580, 54, "Mission engine", ["runs the Orchestrator's plan, executes tool calls, pauses at human gates"], tsize=13, ssize=11)
    s.arrow([(415, 242), (415, 262)], RED, 1.8)
    s.arrow([(715, 242), (715, 262)])
    s.box(280, 262, 270, 82, "Tool Gateway", ["only way out for a change;", "re-checks approval, runs once"], stroke=RED, fill=TINT, sw=2, tsize=13, ssize=11)
    s.box(590, 262, 270, 82, "Error intelligence", ["fingerprints repeated errors,", "links them to code lines"], tsize=13, ssize=11)
    s.box(280, 360, 270, 82, "Read-only connectors", ["GitHub snapshots, uploads, ZIPs;", "uploaded code never runs"], tsize=13, ssize=11)
    s.box(590, 360, 270, 82, "Knowledge search", ["approved resolutions, by", "error fingerprint"], tsize=13, ssize=11)
    s.box(590, 458, 270, 64, "Store + audit trail", ["append-only record of decisions"], tsize=13, ssize=11)
    s.rect(910, 20, 370, 322, INK, "#fff", 1.8)
    s.text(926, 46, "Azure AI Foundry Agent Service", 13, 700)
    s.lines(926, 72, ["Orchestrator + 13 specialists,", "each a versioned Foundry agent", "Models: advanced reasoning (6 agents)", "and fast (8), Azure OpenAI", "Agents may only ask for read tools", "on their own list; no write tools."], 11.5, 17, MUTED)
    s.box(926, 250, 338, 76, "Every answer checked", ["JSON schema · evidence IDs · confidence", "one retry; fallbacks are labelled"], tsize=12.5, ssize=11)
    s.arrow([(860, 215), (910, 215)])
    s.box(910, 360, 370, 82, "Azure AI Search", ["organisational memory, approved", "by a second person"], tsize=13, ssize=11)
    s.arrow([(860, 401), (910, 401)])
    s.box(910, 458, 370, 64, "Azure Files", ["database and backups"], tsize=13, ssize=11)
    s.arrow([(860, 490), (910, 490)])
    s.box(20, 250, 200, 192, "GitHub repositories", ["read as cached snapshots;", "fixes arrive as a pull", "request on a new branch,", "never merged"], tsize=13, ssize=11)
    s.arrow([(220, 401), (280, 401)])
    s.box(20, 458, 200, 82, "Payment API sandbox", ["change applied, then", "re-measured under load"], tsize=13, ssize=11)
    s.arrow([(280, 303), (220, 303)], RED, 1.8)
    s.add(f'<path d="M240,303 L240,392 M240,410 L240,499" fill="none" stroke="{RED}" stroke-width="1.8"/>')
    s.arrow([(240, 499), (220, 499)], RED, 1.8)
    s.text(20, 578, "Platform, reached with a managed identity (no keys in code)", 12, 700)
    for i, (t, sub) in enumerate([("Managed identity", "keyless access"), ("Key Vault", "secrets by reference"),
                                  ("Application Insights", "traces of every step"), ("Container Registry", "image per commit"), ("GitHub Actions", "test, build, deploy (OIDC)")]):
        s.box(20 + i * 254, 592, 238, 64, t, [sub], tsize=13, ssize=11)
    y = 694
    s.add(f'<line x1="20" y1="{y}" x2="60" y2="{y}" stroke="{INK}" stroke-width="1.4"/>')
    s.text(68, y + 4, "data and reads", 11, 400, MUTED)
    s.add(f'<line x1="200" y1="{y}" x2="240" y2="{y}" stroke="{RED}" stroke-width="1.8"/>')
    s.text(248, y + 4, "governed change: only after human approval, only through the Tool Gateway", 11, 400, MUTED)
    s.save("architecture_wide")


def tile(s, x, y, w, h, kicker, title, rows, accent=INK, kfill=None):
    """A flat tile: small red kicker, bold title, two or three short lines."""
    s.rect(x, y, w, h, LINE if accent == INK else accent, kfill or "#fff", 1.4)
    s.add(f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y}" stroke="{INK}" stroke-width="2.2"/>')
    if kicker:
        s.text(x + 14, y + 24, kicker, 10.5, 700, RED)
    s.text(x + 14, y + (46 if kicker else 30), title, 14, 700)
    s.lines(x + 14, y + (68 if kicker else 52), rows, 11.5, 16, MUTED)


def execflow():
    """Executive summary: the mission in seven steps, then six things we proved on real inputs."""
    s = Svg(1300, 420)
    steps = [("Report", "logs, file, ZIP, repo"), ("Team formed", "only the agents needed"), ("Investigate", "13 read-only tools"),
             ("Root cause", "evidence + confidence"), ("Exact fix", "a second person approves"), ("Gateway", "runs once, measured"), ("Memory", "approved, searchable")]
    w, gap = 166, 23
    for i, (t, sub) in enumerate(steps):
        x = 6 + i * (w + gap)
        gate = t in ("Team formed", "Root cause", "Exact fix")
        s.box(x, 10, w, 74, t, [sub], tsize=14, ssize=11, center=True, stroke=RED if gate else INK, fill=TINT if gate else "#fff", sw=2 if gate else 1.4)
        if i:
            s.arrow([(x - gap, 47), (x, 47)])
    s.text(6, 108, "Red: a person decides here. Nothing changes outside the platform without it.", 11.5, 500, MUTED)
    proofs = [("REAL CODE", "Node.js crash found", ["traced to app.js line 49,", "fixed with a checked diff"]),
              ("MEASURED", "10% \u2192 0% failures", ["50 concurrent requests,", "re-measured on the service"]),
              ("REAL DELIVERY", "A pull request", ["on a new branch of a private", "repository; nothing merged"]),
              ("HONEST", "A trap ticket refused", ["cause not in the code:", "escalated, no invented fix"]),
              ("LEARNING", "Same error recalled", ["the next incident started", "from the approved fix"]),
              ("CLOUD", "Full run on Azure", ["real Foundry agents,", "no fallbacks, traced"])]
    tw, tg = 206, 13
    for i, (k, t, rows) in enumerate(proofs):
        tile(s, 6 + i * (tw + tg), 138, tw, 118, k, t, rows)
    s.text(6, 296, "What we proved on real inputs", 14, 700)
    s.text(6, 318, "Every result above was recorded on the working system; the demo video and the checklist in the appendix show where to verify it.", 11.5, 400, MUTED)
    s.save("execflow")


def hub():
    """Why incidents take so long: one engineer in the middle of six tools, and the four costs that follow."""
    s = Svg(1300, 360)
    cx, cy = 650, 170
    s.rect(cx - 130, cy - 44, 260, 88, RED, TINT, 2)
    s.text(cx, cy - 8, "One on-call engineer", 15, 700, INK, "middle")
    s.text(cx, cy + 16, "at 2:47 a.m., searching by hand", 12, 400, MUTED, "middle")
    tools = [("Alerts", 330, 40), ("Logs", 650, 20), ("Traces and metrics", 970, 40), ("Code and commits", 330, 300), ("Deployments", 650, 320), ("Old tickets, runbooks", 970, 300)]
    for t, x, y in tools:
        s.box(x - 105, y - 22, 210, 44, t, [], tsize=13, center=True)
        sx = cx + (-130 if x < cx else 130 if x > cx else 0)
        sy = cy + (-44 if y < cy else 44)
        if x == cx:
            sx = cx
        s.add(f'<line x1="{x}" y1="{y + (22 if y < cy else -22)}" x2="{sx}" y2="{sy}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    costs = [("Scattered evidence", "stitched together before", "diagnosis can start", 20, 120), ("Few experts", "the night depends on", "who is awake", 20, 230),
             ("Risky fixes", "made under pressure,", "without review", 1100, 120), ("Lessons lost", "the same incident", "returns next month", 1100, 230)]
    for t, a, b, x, y in costs:
        s.text(x, y, t, 13.5, 700, RED)
        s.lines(x, y + 20, [a, b], 11.5, 16, MUTED)
    s.save("hub")


def gaps():
    """What teams use today, what it does well, and what it cannot do."""
    s = Svg(1300, 200)
    cols = [("Monitoring and AIOps", "detects and correlates alerts", ["does not read the code,", "propose or verify a fix"]),
            ("AI chat assistants", "explain an error message", ["no access to evidence,", "no governance, no memory"]),
            ("Runbook automation", "runs known procedures", ["only known problems;", "cannot investigate new ones"]),
            ("Manual war rooms", "human judgement", ["slow, expert-dependent,", "inconsistent, undocumented"])]
    w, g = 310, 20
    for i, (t, good, bad) in enumerate(cols):
        x = 6 + i * (w + g)
        s.rect(x, 10, w, 176, LINE, "#fff", 1.4)
        s.add(f'<line x1="{x}" y1="10" x2="{x + w}" y2="10" stroke="{INK}" stroke-width="2.2"/>')
        s.text(x + 14, 40, t, 14, 700)
        s.text(x + 14, 70, "\u2713 " + good, 12, 600, INK)
        s.text(x + 14, 104, "\u2717 missing", 12, 700, RED)
        s.lines(x + 30, 126, bad, 11.5, 17, MUTED)
    s.save("gaps")


def innovations():
    """Eight things that are new, as tiles."""
    s = Svg(1300, 330)
    items = [("Teams per incident", ["Orchestrator picks only the", "specialists needed, says why"]),
             ("Fixes as checked edits", ["exact find/replace edits that", "must match the real file once"]),
             ("Gateway trusts no caller", ["re-checks approval, approver", "and SHA-256; runs once"]),
             ("Honesty in code", ["confidence < 0.6 never becomes", "a fix; Resolved = measured"]),
             ("Governed memory", ["resolutions approved by another", "person, found by fingerprint"]),
             ("Errors tied to code", ["fingerprints group repeats;", "stack frames link to the line"]),
             ("Least privilege per agent", ["each agent may call only", "the read tools it needs"]),
             ("Project-agnostic", ["any language, repo, file or ZIP;", "connected by configuration"])]
    w, h, g = 310, 145, 20
    for i, (t, rows) in enumerate(items):
        x = 6 + (i % 4) * (w + g)
        y = 10 + (i // 4) * (h + 20)
        tile(s, x, y, w, h, f"0{i + 1}", t, rows)
    s.save("innovations")


def matrix():
    """Capability matrix: Behave Kyndryl against the alternatives."""
    caps = ["Investigates real logs and code", "Exact, verified fix", "Human approval, separation of duties",
            "Governed execution with audit", "Measured outcome", "Learns from every resolution"]
    cols = ["AI chat", "AIOps alerting", "Runbooks", "Behave Kyndryl"]
    vals = [[1, 1, 0, 2], [1, 0, 1, 2], [0, 1, 1, 2], [0, 0, 1, 2], [0, 1, 0, 2], [0, 0, 0, 2]]
    s = Svg(1300, 60 + 46 * len(caps))
    x0, cw = 470, 205
    for j, c in enumerate(cols):
        s.text(x0 + j * cw + cw / 2, 30, c, 13, 700, RED if j == 3 else INK, "middle")
    s.add(f'<line x1="6" y1="44" x2="1294" y2="44" stroke="{INK}" stroke-width="1.6"/>')
    for i, cap in enumerate(caps):
        y = 44 + i * 46
        s.text(10, y + 29, cap, 13, 600)
        for j, v in enumerate(vals[i]):
            cx = x0 + j * cw + cw / 2
            if v == 2:
                s.add(f'<circle cx="{cx}" cy="{y + 24}" r="11" fill="{RED}"/>')
                s.text(cx, y + 29, "\u2713", 13, 700, "#fff", "middle")
            elif v == 1:
                s.add(f'<circle cx="{cx}" cy="{y + 24}" r="10" fill="none" stroke="{INK}" stroke-width="1.6"/>')
                s.add(f'<path d="M{cx},{y + 14} A10,10 0 0 1 {cx},{y + 34} z" fill="{INK}"/>')
            else:
                s.add(f'<circle cx="{cx}" cy="{y + 24}" r="10" fill="none" stroke="{LINE}" stroke-width="1.6"/>')
        s.add(f'<line x1="6" y1="{y + 46}" x2="1294" y2="{y + 46}" stroke="{LINE}"/>')
    s.save("matrix")


def savings():
    """The savings model as a formula, then the saving against the platform cost."""
    s = Svg(1300, 260)
    parts = [("100", "incidents / month"), ("4 h", "engineer time each"), ("30%", "taken over by agents"), ("$60", "loaded hourly cost")]
    w, g = 200, 46
    for i, (v, l) in enumerate(parts):
        x = 6 + i * (w + g)
        s.rect(x, 10, w, 92, LINE, "#fff", 1.4)
        s.text(x + w / 2, 56, v, 30, 700, INK, "middle")
        s.text(x + w / 2, 84, l, 11.5, 400, MUTED, "middle")
        s.text(x + w + g / 2, 64, "=" if i == 3 else "\u00d7", 26, 700, MUTED, "middle")
    x = 6 + 4 * (w + g)
    s.rect(x, 10, 1294 - x, 92, RED, TINT, 2)
    s.text(x + (1294 - x) / 2, 56, "\u2248 $7,200", 30, 700, RED, "middle")
    s.text(x + (1294 - x) / 2, 84, "engineer time saved / month", 11.5, 400, INK, "middle")
    # bars: saving vs platform cost
    s.text(6, 146, "Saving against what it costs to run on Azure, per month", 13, 700)
    full = 1000
    s.rect(200, 164, full, 32, RED, RED, 0, r=2)
    s.text(190, 186, "Saving", 12.5, 600, INK, "end")
    s.text(200 + full + 10, 186, "\u2248 $7,200", 12.5, 700, INK)
    s.rect(200, 208, max(4, full * 70 / 7200), 32, INK, INK, 0, r=2)
    s.text(190, 230, "Platform", 12.5, 600, INK, "end")
    s.text(200 + full * 70 / 7200 + 12, 230, "\u2248 $70 (1 replica, AI Search free tier, logs; model spend capped)", 12.5, 400, MUTED)
    s.save("savings")


def controls():
    """Security controls in the deployed system, as tiles."""
    s = Svg(1300, 330)
    items = [("Identity and access", ["Entra ID in front of every page", "and API; managed identity"]),
             ("Secrets", ["Key Vault by reference, OIDC for", "CI; redacted before any AI call"]),
             ("Roles and duties", ["8 roles; the mission starter", "cannot approve the fix"]),
             ("Least privilege", ["per-agent tool allow-lists;", "agents cannot write or run"]),
             ("Input safety", ["type and size allow-lists; ZIPs", "checked in memory, never run"]),
             ("Prompt injection", ["input marked as untrusted data;", "no write tools, gates, gateway"]),
             ("Web security", ["HttpOnly cookies, CSRF, rate", "limits, restricted CORS"]),
             ("Audit and tracing", ["append-only audit of every", "decision; App Insights traces"])]
    w, h, g = 310, 145, 20
    for i, (t, rows) in enumerate(items):
        tile(s, 6 + (i % 4) * (w + g), 10 + (i // 4) * (h + 20), w, h, None, t, rows)
    s.save("controls")


def evidence():
    """The six evidence tests: input, then what happened."""
    s = Svg(1300, 330)
    items = [("Real project, real log", "Node.js blog ZIP + crash log", ["CastError located at app.js:49;", "verified diff; confidence 0.95"]),
             ("Trap ticket", "a symptom the code cannot cause", ["\u201ccause not in this service\u201d;", "no fix proposed, escalated"]),
             ("Pull request", "private copy of a Django app", ["second person approved; PR on a", "new branch, nothing merged"]),
             ("Measured resolution", "Payment API sandbox, 50 users", ["10% failed \u2192 0% after the fix;", "80 s report to recovery"]),
             ("Organizational memory", "same error, new incident", ["approved resolution recalled", "from Azure AI Search"]),
             ("Cloud run", "GitHub repository on Azure", ["full mission with real Foundry", "agents; traced end to end"])]
    w, h, g = 420, 145, 19
    for i, (t, inp, res) in enumerate(items):
        x = 6 + (i % 3) * (w + g)
        y = 10 + (i // 3) * (h + 20)
        tile(s, x, y, w, h, "INPUT: " + inp.upper(), t, res)
        s.add(f'<circle cx="{x + w - 24}" cy="{y + 40}" r="11" fill="{RED}"/>')
        s.text(x + w - 24, y + 45, "\u2713", 13, 700, "#fff", "middle")
    s.save("evidence")


if __name__ == "__main__":
    for fn in (architecture, workflow, squads, boundary, scaling, pipeline, agentloop, layers, dataflow, architecture_wide, execflow, hub, gaps, innovations, matrix, savings, controls, evidence):
        fn()
    print("diagrams written to", OUT)
