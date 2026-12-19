"""MCP 프롬프트 등록. 파일 1개 = 프롬프트 1개, 파일명 = 함수명 = 프롬프트명.

Claude Desktop에서는 입력창의 + 메뉴(또는 / 명령)에서 고를 수 있습니다.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.prompts import Prompt

from .. import config
from . import insta, research, sync_youtube, write

PROMPTS = [write, research, insta, sync_youtube]


def register_all(mcp: FastMCP) -> None:
    profile = config.MCP_TOOL_PROFILE
    for mod in PROMPTS:
        name = mod.__name__.rsplit(".", 1)[-1]
        if profile == "blog" and name == "sync_youtube":
            continue
        if profile == "youtube" and name != "sync_youtube":
            continue
        mcp.add_prompt(Prompt.from_function(getattr(mod, name), name=name, title=getattr(mod, "TITLE", None)))
