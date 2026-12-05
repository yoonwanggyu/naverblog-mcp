"""글 작성 전 마케팅 토의 상태·결과 조회."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import editorial_council

ANNOTATIONS = ToolAnnotations(title="블로그 전략 토의 조회", readOnlyHint=True, openWorldHint=False)


async def discussion_status(discussion_id: str | None = None, wait_seconds: int = 10) -> dict:
    """discuss_post_plan으로 시작한 Gemini 마케팅 토의 결과를 조회합니다(ID 생략 시 최근 토의).
    running이면 같은 ID로 조회만 반복합니다. ready면 의견을 검토해 바로 agreed_plan을 확정하거나,
    쟁점 조율이 필요하면 1회에 한해 Round 2를 진행합니다(최대 2라운드). failed면 재요청하지 말고 자체 전략안으로 진행합니다."""
    return await editorial_council.status(discussion_id, wait_seconds)
