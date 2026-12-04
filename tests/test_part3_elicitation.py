import mcp_types as types
import pytest

from conftest import books, connect, text
from mcp.shared.exceptions import MCPError

pytestmark = pytest.mark.anyio


def answer_with(action: str, confirm: bool | None = None):
    """An elicitation callback that plays the user: accept (with a yes/no), decline or cancel."""
    questions = []

    async def callback(context, params):
        questions.append(params.message)
        if action == "accept":
            return types.ElicitResult(action="accept", content={"confirm": confirm})
        return types.ElicitResult(action=action)

    callback.questions = questions
    return callback


async def add_dune(client) -> int:
    await client.call_tool("add_book", {"title": "Dune", "author": "Frank Herbert"})
    return books(await client.call_tool("search_books", {"query": "Dune"}))[0]["id"]


async def test_claude_cannot_fill_in_the_answer(db_path):
    async with connect("part3-elicitation", db_path, elicitation_callback=answer_with("cancel")) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert set(tools["delete_book"].input_schema["properties"]) == {"book_id"}


async def test_yes_deletes(db_path):
    user = answer_with("accept", confirm=True)
    async with connect("part3-elicitation", db_path, elicitation_callback=user) as client:
        book_id = await add_dune(client)
        result = await client.call_tool("delete_book", {"book_id": book_id})
        assert text(result) == f"Deleted book {book_id}."
        assert books(await client.call_tool("search_books", {"query": "Dune"})) == []
    assert user.questions == ["Delete 'Dune' from your reading list?"]


@pytest.mark.parametrize(
    "action, confirm",
    [("accept", False), ("decline", None), ("cancel", None)],
)
async def test_anything_but_yes_keeps_the_book(db_path, action, confirm):
    async with connect("part3-elicitation", db_path, elicitation_callback=answer_with(action, confirm)) as client:
        book_id = await add_dune(client)
        result = await client.call_tool("delete_book", {"book_id": book_id})
        assert text(result) == "Not deleted: the user didn't confirm."
        assert len(books(await client.call_tool("search_books", {"query": "Dune"}))) == 1


async def test_client_that_cannot_ask_cannot_delete(db_path):
    """A client with no way to ask the user (no elicitation support) gets an error, not a delete."""
    async with connect("part3-elicitation", db_path) as client:
        book_id = await add_dune(client)
        with pytest.raises(MCPError):
            await client.call_tool("delete_book", {"book_id": book_id})
        assert len(books(await client.call_tool("search_books", {"query": "Dune"}))) == 1


async def test_missing_book_does_not_ask_the_user(db_path):
    user = answer_with("accept", confirm=True)
    async with connect("part3-elicitation", db_path, elicitation_callback=user) as client:
        result = await client.call_tool("delete_book", {"book_id": 999})
    assert text(result) == "No book with id 999."
    assert user.questions == []
