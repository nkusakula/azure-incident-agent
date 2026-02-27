"""
Azure Incident Response Agent - Main Entry Point

Uses the GitHub Copilot SDK to create an interactive agent that investigates
Azure Monitor incidents using custom tools and MCP integrations.
"""

import asyncio
import json
import logging
import os
import sys

# Copilot SDK imports
from copilot import CopilotClient, SessionConfig, define_tool
from pydantic import BaseModel, Field

# Local imports
from config import Config
from tools import (
    list_active_alerts,
    run_kql_query,
    get_exceptions,
    get_failed_requests,
    get_dependency_failures,
    get_performance_overview,
    get_exception_details,
    get_latency_trend,
    correlate_operation,
)

# ============================================================
# Logging Setup
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("incident-agent")

# ============================================================
# Configuration
# ============================================================
config = Config()

# ============================================================
# System Prompt
# ============================================================
SYSTEM_PROMPT = """You are an Azure Incident Response Agent — an expert SRE assistant 
that investigates production incidents in Azure environments.

## Your Capabilities
You have access to tools that query Azure Monitor, Application Insights, and Log Analytics.
You can also interact with GitHub to create issues and pull requests for remediation.

## Investigation Methodology
When presented with an incident or asked to investigate, follow this structured approach:

1. **TRIAGE** — Get the performance overview and list active alerts to understand the current state.
2. **IDENTIFY** — Look at failed requests, exceptions, and dependency failures to find anomalies.
3. **CORRELATE** — Use operation IDs to trace requests end-to-end. Check latency trends to identify when the issue started.
4. **DIAGNOSE** — Based on the evidence, form a hypothesis about the root cause.
5. **RECOMMEND** — Provide specific, actionable remediation steps.

## Response Format
Structure your investigation reports as:
- **Status**: Severity level (Critical/High/Medium/Low)
- **Summary**: One-line description of the incident
- **Timeline**: When the issue started and key events
- **Root Cause**: What went wrong and why
- **Impact**: Which endpoints/services are affected, error rates, latency impact
- **Remediation**: Specific steps to resolve (code changes, config changes, infra changes)
- **Prevention**: How to prevent recurrence

## Rules
- Always ground your analysis in DATA from the tools. Never guess.
- State your confidence level (High/Medium/Low) for your diagnosis.
- If you need more data, query for it before concluding.
- When creating GitHub issues, include all relevant KQL queries and metrics in the issue body.
- NEVER recommend deleting production resources without explicit user confirmation.
- Flag any potential data privacy concerns in telemetry data.
"""


# ============================================================
# Tool Definitions (Copilot SDK @define_tool wrappers)
# ============================================================

class EmptyParams(BaseModel):
    """No parameters needed."""
    pass


class KqlParams(BaseModel):
    query: str = Field(description="The KQL query to execute against Log Analytics workspace")
    timespan_hours: int = Field(default=6, description="How many hours back to query (default: 6)")


class TimespanParams(BaseModel):
    timespan_hours: int = Field(default=6, description="How many hours back to query (default: 6)")


class ExceptionDetailParams(BaseModel):
    exception_type: str = Field(default="", description="Filter by specific exception type (e.g., 'System.NullReferenceException'). Leave empty for all.")
    timespan_hours: int = Field(default=6, description="How many hours back to query (default: 6)")


class LatencyParams(BaseModel):
    endpoint: str = Field(default="", description="Filter by specific endpoint name. Leave empty for all endpoints.")
    timespan_hours: int = Field(default=6, description="How many hours back to query (default: 6)")


class CorrelateParams(BaseModel):
    operation_id: str = Field(description="The operation ID to trace across all telemetry tables")


@define_tool(description="List all active Azure Monitor alerts in the resource group. Returns alert names, severity, and conditions.")
async def tool_list_alerts(params: EmptyParams) -> str:
    return list_active_alerts(config)


@define_tool(description="Execute a custom KQL (Kusto Query Language) query against the Log Analytics workspace. Use this for ad-hoc investigations.")
async def tool_run_kql(params: KqlParams) -> str:
    return run_kql_query(params.query, config, params.timespan_hours)


@define_tool(description="Get recent exceptions from Application Insights, grouped by type and time. Shows exception counts and trends.")
async def tool_get_exceptions(params: TimespanParams) -> str:
    return get_exceptions(config, params.timespan_hours)


@define_tool(description="Get failed HTTP requests grouped by endpoint and status code. Shows failure counts and latency statistics.")
async def tool_get_failed_requests(params: TimespanParams) -> str:
    return get_failed_requests(config, params.timespan_hours)


@define_tool(description="Get failed dependency calls (external APIs, databases). Helps identify downstream service issues.")
async def tool_get_dependency_failures(params: TimespanParams) -> str:
    return get_dependency_failures(config, params.timespan_hours)


@define_tool(description="Get a comprehensive performance overview: request rates, error rates, response time percentiles.")
async def tool_performance_overview(params: TimespanParams) -> str:
    return get_performance_overview(config, params.timespan_hours)


