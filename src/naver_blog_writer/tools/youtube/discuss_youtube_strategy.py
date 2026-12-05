"""discuss_youtube_strategy: 유튜브 요약·정리 전 Claude ↔ Gemini 최대 3라운드 수익화 전문가 토의 도구."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council
from naver_blog_writer.core.writing.editorial_council import YoutubeStrategyProposal

ANNOTATIONS = ToolAnnotations(
    title="유튜브 수익화 전략 토의",
    readOnlyHint=False,
    destructiveHint=False,
    openWorldHint=True,
)


async def discuss_youtube_strategy(
    proposal: YoutubeStrategyProposal | None = None,
    sync_job_id: str | None = None,
    discussion_id: str | None = None,
    claude_response: str | None = None,
) -> dict:
    """수집한 유튜브 자막 또는 전체 요약집(sync_job_id)에서 방문자 증가·수익화에 진짜 효과 있는 핵심을 1차 선별 단계부터 누락 없이 발굴하기 위해 Claude와 Gemini(AGY_MODEL)가 최대 3라운드 공동 토의합니다.
    - Round 1 (소량 direct 모드): proposal(영상 제목·원문 자막 발췌·기존 항목, initial_summary는 선택 메모)만 전달합니다.
    - Round 1 (대량 Map-Reduce 완료 후): youtube_sync_status가 ready로 돌려준 sync_job_id만 전달합니다(서버가 전체 요약집을 직접 조립해 1회 통합 토의 시작).
    - Round 2~3 (조율 필요 시): discussion_id와 claude_response(수용·반론·수정안)만 전달합니다.
    접수 즉시 discussion_id를 반환하므로 discussion_status(discussion_id, wait_seconds=10)로 결과를 조회하세요."""
    if discussion_id:
        if proposal is not None or sync_job_id is not None:
            raise ValueError("Round 2~3에는 proposal이나 sync_job_id 대신 discussion_id와 claude_response만 전달하세요.")
        return await editorial_council.start_round2(discussion_id, claude_response or "", expected_stage="youtube")
    if proposal is not None and sync_job_id is not None:
        raise ValueError("Round 1에는 proposal(소량 direct)과 sync_job_id(전체 Map-Reduce) 중 하나만 전달하세요.")
    if sync_job_id is not None:
        return await editorial_council.start_youtube_reduce_round1(sync_job_id)
    if proposal is None:
        raise ValueError("Round 1에는 proposal 또는 sync_job_id를, Round 2~3에는 discussion_id와 claude_response를 전달하세요.")
    return await editorial_council.start_youtube_round1(proposal)
