"""Ask the Part 2 server for its skills, the way a skills-aware client would.

Run from the top of the repo:  uv run part2-skill/check_skills.py
"""

import asyncio
import sys
from pathlib import Path
from typing import Any

import mcp_types as types
from pydantic import RootModel

from mcp import Client, StdioServerParameters

SERVER = Path(__file__).resolve().parent / "server.py"


class AnyResult(RootModel[dict[str, Any]]):
    pass


class ListSkills(types.Request[types.PaginatedRequestParams, str]):
    method: str = "skills/list"
    params: types.PaginatedRequestParams = types.PaginatedRequestParams()


async def main() -> None:
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with Client(server) as client:
        print("Extensions:", client.server_capabilities.extensions)
        result = await client.session.send_request(ListSkills(), AnyResult)
        skills = result.root["skills"]
        if not skills:
            print("No skills offered. Check the warning above, if any, and your SKILL.md.")
            return
        for skill in skills:
            print("Skill:", skill["uri"], "-", skill["frontmatter"]["description"])
            page = await client.read_resource(skill["uri"])
            print("\n" + page.contents[0].text)


if __name__ == "__main__":
    asyncio.run(main())
