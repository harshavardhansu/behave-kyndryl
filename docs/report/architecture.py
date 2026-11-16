"""Draws docs/report/architecture.svg: the deployed architecture of Behave Kyndryl, with numbered data flows.

    python docs/report/architecture.py

Colours follow the product's Kyndryl Bridge theme (teal accent, Kyndryl red for the Tool Gateway).
"""
from pathlib import Path
from xml.sax.saxutils import escape

TEAL, TEAL_DARK, TINT, LINE = "#29707a", "#0a353a", "#e6f0f1", "#c9dfe2"
RED, RED_TINT, TEXT, MUTED, GREY = "#ff462d", "#fff4f3", "#3d3c3c", "#727272", "#b9bcc0"
W, H = 1000, 1384
out = []


def t(x, y, s, size=11.5, weight=400, fill=TEXT, anchor="start"):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')


def group(x, y, w, h, label, dashed=True, colour=TEAL):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="none" stroke="{colour}" stroke-width="1.4"{dash}/>')
    tw = len(label) * 6.3 + 16
    out.append(f'<rect x="{x + 12}" y="{y - 9}" width="{tw}" height="18" fill="#ffffff"/>')
    t(x + 20, y + 4.5, label, 11.5, 600, colour)


def box(x, y, w, h, title, lines=(), kind="app"):
    fill, stroke, head = {"app": ("#ffffff", LINE, TEAL_DARK), "azure": ("#ffffff", GREY, TEAL_DARK),
                          "gate": (RED_TINT, RED, "#9f1c0c"), "ext": ("#f6f6f6", GREY, TEXT)}[kind]
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')
    out.append(f'<rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{RED if kind == "gate" else TEAL}"/>')
    t(x + 13, y + 19, title, 12.6, 600, head)
    for i, line in enumerate(lines):
        t(x + 13, y + 36 + i * 15.5, line, 11, 400, MUTED if kind != "gate" else "#5b2a22")


def edge(points, num=None, label="", at=0, dx=8, dy=-6, both=False, dashed=False, colour=TEAL):
    d = " ".join(f"{'M' if i == 0 else 'L'}{x},{y}" for i, (x, y) in enumerate(points))
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    start = ' marker-start="url(#a0)"' if both else ""
    out.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="1.5"{dash} marker-end="url(#a1)"{start}/>')
    if num is not None:
        x, y = points[at]
        out.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{TEAL_DARK}"/>')
        t(x, y + 4, str(num), 10.5, 700, "#ffffff", "middle")
        if label:
            t(x + 13 + dx, y + 4 + dy + 6, label, 10.5, 500, TEAL_DARK)


out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Roboto, Helvetica Neue, Arial, sans-serif">')
out.append(f'''<defs>
<marker id="a1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{TEAL}"/></marker>
<marker id="a0" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="{TEAL}"/></marker>
</defs>''')

# -- outside Azure ----------------------------------------------------------------------------------------
group(0, 14, 300, 196, "People and evidence", True, GREY)
box(14, 34, 272, 92, "Browser users", ["Incident manager · Change approver", "Engineer / SRE · Knowledge owner", "Administrator (8 roles, scoped permissions)"], "ext")
box(14, 134, 272, 66, "Evidence handed over", ["Logs · source file · project ZIP", "GitHub repository · ticket import (JSON/CSV)"], "ext")

group(320, 14, 330, 196, "Microsoft Entra ID")
box(334, 34, 148, 166, "Sign-in", ["App registration", "Easy Auth in front", "of every page and", "API; only /health", "is open"], "azure")
box(492, 34, 144, 166, "Federated", ["credential", "GitHub OIDC:", "no stored cloud", "password in CI/CD"], "azure")

group(670, 14, 330, 196, "GitHub", True, GREY)
box(684, 32, 302, 50, "Repositories", ["read-only snapshot (tarball, cached)"], "ext")
box(684, 88, 302, 50, "Pull requests", ["new branch only · never merged"], "ext")
box(684, 144, 302, 56, "GitHub Actions", ["test → build in ACR → roll out → health check"], "ext")

