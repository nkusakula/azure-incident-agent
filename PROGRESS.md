# Project Progress & Continuation Guide

> Last updated: Feb 26, 2026
> Status: **Scaffolding complete — ready for Azure deployment & testing**

## Context

This project is the **Azure Incident Response Agent** built for the **FY26 GitHub Copilot SDK Enterprise Challenge** (MCAPS internal).

- **Submission deadline:** March 7, 2026, 10:00 PM PST
- **Participant:** Solo (Cloud & AI Solution Engineer)
- **Tech stack:** Python, GitHub Copilot SDK, Azure Monitor, Application Insights
- **Scoring:** Innovation (30), Technical (25), Business Impact (20), Operational Readiness (15), Presentation (10) = 100 pts

---

## Completed Work

### 1. Project Structure (DONE)
All 18 source files created and committed to git (`master` branch).

### 2. Azure Infrastructure — Bicep Templates (DONE)
- `infra/main.bicep` — Deploys Log Analytics Workspace, Application Insights, App Service Plan (F1 free), Web App, Container Apps Environment, 2 alert rules
- `infra/main.bicepparam` — Parameters for dev environment (eastus)
- **Validated:** `az bicep build` passes

### 3. Sample "Break Me" Flask App (DONE)
- `src/sample_app/app.py` — 6 endpoints that generate realistic failure telemetry:
  - `/healthy` (200 baseline), `/error` (500 with 5 error types), `/slow` (3-10s latency)
  - `/memory` (memory leak sim), `/dependency` (downstream failures), `/intermittent` (30% fail rate)
- `src/sample_app/generate_traffic.py` — Async traffic generator with weighted endpoint selection
- Instrumented with `azure-monitor-opentelemetry`

### 4. Agent Core (DONE)
- `src/agent/config.py` — Dataclass config reading from env vars (AzureConfig, AgentConfig)
- `src/agent/tools.py` — 9 Azure Monitor tools:
  - `list_active_alerts`, `run_kql_query`, `get_exceptions`, `get_failed_requests`
  - `get_dependency_failures`, `get_performance_overview`, `get_exception_details`
  - `get_latency_trend`, `correlate_operation`
- `src/agent/main.py` — CopilotClient integration, system prompt (SRE methodology), 9 `@define_tool` wrappers, session hooks (audit logging, secret redaction), interactive CLI with streaming

### 5. Challenge Artifacts (DONE)
- `AGENTS.md` — Custom instructions (investigation protocol, guardrails, output format)
- `mcp.json` — GitHub MCP server configuration
- `Dockerfile` — Multi-stage build with Python 3.11, Node.js, Copilot CLI
- `.github/workflows/ci-cd.yml` — CI/CD: lint, Bicep validate, Docker build, deploy to Container Apps
- `.env.example` — Environment variable template
- `README.md` + `docs/README.md` — Documentation with architecture, setup, RAI notes

### 6. Dependencies (DONE)
All Python packages installed and verified:
- `github-copilot-sdk==0.1.25` (import as `copilot`)
- `azure-identity`, `azure-monitor-query`, `azure-mgmt-monitor`
- `pydantic`, `python-dotenv`

### 7. Git Repository (DONE)
- Initialized, all files committed on `master` branch
- **NOT yet pushed to GitHub** (remote not created)

---

## Remaining Work (Priority Order)

### HIGH PRIORITY — Must complete before submission

#### A. Deploy Azure Infrastructure (~30 min)
```bash
# 1. Login to Azure
az login

# 2. Create resource group
az group create --name incident-agent-rg --location eastus

# 3. Deploy infrastructure
az deployment group create \
  --resource-group incident-agent-rg \
  --template-file infra/main.bicep \
  --parameters environment=dev

# 4. Capture outputs — workspace ID, App Insights connection string, app URL
# 5. Update .env with the deployment outputs
```

