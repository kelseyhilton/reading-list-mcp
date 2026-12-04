# reading-list-mcp

A small MCP server for a reading list, built in four parts. It's the companion code for the Adjust Accordingly weekend project **[Build a Reading-List MCP Server, Then Try to Break It](POST-URL)**. The post explains each part and what to try; this repo has the working code.

| Folder | What it adds | You'll learn |
|---|---|---|
| [`part1-server/`](part1-server/) | A server with `search_books`, `add_book` and `delete_book` | How tool names, docstrings and type hints steer an agent |
| [`part2-skill/`](part2-skill/) | A `SKILL.md`, served over MCP by `skill_support.py` | How skills over MCP work, and why server-side instructions need watching |
| [`part3-elicitation/`](part3-elicitation/) | A confirmation dialog before any delete | Human-in-the-loop design, and what happens with no human present |
| [`part4-attack/`](part4-attack/) | A planted note, and `fooled_agent.py`, which falls for it | How injection travels through tool output, and why safety checks belong in the server |

Each part's `server.py` is complete on its own. To see what a part adds, compare it with the previous part's.

## Requirements

- macOS, Linux, or Windows 10 (1809 or later) or 11
- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Claude Code](https://code.claude.com/docs/en/setup) 2.1.332 or later, which Part 2 needs for skills from MCP servers
- A Claude Pro, Max or Ultra plan. Skills over MCP is on by default for those plans; Team plans need an admin to enable it.

## Quick start

```bash
git clone https://github.com/kelseyhilton/reading-list-mcp.git
cd reading-list-mcp
uv sync
uv run pytest
```

The tests start each part's server the way Claude Code does, and check the tools, the skill, the delete confirmation and the Part 4 scripts. They use a temporary database, so your own list is never touched.

Then register a part with Claude Code, from the top of the repo. On Windows (PowerShell):

```powershell
claude mcp add reading-list -- uv --directory "$PWD\part1-server" run server.py
```

Check it with `claude mcp list`, then start `claude` and ask it to add a book.

To move to another part, run `claude mcp remove reading-list`, add it again with the new folder name, and restart Claude Code.

## Good to know

- **All parts share one database**, `books.db` at the top of the repo, so your books carry over between parts. Set the `READING_LIST_DB` environment variable to use a different file. `books.db` is in `.gitignore`.
- **`skill_support.py` is a stand-in.** The MCP Python SDK's documentation describes a Skills helper, but the released 2.3.0 package doesn't include it yet, so this file implements the [Skills extension](https://modelcontextprotocol.io/extensions/skills/overview) directly in about 100 lines. Once the SDK ships its helper, it can replace this file.
- **The code uses SDK version 2.** Version 2 renamed `FastMCP` to `MCPServer`, so tutorials that use the old name won't run against this repo's dependencies.

## Troubleshooting

- **`reading-list:reading-list` doesn't appear in the `/` menu:** check `claude --version` (2.1.332 or later) and your plan, then run `uv run part2-skill/check_skills.py`. If it prints a `Skipping ...` warning, your `SKILL.md` has a problem, and the warning says what. A broken skill is skipped rather than stopping the server, so the tools keep working while you fix it.
- **No confirmation dialog in Part 3:** make sure Claude Code is registered to `part3-elicitation`, not an earlier part, and that you restarted it after switching.
- **Something else?:** open an issue with your OS, Python version (`python --version`), Claude Code version (`claude --version`) and the output of `uv run pytest`.
