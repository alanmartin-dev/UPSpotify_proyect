"""Specs de la máquina y versiones, para documentar cada fase y experimento."""

import os
import platform
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import psutil

PACKAGES = (
    "sqlalchemy", "psycopg", "pgvector", "numpy", "scipy", "nltk", "langdetect",
    "fastapi", "uvicorn", "sentence-transformers", "torch", "faster-whisper", "ctranslate2", "av",
)


def _cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def _os_name() -> str:
    os_release = Path("/etc/os-release")
    if os_release.exists():
        for line in os_release.read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
    return platform.platform()


def _packages() -> dict[str, str]:
    found = {}
    for name in PACKAGES:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            pass
    return found


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def collect_env() -> dict:
    return {
        "cpu": {
            "model": _cpu_model(),
            "physical_cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
        },
        "ram_gb": round(psutil.virtual_memory().total / 1024**3, 1),
        "os": {"name": _os_name(), "kernel": platform.release(), "arch": platform.machine()},
        "in_docker": Path("/.dockerenv").exists(),
        "docker_image": os.environ.get("IMAGE_TAG"),
        "python": platform.python_version(),
        "packages": _packages(),
        "git_commit": _git_commit(),
    }
