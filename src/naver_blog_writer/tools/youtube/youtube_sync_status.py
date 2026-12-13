"""youtube_sync_status: 백그라운드 유튜브 전체 수집·압축 잡의 진행 상태와 완료 결과를 조회합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.youtube import sync_job as youtube_sync_job

ANNOTATIONS = ToolAnnotations(
    title="유튜브 전체 수집 상태 조회",
    readOnlyHint=True,
    openWorldHint=False,
)


async def youtube_sync_status(job_id: str | None = None, wait_seconds: int = 45) -> dict:
    """fetch_youtube_updates 대량 수집·압축 작업의 상태를 조회합니다(ID 생략 시 최근 작업, wait_seconds 0~55초·완료 시 즉시 반환).
    running이면 같은 job_id로 재조회. ready면 discuss_youtube_strategy(sync_job_id=job_id) → save_youtube_guide_updates 순으로 저장. unknown이면 fetch_youtube_updates() 재호출로 이어서 재개."""
    return await youtube_sync_job.status(job_id, wait_seconds)
