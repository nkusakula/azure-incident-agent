"""
Azure Incident Response Agent - Azure Monitor Tools

Custom tools that the Copilot agent can invoke to investigate Azure incidents.
Each tool wraps Azure SDK calls and returns structured data for the agent to reason over.
"""

import json
import logging
from datetime import datetime, timedelta, timezone

from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient
from azure.mgmt.monitor import MonitorManagementClient

from config import Config

logger = logging.getLogger(__name__)

# Shared credential - uses Managed Identity in Azure, az cli locally
_credential = DefaultAzureCredential()


def get_logs_client() -> LogsQueryClient:
    return LogsQueryClient(_credential)


def get_metrics_client(config: Config) -> MonitorManagementClient:
    return MonitorManagementClient(_credential, config.azure.subscription_id)


# ================================================================
# Tool: List Active Alerts
# ================================================================
def list_active_alerts(config: Config) -> str:
    """
    Fetch all currently firing Azure Monitor alerts in the subscription.
    Returns a JSON summary of active alerts with severity, state, and affected resources.
    """
    try:
        client = MonitorManagementClient(_credential, config.azure.subscription_id)

        # Check metric alerts
        metric_alerts = client.metric_alerts.list_by_resource_group(config.azure.resource_group)

        results = []
        for alert in metric_alerts:
            results.append({
                "name": alert.name,
                "description": alert.description or "No description",
                "severity": alert.severity,
                "enabled": alert.enabled,
                "scopes": alert.scopes,
                "evaluation_frequency": str(alert.evaluation_frequency),
                "window_size": str(alert.window_size),
            })

        if not results:
            return json.dumps({"message": "No metric alerts configured in this resource group.", "alerts": []})

        return json.dumps({"alert_count": len(results), "alerts": results}, indent=2, default=str)

    except Exception as e:
        logger.error(f"Error listing alerts: {e}")
        return json.dumps({"error": str(e)})


# ================================================================
# Tool: Run KQL Query
# ================================================================
def run_kql_query(query: str, config: Config, timespan_hours: int = 6) -> str:
    """
    Execute a KQL query against the Log Analytics workspace.
    Returns up to max_kql_results rows as JSON.
    """
    try:
        client = get_logs_client()
        timespan = timedelta(hours=timespan_hours)

        response = client.query_workspace(
            workspace_id=config.azure.workspace_id,
            query=query,
            timespan=timespan,
        )

        if response.status.value == "Success":
            rows = []
            for table in response.tables:
                # Columns may be strings or objects with .name depending on SDK version
                columns = [col if isinstance(col, str) else col.name for col in table.columns]
                for row in table.rows[:config.agent.max_kql_results]:
                    rows.append(dict(zip(columns, [str(v) for v in row])))

            return json.dumps({
                "status": "success",
                "row_count": len(rows),
                "query": query,
                "data": rows
            }, indent=2)
        else:
            return json.dumps({
                "status": "partial" if response.partial_data else "error",
                "message": "Query returned partial or no results"
            })

    except Exception as e:
        logger.error(f"KQL query error: {e}")
        return json.dumps({"error": str(e), "query": query})


