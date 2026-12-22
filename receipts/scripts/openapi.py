"""Gera o openapi.json. Com --check, só confere se o arquivo versionado está em dia."""

import json
import sys
from pathlib import Path

from pydantic import AmqpDsn

from pdv_receipts.app import create_app
from pdv_receipts.env import Env

OPENAPI_FILE = Path(__file__).parent.parent / "openapi.json"


def render() -> str:
    # O contrato não depende da fila nem do banco: estes endereços nunca são usados.
    env = Env(rabbitmq_url=AmqpDsn("amqp://nao-usado"), database_path=Path("nao-usado"))
    return json.dumps(create_app(env).openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    if "--check" not in sys.argv[1:]:
        OPENAPI_FILE.write_text(render(), encoding="utf-8", newline="\n")
        return 0
    if OPENAPI_FILE.exists() and OPENAPI_FILE.read_text(encoding="utf-8") == render():
        return 0
    print("openapi.json desatualizado. Rode: uv run scripts/openapi.py")
    return 1


if __name__ == "__main__":
    sys.exit(main())
