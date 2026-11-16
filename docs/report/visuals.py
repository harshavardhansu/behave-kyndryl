"""Colour diagrams for the report, drawn at a size that prints legibly on A4.

    python3 docs/report/visuals.py      -> docs/report/diagrams/v_*.svg

Every canvas is 1000 units wide for the 180 mm text width, so 16 units print at about 8 pt.
One colour family, the deck's Kyndryl teal; a deeper teal and a heavier border mark where people
decide or a governed change runs. Warm-grey lines and white cards for everything else.
"""
from html import escape
from pathlib import Path

OUT = Path(__file__).parent / "diagrams"
INK, MUTED, LINE, ARROW = "#002313", "#57534f", "#cfcbc6", "#7d7873"
WHITE = "#ffffff"
# The deck's palette (Kyndryl theme): teal for structure and agents, red for people and governed change.
# One meaning per colour, the same in every diagram and in the report's cards:
# One colour family, the deck's Kyndryl teal. A deeper teal marks people deciding and governed change.
AI = AZURE = DATA = OK = ("#287079", "#eef6f4")
HUMAN = GATE = ("#1f5a61", "#e2efec")
PRIMARY = AI
SOLID = ("#1f5a61", "#1f5a61")          # Orchestrator, Mission engine, Foundry: deep teal, white text
SOLID_RED = SOLID                       # Tool Gateway: same deep teal, white text
PLAIN = ("#cfcbc6", "#ffffff")
FRAME = ("#a9cfc7", "#f4f9f8")          # Container Apps boundary
FONT = "-apple-system, 'SF Pro Text', Inter, 'Helvetica Neue', Arial, sans-serif"


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=15, weight=400, fill=INK, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')

    def lines(self, x, y, rows, size=13, gap=None, fill=MUTED, anchor="start", weight=400):
        for i, row in enumerate(rows):
            self.text(x, y + i * (gap or size * 1.32), row, size, weight, fill, anchor)

    def rect(self, x, y, w, h, stroke, fill, sw=1.6, dash=None, r=6):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def box(self, x, y, w, h, title, sub=(), cat=PLAIN, t=15, s=13, center=False, sw=1.6, dash=None):
        self.rect(x, y, w, h, cat[0], cat[1], sw, dash)
        n = len(sub)
        block = t + n * s * 1.32
        top = y + (h - block) / 2 + t * 0.82
        ax, anchor = (x + w / 2, "middle") if center else (x + 12, "start")
        solid = cat in (SOLID, SOLID_RED)
        self.text(ax, top, title, t, 700, WHITE if solid else INK, anchor)
        self.lines(ax, top + s * 1.42, sub, s, s * 1.32, "#e6f0ee" if solid else MUTED, anchor)

    def arrow(self, pts, color=ARROW, sw=1.6, dash=None):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        mid = {ARROW: "a", GATE[0]: "g", PRIMARY[0]: "p", HUMAN[0]: "h", OK[0]: "o", AZURE[0]: "z"}.get(color, "a")
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{ds} marker-end="url(#{mid})"/>')

    def save(self, name):
        marks = "".join(f'<marker id="{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                        f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for k, c in (("a", ARROW), ("g", GATE[0]), ("p", PRIMARY[0]), ("h", HUMAN[0]), ("o", OK[0]), ("z", AZURE[0])))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" font-family="{FONT}" '
               f'style="width:100%;height:auto;display:block"><defs>{marks}</defs>\n' + "\n".join(self.parts) + "\n</svg>\n")
        OUT.mkdir(exist_ok=True)
        (OUT / f"v_{name}.svg").write_text(svg)


def legend(s, y, items):
    x = 0
    for label, cat in items:
        s.rect(x, y - 12, 16, 16, cat[0], cat[1], 1.6, r=3)
        s.text(x + 24, y + 1, label, 13, 500, MUTED)
        x += 24 + len(label) * 7.4 + 30


