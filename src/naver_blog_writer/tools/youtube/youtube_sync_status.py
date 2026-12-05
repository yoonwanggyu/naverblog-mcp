"""youtube_sync_status: 백그라운드 유튜브 전체 수집·압축 잡의 진행 상태와 완료 결과를 조회합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.youtube import sync_job as youtube_sync_job

ANNOTATIONS = ToolAnnotations(
    title="유튜브 전체 수집 상태 조회",
    readOnlyHint=True,
    openWorldHint=False,
)


async def youtube_sync_status(job_id: str | None = None, wait_seconds: int = 10) -> dict:
    """fetch_youtube_updates가 대량 미처리 영상에 대해 시작한 Map-Reduce 백그라운드 수집·압축 작업의 상태와 결과를 조회합니다(ID 생략 시 최근 작업).
    running이면 같은 job_id로 조회를 반복합니다.
    ready면 블로그 관련 영상 전체의 압축 요약집(digests)이 반환되므로 discuss_youtube_strategy(sync_job_id=job_id)로 1회 통합 토의를 진행한 뒤 save_youtube_guide_updates(sync_job_id=job_id, ...)로 한 번에 저장하세요.
    unknown(서버 재시작 또는 만료)이면 이미 압축된 영상이 digests.json(7일 TTL)에 남아 있으므로 fetch_youtube_updates()를 다시 호출해 이어서 재개하세요."""
    return await youtube_sync_job.status(job_id, wait_seconds)