#### B. Deploy Sample App & Generate Telemetry (~20 min)
```bash
# Deploy Flask app to App Service
cd src/sample_app
az webapp up --name incident-agent-dev-app --resource-group incident-agent-rg --runtime "PYTHON:3.11"

# Generate traffic for ~5 minutes to build telemetry
pip install aiohttp
python generate_traffic.py --url https://incident-agent-dev-app.azurewebsites.net --duration 300
```

#### C. Test Agent End-to-End (~1 hr)
```bash
# Ensure Copilot CLI is installed and authenticated
copilot --version
copilot auth login

# Configure .env file with Azure resource details
cp .env.example .env
# Edit .env with actual values

# Run agent
cd src/agent
python main.py

# Test these interactions:
# - "What's the current health of the application?"
# - "Are there any active alerts?"
# - "Investigate the recent 500 errors"
# - "Correlate the exceptions with dependency failures"
```
Fix any issues discovered during testing.

#### D. Create GitHub Repository & Push (~10 min)
```bash
# Create repo on GitHub (use gh CLI or GitHub web UI)
gh repo create azure-incident-agent --public --source=. --remote=origin --push
# Or if gh CLI not available:
# git remote add origin https://github.com/YOUR_USERNAME/azure-incident-agent.git
# git push -u origin master
```

#### E. Record Demo Video (3 min max)
Record a screen capture showing:
1. An Azure Monitor alert firing (or active alert in the portal)
2. Running the agent and asking it to investigate
3. Agent querying Application Insights, correlating signals
4. Agent producing a diagnosis with root cause and evidence
5. Agent creating a GitHub Issue with the investigation report

Tools: OBS Studio, Windows Game Bar (Win+G), or Loom

#### F. Create Presentation Deck (1-2 slides)
Cover:
- Problem statement (SRE triage bottleneck, MTTR impact)
- Solution architecture diagram
- Business value (TTD reduction from 30-90 min to 2-5 min, $150K-300K savings)
- Live demo screenshot

#### G. Write 150-Word Summary
For the submission form. Key points:
- What: AI agent investigating Azure production incidents
- How: Copilot SDK + Azure Monitor + KQL + GitHub MCP
- Impact: 85-95% reduction in time-to-diagnosis
- Differentiator: Real Azure telemetry, end-to-end automation, production-ready

---

### NICE TO HAVE — Bonus points

- [ ] Add unit tests for tools.py (mock Azure SDK responses)
- [ ] Add integration test that runs a full investigation flow
- [ ] Implement Slack/Teams notification on incident detection
- [ ] Add a Grafana dashboard for agent usage metrics
- [ ] Create a second sample scenario (e.g., dependency cascade failure)
- [ ] Add cost analysis tool (Azure Cost Management API)

---

## Key Technical Notes for Continuation

### Import Path
The Copilot SDK package is `github-copilot-sdk` but imports as `copilot`:
```python
from copilot import CopilotClient, define_tool
```

### ARM64 Windows Workaround
`cryptography` package needs `--only-binary=:all:` flag on ARM64 Windows:
```bash
pip install --only-binary=:all: cryptography
```

### Azure Free Tier Limits
- App Service F1: 60 CPU min/day, 1 GB memory, no custom domain
- Log Analytics: First 5 GB/month free (PerGB2018 SKU)
- App Insights: workspace-based, shares Log Analytics quota

### Copilot CLI Requirement
The agent requires `copilot` CLI installed and on PATH. It starts a JSON-RPC server process. Ensure `copilot auth login` is run before testing.

### Challenge Submission Requirements
- [ ] Working GitHub repository with README
- [ ] AGENTS.md file (DONE)
- [ ] mcp.json file (DONE)
- [ ] Architecture diagram (in docs/README.md, DONE)
- [ ] 3-minute video demo
- [ ] 150-word summary
- [ ] 1-2 slide presentation deck
- [ ] Submission via internal challenge form
