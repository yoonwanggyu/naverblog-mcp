"""글 작성 전 Claude ↔ Gemini 마케팅·구성 토의 시작 및 2라운드 조율 도구."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council
from naver_blog_writer.core.writing.editorial_council import DiscussionProposal

ANNOTATIONS = ToolAnnotations(title="블로그 전략 토의 요청", readOnlyHint=False, destructiveHint=False, openWorldHint=True)


async def discuss_post_plan(
    proposal: DiscussionProposal | None = None,
    discussion_id: str | None = None,
    claude_response: str | None = None,
) -> dict:
    """글감 수집 후 prepare_writing_packet 전에 Claude와 Gemini가 마케팅·구성 전략을 토의합니다(최대 2라운드, 사진 미전달).
    Round 1은 proposal(초기 전략안 + guide/place/review 참조 + 텍스트 관찰 요약)만 넣어 호출하고,
    협찬·체험단 글은 proposal.is_sponsored=True로 전달해 순수 검색 키워드 조합 제목 트랙을 활성화하세요(비협찬 글은 사전에 사용자에게 되물어 확인한 실제 경험을 user_updates에 담아 전달).
    Round 2 조율이 필요할 때만 discussion_id와 claude_response(수용·반론·수정안)를 넣어 호출합니다.
    접수 즉시 discussion_id를 반환하므로 discussion_status(discussion_id, wait_seconds=45)로 결과를 조회합니다."""
    if discussion_id:
        if proposal is not None:
            raise ValueError("Round 2에는 proposal 대신 discussion_id와 claude_response만 전달하세요.")
        return await editorial_council.start_round2(discussion_id, claude_response or "", expected_stage="plan")
    if proposal is None:
        raise ValueError("Round 1에는 proposal을, Round 2에는 discussion_id와 claude_response를 전달하세요.")
    return await editorial_council.start_round1(proposal)
