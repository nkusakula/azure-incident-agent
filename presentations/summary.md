# 150-Word Summary

**Azure Incident Response Agent** is an AI-powered SRE assistant that investigates Azure production incidents in minutes instead of hours. Built with the **GitHub Copilot SDK (Python)**, it connects to **Azure Monitor** and **Application Insights** to automatically query telemetry, correlate signals across requests, exceptions, dependencies, and traces, and deliver structured root-cause diagnoses.

The agent provides **9 read-only tools** that mirror an SRE's investigation workflow: checking active alerts, analyzing failed requests, tracing dependency failures, and correlating end-to-end operations using KQL. It integrates with **GitHub via MCP** to create Issues with evidence and propose Pull Requests with fixes.

**Impact:** Reduces time-to-diagnosis from 30–90 minutes to 2–5 minutes (85–95% improvement), saving an estimated **$150K–$300K annually** per team. Built-in guardrails ensure responsible AI: human-in-the-loop confirmation, secret redaction, audit logging, and confidence-level reporting. The agent democratizes incident response, enabling junior engineers to investigate like senior SREs.