# -- Azure resource group -----------------------------------------------------------------------------------
group(0, 248, 1000, 1130, "Azure resource group · West US 3", True, TEAL)
group(14, 280, 646, 1082, "Container Apps environment", False, LINE)
out.append(f'<rect x="28" y="304" width="618" height="1044" rx="8" fill="#fbfcfc" stroke="{TEAL}" stroke-width="1.6"/>')
out.append(f'<rect x="28" y="304" width="618" height="40" rx="8" fill="{TINT}"/>')
t(42, 323, "Container App · behave-kyndryl", 13.5, 700, TEAL_DARK)
t(42, 338, "one image · 1 replica · non-root (uid 10001) · liveness and readiness probes on /api/v1/health", 10.5, 400, MUTED)

A, B, FW = 42, 344, 590   # columns inside the container app
CW = 288
box(A, 356, FW, 46, "HTTPS ingress + Easy Auth", ["platform sign-in on every route; the app reads the signed-in principal"])
box(A, 414, CW, 92, "React 19 SPA", ["Command centre · AI War Room", "Errors · Testing · Changes", "Knowledge · Reports · Admin"])
box(B, 414, CW, 92, "FastAPI · /api/v1", ["strict Pydantic models · OpenAPI", "session cookie · CSRF · rate limit", "idempotency keys · secret redaction"])
box(A, 518, FW, 100, "Mission engine", ["Orchestrator: selects the team · task graph · reviews against 5 checks · ≤ 3 iterations",
                                           "Human gates: team → root cause → fix (a second person) → outcome",
                                           "Daily agent-run budget with cache · running work Paused and resumable after a restart"])
box(A, 630, CW, 112, "Brain chain", ["1 Foundry agent: tool loop", "   (≤ 6 rounds, ≤ 10 calls)", "2 Azure OpenAI fallback", "3 labelled no-AI path", "JSON schema check + one retry"])
box(B, 630, CW, 112, "Investigation tools · 13", ["read-only · per-role allow-lists", "confined to the incident's data", "size caps · secrets redacted", "every call recorded and shown"])
box(A, 754, CW, 82, "Connectors", ["upload / ZIP inspector (in memory,", "never unpacked or executed)", "GitHub snapshot · ticket import"])
box(B, 754, CW, 82, "Error intelligence", ["stable fingerprints · grouping", "stack frame → exact source line", "(only when unambiguous)"])
box(A, 848, CW, 98, "Fix delivery", ["exact {path, find, replace} edits", "each must match the file once", "diff built; re-applied to the", "latest code at delivery"])
box(B, 848, CW, 98, "Tool Gateway", ["allow-list: run_workload, apply_config,", "open_pull_request · persisted approval", "approver ≠ mission starter · SHA-256", "of the approved change · runs once"], "gate")
box(A, 970, CW, 70, "Payment API sandbox", ["isolated child process", "50 concurrent requests, measured"])
box(B, 970, CW, 70, "Knowledge search", ["Azure AI Search → local fallback", "(the answer states which one)"])
box(A, 1052, CW, 70, "Reports and KPIs", ["incident report: preview + PDF", "KPIs from the workspace's records"])
box(B, 1052, CW, 70, "Telemetry", ["OpenTelemetry spans: invoke_agent,", "execute_tool, tool_gateway, mission_step"])
box(A, 1134, FW, 82, "Store · SQLAlchemy 2", ["SQLite on /mnt/data (PostgreSQL supported) · workspace document + entity collections:",
                                                 "incidents, evidence, errors, missions, approvals, changes, tests, knowledge, gateway log",
                                                 "append-only audit records · hashed session tokens · backups before any reset"])
