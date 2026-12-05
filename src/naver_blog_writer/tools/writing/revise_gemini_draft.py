"""수정 토의 결과로 Gemini 2차 집필 요청."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council, gemini_writer

from ... import config

ANNOTATIONS = ToolAnnotations(title="Gemini 2차 집필", readOnlyHint=False, destructiveHint=False, openWorldHint=True)


async def revise_gemini_draft(packet_id: str, revision_plan: str, discussion_id: str | None = None) -> dict:
    """수정 토의(discuss_draft_revision → discussion_status)를 마친 뒤, 양측이 합의한 수정 방향(revision_plan)으로 Gemini에게 2차 원고를 맡깁니다.
    같은 자료 묶음(사진 전체)과 1차 원고·점검 결과가 함께 전달되고, Gemini 집필은 묶음당 2차까지입니다. gemini_draft_status로 조회합니다.
    EDITORIAL_DISCUSSION=true면 이 묶음의 수정 토의 discussion_id가 필수입니다(토의가 실패했으면 Claude 의견을 revision_plan으로 진행)."""
    summary = None
    if config.EDITORIAL_DISCUSSION:
        status, feedback = editorial_council.verify_for_revision(discussion_id, packet_id)
        summary = {"status": status, "feedback": feedback}
    return await gemini_writer.start_revision(packet_id, revision_plan, summary)
