FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Create non-root runtime user
RUN useradd --create-home --shell /bin/bash appuser

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY agent.py ./
COPY mk2_coach ./mk2_coach
COPY eval ./eval

RUN mkdir -p /app/.mk2_state /app/exports && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

# Run ADK API server with Cloud Trace export enabled
CMD ["adk", "api_server", "--host", "0.0.0.0", "--port", "8080", "--trace_to_cloud", "."]
