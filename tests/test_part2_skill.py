import hashlib
import subprocess
import sys
from typing import Any

import mcp_types as types
import pytest
from pydantic import RootModel

from conftest import REPO, connect
from mcp.shared.exceptions import MCPError

pytestmark = pytest.mark.anyio

SKILL_URI = "skill://reading-list/SKILL.md"


class AnyResult(RootModel[dict[str, Any]]):
    pass


class GetSkillParams(types.RequestParams):
    uri: str


class ListSkills(types.Request[types.PaginatedRequestParams, str]):
    method: str = "skills/list"
    params: types.PaginatedRequestParams = types.PaginatedRequestParams()


class GetSkill(types.Request[GetSkillParams, str]):
    method: str = "skills/get"
    params: GetSkillParams


async def test_advertises_skills_extension(db_path):
    async with connect("part2-skill", db_path) as client:
        extensions = client.server_capabilities.extensions or {}
        assert "io.modelcontextprotocol/skills" in extensions
        assert client.server_capabilities.resources is not None


async def test_skill_manifest_matches_served_file(db_path):
    async with connect("part2-skill", db_path) as client:
        listing = (await client.session.send_request(ListSkills(), AnyResult)).root
        assert "ttlMs" in listing and "cacheScope" in listing
        [skill] = listing["skills"]
        assert skill["uri"] == SKILL_URI
        assert skill["frontmatter"]["name"] == "reading-list"
        assert skill["frontmatter"]["description"]

        served = (await client.read_resource(SKILL_URI)).contents[0]
        assert served.mime_type == "text/markdown"
        data = served.text.encode("utf-8")
        [manifest] = skill["resources"]
        assert manifest["digest"] == "sha256:" + hashlib.sha256(data).hexdigest()
        assert manifest["size"] == len(data)


async def test_get_skill(db_path):
    async with connect("part2-skill", db_path) as client:
        got = await client.session.send_request(GetSkill(params=GetSkillParams(uri=SKILL_URI)), AnyResult)
        assert got.root["skill"]["uri"] == SKILL_URI

        with pytest.raises(MCPError):
            await client.session.send_request(
                GetSkill(params=GetSkillParams(uri="skill://nope/SKILL.md")), AnyResult
            )


async def test_tools_still_work(db_path):
    async with connect("part2-skill", db_path) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
    assert tools == {"search_books", "add_book", "delete_book"}


def test_check_skills_script_runs_from_repo_root():
    result = subprocess.run(
        [sys.executable, "part2-skill/check_skills.py"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "Skill: skill://reading-list/SKILL.md" in result.stdout


def copy_part2(tmp_path, skill_md: bytes):
    """A copy of part2-skill with a different SKILL.md, so the real one is never changed."""
    import shutil

    folder = tmp_path / "part2-skill"
    shutil.copytree(REPO / "part2-skill", folder, ignore=shutil.ignore_patterns("__pycache__"))
    (folder / "skills" / "reading-list" / "SKILL.md").write_bytes(skill_md)
    return folder


@pytest.mark.parametrize(
    "label, skill_md",
    [
        ("windows line endings", b"---\r\nname: reading-list\r\ndescription: Notes\r\n---\r\n\r\nBody\r\n"),
        ("byte-order mark", "﻿---\nname: reading-list\ndescription: Notes\n---\n\nBody\n".encode()),
        ("quoted description", b'---\nname: reading-list\ndescription: "Notes"\n---\n\nBody\n'),
    ],
)
async def test_skill_survives_common_editor_quirks(tmp_path, db_path, label, skill_md):
    folder = copy_part2(tmp_path, skill_md)
    async with connect(folder, db_path) as client:
        [skill] = (await client.session.send_request(ListSkills(), AnyResult)).root["skills"]
        served = (await client.read_resource(SKILL_URI)).contents[0].text
    assert skill["frontmatter"] == {"name": "reading-list", "description": "Notes"}, label
    assert served.startswith("---\n"), label
    data = served.encode("utf-8")
    assert skill["resources"][0]["digest"] == "sha256:" + hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize(
    "skill_md",
    [
        b"# Forgot the header\n",
        b"---\nname: books\ndescription: Wrong folder name\n---\nBody\n",
        b"---\nname: reading-list\n---\nNo description\n",
        b"---\nname: reading-list\ndescription: Never closed\n",
    ],
)
async def test_broken_skill_is_skipped_and_tools_still_work(tmp_path, db_path, skill_md):
    folder = copy_part2(tmp_path, skill_md)
    async with connect(folder, db_path) as client:
        listing = (await client.session.send_request(ListSkills(), AnyResult)).root
        tools = {tool.name for tool in (await client.list_tools()).tools}
    assert listing["skills"] == []
    assert tools == {"search_books", "add_book", "delete_book"}
