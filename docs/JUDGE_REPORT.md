# BEHAVE KYNDRYL — Project Report for Judges

**Your problem. Their mission.** An agentic incident-resolution platform: an Orchestrator forms a team of
specialist AI agents per incident, the agents investigate real evidence with read-only tools, people approve
every important step, approved fixes are delivered through a governed Tool Gateway, and every resolution
becomes organizational memory for the next incident.

> **How to use this file:** copy the sections into your report. Every `📷 FIGURE n` marker says what to
> insert and exactly what to capture. Items in *[brackets]* are values you fill in (team names, links,
> dates). Everything stated as a fact here was verified in a real run; things that are **not** built are
> listed openly in section 9 — judges reward honesty, and they can check.

---

## 0. How this report maps to the judging criteria

| Criterion | Weight | Where to read it |
|---|---|---|
| **Technical Solution & Architecture** — quality of codebase, API and cloud design | **30 %** | Sections 4 (architecture), 5 (security), 6 (reliability), 7 (scalability & performance), 8 (testing, deployment, observability) |
| **Business Value & Impact** — feasibility and potential ROI | **25 %** | Section 1 |
| **Innovation & Originality** — uniqueness of the AI solution | **25 %** | Section 3 |
| **Solution Presentation & Demo** — clear demo video and evidence | **20 %** | Section 2 and the evidence checklist in section 10 |

📷 **FIGURE 1 — One-page overview (put on the first page).** A single diagram:
`Incident → Orchestrator → Dynamic team → Evidence & read-only tools → Root cause → Human gate → Fix (diff) → Human gate (2nd person) → Tool Gateway → PR / sandbox → Validation → Memory`.
Use the end-to-end pipeline line from section 4.1 as the row of boxes; colour human gates differently.

---

## Executive summary

When a critical application fails, engineers hunt through logs, code, deployments and old tickets by hand.
BEHAVE turns that into a governed, evidence-based workflow:

1. A person reports an incident and hands over **logs, a source file, a project ZIP or a GitHub repository**.
2. The **Orchestrator** reads the ticket and picks **only the specialists it needs** from 14 Azure AI Foundry agents.
3. Agents investigate through **13 read-only tools** (logs, errors with source lines, code, commits, knowledge) — every call is recorded.
4. They produce a **root cause** (people approve it) and an **exact code change shown as a diff** (a *different* person approves it).
5. Approved changes leave the system only through a **Tool Gateway** that re-checks the approval itself: as a **pull request** on a new branch, or applied to an isolated sandbox and **measured**.
6. The finished mission is written as **organizational memory**, indexed in **Azure AI Search**, and found automatically when the same error returns.

**What was proven in real runs (not mock-ups):** two real projects in two languages (Django, Node.js) were
diagnosed from uploaded logs and code; a trap ticket (a symptom the code cannot explain) was correctly
refused instead of "fixed"; a real pull request was opened on a private repository; a Payment API sandbox
went from **16 % failed requests to 0 failures, measured**, through the Tool Gateway; and the cloud
deployment ran a complete mission with real Foundry agents and no fallbacks.

📷 **FIGURE 2 — Screenshot of the AI War Room with a finished mission** (team of agents, the timeline, the "Solution ready" status). Caption: "A real mission on a real incident."

---

## 1. Business Value & Impact (25 %)

### 1.1 The problem
- Incident work is slow because evidence lives in many places (logs, code, deployments, tickets, runbooks) and the knowledge of *why last time's fix worked* lives in people's heads.
- Fixes made under pressure skip review, skip rollback plans and are rarely written down — the same incident returns.
- AI assistants that "explain errors" don't change this: nothing is verified, nothing is governed, nothing is remembered.

### 1.2 Who it serves
- **SRE / operations teams** — faster, evidence-led diagnosis.
- **Developers** — an exact, reviewable change instead of a vague suggestion.
- **Engineering managers / change approvers** — every decision, approver and tool call is on record.
- **Security & compliance** — separation of duties, least privilege, audit trail.

