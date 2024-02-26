# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 spanmark
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
USER spanmark
VOLUME ["/data"]
HEALTHCHECK --interval=60s --timeout=5s \
  CMD spanmark --version || exit 1
ENTRYPOINT ["spanmark", "--db", "/data/spanmark.db"]
CMD ["--help"]
