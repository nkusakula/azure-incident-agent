# Azure Incident Response Agent

> An AI-powered SRE assistant that investigates Azure production incidents using the GitHub Copilot SDK, Azure Monitor, and Application Insights.

Built for the **FY26 GitHub Copilot SDK Enterprise Challenge**.

---

## Problem

When production incidents strike, engineers spend **30-90 minutes** manually triaging: switching between Azure Portal dashboards, writing KQL queries, correlating logs, and forming hypotheses. This time-to-diagnosis (TTD) directly impacts **Mean Time to Resolution (MTTR)**, customer experience, and SLA compliance.

**Enterprise pain:** Companies with 50+ Azure workloads face hundreds of alerts weekly. Senior SREs become bottlenecks, while junior engineers lack the tribal knowledge to investigate efficiently.

## Solution

An **AI agent** powered by the GitHub Copilot SDK that automates the first-response investigation:

1. **Detects** — Monitors Azure Monitor alerts in real-time
2. **Investigates** — Queries Application Insights telemetry (requests, exceptions, dependencies) using KQL
3. **Diagnoses** — Correlates signals across multiple telemetry tables to identify probable root cause
4. **Reports** — Creates structured GitHub Issues with diagnosis, evidence, and KQL queries
5. **Remediates** — Proposes Pull Requests with specific fixes (config changes, code patches)

**Result:** Reduces TTD from 30-90 minutes to **2-5 minutes**, enabling faster MTTR and freeing SRE capacity.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Azure Environment                         │
│                                                              │
│  ┌─────────────┐    ┌──────────────────┐                     │
│  │  App Service │───▶│ Application      │                    │
│  │  (Sample App)│    │ Insights         │                    │
│  └─────────────┘    └────────┬─────────┘                     │
│                              │                               │
│  ┌─────────────┐    ┌────────▼─────────┐                     │
│  │   Azure      │───▶│ Log Analytics    │                    │
│  │   Monitor    │    │ Workspace        │                    │
│  │   Alerts     │    └────────┬─────────┘                    │
│  └─────────────┘             │                               │
│                              │   KQL Queries                 │
└──────────────────────────────┼───────────────────────────────┘
                               │
                    ┌──────────▼──────────┐
                    │  Incident Response  │
                    │  Agent              │
                    │                     │
                    │  ┌───────────────┐  │
                    │  │ Copilot SDK   │  │
                    │  │ (Python)      │  │
                    │  └───────┬───────┘  │
                    │          │          │
                    │  ┌───────▼───────┐  │
                    │  │ Custom Tools  │  │
                    │  │ • KQL queries │  │
                    │  │ • Alerts API  │  │
                    │  │ • Metrics API │  │
                    │  │ • Correlator  │  │
                    │  └───────────────┘  │
                    │                     │
                    │  ┌───────────────┐  │
                    │  │ GitHub MCP    │  │
                    │  │ • Issues      │  │
                    │  │ • Pull Reqs   │  │
                    │  └───────────────┘  │
                    │                     │
                    └─────────────────────┘
                    Hosted on Azure Container Apps
```

---

## Prerequisites

- **Python 3.11+**
- **GitHub Copilot CLI** installed and authenticated (`copilot auth login`)
- **Azure CLI** authenticated (`az login`)
- **Azure Subscription** with the following services deployed (see [Infrastructure Setup](#infrastructure-setup))

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/azure-incident-agent.git
cd azure-incident-agent

# Install agent dependencies
pip install -r src/agent/requirements.txt
```

### 2. Infrastructure Setup

Deploy the Azure infrastructure (Log Analytics + App Insights + Sample App):

```bash
# Create resource group
az group create --name incident-agent-rg --location eastus

# Deploy infrastructure
az deployment group create \
  --resource-group incident-agent-rg \
  --template-file infra/main.bicep \
  --parameters environment=dev

# Note the outputs — you'll need workspace ID and connection string
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your Azure resource IDs from the deployment outputs
```

### 4. Deploy the sample app & generate telemetry

```bash
# Deploy sample app to App Service
cd src/sample_app
az webapp up --name <your-app-name> --resource-group incident-agent-rg --runtime "PYTHON:3.11"

# Generate traffic (run for ~5 minutes to build up telemetry)
pip install aiohttp
python generate_traffic.py --url https://<your-app-name>.azurewebsites.net --duration 300
```

### 5. Run the agent

