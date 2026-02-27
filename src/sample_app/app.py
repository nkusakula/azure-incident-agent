"""
Azure Incident Response Agent - Sample "Break Me" Application

A Flask app with intentional failure endpoints that generate realistic
telemetry in Application Insights for the agent to investigate.

Endpoints:
  GET /           - Health check (200)
  GET /healthy    - Returns 200 with metadata
  GET /error      - Throws 500 errors (simulates crashes)
  GET /slow       - Adds 5-10s latency (performance degradation)
  GET /memory     - Allocates large objects (memory pressure)
  GET /dependency - Calls a non-existent service (dependency timeout)
  GET /intermittent - Fails ~30% of the time (flaky endpoint)
"""

import os
import time
import random
import logging
import traceback
from datetime import datetime

from flask import Flask, jsonify, request

# Azure Monitor OpenTelemetry integration
logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

try:
    from azure.monitor.opentelemetry import configure_azure_monitor

    conn_str = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")
    if conn_str:
        configure_azure_monitor(
            connection_string=conn_str,
            logger_name=__name__,
        )
        _logger.info("Application Insights configured successfully")
    else:
        _logger.warning("No APPLICATIONINSIGHTS_CONNECTION_STRING found")
except ImportError:
    _logger.warning("azure-monitor-opentelemetry not installed, telemetry disabled")

app = Flask(__name__)
app.logger.setLevel(logging.INFO)

# Explicitly instrument Flask (belt and suspenders)
try:
    from opentelemetry.instrumentation.flask import FlaskInstrumentor
    FlaskInstrumentor().instrument_app(app)
    _logger.info("Flask explicitly instrumented with OpenTelemetry")
except Exception as e:
    _logger.warning(f"Explicit Flask instrumentation failed: {e}")

# In-memory store to simulate memory leak
_memory_store = []


@app.route("/")
def index():
    """Health check endpoint."""
    return jsonify({
        "service": "break-me-sample-app",
        "status": "running",
        "timestamp": datetime.utcnow().isoformat(),
        "endpoints": [
            "/healthy", "/error", "/slow",
            "/memory", "/dependency", "/intermittent"
        ]
    })


@app.route("/healthy")
def healthy():
    """Always returns 200 — baseline for normal operations."""
    app.logger.info("Healthy endpoint called")
    return jsonify({
        "status": "healthy",
        "response_time_ms": random.randint(10, 50),
        "timestamp": datetime.utcnow().isoformat()
    })


@app.route("/error")
def error():
    """Throws a 500 error — simulates application crashes."""
    error_types = [
        ("DatabaseConnectionError", "Failed to connect to database: connection refused on port 5432"),
        ("NullReferenceError", "Object reference not set: user.profile.settings is None"),
        ("ConfigurationError", "Missing required config key: PAYMENT_API_KEY"),
        ("SerializationError", "Failed to deserialize response: unexpected token at position 0"),
        ("AuthenticationError", "Token validation failed: token expired at 2026-02-25T23:59:59Z"),
    ]
    error_name, error_msg = random.choice(error_types)
    app.logger.error(f"{error_name}: {error_msg}")

    # Raise the exception so App Insights captures the full stack trace
    try:
        raise Exception(f"{error_name}: {error_msg}")
    except Exception:
        app.logger.exception(f"Unhandled exception in /error endpoint")
        return jsonify({
            "error": error_name,
            "message": error_msg,
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@app.route("/slow")
def slow():
    """Adds artificial latency — simulates performance degradation."""
    delay_seconds = random.uniform(3.0, 10.0)
    app.logger.warning(f"Slow endpoint: sleeping for {delay_seconds:.1f}s")
    time.sleep(delay_seconds)
    return jsonify({
        "status": "completed",
        "delay_seconds": round(delay_seconds, 1),
        "timestamp": datetime.utcnow().isoformat()
    })


@app.route("/memory")
def memory_pressure():
    """Allocates large objects — simulates memory leak."""
    global _memory_store
    # Allocate ~1MB of random data per call
    chunk = bytearray(random.randint(500_000, 1_500_000))
    _memory_store.append(chunk)
    total_mb = sum(len(c) for c in _memory_store) / (1024 * 1024)
    app.logger.warning(f"Memory pressure: total retained = {total_mb:.1f} MB ({len(_memory_store)} chunks)")

    # Auto-reset at 50MB to avoid actually crashing
    if total_mb > 50:
        _memory_store.clear()
        app.logger.info("Memory store auto-cleared at 50MB threshold")

    return jsonify({
        "status": "allocated",
        "chunk_size_bytes": len(chunk),
        "total_retained_mb": round(total_mb, 1),
        "total_chunks": len(_memory_store),
        "timestamp": datetime.utcnow().isoformat()
    })


@app.route("/dependency")
def dependency_failure():
    """Calls a non-existent external service — simulates dependency timeout."""
    import urllib.request
    import urllib.error

    fake_services = [
        ("payment-api", "https://payment-service.internal.example.com/api/v2/charge"),
        ("inventory-api", "https://inventory.internal.example.com/api/stock/check"),
        ("notification-svc", "https://notifications.internal.example.com/api/send"),
        ("auth-service", "https://auth.internal.example.com/api/validate-token"),
    ]
    service_name, url = random.choice(fake_services)
    app.logger.info(f"Calling dependency: {service_name} at {url}")

    try:
        req = urllib.request.Request(url, method="GET")
        urllib.request.urlopen(req, timeout=3)
    except Exception as e:
        app.logger.error(f"Dependency failure: {service_name} - {type(e).__name__}: {e}")
        return jsonify({
            "error": "DependencyFailure",
            "service": service_name,
            "url": url,
            "exception": f"{type(e).__name__}: {str(e)}",
            "timestamp": datetime.utcnow().isoformat()
        }), 502


@app.route("/intermittent")
def intermittent():
    """Fails ~30% of the time — simulates flaky behavior."""
    if random.random() < 0.3:
        app.logger.error("Intermittent failure triggered")
        return jsonify({
            "error": "IntermittentError",
            "message": "Service temporarily unavailable - please retry",
            "timestamp": datetime.utcnow().isoformat()
        }), 503
    return jsonify({
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat()
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=False)