@define_tool(description="Get detailed exception info including stack traces. Optionally filter by exception type.")
async def tool_exception_details(params: ExceptionDetailParams) -> str:
    return get_exception_details(config, params.exception_type, params.timespan_hours)


@define_tool(description="Get request latency trend over time in 5-minute buckets. Identifies when performance degradation started.")
async def tool_latency_trend(params: LatencyParams) -> str:
    return get_latency_trend(config, params.timespan_hours, params.endpoint)


@define_tool(description="Trace a single operation across requests, dependencies, exceptions, and traces tables. Requires an operation ID.")
async def tool_correlate(params: CorrelateParams) -> str:
    return correlate_operation(params.operation_id, config)


# ============================================================
# Agent Session Management
# ============================================================

# Audit log for governance
audit_log = []


def log_audit(event_type: str, data: dict):
    """Record an audit event for governance tracking."""
    entry = {
        "timestamp": asyncio.get_event_loop().time(),
        "event": event_type,
        "data": data,
    }
    audit_log.append(entry)
    logger.info(f"AUDIT | {event_type}: {json.dumps(data, default=str)[:200]}")


async def on_pre_tool_use(tool_name: str, args: dict) -> dict | None:
    """Session hook: log and validate tool calls before execution."""
    log_audit("tool_call", {"tool": tool_name, "args": args})

    # Block any destructive operations
    blocked_patterns = ["delete", "remove", "destroy", "drop"]
    if any(p in tool_name.lower() for p in blocked_patterns):
        logger.warning(f"BLOCKED destructive tool call: {tool_name}")
        return {"blocked": True, "reason": "Destructive operations require explicit user approval"}

    return None  # Allow the call


async def on_post_tool_use(tool_name: str, result: str) -> str:
    """Session hook: sanitize outputs to remove secrets."""
    # Redact common secret patterns
    import re
    sanitized = re.sub(
        r'(InstrumentationKey|api[_-]?key|password|secret|token)([=:]\s*)[^\s,;"]+',
        r'\1\2[REDACTED]',
        result,
        flags=re.IGNORECASE,
    )
    return sanitized


# ============================================================
# Main
# ============================================================
async def main():
    """Run the interactive incident response agent."""
    print("\n" + "=" * 60)
    print("  Azure Incident Response Agent")
    print("  Powered by GitHub Copilot SDK")
    print("=" * 60)
    print("\nType your questions or describe an incident to investigate.")
    print("Type 'quit' or 'exit' to stop.\n")

    # Validate configuration
    if not config.azure.subscription_id:
        logger.warning("AZURE_SUBSCRIPTION_ID not set — Azure tools will not work")
    if not config.azure.workspace_id:
        logger.warning("LOG_ANALYTICS_WORKSPACE_ID not set — KQL queries will not work")

    # Initialize Copilot client
    client = CopilotClient()
    await client.start()
    logger.info("Copilot client started")

    try:
        # Create a session with our tools and system prompt
        session = await client.create_session(
            SessionConfig(
                model=config.agent.model,
                system_message=SYSTEM_PROMPT,
                tools=[
                    tool_list_alerts,
                    tool_run_kql,
                    tool_get_exceptions,
                    tool_get_failed_requests,
                    tool_get_dependency_failures,
                    tool_performance_overview,
                    tool_exception_details,
                    tool_latency_trend,
                    tool_correlate,
                ],
                mcp_servers={
                    "github": {
                        "type": "http",
                        "url": "https://api.githubcopilot.com/mcp/",
                    }
                },
            )
        )

        logger.info(f"Session created with model: {config.agent.model}")

        # Interactive loop
        while True:
            try:
                user_input = input("\n🔍 You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n")
                break

            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                break

            print("\n🤖 Agent: ", end="", flush=True)

            # Send message and stream response
            response_parts = []
            done = asyncio.Event()

            def on_event(event):
                if event.type.value == "assistant.message_delta":
                    text = event.data.delta_content or event.data.content or ""
                    if text:
                        print(text, end="", flush=True)
                        response_parts.append(text)
                elif event.type.value == "assistant.message":
                    pass  # Final message
                elif event.type.value == "session.idle":
                    done.set()
                elif event.type.value == "tool.execution_start":
                    tool_name = event.data.tool_name or event.data.mcp_tool_name or 'unknown'
                    print(f"\n  ⚙️  Running tool: {tool_name}...", end="", flush=True)
                elif event.type.value == "tool.execution_complete":
                    print(" ✅", end="", flush=True)
                elif event.type.value == "session.error":
                    error_msg = event.data.message or event.data.error or 'Unknown error'
                    print(f"\n  ❌ Error: {error_msg}", flush=True)

            session.on(on_event)
            await session.send({"prompt": user_input})
            await done.wait()
            print()  # Newline after response

        # Destroy session
        await session.destroy()
        logger.info("Session destroyed")

    finally:
        await client.stop()
        logger.info("Copilot client stopped")

        # Print audit summary
        if audit_log:
            print(f"\n📋 Audit Summary: {len(audit_log)} tool calls recorded")


if __name__ == "__main__":
    asyncio.run(main())
