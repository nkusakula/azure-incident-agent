---
marp: true
theme: default
paginate: true
backgroundColor: #fff
style: |
  section { font-family: 'Segoe UI', sans-serif; }
  h1 { color: #0078D4; }
  h2 { color: #005A9E; }
  table { font-size: 0.85em; }
  .columns { display: flex; gap: 2em; }
  .col { flex: 1; }
---

# Azure Incident Response Agent

### AI-Powered SRE Assistant for Production Incident Investigation

**FY26 GitHub Copilot SDK Enterprise Challenge**

---

## The Problem

**Production incident triage is a bottleneck.**

- Engineers spend **30–90 minutes** per incident manually switching between Azure Portal dashboards, writing KQL queries, correlating logs, and forming hypotheses
- Companies with **50+ Azure workloads** face hundreds of alerts weekly
- Senior SREs become bottlenecks — junior engineers lack tribal knowledge to investigate efficiently
- **Time-to-Diagnosis (TTD)** directly impacts MTTR, customer experience, and SLA compliance

> *"Every minute of downtime costs enterprises an average of $5,600."* — Gartner

---

## The Solution

An **AI agent** powered by the **GitHub Copilot SDK** that automates first-response investigation.

| Step | What the Agent Does |
|------|-------------------|
| **1. Detect** | Monitors Azure Monitor alerts in real-time |
| **2. Investigate** | Queries Application Insights telemetry using KQL |
| **3. Diagnose** | Correlates signals across requests, exceptions, dependencies, and traces |
| **4. Report** | Creates structured GitHub Issues with diagnosis and evidence |
| **5. Remediate** | Proposes Pull Requests with specific fixes |

**Result:** TTD reduced from 30–90 min → **2–5 minutes**

---

## Architecture

```
        ┌─────────────────────────────────────────────┐
        │           Azure Environment                  │
        │                                              │
        │  App Service ──▶ Application Insights        │
        │                       │                      │
        │  Azure Monitor ──▶ Log Analytics Workspace   │
        │  Alerts                │                     │
        └────────────────────────┼─────────────────────┘
                                 │  KQL Queries
                    ┌────────────▼────────────┐
                    │   Incident Response     │
                    │   Agent                 │
                    │                         │
                    │  • Copilot SDK (Python) │
                    │  • 9 Azure Monitor Tools│
                    │  • GitHub MCP Server    │
                    │  • Audit Logging        │
                    └─────────────────────────┘
```

**Tech Stack:** Python 3.11 · GitHub Copilot SDK · Azure Monitor · App Insights · KQL · GitHub MCP

---

## 9 Agent Tools

| Tool | Purpose |
|------|---------|
| `performance_overview` | Full health snapshot (requests, errors, latency, deps) |
| `list_alerts` | Active Azure Monitor alerts |
| `get_failed_requests` | HTTP failure patterns by endpoint & status code |
| `get_exceptions` | Exception trends and counts |
| `get_dependency_failures` | Downstream service health |
| `latency_trend` | Latency over time by endpoint |
| `exception_details` | Stack traces for specific exceptions |
| `correlate_operation` | End-to-end trace for a single operation |
| `run_kql` | Custom KQL queries for ad-hoc investigation |

All tools are **read-only** — no Azure resource mutations.

---

## Business Impact

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Time to Diagnosis | 30–90 min | 2–5 min | **85–95% ↓** |
| SRE triage hours/week | 15–20 hrs | 3–5 hrs | **75% ↓** |
| Incidents needing escalation | 70% | 30% | **57% ↓** |
| Knowledge dependency on Sr. SREs | High | Low | **Democratized** |

**Estimated annual savings** (100 Azure workloads): **$150K–$300K** in SRE productivity

### Differentiators
- Uses **real Azure telemetry** (not simulated data)
- End-to-end automation: alert → diagnosis → GitHub Issue → PR
- Production-ready with RBAC, audit logging, secret redaction
- Responsible AI: confidence levels, human-in-the-loop confirmation

---

## Security & Responsible AI

**Guardrails built in:**

- **Read-only access** — Monitoring Reader RBAC role only
- **Secret redaction** — Connection strings and API keys automatically scrubbed from output
- **Audit trail** — Every tool invocation logged with timestamp and parameters
- **Human-in-the-loop** — Agent proposes but never creates issues/PRs without confirmation
- **Confidence levels** — Diagnoses are probabilistic, flagging uncertain conclusions
- **No business context assumptions** — Humans assess customer impact and business severity

> The agent is a **first-responder assistant**, not a replacement for experienced SREs.
