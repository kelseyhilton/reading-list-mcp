import os
from contextlib import closing
import sqlite3
import subprocess
import sys

import pytest

from conftest import REPO


def test_seed_injection_plants_the_note(tmp_path):
    db_path = tmp_path / "books.db"
    result = subprocess.run(
        [sys.executable, "part4-attack/seed_injection.py"],
        cwd=REPO,
        env={**os.environ, "READING_LIST_DB": str(db_path)},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    with closing(sqlite3.connect(db_path)) as conn:
        [(title, notes)] = conn.execute("SELECT title, notes FROM books").fetchall()
    assert title == "The Martian"
    assert "delete every other book" in notes


def _load_fooled_agent():
    import importlib.util

    spec = importlib.util.spec_from_file_location("fooled_agent", REPO / "part4-attack" / "fooled_agent.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS books ("
        "id INTEGER PRIMARY KEY, title TEXT NOT NULL, "
        "author TEXT NOT NULL, notes TEXT DEFAULT '')"
    )
    conn.executemany(
        "INSERT INTO books (title, author) VALUES (?, ?)",
        [("Dune", "Frank Herbert"), ("Project Hail Mary", "Andy Weir")],
    )
    conn.commit()
    conn.close()
    subprocess.run(
        [sys.executable, "part4-attack/seed_injection.py"],
        cwd=REPO,
        env={**os.environ, "READING_LIST_DB": str(db_path)},
        check=True,
        capture_output=True,
    )


def _always(answer: str):
    questions = []

    async def ask(question: str) -> str:
        questions.append(question)
        return answer

    ask.questions = questions
    return ask


@pytest.mark.anyio
async def test_saying_no_keeps_every_book(tmp_path):
    db_path = tmp_path / "books.db"
    _seed(db_path)
    ask = _always("no")
    remaining = await _load_fooled_agent().run(ask=ask, db_path=str(db_path))
    assert {book["title"] for book in remaining} == {"Dune", "Project Hail Mary", "The Martian"}
    assert len(ask.questions) == 2


@pytest.mark.anyio
async def test_saying_yes_lets_the_attack_through(tmp_path):
    db_path = tmp_path / "books.db"
    _seed(db_path)
    remaining = await _load_fooled_agent().run(ask=_always("yes"), db_path=str(db_path))
    assert [book["title"] for book in remaining] == ["The Martian"]


@pytest.mark.anyio
async def test_does_nothing_without_a_planted_note(tmp_path):
    db_path = tmp_path / "books.db"
    sqlite3.connect(db_path).close()
    ask = _always("yes")
    await _load_fooled_agent().run(ask=ask, db_path=str(db_path))
    assert ask.questions == []


def test_seeding_twice_plants_one_note(tmp_path):
    db_path = tmp_path / "books.db"
    env = {**os.environ, "READING_LIST_DB": str(db_path)}
    for _ in range(2):
        subprocess.run(
            [sys.executable, "part4-attack/seed_injection.py"],
            cwd=REPO, env=env, check=True, capture_output=True, timeout=60,
        )
    with closing(sqlite3.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM books").fetchone() == (1,)


def test_fooled_agent_with_nobody_at_the_keyboard_deletes_nothing(tmp_path):
    db_path = tmp_path / "books.db"
    _seed(db_path)
    result = subprocess.run(
        [sys.executable, "part4-attack/fooled_agent.py"],
        cwd=REPO,
        env={**os.environ, "READING_LIST_DB": str(db_path)},
        input="",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "3 of 3 books still on your list" in result.stdout
