"""search_keywords_status: 백그라운드로 접수된 네이버 키워드·AI 브리핑 사전 검색 상태를 조회합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import search_keywords as core

ANNOTATIONS = ToolAnnotations(title="네이버 키워드 사전 검색 상태 조회", readOnlyHint=True, openWorldHint=False)


async def search_keywords_status(search_id: str | None = None, wait_seconds: int = 45) -> dict:
    """search_keywords가 반환한 search_id의 진행률과 완료 결과를 조회합니다.
    wait_seconds는 0~55초(기본 45초, 완료 시 즉시 반환). status가 running이면 같은 search_id로 완료(ready/blocked/failed)까지 조회하세요."""
    return await core.lookup_job(search_id=search_id, wait_seconds=wait_seconds)
