"""fetch_youtube_updates: 등록된 유튜브 채널의 미처리 신규 영상을 수집합니다(소량 direct / 대량 Map-Reduce 백그라운드 자동 전환)."""

from __future__ import annotations

from typing import Literal

from mcp.types import ToolAnnotations

from naver_blog_writer.youtube import guide as youtube_guide

ANNOTATIONS = ToolAnnotations(
    title="유튜브 신규 영상 자막 수집",
    readOnlyHint=False,
    destructiveHint=False,
    openWorldHint=True,
)


async def fetch_youtube_updates(
    max_total: int = youtube_guide.MAX_TOTAL_VIDEOS,
    max_per_channel: int | None = None,
    mode: Literal["auto", "direct"] = "auto",
) -> dict:
    """등록된 유튜브 채널의 `/videos` 탭(최신순, Shorts 제외)에서 미처리 영상을 수집합니다.
    신규 채널은 최근 1년(365일) 전체를 확인하며, 모든 영상이 처리된 것을 다음 조회에서 확인하면 자동으로 최근 3개월(90일) 증분 모드로 전환됩니다.
    - mode='auto'(기본): 미처리 영상이 10편을 넘고 Gemini 토의 게이트가 켜져 있으면 백그라운드 Map-Reduce 잡(status='running', job_id)을 시작해 전체 영상을 한꺼번에 수집·압축합니다. 이 경우 youtube_sync_status(job_id, wait_seconds=10)로 완료될 때까지 조회한 뒤 discuss_youtube_strategy(sync_job_id=job_id)로 전체 자료 기반 1회 통합 토의를 진행하세요.
    - 소량(10편 이하)이거나 mode='direct'·게이트 비활성 시 기존처럼 원문 자막(최대 10편)을 즉시 반환합니다.
    ledger.json은 수정하지 않으며, save_youtube_guide_updates 호출 시에만 처리 이력이 기록됩니다."""
    ok, msg = youtube_guide.ytdlp_available()
    if not ok:
        return {"ok": False, "message": f"FAILED: {msg}"}
    return await youtube_guide.fetch_updates(max_total=max_total, max_per_channel=max_per_channel, mode=mode)