# ================================================================
# Tool: Get App Insights Exceptions
# ================================================================
def get_exceptions(config: Config, timespan_hours: int = 6, top: int = 20) -> str:
    """
    Query the exceptions table in Application Insights via Log Analytics.
    Returns recent exceptions with stack traces, counts, and trends.
    """
    query = f"""
    AppExceptions
    | where TimeGenerated > ago({timespan_hours}h)
    | summarize count() by ExceptionType, OuterMessage, ProblemId, bin(TimeGenerated, 15m)
    | order by count_ desc
    | take {top}
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Get Failed Requests
# ================================================================
def get_failed_requests(config: Config, timespan_hours: int = 6, top: int = 20) -> str:
    """
    Query failed HTTP requests from Application Insights.
    Returns request failures grouped by endpoint, status code, and time.
    """
    query = f"""
    AppRequests
    | where TimeGenerated > ago({timespan_hours}h)
    | where Success == false
    | summarize
        failure_count = count(),
        avg_duration_ms = avg(todouble(DurationMs)),
        p95_duration_ms = percentile(todouble(DurationMs), 95)
      by Name, ResultCode, bin(TimeGenerated, 15m)
    | order by failure_count desc
    | take {top}
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Get Dependency Failures
# ================================================================
def get_dependency_failures(config: Config, timespan_hours: int = 6, top: int = 20) -> str:
    """
    Query failed dependency calls (external services, databases, etc.).
    Helps identify downstream service issues causing incidents.
    """
    query = f"""
    AppDependencies
    | where TimeGenerated > ago({timespan_hours}h)
    | where Success == false
    | summarize
        failure_count = count(),
        avg_duration_ms = avg(todouble(DurationMs)),
        sample_data = take_any(Data)
      by DependencyType, Target, Name, ResultCode, bin(TimeGenerated, 15m)
    | order by failure_count desc
    | take {top}
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Get Performance Overview
# ================================================================
def get_performance_overview(config: Config, timespan_hours: int = 6) -> str:
    """
    Get a comprehensive performance overview: request rates, error rates,
    response times, and dependency health.
    """
    query = f"""
    let timeRange = {timespan_hours}h;
    let requests_summary = AppRequests
    | where TimeGenerated > ago(timeRange)
    | summarize
        total_requests = count(),
        failed_requests = countif(Success == false),
        avg_duration_ms = avg(todouble(DurationMs)),
        p50_duration_ms = percentile(todouble(DurationMs), 50),
        p95_duration_ms = percentile(todouble(DurationMs), 95),
        p99_duration_ms = percentile(todouble(DurationMs), 99)
    ;
    let error_rate = AppRequests
    | where TimeGenerated > ago(timeRange)
    | summarize
        error_rate_pct = round(100.0 * countif(Success == false) / count(), 2)
    ;
    let top_errors = AppRequests
    | where TimeGenerated > ago(timeRange)
    | where Success == false
    | summarize count() by Name, ResultCode
    | top 5 by count_
    ;
    let dependency_health = AppDependencies
    | where TimeGenerated > ago(timeRange)
    | summarize
        total_calls = count(),
        failed_calls = countif(Success == false),
        avg_duration_ms = avg(todouble(DurationMs))
      by Target
    ;
    requests_summary
    | project
        total_requests,
        failed_requests,
        avg_duration_ms = round(avg_duration_ms, 1),
        p50_duration_ms = round(p50_duration_ms, 1),
        p95_duration_ms = round(p95_duration_ms, 1),
        p99_duration_ms = round(p99_duration_ms, 1)
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Get Exception Details (with stack traces)
# ================================================================
def get_exception_details(config: Config, exception_type: str = "", timespan_hours: int = 6, top: int = 5) -> str:
    """
    Get detailed exception information including stack traces for a specific exception type.
    """
    type_filter = f'| where ExceptionType == "{exception_type}"' if exception_type else ""
    query = f"""
    AppExceptions
    | where TimeGenerated > ago({timespan_hours}h)
    {type_filter}
    | project TimeGenerated, ExceptionType, OuterMessage, Details, ProblemId, OperationId
    | order by TimeGenerated desc
    | take {top}
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Get Request Latency Trend
# ================================================================
def get_latency_trend(config: Config, timespan_hours: int = 6, endpoint: str = "") -> str:
    """
    Get request latency trend over time, optionally filtered by endpoint.
    Useful for identifying when performance degradation started.
    """
    name_filter = f'| where Name == "{endpoint}"' if endpoint else ""
    query = f"""
    AppRequests
    | where TimeGenerated > ago({timespan_hours}h)
    {name_filter}
    | summarize
        avg_ms = round(avg(todouble(DurationMs)), 1),
        p95_ms = round(percentile(todouble(DurationMs), 95), 1),
        request_count = count(),
        error_count = countif(Success == false)
      by bin(TimeGenerated, 5m)
    | order by TimeGenerated asc
    """
    return run_kql_query(query, config, timespan_hours)


# ================================================================
# Tool: Correlate Operations
# ================================================================
def correlate_operation(operation_id: str, config: Config) -> str:
    """
    Given an operation ID, trace the full request lifecycle across
    requests, dependencies, exceptions, and traces tables.
    """
    query = f"""
    let opId = "{operation_id}";
    let req = AppRequests | where OperationId == opId | project TimeGenerated, Name, Url, ResultCode, DurationMs, Success, itemType = "request";
    let dep = AppDependencies | where OperationId == opId | project TimeGenerated, Name, Target, ResultCode, DurationMs, Success, itemType = "dependency";
    let exc = AppExceptions | where OperationId == opId | project TimeGenerated, Name = ExceptionType, Target = OuterMessage, ResultCode = "", DurationMs = "0", Success = false, itemType = "exception";
    let trc = AppTraces | where OperationId == opId | project TimeGenerated, Name = Message, Target = "", ResultCode = SeverityLevel, DurationMs = "0", Success = true, itemType = "trace";
    union req, dep, exc, trc
    | order by TimeGenerated asc
    """
    return run_kql_query(query, config, timespan_hours=24)
