# Azure Incident Response Agent - Dockerfile
# Runs the Copilot SDK agent with all Azure SDK dependencies

FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install GitHub Copilot CLI
RUN curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
    | dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
    | tee /etc/apt/sources.list.d/github-cli.list > /dev/null \
    && apt-get update \
    && apt-get install -y gh \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js (required for Copilot CLI)
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Install Copilot CLI
RUN npm install -g @anthropic-ai/copilot-cli || npm install -g copilot-cli || true

# Set working directory
WORKDIR /app

# Copy and install agent requirements
COPY src/agent/requirements.txt ./agent-requirements.txt
RUN pip install --no-cache-dir -r agent-requirements.txt

# Copy agent source code
COPY src/agent/ ./agent/
COPY AGENTS.md ./
COPY mcp.json ./

# Environment variables (overridden at runtime)
ENV AZURE_SUBSCRIPTION_ID=""
ENV AZURE_RESOURCE_GROUP="incident-agent-rg"
ENV LOG_ANALYTICS_WORKSPACE_ID=""
ENV COPILOT_MODEL="gpt-4.1"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import copilot; print('healthy')" || exit 1

# Run the agent
CMD ["python", "agent/main.py"]
