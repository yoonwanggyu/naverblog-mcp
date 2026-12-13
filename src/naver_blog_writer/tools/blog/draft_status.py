"""draft_status: 접수된 임시저장 작업의 진행 단계와 결과 조회."""

import json

from mcp.server.fastmcp import Image
from mcp.types import ToolAnnotations

from naver_blog_writer.core.editor import draft_jobs

from ... import config

ANNOTATIONS = ToolAnnotations(title="임시저장 작업 상태", readOnlyHint=True, openWorldHint=False)


async def draft_status(job_id: str | None = None, wait_seconds: int | None = None) -> list:
    """write_post 작업의 진행 단계·검증·임시저장 결과를 조회합니다(ID 생략 시 최근 작업 즉시 확인).
    wait_seconds는 0~55초(job_id 지정 시 기본 45초 롱폴링·완료 시 즉시 반환, ID 생략 시 기본 0초). running이면 같은 ID로 재조회. saved만 저장 성공."""
    effective_wait = (45 if job_id else 0) if wait_seconds is None else wait_seconds
    if not 0 <= effective_wait <= 55:
        raise ValueError("wait_seconds는 0~55초입니다.")
    state, shot = await draft_jobs.lookup(job_id, effective_wait)
    out = [json.dumps(state, ensure_ascii=False)]
    if shot and config.RETURN_ERROR_SCREENSHOT:
        out.append(Image(data=shot, format="png"))
    return out
