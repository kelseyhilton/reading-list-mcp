"""Shared helpers: run each part's server over stdio, against a throwaway database."""

import os
import sys
from pathlib import Path

import pytest

from mcp import Client, StdioServerParameters

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def db_path(tmp_path):
    """A fresh database for each test, so your real books.db is never touched."""
    return tmp_path / "books.db"


def connect(part: str | Path, db_path: Path, **client_options) -> Client:
    """Start `<part>/server.py` the way Claude Code would: as a subprocess over stdio.

    `part` is a folder name in the repo, or a path to a copy of one.
    """
    folder = part if isinstance(part, Path) else REPO / part
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(folder / "server.py")],
        env={**os.environ, "READING_LIST_DB": str(db_path)},
    )
    return Client(server, **client_options)


def text(result) -> str:
    return result.content[0].text


def books(result) -> list[dict]:
    """search_books returns a list, which arrives as structured content."""
    return (result.structured_content or {}).get("result", [])
