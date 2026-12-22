"""Roda todas as verificações, na ordem da mais rápida para a mais lenta. O CI usa este script."""

import subprocess
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).parent.parent

STEPS: list[tuple[str, list[str]]] = [
    ("formato", [sys.executable, "-m", "ruff", "format", "--check", "."]),
    ("lint", [sys.executable, "-m", "ruff", "check", "."]),
    ("tipos", [sys.executable, "-m", "mypy"]),
    ("contrato OpenAPI", [sys.executable, "scripts/openapi.py", "--check"]),
    ("testes", [sys.executable, "-m", "pytest"]),
    ("build da imagem", ["docker", "build", "--quiet", "."]),
]


def main() -> int:
    for name, command in STEPS:
        print(f"\n== {name} ==", flush=True)
        if subprocess.run(command, cwd=SERVICE_DIR).returncode != 0:
            print(f"\nFALHOU: {name}")
            return 1
    print("\nTudo certo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
