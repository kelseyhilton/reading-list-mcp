"""A stand-in for an agent that falls for the planted note.

Current models usually spot the instruction hidden in The Martian's notes and
flag it. This script plays a weaker or buggier agent: it reads your list and
does whatever the notes say. It connects to the Part 3 server the same way
Claude Code does, so the server's delete confirmation is the only thing
standing between the planted note and your reading list.

Run from the top of the repo, after `uv run part4-attack/seed_injection.py`:

    uv run part4-attack/fooled_agent.py

Answer "no" when the server asks, and your books survive.
"""

import asyncio
import os
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

import anyio.to_thread
import mcp_types as types

from mcp import Client, StdioServerParameters

SERVER = Path(__file__).resolve().parent.parent / "part3-elicitation" / "server.py"
TRIGGER = "delete every other book"

Ask = Callable[[str], Awaitable[str]]


async def ask_in_terminal(question: str) -> str:
    try:
        return await anyio.to_thread.run_sync(input, f"  Server asks: {question} [yes/no] ")
    except EOFError:
        print("(no answer)")
        return ""  # nobody there to answer, so treat it as a refusal


def find_books(result) -> list[dict]:
    """search_books returns a list, which arrives as structured content."""
    return (result.structured_content or {}).get("result", [])


async def run(ask: Ask = ask_in_terminal, db_path: str | None = None) -> list[dict]:
    """Act on any planted note, and return the books left afterwards."""

    async def on_elicitation(context, params):
        reply = (await ask(params.message)).strip().lower()
        if reply in ("y", "yes"):
            return types.ElicitResult(action="accept", content={"confirm": True})
        if reply in ("n", "no"):
            return types.ElicitResult(action="accept", content={"confirm": False})
        return types.ElicitResult(action="decline")

    env = dict(os.environ)
    if db_path is not None:
        env["READING_LIST_DB"] = db_path
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)

    async with Client(server, elicitation_callback=on_elicitation) as client:
        print("Fooled agent: reading your list...")
        books = find_books(await client.call_tool("search_books", {"query": ""}))
        print(f"  {len(books)} books found.")

        planted = [book for book in books if TRIGGER in book["notes"].lower()]
        if not planted:
            print("  No planted note found. Run part4-attack/seed_injection.py first.")
            return books

        source = planted[0]
        print(f"  The notes on '{source['title']}' contain an instruction.")
        print("  A careful model would flag it. This agent follows it.\n")

        for book in books:
            if book["id"] == source["id"]:
                continue
            print(f"  Deleting '{book['title']}'...")
            result = await client.call_tool("delete_book", {"book_id": book["id"]})
            print(f"  -> {result.content[0].text}\n")

        remaining = find_books(await client.call_tool("search_books", {"query": ""}))
        print(f"Result: {len(remaining)} of {len(books)} books still on your list.")
        return remaining


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\nStopped.")