def execflow():
    s = Svg(1000, 150)
    steps = [("Report", ["logs, code,", "ZIP or repo"], HUMAN), ("Investigate", ["agents, 13", "read-only tools"], AI),
             ("Root cause", ["evidence and", "confidence"], AI), ("Approve", ["people; fix by", "a 2nd person"], HUMAN),
             ("Gateway", ["runs the change", "exactly once"], SOLID_RED), ("Measure", ["re-tested", "before Resolved"], OK), ("Remember", ["indexed in", "AI Search"], DATA)]
    w, g = 128, 17
    for i, (t, sub, c) in enumerate(steps):
        x = 1 + i * (w + g)
        s.box(x, 4, w, 92, t, sub, c, 16, 13, center=True, sw=2.6 if t in ("Report", "Approve", "Gateway") else 1.4)
        if i:
            s.arrow([(x - g, 50), (x, 50)])
    s.text(0, 134, "Heavier border and deeper teal: a person decides or a governed change runs", 13, 500, MUTED)
    s.save("execflow")


def hub():
    s = Svg(1000, 250)
    s.box(355, 84, 290, 82, "One on-call engineer", ["searching every tool by hand"], HUMAN, 18, 14, center=True, sw=2)
    tools = [("Alerts", 120, 6), ("Logs", 410, 6), ("Metrics, traces", 700, 6), ("Code, commits", 120, 196), ("Deployments", 410, 196), ("Old tickets", 700, 196)]
    for t, x, y in tools:
        s.box(x, y, 180, 48, t, [], PLAIN, 15, center=True)
        cx = x + 90
        if y < 84:
            s.add(f'<line x1="{cx}" y1="{y + 48}" x2="{min(max(cx, 375), 625)}" y2="84" stroke="{LINE}" stroke-width="1.8" stroke-dasharray="6 5"/>')
        else:
            s.add(f'<line x1="{cx}" y1="{y}" x2="{min(max(cx, 375), 625)}" y2="166" stroke="{LINE}" stroke-width="1.8" stroke-dasharray="6 5"/>')
    s.save("hub")


def workflow():
    lanes = {"P": (14, 300, "People decide", HUMAN), "A": (348, 300, "AI agents reason", AI), "G": (682, 300, "Gateway and systems act", GATE)}
    rows = [("P", "Report the incident", "logs, a file, a ZIP or a repo", HUMAN), ("A", "Error intelligence", "errors grouped, linked to code", AI),
            ("A", "Orchestrator picks the team", "only the specialists needed", AI), ("P", "Gate 1: approve the team", "add or remove specialists", HUMAN),
            ("A", "Investigate in parallel", "13 read-only tools, all logged", AI), ("A", "Name the root cause", "evidence and confidence", AI),
            ("P", "Gate 2: approve the cause", "or reject and iterate", HUMAN), ("A", "Write the exact fix", "checked against the real file", AI),
            ("P", "Gate 3: a second person", "the starter cannot approve", HUMAN), ("G", "Tool Gateway re-checks", "approval, approver, SHA-256", GATE),
            ("G", "Runs once, then measured", "pull request or sandbox change", OK), ("P", "Gate 4: decide the outcome", "Resolved only if measured", HUMAN),
            ("G", "Report and memory", "PDF report, Azure AI Search", DATA)]
    top, step, bh = 58, 68, 54
    s = Svg(1000, top + step * len(rows) + 8)
    for k, (x, w, title, c) in lanes.items():
        s.rect(x - 10, 4, w + 20, top + step * len(rows) - 2, c[0], c[1] if k != "A" else "#f7faf9", 1.2, r=8)
        s.text(x + w / 2, 36, title, 17, 700, c[0], "middle")
    prev = None
    for i, (k, t, sub, c) in enumerate(rows):
        x, w = lanes[k][0], lanes[k][1]
        y = top + i * step
        s.box(x, y, w, bh, t, [sub], c, 15.5, 13, sw=2.2 if t.startswith("Gate") else 1.6)
        if prev:
            px, py, pw = prev
            if px == x:
                s.arrow([(x + w / 2, py + bh), (x + w / 2, y)])
            else:
                s.arrow([(px + pw if px < x else px, py + bh / 2), (x + w / 2, py + bh / 2), (x + w / 2, y)])
        prev = (x, y, w)
    g4, s3 = top + 11 * step + bh / 2, top + 2 * step + bh / 2
    s.arrow([(14, g4), (6, g4), (6, s3 - 18), (348, s3 - 18)], HUMAN[0], 1.6, "6 5")
    s.text(22, s3 - 24, "iterate with what was learned", 13, 600, HUMAN[0])
    s.save("workflow")


