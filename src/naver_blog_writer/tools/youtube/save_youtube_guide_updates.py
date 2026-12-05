"""save_youtube_guide_updates: 토의·선별된 유튜브 핵심 항목을 검증 저장하고 youtube_guide.md/youtube_issues.md를 갱신합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council
from naver_blog_writer.youtube import guide as youtube_guide
from naver_blog_writer.youtube import sync_job as youtube_sync_job
from naver_blog_writer.youtube.guide import YoutubeItemInput

ANNOTATIONS = ToolAnnotations(
    title="유튜브 가이드·이슈 저장",
    readOnlyHint=False,
    destructiveHint=False,
    openWorldHint=False,
)


def _merge_unique(a: list[str] | None, b: list[str] | None) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for grp in (a or (), b or ()):
        for item in grp:
            if item and item not in seen:
                seen.add(item)
                out.append(item)
    return out


async def save_youtube_guide_updates(
    processed_video_ids: list[str] | None = None,
    items: list[YoutubeItemInput] | None = None,
    no_transcript_ids: list[str] | None = None,
    failed_videos: list[dict[str, str]] | None = None,
    discussion_id: str | None = None,
    sync_job_id: str | None = None,
) -> dict:
    """선별된 유튜브 핵심 항목(guide/issue, 120자 이내)을 저장하고 youtube_guide.md(최대 20개)·youtube_issues.md(최대 12개)를 갱신합니다.
    같은 topic_key 또는 replaces_id가 겹치면 오래된 항목을 교체하고, 상한 초과 시 오래된 순으로 자동 삭제한 뒤 변경 요약(추가·교체·삭제)을 반환합니다.
    Map-Reduce 전체 수집(sync_job_id)을 거쳤으면 sync_job_id를 넘기세요: 처리 완료(relevant+irrelevant)·자막없음 영상 ID가 ledger에 자동 병합되고 digests.json에서 정리됩니다(일시 실패 영상은 ledger에 넣지 않고 보고에만 남겨 다음 조회에서 재시도하며, 잔여 미처리가 10편 이하로 줄어 direct 모드가 되면 기존 2회 실패 정책으로 영구 정리됩니다).
    discuss_youtube_strategy를 거쳤으면 discussion_id를 함께 넘겨 토의 라운드와 모델 메타를 보고에 남깁니다."""
    # 서버 측 실제 방어선: YoutubeItemInput(extra=forbid)과 youtube_guide.save_updates가 길이·필드 화이트리스트·replaces_id를 검증합니다.
    disc_meta = editorial_council.verify_for_youtube(discussion_id) if discussion_id else None
    merged_processed = list(processed_video_ids or [])
    merged_no_transcript = list(no_transcript_ids or [])
    sync_failed_report: list[dict[str, str]] = []
    if sync_job_id:
        job_res = youtube_sync_job.get_completed(sync_job_id)
        merged_processed = _merge_unique(job_res.get("processed_video_ids"), merged_processed)
        merged_no_transcript = _merge_unique(job_res.get("no_transcript_ids"), merged_no_transcript)
        # Map-Reduce 잡의 일시 실패 영상은 ledger.failed에 기록하지 않고 보고에만 남겨 다음 조회에서 재시도합니다.
        sync_failed_report = list(job_res.get("failed_videos") or [])

    dumped = [it.model_dump() for it in (items or [])]
    result = youtube_guide.save_updates(
        processed_video_ids=merged_processed,
        items=dumped,
        no_transcript_ids=merged_no_transcript,
        failed_videos=failed_videos,
        discussion_meta=disc_meta,
    )
    if sync_failed_report:
        result["retryable_failed_videos"] = sync_failed_report
    return result
