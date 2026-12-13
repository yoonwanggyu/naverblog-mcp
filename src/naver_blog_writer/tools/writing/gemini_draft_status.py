"""Gemini 문안 생성 상태·결과 조회."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import gemini_writer

ANNOTATIONS = ToolAnnotations(title="Gemini 문안 조회", readOnlyHint=True, openWorldHint=False)


async def gemini_draft_status(generation_id: str | None = None, wait_seconds: int = 45) -> dict:
    """prepare_writing_packet(gemini 모드)의 Gemini 원고 결과를 조회합니다(ID 생략 시 최근 작업, wait_seconds 0~55초·완료 시 즉시 반환).
    running이면 같은 ID로 재조회. 1차 원고에 문제가 있으면 discuss_draft_revision → revise_gemini_draft로 2차 집필, 2차는 치명 항목만 critical_edits로 수정. failed면 read_writing_packet으로 대체 작성."""
    return await gemini_writer.status(generation_id, wait_seconds)
