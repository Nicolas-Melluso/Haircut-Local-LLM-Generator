import sys


MIN_PYTHON = (3, 10)


def ensure_python_version() -> None:
    if sys.version_info < MIN_PYTHON:
        required = f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}"
        current = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        raise SystemExit(
            f"Python {required}+ requerido. Version actual: {current}. "
            "Activa el entorno correcto antes de ejecutar."
        )


ensure_python_version()

from server import run_server


if __name__ == "__main__":
    run_server()