box(A, 1228, FW, 108, "Agents' reasoning stays inside; actions leave only through the gateway", [
    "Agents have no write tools. A finding becomes a change only after people approve it, and",
    "the Tool Gateway re-reads the persisted approval itself before anything runs.",
    "Untrusted input (tickets, logs, code) is marked as data in every agent instruction.",
    "Every decision, approval, tool call and gateway request is written to the audit trail",
    "and traced in Application Insights."], "ext")

# -- Azure services (right column) ---------------------------------------------------------------------------
R, RW = 684, 302
box(R, 282, RW, 52, "Managed identity (user-assigned)", ["Foundry · Search · Key Vault · registry: no keys"], "azure")
group(676, 360, 318, 290, "Azure AI Foundry project")
box(R, 380, RW, 186, "Agent Service · 14 agents", [], "azure")
agents = ["Orchestrator", "Intake", "Log analysis", "Observability", "Repository", "Knowledge", "Root cause",
          "Remediation", "Test engineering", "Security", "Validation", "Change risk", "Release", "Summary"]
for i, name in enumerate(agents):
    col, row = divmod(i, 7)
    out.append(f'<circle cx="{R + 18 + col * 146}" cy="{412 + row * 21}" r="3.5" fill="{TEAL}"/>')
    t(R + 28 + col * 146, 416 + row * 21, name, 11, 400, TEXT)
box(R, 576, RW, 58, "Model deployments", ["Advanced reasoning (6) + fast (8), Azure OpenAI"], "azure")
box(R, 668, RW, 78, "Azure AI Search (Free tier)", ["knowledge index · BM25", "scoring profile service-boost", "filter: approved records only"], "azure")
box(R, 758, RW, 64, "Azure Key Vault (RBAC)", ["sign-in secret · tracing connection string"], "azure")
box(R, 834, RW, 60, "Container Registry", ["built by Actions · pulled with identity"], "azure")
box(R, 906, RW, 60, "Storage account · Azure Files", ["data volume mounted at /mnt/data"], "azure")
box(R, 978, RW, 64, "Application Insights", ["traces with gen_ai.* attributes"], "azure")
box(R, 1054, RW, 60, "Log Analytics", ["container and platform logs"], "azure")
box(R, 1134, RW, 202, "Operating envelope", ["~ $70 / month platform cost", "AI spend capped by a daily budget", "health-gated rollout; previous", "revision kept by Container Apps",
                                                "deploy only from main through a", "protected GitHub environment", "", "Scale path: queue-based mission", "workers + Azure Database for", "PostgreSQL; more replicas"], "ext")

# -- flows (numbers are explained in the legend under the figure) ----------------------------------------------
edge([(262, 210), (262, 304)], 1, at=0)
edge([(408, 200), (408, 304)], 2, at=0)
edge([(632, 568), (664, 568), (664, 472), (684, 472)], 3, at=1, both=True)
edge([(684, 308), (646, 308)], 4, at=0)
edge([(835, 566), (835, 576)])
edge([(42, 795), (8, 795), (8, 230), (672, 230), (672, 57), (684, 57)], 5, at=1)
edge([(632, 897), (652, 897), (652, 238), (678, 238), (678, 113), (684, 113)], 6, at=1)
edge([(400, 946), (400, 958), (186, 958), (186, 970)], 7, at=2)
edge([(330, 897), (344, 897)])
edge([(632, 1005), (656, 1005), (656, 707), (684, 707)], 8, at=1)
edge([(632, 1087), (668, 1087), (668, 1010), (684, 1010)], 9, at=1)
edge([(684, 790), (646, 790)], 10, at=0)
edge([(684, 864), (646, 864)], 11, at=0)
edge([(684, 936), (676, 936), (676, 1175), (632, 1175)], 12, at=1, both=True)
edge([(986, 172), (990, 172), (990, 520), (990, 864), (986, 864)], 13, at=2)
edge([(636, 118), (660, 118), (660, 172), (684, 172)], 14, at=1, dashed=True)

out.append("</svg>")
Path(__file__).with_name("architecture.svg").write_text("\n".join(out))
print("architecture.svg written")
