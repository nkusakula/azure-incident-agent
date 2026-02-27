"""
Azure Incident Response Agent - Configuration
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (two levels up from src/agent/)
_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(_env_path)


@dataclass
class AzureConfig:
    """Azure service configuration."""
    subscription_id: str = field(default_factory=lambda: os.environ.get("AZURE_SUBSCRIPTION_ID", ""))
    resource_group: str = field(default_factory=lambda: os.environ.get("AZURE_RESOURCE_GROUP", "incident-agent-rg"))
    workspace_id: str = field(default_factory=lambda: os.environ.get("LOG_ANALYTICS_WORKSPACE_ID", ""))
    app_insights_conn_str: str = field(default_factory=lambda: os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", ""))
    sample_app_name: str = field(default_factory=lambda: os.environ.get("SAMPLE_APP_NAME", ""))

    @property
    def sample_app_resource_id(self) -> str:
        return (
            f"/subscriptions/{self.subscription_id}"
            f"/resourceGroups/{self.resource_group}"
            f"/providers/Microsoft.Web/sites/{self.sample_app_name}"
        )


@dataclass
class AgentConfig:
    """Agent behavior configuration."""
    model: str = field(default_factory=lambda: os.environ.get("COPILOT_MODEL", "gpt-4.1"))
    reasoning_effort: str = field(default_factory=lambda: os.environ.get("COPILOT_REASONING_EFFORT", "high"))
    github_repo: str = field(default_factory=lambda: os.environ.get("GITHUB_REPO", ""))
    max_kql_results: int = 50
    metrics_timespan: str = "PT6H"  # Default: last 6 hours


@dataclass
class Config:
    """Root configuration."""
    azure: AzureConfig = field(default_factory=AzureConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
