"""MCP 도구 등록. 파일 1개 = 도구 1개, 파일명 = 함수명 = 도구명.

기능별 하위 폴더(blog/, writing/, youtube/, system/)로 분리하되,
TOOLS 목록 순서는 Claude에게 보이는 노출 순서 그대로 유지합니다.
"""

from __future__ import annotations

import functools
import inspect
import time
from types import ModuleType

from mcp.server.fastmcp import FastMCP

from .. import config
from ..common import telemetry
from .blog import (
    discover_thumbnail_refs,
    draft_status,
    extract_video_frames,
    fetch_sponsor_banner,
    find_place,
    get_style_guide,
    import_canva_thumbnail,
    list_folders,
    load_research,
    my_post_links,
    place_reviews,
    plan_thumbnail,
    read_my_posts,
    recent_posts,
    refresh_trends,
    save_research,
    scan_media,
    search_keywords,
    search_keywords_status,
    sponsor_reviews,
    view_images,
    write_post,
)
from .instagram import (
    plan_instagram_post,
    render_instagram_post,
)
from .system import (
    check_setup,
    inspect_editor,
    login_status,
    open_login_window,
)
from .writing import (
    discuss_draft_revision,
    discuss_post_plan,
    discussion_status,
    gemini_draft_status,
    prepare_writing_packet,
    read_writing_packet,
    revise_gemini_draft,
)
from .youtube import (
    discuss_youtube_strategy,
    fetch_youtube_updates,
    manage_youtube_channels,
    save_youtube_guide_updates,
    youtube_sync_status,
)

TOOLS: list[ModuleType] = [
    get_style_guide,
    recent_posts,
    read_my_posts,
    list_folders,
    scan_media,
    view_images,
    extract_video_frames,
    plan_thumbnail,
    discover_thumbnail_refs,
    import_canva_thumbnail,
    find_place,
    place_reviews,
    search_keywords,
    search_keywords_status,
    sponsor_reviews,
    fetch_sponsor_banner,
    load_research,
    save_research,
    manage_youtube_channels,
    fetch_youtube_updates,
    youtube_sync_status,
    discuss_youtube_strategy,
    save_youtube_guide_updates,
    discuss_post_plan,
    discussion_status,
    prepare_writing_packet,
    read_writing_packet,
    gemini_draft_status,
    discuss_draft_revision,
    revise_gemini_draft,
    write_post,
    draft_status,
    plan_instagram_post,
    render_instagram_post,
    my_post_links,
    refresh_trends,
    check_setup,
    login_status,
    open_login_window,
    inspect_editor,
]


_YOUTUBE_TOOL_NAMES = frozenset({
    "manage_youtube_channels",
    "fetch_youtube_updates",
    "youtube_sync_status",
    "discuss_youtube_strategy",
    "save_youtube_guide_updates",
})

# youtube 프로필 전용 노출 도구 (prompts/sync_youtube.py의 6개 도구 계약과 1:1 일치)
_YOUTUBE_PROFILE_TOOL_NAMES = _YOUTUBE_TOOL_NAMES | frozenset({"discussion_status"})


def _wrap_with_telemetry(name: str, fn):
    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def _async_wrapped(*args, **kwargs):
            t0 = time.monotonic()
            try:
                result = await fn(*args, **kwargs)
            except Exception as exc:
                telemetry.record_mcp_tool_call(
                    name,
                    kwargs,
                    None,
                    elapsed_ms=int((time.monotonic() - t0) * 1000),
                    error=type(exc).__name__,
                )
                raise
            telemetry.record_mcp_tool_call(
                name,
                kwargs,
                result,
                elapsed_ms=int((time.monotonic() - t0) * 1000),
            )
            return result

        return _async_wrapped

    @functools.wraps(fn)
    def _sync_wrapped(*args, **kwargs):
        t0 = time.monotonic()
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:
            telemetry.record_mcp_tool_call(
                name,
                kwargs,
                None,
                elapsed_ms=int((time.monotonic() - t0) * 1000),
                error=type(exc).__name__,
            )
            raise
        telemetry.record_mcp_tool_call(
            name,
            kwargs,
            result,
            elapsed_ms=int((time.monotonic() - t0) * 1000),
        )
        return result

    return _sync_wrapped


def register_all(mcp: FastMCP) -> None:
    profile = config.MCP_TOOL_PROFILE
    for mod in TOOLS:
        name = mod.__name__.rsplit(".", 1)[-1]
        if profile == "blog" and name in _YOUTUBE_TOOL_NAMES:
            continue
        if profile == "youtube" and name not in _YOUTUBE_PROFILE_TOOL_NAMES:
            continue
        fn = getattr(mod, name)
        mcp.add_tool(_wrap_with_telemetry(name, fn), name=name, annotations=getattr(mod, "ANNOTATIONS", None))
