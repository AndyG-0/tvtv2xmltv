# Base images are pinned by digest (tag kept for readability); Dependabot's docker ecosystem keeps them current.
# uv is a named stage, not an inline COPY --from=<image>, so Dependabot sees it as a FROM line and updates it.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

LABEL org.opencontainers.image.title="gracenote2xmltv" \
      org.opencontainers.image.description="Convert Gracenote/Zap2it TV listings to XMLTV format and serve via HTTP" \
      org.opencontainers.image.source="https://github.com/AndyG-0/tvtv2xmltv"

# Set working directory
WORKDIR /app

# Install uv
COPY --from=uv /uv /usr/local/bin/uv

# Copy project files
COPY pyproject.toml .
COPY src/ ./src/
COPY tests/fixtures/ ./tests/fixtures/

# Install dependencies using uv (without the package itself)
RUN uv pip install --system --no-cache requests flask python-dateutil pytz

# Run as an unprivileged user. It owns /data (single-lineup output and the persisted default lineup) and /app,
# because multi-lineup mode writes <lineup>.xml to the working directory (converter.save_to_file).
RUN useradd --system --uid 10001 --user-group --home-dir /app --no-create-home app \
    && mkdir -p /data \
    && chown app:app /app /data
USER app

# Expose port
EXPOSE 8080

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV GRACENOTE_OUTPUT_FILE=/data/xmltv.xml
ENV TVTV_OUTPUT_FILE=/data/xmltv.xml
ENV GRACENOTE_TIMEZONE=America/Phoenix
ENV TVTV_TIMEZONE=America/Phoenix
ENV GRACENOTE_LINEUPS=85142_OTA
ENV TVTV_LINEUPS=85142_OTA
ENV PYTHONPATH=/app/src

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Run the application
CMD ["python", "src/main.py", "--mode", "serve"]
