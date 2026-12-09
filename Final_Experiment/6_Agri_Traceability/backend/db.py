"""
6_Agri_Traceability - MariaDB Connection Helper (PyMySQL)
---------------------------------------------------------
Reads connection settings from environment variables (or `.env` if present):
  DB_HOST     (default: 127.0.0.1)
  DB_PORT     (default: 3306)
  DB_USER     (default: agri_user)
  DB_PASSWORD (default: agri_pass_2026!)
  DB_NAME     (default: agri_traceability)
"""

from datetime import date, datetime
from decimal import Decimal
import os
from typing import Any, Optional

import pymysql
from pymysql.cursors import DictCursor

try:
    from dotenv import load_dotenv

    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    _PROJECT_DIR = os.path.abspath(os.path.join(_BASE_DIR, ".."))
    for _env_path in (os.path.join(_PROJECT_DIR, ".env"), os.path.join(_BASE_DIR, ".env")):
        if os.path.isfile(_env_path):
            load_dotenv(_env_path, override=False)
except ImportError:
    pass

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "agri_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "agri_pass_2026!")
DB_NAME = os.getenv("DB_NAME", "agri_traceability")


def get_connection(use_database: bool = True) -> pymysql.connections.Connection:
    """Open a new MariaDB connection returning rows as dicts."""
    kwargs: dict[str, Any] = {
        "host": os.getenv("DB_HOST", DB_HOST),
        "port": int(os.getenv("DB_PORT", str(DB_PORT))),
        "user": os.getenv("DB_USER", DB_USER),
        "password": os.getenv("DB_PASSWORD", DB_PASSWORD),
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "connect_timeout": 8,
        "autocommit": False,
    }
    if use_database:
        kwargs["database"] = os.getenv("DB_NAME", DB_NAME)
    return pymysql.connect(**kwargs)


def _normalize_value(val: Any) -> Any:
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, Decimal):
        return float(val)
    return val


def normalize_row(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    return {k: _normalize_value(v) for k, v in row.items()}


def normalize_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: _normalize_value(v) for k, v in r.items()} for r in rows]
