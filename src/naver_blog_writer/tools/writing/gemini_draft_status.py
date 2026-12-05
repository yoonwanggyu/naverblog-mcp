"""Gemini 문안 생성 상태·결과 조회."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import gemini_writer

ANNOTATIONS = ToolAnnotations(title="Gemini 문안 조회", readOnlyHint=True, openWorldHint=False)


async def gemini_draft_status(generation_id: str | None = None, wait_seconds: int = 10) -> dict:
    """prepare_writing_packet(gemini 모드)이 시작한 Gemini 문안을 generation_id로 회수합니다. ID 생략 시 현재 서버의 최근 생성입니다.
    running이면 같은 ID로 조회만 반복합니다. ready면 원고(draft)와 서버 점검(review: critical 치명, minor 경미), attempt(1차/2차)가 옵니다.
    1차 원고에 문제가 있으면 Claude가 고치지 말고 discuss_draft_revision → revise_gemini_draft로 2차 집필을 맡깁니다(next 안내).
    2차 원고는 경미한 문제를 그대로 두고 치명 항목만 고쳐 저장합니다. 네이버 저장 상태는 draft_status로 확인합니다.
    failed면 다시 요청하지 말고 fallback 안내대로 같은 packet_id를 read_writing_packet으로 읽어 Claude가 직접 씁니다."""
    return await gemini_writer.status(generation_id, wait_seconds)
