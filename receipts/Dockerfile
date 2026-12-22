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
# O volume do SQLite herda o dono desta pasta. Sem isso, o usuário sem privilégio não grava.
RUN useradd --system --no-create-home pdv && mkdir /data && chown pdv /data
WORKDIR /app
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER pdv
CMD ["python", "-m", "pdv_receipts.main"]