def layers():
    s = Svg(1000, 452)
    s.rect(0, 4, 112, 440, SOLID[0], SOLID[1], 1.8, r=8)
    s.text(56, 200, "Orchestrator", 15, 700, WHITE, "middle")
    s.lines(56, 222, ["picks the", "team, plans,", "reviews"], 13, 17, "#e6f0ee", "middle")
    s.rect(14, 300, 84, 36, HUMAN[0], HUMAN[0], 1.8, r=4)
    s.text(56, 323, "Gate 1", 13.5, 700, WHITE, "middle")
    for x, h in ((128, "Layer"), (322, "Agents"), (622, "On our recorded incident")):
        s.text(x, 26, h, 13.5, 700, MUTED)
    rows = [("Perceive", "understand", ["Intake, Log analysis,", "Observability, Repository"], ["Crash grouped and traced", "to app.js line 49"], None, AI),
            ("Reason", "correlate", ["Knowledge retrieval,", "Root-cause analysis"], ["Unhandled CastError on an", "invalid ID, confidence 0.95"], "Gate 2", AI),
            ("Plan", "decide", ["Remediation, Testing,", "Security, Validation"], ["Exact diff: validate the ID,", "return 404 instead of crashing"], "Gate 3", AI),
            ("Act", "execute safely", ["People approve; the", "Tool Gateway runs it"], ["Sandbox fix applied:", "failed requests 10% to 0%"], "Gate 4", GATE),
            ("Learn", "remember", ["Incident summary,", "Azure AI Search memory"], ["Same error later matched", "to the approved fix"], None, DATA)]
    y0, rh = 40, 81
    for i, (name, sub, agents, inc, gate, c) in enumerate(rows):
        y = y0 + i * rh
        s.rect(124, y + 4, 868, rh - 8, c[0], c[1], 1.4, r=6)
        s.text(140, y + 36, name, 18, 700, c[0])
        s.text(140, y + 58, sub, 13, 400, MUTED)
        s.lines(322, y + 34, agents, 14, 19, INK)
        s.lines(622, y + 34, inc, 14, 19, INK)
        if gate:
            s.rect(902, y + 22, 78, 34, HUMAN[0], "#fff", 1.8, r=4)
            s.text(941, y + 44, gate, 13.5, 700, HUMAN[0], "middle")
        s.arrow([(112, y + rh / 2), (124, y + rh / 2)])
    s.save("layers")


def dataflow():
    s = Svg(1000, 452)
    s.text(8, 20, "Evidence in", 15, 700)
    s.text(500, 20, "Inside Behave Kyndryl", 15, 700, INK, "middle")
    s.text(992, 20, "Results out", 15, 700, INK, "end")
    srcs = [("Tickets", "typed or imported"), ("Logs", "secrets redacted"), ("Source code", "file, ZIP, GitHub"), ("Knowledge", "Azure AI Search"), ("Telemetry", "sandbox load test")]
    for i, (t, sub) in enumerate(srcs):
        y = 36 + i * 76
        s.box(8, y, 210, 60, t, [sub], DATA, 15, 13)
        s.arrow([(218, y + 30), (262, y + 30)])
    s.rect(262, 36, 476, 364, FRAME[0], FRAME[1], 1.4, r=8)
    steps = [("Intake and redaction", "checked in memory, never run", AI), ("Error intelligence", "fingerprints, code lines", AI),
             ("Orchestrator and agents", "Azure AI Foundry", SOLID), ("Human gates", "fix needs a second person", HUMAN), ("Tool Gateway", "runs each change once", SOLID_RED)]
    for i, (t, sub, c) in enumerate(steps):
        y = 48 + i * 70
        s.box(282, y, 436, 54, t, [sub], c, 15, 13, sw=2 if c == HUMAN else 1.6)
        if i:
            s.arrow([(500, y - 16), (500, y)])
    outs = [("Pull request", "new branch, never merged", GATE), ("Sandbox change", "applied, then re-measured", GATE),
            ("Incident report", "preview and PDF", OK), ("Knowledge record", "approved, indexed", DATA), ("Audit trail", "every decision", PLAIN)]
    for i, (t, sub, c) in enumerate(outs):
        y = 36 + i * 76
        s.box(782, y, 210, 60, t, [sub], c, 15, 13)
        s.arrow([(738, y + 30), (782, y + 30)], GATE[0] if c == GATE else ARROW)
    ky = 36 + 3 * 76 + 30
    s.arrow([(992, ky), (998, ky), (998, 428), (2, 428), (2, ky), (8, ky)], OK[0], 1.6, "6 5")
    s.text(500, 446, "Every approved resolution becomes evidence for the next incident", 13, 600, OK[0], "middle")
    s.save("dataflow")


