FROM python:3.13-slim AS builder
COPY --from=astral/uv:0.11.32 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependências antes do código: mudar o código não reinstala tudo.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev

FROM python:3.13-slim
RUN useradd --system --no-create-home pdv
WORKDIR /app
COPY --from=builder /app /app
COPY alembic.ini ./
COPY migrations ./migrations
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER pdv
CMD ["python", "-m", "pdv_api.main"]
