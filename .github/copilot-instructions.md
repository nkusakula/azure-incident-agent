# Copilot Instructions for Azure Incident Response Agent

## Project Overview
This is an **Azure Incident Response Agent** for the FY26 GitHub Copilot SDK Enterprise Challenge.
It uses the GitHub Copilot SDK (Python) to investigate Azure production incidents via Azure Monitor and Application Insights.

## Current Status
Read `PROGRESS.md` at the project root for detailed status and next action items.
**TL;DR:** All code is written and validated. Next steps are: deploy Azure infra, deploy sample app, generate telemetry, test agent end-to-end, push to GitHub, record demo video, create presentation deck.

## Key Conventions
- Python 3.11+, import Copilot SDK as `from copilot import CopilotClient, define_tool`
- Azure SDK: `azure-identity` (DefaultAzureCredential), `azure-monitor-query` (LogsQueryClient), `azure-mgmt-monitor`
- Config via environment variables loaded with `python-dotenv` (see `.env.example`)
- Agent tools are in `src/agent/tools.py`, each returns a dict with results
- All tools are read-only — no Azure resource mutations
- KQL queries target Application Insights tables: `requests`, `exceptions`, `dependencies`, `traces`
- MCP integration uses GitHub MCP server for issue/PR creation
- Infrastructure defined in Bicep (`infra/main.bicep`)

## File Layout
```
src/agent/main.py      — Entry point, CopilotClient setup, tool registration
src/agent/tools.py     — 9 Azure Monitor tool implementations
src/agent/config.py    — Dataclass configuration from env vars
src/sample_app/app.py  — Flask "Break Me" app generating test telemetry
infra/main.bicep       — Azure infrastructure (Log Analytics, App Insights, App Service, Container Apps)
```

## Testing
Before running the agent, ensure:
1. `copilot auth login` has been run (Copilot CLI authenticated)
2. `az login` has been run (Azure CLI authenticated)
3. `.env` file contains valid Azure resource IDs (copy from `.env.example`)
4. Azure infrastructure is deployed and sample app is generating telemetry
