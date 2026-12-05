"""Gemini 1차 원고를 두고 Claude ↔ Gemini 수정 토의(최대 2라운드, 사진 미전달)."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council, gemini_writer, writing_packet

ANNOTATIONS = ToolAnnotations(title="1차 원고 수정 토의", readOnlyHint=False, destructiveHint=False, openWorldHint=True)


async def discuss_draft_revision(
    packet_id: str | None = None,
    claude_notes: str | None = None,
    discussion_id: str | None = None,
    claude_response: str | None = None,
) -> dict:
    """Gemini 1차 원고의 점검 결과(review)에 문제가 있으면, Claude가 직접 고치지 말고 이 도구로 Gemini와 수정 방향을 토의합니다.
    Round 1은 packet_id와 claude_notes(서버 점검에 대한 판단, 사실 오류, 고칠 곳과 살릴 곳)를 넣고,
    Round 2 조율이 필요할 때만 discussion_id와 claude_response를 넣습니다(최대 2라운드). 결과는 discussion_status로 조회하고,
    합의한 수정 방향(revision_plan)으로 revise_gemini_draft를 호출하면 Gemini가 2차 원고를 씁니다."""
    if discussion_id:
        if packet_id or claude_notes:
            raise ValueError("Round 2에는 discussion_id와 claude_response만 전달하세요.")
        return await editorial_council.start_round2(discussion_id, claude_response or "", expected_stage="revision")
    if not packet_id:
        raise ValueError("Round 1에는 packet_id와 claude_notes를, Round 2에는 discussion_id와 claude_response를 전달하세요.")
    packet = writing_packet.touch(packet_id)
    first = gemini_writer.first_result(packet_id)
    return await editorial_council.start_revision_round1(packet_id, packet.text, first["draft"]["copy"], first["review"], claude_notes or "")
