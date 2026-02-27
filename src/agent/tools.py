"""
Azure Incident Response Agent - Azure Monitor Tools

Custom tools that the Copilot agent can invoke to investigate Azure incidents.
Each tool wraps Azure SDK calls and returns structured data for the agent to reason over.
"""

import json
import logging
from datetime import datetime, timedelta, timezone

from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient, MetricsQueryClient, MetricsClient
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
        alerts = client.alert_rules.list_by_resource_group(config.azure.resource_group)

        # Also check metric alerts
        from azure.mgmt.monitor.models import MetricAlertResource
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
                columns = [col.name for col in table.columns]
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
    exceptions
    | where timestamp > ago({timespan_hours}h)
    | summarize count() by type, outerMessage, problemId, bin(timestamp, 15m)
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
    requests
    | where timestamp > ago({timespan_hours}h)
    | where success == false
    | summarize
        failure_count = count(),
        avg_duration_ms = avg(duration),
        p95_duration_ms = percentile(duration, 95)
      by name, resultCode, bin(timestamp, 15m)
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
    dependencies
    | where timestamp > ago({timespan_hours}h)
    | where success == false
    | summarize
        failure_count = count(),
        avg_duration_ms = avg(duration),
        sample_data = take_any(data)
      by type, target, name, resultCode, bin(timestamp, 15m)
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
    let requests_summary = requests
    | where timestamp > ago(timeRange)
    | summarize
        total_requests = count(),
        failed_requests = countif(success == false),
        avg_duration_ms = avg(duration),
        p50_duration_ms = percentile(duration, 50),
        p95_duration_ms = percentile(duration, 95),
        p99_duration_ms = percentile(duration, 99)
    ;
    let error_rate = requests
    | where timestamp > ago(timeRange)
    | summarize
        error_rate_pct = round(100.0 * countif(success == false) / count(), 2)
    ;
    let top_errors = requests
    | where timestamp > ago(timeRange)
    | where success == false
    | summarize count() by name, resultCode
    | top 5 by count_
    ;
    let dependency_health = dependencies
    | where timestamp > ago(timeRange)
    | summarize
        total_calls = count(),
        failed_calls = countif(success == false),
        avg_duration_ms = avg(duration)
      by target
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
    type_filter = f'| where type == "{exception_type}"' if exception_type else ""
    query = f"""
    exceptions
    | where timestamp > ago({timespan_hours}h)
    {type_filter}
    | project timestamp, type, outerMessage, details, problemId, operation_Id
    | order by timestamp desc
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
    name_filter = f'| where name == "{endpoint}"' if endpoint else ""
    query = f"""
    requests
    | where timestamp > ago({timespan_hours}h)
    {name_filter}
    | summarize
        avg_ms = round(avg(duration), 1),
        p95_ms = round(percentile(duration, 95), 1),
        request_count = count(),
        error_count = countif(success == false)
      by bin(timestamp, 5m)
    | order by timestamp asc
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
    let req = requests | where operation_Id == opId | project timestamp, name, url, resultCode, duration, success, itemType = "request";
    let dep = dependencies | where operation_Id == opId | project timestamp, name, target = target, resultCode, duration, success, itemType = "dependency";
    let exc = exceptions | where operation_Id == opId | project timestamp, name = type, target = outerMessage, resultCode = "", duration = 0.0, success = false, itemType = "exception";
    let trc = traces | where operation_Id == opId | project timestamp, name = message, target = "", resultCode = severityLevel, duration = 0.0, success = true, itemType = "trace";
    union req, dep, exc, trc
    | order by timestamp asc
    """
    return run_kql_query(query, config, timespan_hours=24)
