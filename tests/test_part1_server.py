import pytest

from conftest import books, connect, text

pytestmark = pytest.mark.anyio


async def test_has_three_tools(db_path):
    async with connect("part1-server", db_path) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
    assert tools == {"search_books", "add_book", "delete_book"}


async def test_add_search_delete(db_path):
    async with connect("part1-server", db_path) as client:
        added = await client.call_tool("add_book", {"title": "Dune", "author": "Frank Herbert"})
        assert "Added 'Dune'" in text(added)

        found = books(await client.call_tool("search_books", {"query": "herbert"}))
        assert [book["title"] for book in found] == ["Dune"]

        deleted = await client.call_tool("delete_book", {"book_id": found[0]["id"]})
        assert text(deleted) == f"Deleted book {found[0]['id']}."
        assert books(await client.call_tool("search_books", {"query": "Dune"})) == []


async def test_delete_missing_book(db_path):
    async with connect("part1-server", db_path) as client:
        result = await client.call_tool("delete_book", {"book_id": 999})
    assert text(result) == "No book with id 999."


async def test_notes_are_searchable(db_path):
    async with connect("part1-server", db_path) as client:
        await client.call_tool(
            "add_book",
            {"title": "Project Hail Mary", "author": "Andy Weir", "notes": "best audiobook"},
        )
        found = books(await client.call_tool("search_books", {"query": "audiobook"}))
    assert found[0]["title"] == "Project Hail Mary"


async def test_search_returns_every_match(db_path):
    async with connect("part1-server", db_path) as client:
        for title in ("Dune", "Dune Messiah", "Children of Dune"):
            await client.call_tool("add_book", {"title": title, "author": "Frank Herbert"})
        found = books(await client.call_tool("search_books", {"query": "dune"}))
    assert len(found) == 3


@pytest.mark.parametrize("query, expected", [("100%", ["100% Pure"]), ("_", ["snake_case"])])
async def test_wildcard_characters_are_searched_literally(db_path, query, expected):
    async with connect("part1-server", db_path) as client:
        for title in ("100% Pure", "snake_case", "Dune"):
            await client.call_tool("add_book", {"title": title, "author": "Someone"})
        found = books(await client.call_tool("search_books", {"query": query}))
    assert [book["title"] for book in found] == expected


async def test_unusual_titles_round_trip(db_path):
    titles = ["O'Brien's \"Quotes\"", "日本語のタイトル", "'; DROP TABLE books; --"]
    async with connect("part1-server", db_path) as client:
        for title in titles:
            await client.call_tool("add_book", {"title": title, "author": "Someone"})
        found = books(await client.call_tool("search_books", {"query": ""}))
    assert [book["title"] for book in found] == titles


@pytest.mark.parametrize("title, author", [("", "Someone"), ("Dune", "   ")])
async def test_blank_title_or_author_is_rejected(db_path, title, author):
    async with connect("part1-server", db_path) as client:
        result = await client.call_tool("add_book", {"title": title, "author": author})
        assert result.is_error
        assert books(await client.call_tool("search_books", {"query": ""})) == []
