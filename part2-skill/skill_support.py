"""Serve SKILL.md files from a local folder using the MCP Skills extension."""

import hashlib
import sys
from pathlib import Path
from typing import Any

from mcp_types import PaginatedRequestParams, RequestParams

from mcp.server.mcpserver import Extension, MethodBinding, ResourceBinding
from mcp.server.mcpserver.resources import TextResource
from mcp.shared.exceptions import MCPError

INVALID_PARAMS = -32602
CACHE = {"ttlMs": 60_000, "cacheScope": "private"}


class GetSkillParams(RequestParams):
    uri: str


def parse_frontmatter(text: str) -> dict[str, str]:
    """Read the simple `key: value` lines between the opening `---` markers."""
    if not text.startswith("---"):
        raise ValueError("it must start with a --- line, then name and description")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("its header needs a closing --- line")
    fields = {}
    for line in parts[1].strip().splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]  # drop matching quotes, as YAML would
        fields[key.strip()] = value
    return fields


def load_skill(skill_md: Path) -> tuple[dict[str, Any], TextResource]:
    # utf-8-sig drops the byte-order mark some Windows editors add.
    text = skill_md.read_text(encoding="utf-8-sig")
    data = text.encode("utf-8")
    frontmatter = parse_frontmatter(text)
    name = skill_md.parent.name
    if frontmatter.get("name") != name:
        raise ValueError(f"its name must match its folder, '{name}'")
    if not frontmatter.get("description"):
        raise ValueError("it needs a description")
    uri = f"skill://{name}/SKILL.md"
    entry = {
        "uri": uri,
        "frontmatter": frontmatter,
        "resources": [
            {
                "uri": uri,
                "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
                "size": len(data),
            }
        ],
    }
    resource = TextResource(uri=uri, name=f"{name}/SKILL.md", mime_type="text/markdown", text=text)
    return entry, resource


def load_skills(folder: Path) -> list[tuple[dict[str, Any], TextResource]]:
    """Load every valid skill. A broken one is skipped with a warning, so the tools still work."""
    loaded = []
    for skill_md in sorted(folder.glob("*/SKILL.md")):
        try:
            loaded.append(load_skill(skill_md))
        except (ValueError, UnicodeDecodeError) as error:
            print(f"Skipping {skill_md}: {error}", file=sys.stderr)
    return loaded


class LocalSkills(Extension):
    identifier = "io.modelcontextprotocol/skills"

    def __init__(self, folder: Path) -> None:
        loaded = load_skills(folder)
        self.entries = {entry["uri"]: entry for entry, _ in loaded}
        self.files = [resource for _, resource in loaded]

    def resources(self):
        return [ResourceBinding(r) for r in self.files]

    def methods(self):
        async def list_skills(ctx, params: PaginatedRequestParams):
            return {"skills": list(self.entries.values()), **CACHE}

        async def get_skill(ctx, params: GetSkillParams):
            if params.uri not in self.entries:
                raise MCPError(code=INVALID_PARAMS, message=f"Unknown skill: {params.uri}")
            return {"skill": self.entries[params.uri], **CACHE}

        return [
            MethodBinding("skills/list", PaginatedRequestParams, list_skills),
            MethodBinding("skills/get", GetSkillParams, get_skill),
        ]