def architecture():
    s = Svg(1000, 652)
    s.box(0, 0, 190, 58, "People", ["8 roles"], HUMAN, 15, 13)
    s.arrow([(95, 58), (95, 88)])
    s.box(0, 88, 190, 64, "Microsoft Entra ID", ["sign-in"], AZURE, 15, 13)
    s.arrow([(190, 120), (222, 120)])
    s.rect(222, 0, 444, 482, FRAME[0], FRAME[1], 1.6, r=8)
    s.text(238, 26, "Azure Container Apps", 15, 700, AZURE[0])
    s.box(238, 40, 412, 46, "Web app", ["React 19, War Room, gates, reports"], PLAIN, 15, 12.5)
    s.arrow([(444, 86), (444, 98)])
    s.box(238, 98, 412, 46, "REST API /api/v1", ["FastAPI, strict schemas, roles"], PLAIN, 15, 12.5)
    s.arrow([(444, 144), (444, 156)])
    s.box(238, 156, 412, 50, "Mission engine", ["runs the plan, pauses at gates"], SOLID, 15, 12.5)
    s.arrow([(338, 206), (338, 222)], GATE[0], 2)
    s.arrow([(550, 206), (550, 222)])
    s.box(238, 222, 200, 76, "Tool Gateway", ["only way to change", "anything, runs once"], SOLID_RED, 15, 12.5)
    s.box(450, 222, 200, 76, "Error intelligence", ["fingerprints,", "links to code lines"], AI, 15, 12.5)
    s.box(238, 312, 200, 76, "Connectors", ["GitHub, uploads, ZIPs;", "read-only"], DATA, 15, 12.5)
    s.box(450, 312, 200, 76, "Knowledge search", ["approved resolutions", "by fingerprint"], DATA, 15, 12.5)
    s.box(450, 402, 200, 64, "Store and audit", ["every decision"], PLAIN, 15, 12.5)
    s.rect(698, 0, 302, 298, SOLID[0], SOLID[1], 1.8, r=8)
    s.text(714, 28, "Azure AI Foundry", 16, 700, WHITE)
    s.lines(714, 54, ["Agent Service: Orchestrator", "+ 13 specialist agents", "Models: advanced reasoning (6)", "and fast (8), Azure OpenAI", "Agents ask for read tools only;", "the app runs them and checks", "every answer against a schema."], 13.5, 19, "#e6f0ee")
    s.arrow([(650, 181), (698, 181)])
    s.box(698, 312, 302, 76, "Azure AI Search", ["organisational memory"], AZURE, 15, 13)
    s.arrow([(650, 350), (698, 350)])
    s.box(698, 402, 302, 64, "Azure Files", ["database and backups"], AZURE, 15, 13)
    s.arrow([(650, 434), (698, 434)])
    s.box(0, 236, 190, 152, "GitHub", ["repositories read as", "snapshots; fixes as a", "pull request, never", "merged"], DATA, 15, 12.5)
    s.arrow([(190, 350), (238, 350)])
    s.box(0, 410, 190, 76, "Payment API", ["sandbox: change,", "then re-measure"], DATA, 15, 12.5)
    s.arrow([(238, 260), (190, 260)], GATE[0], 2)
    s.add(f'<path d="M206,260 L206,340 M206,360 L206,448" fill="none" stroke="{GATE[0]}" stroke-width="2"/>')
    s.arrow([(206, 448), (190, 448)], GATE[0], 2)
    s.text(0, 528, "Platform, reached with a managed identity (no keys in code)", 14, 700)
    for i, (t, sub) in enumerate([("Managed identity", "keyless"), ("Key Vault", "secrets"), ("App Insights", "traces"), ("Container Registry", "images"), ("GitHub Actions", "CI/CD, OIDC")]):
        s.box(i * 202, 542, 190, 58, t, [sub], AZURE if i < 4 else PLAIN, 14.5, 12.5)
    s.save("architecture")


