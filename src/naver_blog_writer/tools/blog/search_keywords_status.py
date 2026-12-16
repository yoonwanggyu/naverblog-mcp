"""search_keywords_status: 백그라운드로 접수된 네이버 키워드·AI 브리핑 사전 검색 상태를 조회합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import search_keywords as core

ANNOTATIONS = ToolAnnotations(title="네이버 키워드 사전 검색 상태 조회", readOnlyHint=True, openWorldHint=False)


async def search_keywords_status(search_id: str | None = None, wait_seconds: int = 45) -> dict:
    """search_keywords가 반환한 search_id의 진행률과 완료 결과를 조회합니다.
    wait_seconds는 0~55초(기본 45초, 완료 시 즉시 반환). status가 running이면 같은 search_id로 완료(ready/blocked/failed)까지 조회하세요.
    완료되면 summary.report_markdown(검색 키워드 목록·검색 결과 표·AI 브리핑 분석·추천 키워드)을 사용자에게 보고한 뒤,
    협찬 글은 키워드 조합 제목으로 바로 진행하고 비협찬 글은 실제 경험·이득을 되물어 확인하세요."""
    return await core.lookup_job(search_id=search_id, wait_seconds=wait_seconds)
