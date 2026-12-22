"""Gera o openapi.json. Com --check, só confere se o arquivo versionado está em dia."""

import json
import sys
from pathlib import Path

from pydantic import PostgresDsn

from pdv_api.app import create_app
from pdv_api.config.env import Env

OPENAPI_FILE = Path(__file__).parent.parent / "openapi.json"


def render() -> str:
    # O contrato não depende do banco: esta URL nunca é usada para conectar.
    env = Env(database_url=PostgresDsn("postgresql+psycopg://nao-usado/nao-usado"))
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