### 1.3 What the product changes (verified outcomes)
| Before | With BEHAVE | Evidence in this report |
|---|---|---|
| Manual log + code search | Agents find the failing file and line from the stack trace | Section 2.2, Test 1 |
| Fix proposed as advice | Exact diff, checked against the real file, delivered as a pull request | Section 2.2, Test 3 |
| "It's fixed" without proof | Fix applied and re-measured: 16 % → 0 % errors | Section 2.2, Test 4 |
| Knowledge lost after the incident | Resolution record, approved by a second person, searchable | Section 2.2, Test 5 |
| AI that guesses | AI that refuses when the cause isn't in the code | Section 2.2, Test 2 |

### 1.4 Feasibility
- Runs today on Azure for a small, predictable cost (see 1.6); no exotic dependencies.
- **Works on any project with configuration only:** a project is connected by one entry in `projects.json` or picked live in the form — no change to the client's code, languages or architecture (Python, Java, JavaScript were exercised; any language is read as text).
- Read-only by default; write actions are opt-in per repository and always behind a second person's approval.

### 1.5 ROI model (state your assumptions — these are estimates, not measurements)
Use a simple, transparent formula and let judges change the inputs:

```
Monthly saving = incidents per month × hours of engineer time per incident × share of that time the agents remove × hourly cost
Monthly cost   = platform (≈ container + search + vault + insights) + AI model usage
```

| Input | Example value *[replace with your own]* | Basis |
|---|---|---|
| Incidents needing investigation per month | 100 | Assumption |
| Engineer hours per incident (diagnosis + fix proposal + write-up) | 4 h | Assumption |
| Share of the investigation + write-up the agents can take over | 30–50 % | Assumption; the sandbox run took **under 2 minutes** report-to-measured-recovery, the code diagnoses took about a minute of agent time plus human gates |
| Hourly cost | $60 | Assumption |

Example result: 100 × 4 h × 30 % × $60 = **$7,200 / month** saved against a platform cost in the tens of dollars (1.6).
Be explicit that humans still approve every step — the saving is investigation and documentation effort, not removal of review.

**Measured by the product itself:** the Command centre and Reports pages compute *time from report to first
mission*, *time to recorded recovery*, *resolved with agents* and *measured resolutions* from the workspace's
own records, so a pilot can replace the assumptions above with real numbers.

### 1.6 Cost (estimates — check current prices before quoting)
| Item | Cost shape |
|---|---|
| Azure Container Apps (1 replica, always on) | ≈ $70 / month (can scale to zero) |
| Azure AI Search | **Free tier** ($0) |
| Azure Key Vault | cents per month |
| Azure Container Registry, Azure Files, Log Analytics / App Insights | a few dollars at demo volume |
| AI model (`gpt-4.1-mini` via Foundry) | pay per token; a **daily call budget** (default 120 agent runs) caps spend |

The whole demonstration ran inside a ~$250 team credit pool.

### 1.7 Path from proof-of-concept to product
Pilot with one team → connect their log/monitoring source → enable pull requests on one repository →
measure time-to-diagnosis → add an isolated test runner (section 9) → roll out per team.

