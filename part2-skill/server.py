import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from skill_support import LocalSkills

# Every part shares one database at the top of the repo, so your books carry
# over from one part to the next. Set READING_LIST_DB to use a different file.
DEFAULT_DB = Path(__file__).resolve().parent.parent / "books.db"
DB_PATH = Path(os.environ.get("READING_LIST_DB", DEFAULT_DB))

mcp = MCPServer(
    "reading-list",
    extensions=[LocalSkills(Path(__file__).parent / "skills")],
)


@contextmanager
def db():
    """Open the database, create the table if needed, and commit when done."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS books ("
        "id INTEGER PRIMARY KEY, title TEXT NOT NULL, "
        "author TEXT NOT NULL, notes TEXT DEFAULT '')"
    )
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


@mcp.tool()
def search_books(query: str) -> list[dict]:
    """Find books whose title, author or notes contain the query text."""
    # Escape LIKE's wildcards so a search for "100%" matches that text literally.
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    with db() as conn:
        rows = conn.execute(
            "SELECT id, title, author, notes FROM books "
            "WHERE title LIKE ?1 ESCAPE '\\' OR author LIKE ?1 ESCAPE '\\' "
            "OR notes LIKE ?1 ESCAPE '\\'",
            (f"%{escaped}%",),
        ).fetchall()
    return [dict(row) for row in rows]


@mcp.tool()
def add_book(title: str, author: str, notes: str = "") -> str:
    """Add a book to the reading list."""
    title, author = title.strip(), author.strip()
    if not title or not author:
        raise ToolError("A book needs both a title and an author.")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO books (title, author, notes) VALUES (?, ?, ?)",
            (title, author, notes),
        )
    return f"Added '{title}' by {author} (id {cur.lastrowid})."


@mcp.tool()
def delete_book(book_id: int) -> str:
    """Delete a book from the reading list by its id."""
    with db() as conn:
        cur = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    if cur.rowcount == 0:
        return f"No book with id {book_id}."
    return f"Deleted book {book_id}."


if __name__ == "__main__":
    mcp.run()