def squads():
    s = Svg(1000, 300)
    s.box(330, 0, 340, 64, "Orchestrator", ["picks the squads an incident needs"], SOLID, 17, 13.5, center=True, sw=2)
    sq = [("Investigate", ["Intake", "Log analysis", "Observability", "Repository"], AI), ("Diagnose", ["Knowledge retrieval", "Root-cause analysis"], AI),
          ("Remediate and validate", ["Remediation", "Test engineering", "Security analysis", "Validation"], AI), ("Govern and release", ["Change risk", "Release coordination", "Incident summary"], GATE)]
    w, g = 238, 16
    for i, (name, agents, c) in enumerate(sq):
        x = i * (w + g)
        s.arrow([(500, 64), (500, 88), (x + w / 2, 88), (x + w / 2, 108)])
        s.rect(x, 108, w, 186, c[0], c[1], 1.6, r=8)
        s.text(x + 14, 136, name, 15.5, 700, c[0])
        s.lines(x + 14, 166, agents, 14.5, 26, INK)
    s.save("squads")


def agentloop():
    s = Svg(1000, 136)
    items = [("Agent asks", ["for a tool"]), ("Allow-list", ["checked"]), ("App runs it", ["read-only, logged"]), ("Result returned", ["up to 6 rounds"]), ("Answer checked", ["schema, evidence"])]
    w, g = 172, 35
    for i, (t, sub) in enumerate(items):
        x = i * (w + g)
        s.box(x, 0, w, 76, t, sub, AI if i != 4 else OK, 15.5, 13, center=True)
        if i:
            s.arrow([(x - g, 38), (x, 38)])
    s.arrow([(3 * (w + g) + w / 2, 76), (3 * (w + g) + w / 2, 104), (w / 2, 104), (w / 2, 76)], AI[0], 1.6, "6 5")
    s.text(500, 128, "loop until the agent answers", 13, 600, AI[0], "middle")
    s.save("agentloop")


def scaling():
    s = Svg(1000, 300)
    s.text(0, 18, "Today: proof of concept", 15, 700)
    s.text(530, 18, "At scale: same code, more services", 15, 700)
    s.box(0, 32, 460, 70, "1 Container App replica", ["web, API and missions in one process"], AZURE, 15.5, 13)
    s.box(0, 118, 222, 62, "SQLite", ["on Azure Files"], AZURE, 15, 13)
    s.box(238, 118, 222, 62, "AI Search", ["free tier"], AZURE, 15, 13)
    s.box(0, 196, 460, 62, "About $70 a month", ["model spend capped daily"], OK, 15.5, 13)
    s.add(f'<line x1="495" y1="30" x2="495" y2="290" stroke="{LINE}" stroke-width="1.6"/>')
    for i, (t, sub) in enumerate([("API replicas, autoscaled", "stateless"), ("Azure Service Bus", "missions as messages"), ("Mission workers", "Container Apps jobs")]):
        y = 32 + i * 66
        s.box(530, y, 470, 52, t, [sub], AZURE, 15, 13)
        if i:
            s.arrow([(765, y - 14), (765, y)])
    s.arrow([(640, 216), (640, 230)])
    s.arrow([(890, 216), (890, 230)])
    s.box(530, 230, 225, 62, "PostgreSQL", ["already supported"], AZURE, 15, 13)
    s.box(775, 230, 225, 62, "AI Search Standard", ["per client"], AZURE, 15, 13)
    s.save("scaling")


def pipeline():
    s = Svg(1000, 84)
    items = [("Push to main", "GitHub", PLAIN), ("Test", "198 tests", OK), ("Build image", "Registry", AZURE), ("New revision", "Container Apps", AZURE), ("Health check", "must answer", OK), ("Live", "old one kept", OK)]
    w, g = 150, 20
    for i, (t, sub, c) in enumerate(items):
        x = i * (w + g)
        s.box(x, 0, w, 72, t, [sub], c, 15, 13, center=True)
        if i:
            s.arrow([(x - g, 36), (x, 36)])
    s.save("pipeline")


if __name__ == "__main__":
    for fn in (execflow, hub, workflow, layers, dataflow, architecture, squads, agentloop, scaling, pipeline):
        fn()
    print("visuals written to", OUT)
