# Azure Incident Response Agent

> An AI-powered SRE assistant that investigates Azure production incidents using the GitHub Copilot SDK, Azure Monitor, and Application Insights.

Built for the **FY26 GitHub Copilot SDK Enterprise Challenge**.

See [docs/README.md](docs/README.md) for full documentation.

## Quick Start

```bash
# Install dependencies
pip install -r src/agent/requirements.txt

# Deploy Azure infrastructure
az group create --name incident-agent-rg --location eastus
az deployment group create \
  --resource-group incident-agent-rg \
  --template-file infra/main.bicep \
  --parameters environment=dev

# Configure environment
cp .env.example .env
# Edit .env with your Azure resource IDs

# Run the agent
cd src/agent
python main.py
```

## What it does

1. **Monitors** Azure Monitor alerts for your workloads
2. **Investigates** incidents using KQL queries against Application Insights
3. **Correlates** signals across requests, exceptions, and dependencies
4. **Diagnoses** probable root cause with evidence
5. **Reports** structured findings as GitHub Issues with remediation PRs

## Tech Stack

- **GitHub Copilot SDK** (Python) — AI reasoning engine
- **Azure Monitor + Application Insights** — Telemetry source
- **GitHub MCP Server** — Issue/PR creation
- **Azure Container Apps** — Production hosting
- **Bicep** — Infrastructure as Code