```bash
cd src/agent
python main.py
```

Then interact:
```
🔍 You: What's the current health of the application?

🤖 Agent: Let me check the performance overview and active alerts...
   ⚙️  Running tool: tool_performance_overview... ✅
   ⚙️  Running tool: tool_list_alerts... ✅

## Investigation Report

**Status:** ⚠️ High

**Summary:** Application experiencing elevated 5xx error rate (23%) and
dependency failures to payment-api service.

**Timeline:**
- 14:30 UTC — Error rate began increasing
- 14:35 UTC — Azure Monitor alert fired: HTTP 5xx > 5%
...
```

---

## Project Structure

```
azure-incident-agent/
├── AGENTS.md                    # Agent custom instructions
├── mcp.json                     # MCP server configuration
├── Dockerfile                   # Container image for deployment
├── .env.example                 # Environment variable template
├── .github/
│   └── workflows/
│       └── ci-cd.yml            # GitHub Actions CI/CD pipeline
├── infra/
│   ├── main.bicep               # Azure infrastructure (IaC)
│   └── main.bicepparam          # Bicep parameters
├── src/
│   ├── agent/
│   │   ├── main.py              # Agent entry point & session management
│   │   ├── tools.py             # Azure Monitor tool implementations
│   │   ├── config.py            # Configuration management
│   │   └── requirements.txt     # Python dependencies
│   └── sample_app/
│       ├── app.py               # "Break Me" Flask app
│       ├── generate_traffic.py  # Traffic generator script
│       └── requirements.txt     # Sample app dependencies
├── docs/
│   └── README.md                # This file (duplicated)
└── presentations/
    └── (deck goes here)
```

---

## Agent Tools

| Tool | Description | Azure API |
|---|---|---|
| `tool_list_alerts` | List active Azure Monitor alerts | Azure Monitor Management |
| `tool_run_kql` | Execute custom KQL queries | Log Analytics Query API |
| `tool_get_exceptions` | Get exception trends | App Insights (KQL) |
| `tool_get_failed_requests` | Get HTTP failure patterns | App Insights (KQL) |
| `tool_get_dependency_failures` | Check downstream service health | App Insights (KQL) |
| `tool_performance_overview` | Full performance snapshot | App Insights (KQL) |
| `tool_exception_details` | Get stack traces for exceptions | App Insights (KQL) |
| `tool_latency_trend` | Latency over time by endpoint | App Insights (KQL) |
| `tool_correlate` | End-to-end operation trace | App Insights (KQL) |

---

## Security & Governance

- **Read-only by default** — Agent only reads Azure telemetry. No Azure resource mutations.
- **RBAC scoped** — Uses `Monitoring Reader` role. No write access to Azure resources.
- **Audit trail** — Every tool invocation is logged with timestamp, parameters, and outcome.
- **Secret redaction** — Connection strings, API keys, and tokens are automatically redacted from agent output.
- **Human-in-the-loop** — Agent proposes GitHub issues/PRs but requires confirmation before creation.
- **Managed Identity** — Uses Azure Managed Identity when deployed on Container Apps (no secrets in code).

---

## Responsible AI Notes

- The agent's diagnoses are **probabilistic** — always include a confidence level.
- Complex, multi-factor incidents may require human SRE judgment beyond what the agent provides.
- The agent does not have access to business context (customer impact, revenue implications) — humans should assess business severity.
- KQL queries are generated/executed as-is. Review queries before acting on results in production environments.
- The agent is designed as a **first-responder assistant**, not a replacement for experienced SREs.

---

## Deployment

### Container Apps (recommended)

```bash
# Build and push image
docker build -t ghcr.io/YOUR_USERNAME/incident-agent:latest .
docker push ghcr.io/YOUR_USERNAME/incident-agent:latest

# Deploy via CI/CD (push to main triggers the pipeline)
git push origin main
```

### Local development

```bash
cd src/agent
pip install -r requirements.txt
python main.py
```

---

## Business Value Proposition

| Metric | Before | After |
|---|---|---|
| Time to Diagnosis | 30-90 min | 2-5 min |
| SRE hours on triage/week | 15-20 hrs | 3-5 hrs |
| Incidents requiring escalation | 70% | 30% |
| Knowledge dependency on Sr. SREs | High | Low |

**Estimated annual savings** for a team with 100 Azure workloads: **$150K-300K** in SRE productivity + faster SLA compliance.

---

## License

MIT
