"""글 작성 전 마케팅 토의 상태·결과 조회."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council

ANNOTATIONS = ToolAnnotations(title="블로그 전략 토의 조회", readOnlyHint=True, openWorldHint=False)


async def discussion_status(discussion_id: str | None = None, wait_seconds: int = 45) -> dict:
    """discuss_post_plan으로 시작한 Gemini 마케팅 토의 결과를 조회합니다(ID 생략 시 최근 토의, wait_seconds 0~55초·완료 시 즉시 반환).
    running이면 같은 ID로 재조회. ready면 agreed_plan 확정 또는 최대 2라운드 조율. failed면 자체 전략안으로 진행."""
    return await editorial_council.status(discussion_id, wait_seconds)
