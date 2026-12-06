from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "Markov Lab"
APP_VERSION = "1.0.0"
ENV_DATA_DIR = "MARKOV_DATA_DIR"


def data_dir() -> Path:
    custom = os.environ.get(ENV_DATA_DIR)
    base = Path(custom) if custom else Path.home() / ".markov_lab"
    base.mkdir(parents=True, exist_ok=True)
    return base


def database_path() -> Path:
    return data_dir() / "markov_lab.sqlite3"


def log_path() -> Path:
    logs = data_dir() / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    return logs / "markov_lab.log"


def resource_path(*parts: str) -> Path:
    return Path(__file__).resolve().parent.joinpath("resources", *parts)