📷 **FIGURE 3 — "Before vs after" workflow diagram** (left: manual steps across 5 tools; right: BEHAVE's 6 steps). Caption: "Where the time goes."

---

## 2. Solution Presentation & Demo (20 %)

### 2.1 Recommended demo video (5–6 minutes) — storyboard
| Time | Scene | What to show | Capture |
|---|---|---|---|
| 0:00–0:30 | The problem | A real crash log and a repository | Voice-over + log file |
| 0:30–1:15 | Intake | New incident → choose **Project ZIP** (or GitHub picker) → upload log | 📷 FIGURE 4: the four-choice intake form |
| 1:15–1:45 | Error intelligence | Error tracking page: grouped errors, the line highlighted in the source | 📷 FIGURE 5: error detail with highlighted source line |
| 1:45–2:30 | The team forms | Start mission → Orchestrator proposes only needed agents, with reasons for those skipped → approve | 📷 FIGURE 6: team gate with "left out on purpose" |
| 2:30–3:15 | Investigation | Agents' findings and **tool-call trail** (which file each read) → root-cause gate | 📷 FIGURE 7: root-cause gate with evidence |
| 3:15–4:00 | The fix | Diff at the fix gate; switch role; show the **separation-of-duties** block, then approve as the second person | 📷 FIGURE 8: coloured diff + "different person must approve" |
| 4:00–4:45 | Delivery | Pull request on GitHub (or sandbox 16 % → 0 % measured) and the **Tool Gateway log** | 📷 FIGURE 9: the pull request; FIGURE 10: gateway log |
| 4:45–5:30 | Memory | Approve the knowledge record → create a new incident with the same error → "resolved before in KB-…" | 📷 FIGURE 11: memory event + Azure AI Search status |
| 5:30–6:00 | Report | Incident report **preview** → PDF; the Administration page with live-checked services | 📷 FIGURE 12: PDF preview; FIGURE 13: Administration integrations |

### 2.2 The five evidence tests (give each a half page + screenshots)
1. **Real project, real log (Node.js).** Upload crash log + project ZIP → the unhandled `CastError` is grouped (2 occurrences), linked to `app.js` line 49 (`Post.findById(req.params.id)`); the Remediation agent returns a verified diff that adds an ID check to **all four** routes with the same defect.
2. **Trap ticket.** A ticket describing login failures for a blog that has no login code. First run exposed a weakness (the fix agent invented a cause). We added hard rules in code; the re-run concluded three times "the cause is not in this service", proposed **no fix**, and escalated to a human. *(Judges value seeing the failure and the fix.)*
3. **Pull request.** On a private copy of a Django app: after a second person approved, the Tool Gateway opened a pull request on a new branch with the cause, fix, acceptance criteria and approvers in its description; `main` untouched; nothing merged.
4. **Measured resolution.** Payment API sandbox: 50 concurrent requests → 16 % failed (p95 2.4 s); approved pool change applied through the Tool Gateway (logged once, approved by a second person); re-measured → **0 failures**; status **Resolved (MEASURED)**.
5. **Organizational memory.** The mission wrote a resolution record; a different person approved it; it was indexed in **Azure AI Search**; a *new* incident with the same error fingerprint was told "this error was resolved before in KB-…" and the Knowledge agent retrieved it from Azure AI Search.

📷 **FIGURE 14 — Test results table** (the five tests: input, expected, actual, pass). Include dates and incident IDs.

### 2.3 Honest demo notes
- The cloud site is a **real workspace with no demonstration data**: create the incident live (upload or pick a repo).
- AI answers vary between runs; the human gates and the checked diff are the protection (shown in Test 2).

---

## 3. Innovation & Originality (25 %)

What is new — and **how to see it in the product**:

| # | Innovation | Why it matters | Where to see it |
|---|---|---|---|
| 1 | **Dynamic team formation.** The Orchestrator explains which of 14 agents it *needs* and why each other agent is left out; later iterations add what was missed. | Cheaper, clearer than "run every agent"; auditable reasoning | Team gate, "Left out on purpose" |
| 2 | **Fixes as checked edits, not advice.** The agent returns exact `{path, find, replace}` edits; the system verifies each against the real file (must match once), builds the diff, and re-applies them to the latest code at delivery. | Removes hallucinated fixes; reviewable like any code change | Fix gate diff; PR |
| 3 | **A governed Tool Gateway that does not trust its caller.** It re-reads the *persisted* approval, checks the approver ≠ the mission starter, and that the change to run is **byte-for-byte what was approved** (SHA-256 hash); each approved action runs once. | AI reasoning is separated from execution — the central safety idea | Changes → gateway log; denials recorded |
| 4 | **Honesty enforced in code.** Root-cause confidence < 0.6 can never become a solution; "Resolved" is only used for fixes this system applied and measured; otherwise "Solution ready — handed to the owning team"; no-AI mode says "not performed" instead of inventing findings. | Prevents the most dangerous AI failure: confident, wrong, unverified | Trap-ticket run |
| 5 | **Organizational memory that is governed.** Resolutions are written automatically, approved by someone other than the starter, searched with Azure AI Search (boosted for the affected service) and matched by **error fingerprint**. | Each incident makes the next one cheaper | Knowledge page; memory events |
| 6 | **Project-agnostic by configuration.** Any language, any GitHub repo, uploaded file or ZIP — no client-side change. | Real clients cannot adopt a fixed architecture | Intake form, GitHub picker |
| 7 | **Error intelligence tied to code.** Stable fingerprints group repeats; stack frames link to the exact source line only when the match is unambiguous. | Turns raw logs into a trackable issue with a location | Error tracking page |
| 8 | **Least privilege per agent.** Each agent only has the tools its role needs; a call outside the list is refused. | Limits what a manipulated agent can do | Tool-call trail |
| 9 | **A real workspace with no demo records**, where unmeasured values are shown as "—". | Trustworthy numbers | Every page |

📷 **FIGURE 15 — "What makes this different" comparison table** (columns: typical AI chatbot, typical AIOps alerting, BEHAVE; rows: investigates real evidence, exact fix, human approval, governed execution, measured outcome, remembers). Keep claims to what the product does.

---

## 4. Technical Solution & Architecture (30 %)

### 4.1 End-to-end flow
`Incident → Orchestrator → Dynamic Agent Assembly → Evidence Collection → Multi-Agent Investigation → Root cause (human gate) → Remediation as exact edits → Fix approval (second person) → Tool Gateway → Controlled execution (pull request / sandbox) → Validation → Report → Organizational memory`

### 4.2 Logical architecture

📷 **FIGURE 16 — Architecture diagram (the most important figure).** Draw these layers, left to right:

```
Browser (React SPA)
   │ HTTPS
Microsoft Entra ID (Easy Auth in front of the whole site; /health excluded)
   │
Azure Container Apps — ONE container image
   ├─ FastAPI REST API (/api/v1) + serves the built SPA
   ├─ Mission engine (async runner, human gates, iterations)
   │     └─ Brain chain: Azure AI Foundry agents → Azure OpenAI → labelled no-AI path
   │            └─ Read-only Investigation Tools (13)
   │                   └─ Connectors: GitHub (read-only) · uploaded ZIP/file · local
   ├─ Tool Gateway ──► Payment API sandbox (isolated child process)  |  GitHub pull request
   ├─ Knowledge search ──► Azure AI Search (Entra token, no key)
   ├─ Platform status ──► Key Vault (secret names), Search, Foundry
   └─ SQLite database on Azure Files (/mnt/data)
Azure AI Foundry — 14 agents, gpt-4.1-mini        (managed identity)
Application Insights + Log Analytics               (OpenTelemetry spans, container logs)
GitHub Actions ── OIDC ──► Azure (test, build, deploy)
```
Use three colours: *user-facing*, *AI/agents*, *governance (gateway, approvals, audit)*.

### 4.3 Technology stack (use as a table)
| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript 7, Vite 8, Tailwind CSS 4, React Router 7, TanStack Query 5 & Table 8, XYFlow 12, Recharts 3, Radix UI, Lucide |
| Backend | Python 3.13, FastAPI, Pydantic 2 (strict), SQLAlchemy 2 (SQLite; PostgreSQL supported), httpx, reportlab, PyJWT, OpenTelemetry |
| AI | Azure AI Foundry Agent Service (14 prompt agents with function tools), Azure OpenAI `gpt-4.1-mini` (fallback), `azure-ai-projects`, `azure-identity` |
| Knowledge | Azure AI Search (Free tier), BM25 full-text with a service-boost scoring profile |
| Cloud | Azure Container Apps, Container Registry, Azure Files, Key Vault, Application Insights, Log Analytics, Entra ID, managed identity |
| CI/CD | GitHub Actions with OIDC (no stored cloud passwords), environment restricted to `main` |
| Tests | pytest (~180, fully offline), Playwright (13 browser tests) |

### 4.4 The agent system
📷 **FIGURE 17 — The 14 agents in four squads** (Investigate: Intake, Logs, Observability, Repository · Diagnose: Knowledge, Root cause · Remediate & validate: Remediation, Testing, Security, Validation · Govern & release: Risk, Release, Summary; the Orchestrator above them). Show which tools each may use.

- **Orchestrator** — plans the team (always including root-cause, remediation and a checker so one iteration can finish) and reviews the outcome against five checks (correctness, completeness, consistency, security/risk, human approvals).
- **Execution** — each agent runs on Azure AI Foundry; the app executes the agent's tool calls (up to 6 rounds, ≤ 10 calls), returns results, and validates the final JSON against a schema (one automatic retry on a malformed answer).
- **Fallbacks are labelled** — every finding shows its source ("AI-GENERATED / Foundry agent behave-root-cause vN", or "SIMULATED fallback: reason"). Without an AI model a real incident receives no invented findings.
- **Three iterations maximum**, with learnings carried forward.

### 4.5 Human gates and separation of duties
| Gate | Who | Rule |
|---|---|---|
| Team | Mission starter or any permitted role | Can add/remove specialists |
| Root cause | Permitted role | If confidence < 0.6 the gate warns and recommends **Reject** |
| Fix | `approval:decide`, **not the mission starter** | Shows the exact diff and what will happen on approval |
| Outcome | Permitted role | Resolve / **hand over** / iterate / escalate |

📷 **FIGURE 18 — State diagram of a mission:** Analysing → Awaiting team approval → Working → Awaiting decision (root cause) → Working → Awaiting decision (fix) → Awaiting resolution review → Resolved | Solution ready | Escalated | Cancelled (and Paused after a restart).

### 4.6 Evidence & read-only tools
13 tools: `get_ticket, list_evidence, read_evidence, search_logs, list_log_files, read_log, get_service_status, list_changes (with commits), list_repo_files, read_repo_file, search_repo, get_error_groups, search_knowledge`. Results are size-capped, secrets redacted, confined to the incident's own data, and every call is recorded and shown in the UI and PDF.

### 4.7 Fix delivery
- Edits are checked against the real files (complete lines, exactly one match, ≤ 8 edits, ≤ 5 files); problems are fed back to the agent once.
- Pull requests: new branch `behave/<incident>-<mission>`, never the base branch, never merged, never `.github/`, hidden files or `.env`; a half-made branch is removed on failure.
- Opt-in per repository (`pull_requests: true`) plus a token supplied only through the environment.

### 4.8 Data model
📷 **FIGURE 19 — Data model diagram:** `workspace` (policy, agent registry, AI usage) · `entities(collection, id, body)` for incidents, evidence, errors, logs, hypotheses, changes, approvals, tests, security, knowledge, deployments, missions, gateway · `audit_records` · `auth_sessions` (hashed tokens). Mention transactional `mutate()` under a row lock.

### 4.9 API design
Versioned REST under `/api/v1`, strict Pydantic schemas (unknown fields rejected), OpenAPI at `/api/docs`, idempotency keys on state-changing incident actions, CSRF token on writes, consistent error messages that never expose internals.

📷 **FIGURE 20 — Screenshot of the OpenAPI page** (shows the endpoint list: incidents, missions, gateway, GitHub lookups, knowledge, sandbox, reports).

---

## 5. Security

📷 **FIGURE 21 — Security layers diagram** (concentric: Entra sign-in → session/CSRF/rate limit → role permissions & separation of duties → input validation & redaction → least-privilege tools → Tool Gateway → audit).

| Area | What is implemented |
|---|---|
| **Identity & access** | Entra ID Easy Auth in front of every page and API (only `/health` is open); the app reaches Azure with a **user-assigned managed identity** — no keys for Foundry, Search, Key Vault or the registry |
| **Secrets** | Sign-in secret and tracing connection string live in **Key Vault** and are referenced by the container app via its identity; GitHub token only via environment; CI uses **OIDC** (no stored cloud password); `.env` and local project lists are git-ignored; commits are scanned for secrets before pushing |
| **Roles & approvals** | 8 roles with scoped permissions; the **fix approver must differ from the mission starter**, enforced in the API *and again* in the Tool Gateway; knowledge approval has the same rule |
| **Governed execution** | Allow-listed gateway actions, hash of the approved change, once per approval, target rules, every request (allowed or denied) logged |
| **Least privilege** | Per-agent read-tool lists; agents cannot write, run or deploy |
| **Input safety** | Filename and MIME allow-lists, size limits; ZIPs inspected **in memory and never unpacked**; refused: absolute paths, `..`, links, encrypted entries, zip bombs; only source/config/log files kept; uploaded code is **never executed** |
| **Prompt-injection posture** | Ticket, evidence, code and logs are labelled untrusted data in every agent's instructions; agents have no write tools; the real defences are the read-only tools, the gateway and the human gates |
| **Data protection** | Secrets redacted before storage, before AI calls, in tool results and in reports; data classification gates what may reach the AI; repositories typed in by users are read **without** the server's token (public only, never PRs) |
| **Web security** | HttpOnly + Secure cookies, hashed session tokens, CSRF header, per-client rate limiting, restricted CORS, demo-mode host guard, path-safe static file serving |
| **Container & pipeline** | Non-root user (uid 10001), health check; deploy only from `main` through a protected GitHub environment |
| **Audit** | Append-only audit of every decision, approval, tool call, gateway decision and status change |

**Known security limits (state these):** in the deployed demo, people choose a *role* from a menu after
Entra sign-in — separation of duties is enforced between roles/personas, not yet between individual Entra
identities mapped to app roles; the workspace is single-tenant (no per-tenant isolation); security scanning
is built-in static rules, not a dedicated SAST/dependency-vulnerability scanner; prompt-injection is
mitigated by design, not eliminated.

---

## 6. Reliability

📷 **FIGURE 22 — Failure-handling table or diagram** (what happens when: AI is slow/down, agent returns bad JSON, Search is down, GitHub is rate-limited, server restarts mid-mission, approved file changed).

| Failure | Behaviour |
|---|---|
| Foundry agent unavailable | Falls back to the model, then to a **labelled** no-AI path; a real incident never receives invented findings |
| Malformed AI answer | Validated against a schema; one automatic retry; then labelled fallback |
| Agent runs out of tool rounds | Final-answer nudge |
| Azure AI Search unavailable | Local keyword search; the answer states which retrieval produced it |
| GitHub unavailable / rate-limited | Clear message; snapshots cached 10 min (failures cached too, so a broken link is not hammered); lookups cached 90 s |
| Server restarts mid-mission | Running work is marked **Paused** and can be resumed; sandbox operations with uncertain outcome require manual review |
| Approved change no longer applies (file moved) | Nothing is written; the failure is reported |
| Duplicate submissions | Idempotency keys on incident actions; the gateway runs an approved action once |
| Spend runaway | Daily agent-run budget with cache; usage shown in the UI |
| Data loss | Transactional store; backups before any reset, written next to the database on Azure Files |
| Bad deploy | Health check gates the pipeline; previous revision kept by Container Apps |
| Long AI/tool calls | Run outside the database lock so the site stays responsive |

Reliability limits: one replica (a restart interrupts the in-process mission runner briefly; rollouts show a few seconds of overlap); SQLite on a network share is suited to a pilot, not high write volume (PostgreSQL is supported in code for production).

---

## 7. Scalability & Performance

| Dimension | Today | Path to scale |
|---|---|---|
| Web/API | One container replica, stateless HTTP | Scale replicas once missions move to a queue (see below) |
| Mission execution | In-process async runner, parallel agents per step (up to 4 at once) | Move to a work queue (Azure Service Bus / Storage Queue) with workers |
| Database | SQLite on Azure Files | PostgreSQL (already supported; Azure Database for PostgreSQL) |
| AI throughput | Parallel agent calls per step; daily budget | Higher Foundry quota / deployment capacity; batch low-priority work |
| Knowledge | Azure AI Search Free tier (50 MB, 3 indexes) | Basic/Standard tiers, replicas and partitions |
| GitHub reads | Tarball snapshot per repo, cached | GitHub App with higher rate limits |
| Evidence/log volume | Per-file caps, up to 1,000 log lines parsed per upload, 20,000 stored | Ingest through a connector (Log Analytics / Splunk) instead of uploads |

Performance observations from real runs *[replace with your own timings]*: a full agent mission on a small project completed in roughly a minute of agent time plus human gates; the sandbox measurement ran 50 concurrent requests in under 3 s. Application Insights shows the per-agent and per-tool spans for exact timings.

📷 **FIGURE 23 — Application Insights screenshot** (Transaction search or Logs query of `execute_tool …` / `invoke_agent …` spans). Caption: "Every agent run and tool call is traced."

---

## 8. Quality, Operations & Observability

### 8.1 Testing
- **~180 backend tests, fully offline** (GitHub, Azure and AI are faked): domain and redaction; missions and gates; separation of duties; the Foundry tool loop; investigation tools and confinement; connectors; ZIP safety; error parsing; fix delivery and pull-request flow with refusals; **Tool Gateway (every refusal case)**; the real workspace; the learning loop; Azure AI Search with a fake service.
- **13 browser tests** (Playwright): pages, filters, the full mission with every gate, layouts with any number of squads, mobile, API failure.
- **Live runs** against real Azure and GitHub for the five evidence tests.

📷 **FIGURE 24 — Test run screenshot** (pytest summary and the Playwright list).

### 8.2 Deployment
Multi-stage container build; one idempotent script for the Azure resources; a GitHub Actions pipeline that tests on every push/PR and, on `main` only, builds in Azure Container Registry, updates the container app and checks health. Roll-out verified by the pipeline.

📷 **FIGURE 25 — Deployment pipeline diagram** (push → test → build image → roll out revision → health check) and a screenshot of a green pipeline run.

### 8.3 Observability
Audit trail (UI), Tool Gateway log (UI), Application Insights spans with `gen_ai.*` attributes (tokens, agent, tool), container logs in Log Analytics, and **live-checked service statuses** on the Administration page (Foundry, GitHub, Azure AI Search with record count, Key Vault with secret *names*, tracing, gateway).

📷 **FIGURE 13 (again)** — Administration → Integrations.

### 8.4 Maintainability
Typed API and frontend (strict TypeScript), small modules with one job (connectors, gateway, error intelligence, fix delivery, knowledge search), configuration through environment variables, documented in a README and a master build prompt.

---

## 9. Honest limitations and roadmap (judges value this)

| Not built yet | Why it matters | Next step |
|---|---|---|
| **Isolated test runner** — uploaded code is never executed, so no test/build result is claimed for it | Real "tests passed" evidence | Azure Container Apps jobs or the repository's own CI result |
| **Live monitoring/log connectors** (Log Analytics, Splunk, Datadog) | Today logs come from uploads/paste | Connector interface already exists |
| **ITSM connectors** (ServiceNow/Jira) | Intake is the app form or JSON/CSV import | Connector per system |
| **Entra app roles and tenant isolation** | Per-person role enforcement; multi-tenant use | Map Entra groups to roles |
| **Horizontal scale** | One replica, SQLite | Queue + PostgreSQL |
| **Pull-request pipeline result** and measured recovery after merge | Close the loop for external projects | Read CI status; connect metrics |
| **Microsoft Agent Framework** | The submission text mentioned it; orchestration is our own engine on **Azure AI Foundry Agent Service** | *Correct the submission wording to "custom Orchestrator on Azure AI Foundry Agent Service"* |
| **Adding new files (e.g. tests) in a pull request** | Fixes can only edit existing files today | Extend the edit format |

---

## 10. Verification checklist for judges (put this on the last page)

| # | Claim | How to verify | Evidence |
|---|---|---|---|
| 1 | Real workspace, no demo data | Open the site → Administration → every page shows only records you create | FIGURE 13 |
| 2 | Agents investigate real evidence | Create an incident from a log + ZIP or a GitHub repo → start a mission → open the tool-call trail | FIGURES 5–7 |
| 3 | Exact, checked fix | Fix gate shows the diff and "Checked against the current files" | FIGURE 8 |
| 4 | Separation of duties | Approve the fix as the starter → blocked; switch role → allowed | FIGURE 8 |
| 5 | Governed execution | Changes → Tool Gateway log shows each request, approver and result (and denials) | FIGURE 10 |
| 6 | No invented fixes | Raise a ticket about a feature the code lacks → "root cause not established" | Test 2 |
| 7 | Measured outcome | Payment API sandbox mission → 16 % → 0 % errors, status Resolved (MEASURED) | Test 4 |
| 8 | Organizational memory | Approve the knowledge record → new incident with the same error shows the memory event; Administration shows the Search index count | FIGURE 11 |
| 9 | Live service status | Administration → each service checked live | FIGURE 13 |
| 10 | Tracing | Application Insights → spans for agents, tools and gateway | FIGURE 23 |
| 11 | Quality | Test summaries; green pipeline | FIGURES 24–25 |

---

## Appendix A — Figures to prepare (checklist)

| Fig | What | Type |
|---|---|---|
| 1 | One-page overview of the end-to-end flow | Diagram |
| 2 | War Room with a finished mission | Screenshot |
| 3 | Before vs after workflow | Diagram |
| 4 | Intake form with four input choices | Screenshot |
| 5 | Error tracking detail with highlighted source line | Screenshot |
| 6 | Team gate with reasons and "left out on purpose" | Screenshot |
| 7 | Root-cause gate with evidence and confidence | Screenshot |
| 8 | Fix gate: coloured diff + separation-of-duties message | Screenshot |
| 9 | The real pull request on GitHub | Screenshot |
| 10 | Tool Gateway log (allowed, denied) | Screenshot |
| 11 | Memory event + knowledge record + Search status | Screenshot |
| 12 | Incident report PDF preview | Screenshot |
| 13 | Administration → Integrations (live statuses) | Screenshot |
| 14 | Five evidence tests table | Table |
| 15 | Comparison table (chatbot / AIOps / BEHAVE) | Table |
| 16 | Architecture diagram | Diagram |
| 17 | The 14 agents in four squads | Diagram |
| 18 | Mission state diagram | Diagram |
| 19 | Data model | Diagram |
| 20 | OpenAPI page | Screenshot |
| 21 | Security layers | Diagram |
| 22 | Failure-handling table | Table |
| 23 | Application Insights spans | Screenshot |
| 24 | Test runs (pytest, Playwright) | Screenshot |
| 25 | Deployment pipeline + green run | Diagram + screenshot |

## Appendix B — Suggested report layout (≈ 15–18 pages)
1. Cover + one-page overview (Fig 1) · 2. Executive summary · 3. Criteria map (section 0) · 4. Business value (section 1) ·
5. Demo & evidence (section 2) · 6. Innovation (section 3) · 7. Architecture (section 4) · 8. Security (section 5) ·
9. Reliability, scalability (6–7) · 10. Quality & operations (8) · 11. Limitations & roadmap (9) · 12. Verification checklist (10) · 13. Appendices.

## Appendix C — Links to include *[fill in]*
Live site · demo video · source repository · sample pull request · sample incident report PDF · master build prompt (`docs/MASTER_PROMPT.md`).
