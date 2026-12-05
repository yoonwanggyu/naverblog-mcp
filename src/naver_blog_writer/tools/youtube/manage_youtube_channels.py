"""manage_youtube_channels: 유튜브 블로그 전략 수집 대상 채널을 조회·추가·삭제합니다."""

from __future__ import annotations

from typing import Literal

from mcp.types import ToolAnnotations

from naver_blog_writer.youtube import guide as youtube_guide

ANNOTATIONS = ToolAnnotations(
    title="유튜브 참고 채널 관리",
    readOnlyHint=False,
    destructiveHint=False,
    openWorldHint=True,
)


async def manage_youtube_channels(
    action: Literal["list", "add", "remove"] = "list",
    url: str | None = None,
) -> dict:
    """유튜브 수집 대상 채널 목록을 조회·추가·삭제합니다. 최초 실행 시 @블퇴기가 기본 등록됩니다.
    채팅창(일반 채팅·예약 채팅 모두)에서 유튜브 링크를 주면 action='add', url='...'로 바로 등록되며 재시작이 필요 없습니다."""
    if action == "list":
        channels = youtube_guide.load_channels(seed_default=True)
        return {"channels": channels, "count": len(channels)}
    if action == "add":
        if not (url and url.strip()):
            raise ValueError("추가할 유튜브 채널 링크나 @핸들을 url에 입력하세요.")
        return await youtube_guide.add_channel(url)
    if action == "remove":
        if not (url and url.strip()):
            raise ValueError("삭제할 유튜브 채널 링크, @핸들, 또는 채널명을 url에 입력하세요.")
        return youtube_guide.remove_channel(url)
    raise ValueError(f"지원하지 않는 action입니다: {action}. list, add, remove 중 하나를 사용하세요.")
