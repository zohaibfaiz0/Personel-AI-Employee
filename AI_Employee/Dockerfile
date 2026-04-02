# AI Employee Dockerfile
# Multi-agent automation system for personal and business workflows
#
# Build: docker build -t ai-employee:platinum .
# Run:   docker run -e VAULT_PATH=/app/vault ai-employee:platinum

# =============================================================================
# Stage 1: Builder
# =============================================================================
FROM python:3.13-slim AS builder

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Set working directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies
RUN uv sync --frozen --no-dev

# =============================================================================
# Stage 2: Runtime
# =============================================================================
FROM python:3.13-slim AS runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash aiemployee

# Set working directory
WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY --chown=aiemployee:aiemployee src/ ./src/
COPY --chown=aiemployee:aiemployee pyproject.toml ./

# Create vault directory
RUN mkdir -p /app/vault && chown -R aiemployee:aiemployee /app/vault

# Set environment variables
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # Default configuration
    AGENT_MODE=cloud \
    DRY_RUN=true \
    VAULT_PATH=/app/vault \
    VAULT_GIT_SYNC=true \
    WEB_DASHBOARD=true \
    WEB_DASHBOARD_PORT=8501 \
    # Mock modes for safety
    TWITTER_MOCK_MODE=true \
    META_MOCK_MODE=true \
    ODOO_MOCK_MODE=true \
    WHATSAPP_MOCK_MODE=true \
    GMAIL_ENABLED=false

# Switch to non-root user
USER aiemployee

# Expose web dashboard port
EXPOSE 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8501/api/agent/status || exit 1

# Entry point
CMD ["python", "-m", "ai_employee"]
