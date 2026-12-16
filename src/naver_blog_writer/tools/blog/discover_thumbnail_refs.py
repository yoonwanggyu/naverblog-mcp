"""discover_thumbnail_refs: 6안이 마음에 안 들 때 네이버 검색 SERP에서 썸네일 예시 10개를 찾아 보여 주고, 선택 시 구글 드라이브 '썸네일 예시' 폴더에 저장합니다."""

from __future__ import annotations

import asyncio
import json

from mcp.server.fastmcp import Image as MCPImage
from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import thumbnail_refs as core
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session

ANNOTATIONS = ToolAnnotations(
    title="웹 썸네일 레퍼런스 10개 검색 · 저장",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)


async def discover_thumbnail_refs(
    topic: str = "맛집",
    query: str | None = None,
    search_id: str | None = None,
    select_index: int | None = None,
) -> dict | list | str:
    """1단계 6안이 마음에 안 들어 사용자가 '다시 추천해 줘 / 새 디자인 찾아줘'라고 할 때 사용합니다.

    - 조회 모드(select_index 미지정): 네이버 검색 SERP(타인 블로그 본문 미열람)에서 주제별 썸네일 참고 예시 최대 10개를 수집해
      5×2 번호표 비교 시트를 macOS 미리보기(Preview)로 띄우고 search_id를 반환합니다(READ_OTHER_BLOGS=false 또는 차단 시 plan_thumbnail(reroll=True) 폴백 안내).
    - 선택·저장 모드(search_id + select_index=1~10): 사용자가 고른 번호의 예시를 구글 드라이브 기존 '썸네일 예시' 폴더에 다음 순번으로 저장하고,
      Claude가 구도·이모지·색감을 직접 분석할 수 있도록 512px 이미지를 함께 반환합니다.
      이후 plan_thumbnail(..., user_confirmed=True, reference_image_path=saved_reference_path)로 내 사진(2~4장 개별 에셋)과 내 문구로 Canva에 제작하세요.
    """
    if select_index is not None:
        if not search_id or not search_id.strip():
            raise ValueError("레퍼런스 번호(select_index)를 선택할 때는 직전 조회의 search_id를 함께 전달하세요.")
        saved = await asyncio.to_thread(core.save_reference_to_gdrive_sync, search_id, int(select_index))
        preview_jpeg = saved.pop("preview_jpeg")
        return [
            json.dumps(saved, ensure_ascii=False, indent=2),
            MCPImage(data=preview_jpeg, format="jpeg"),
        ]

    try:
        async with browser_session() as (_ctx, page):
            return await core.search_naver_thumbnail_refs(page, topic=topic, query=query)
    except ProfileBusyError as e:
        return f"FAILED {e}"
    except Exception as e:
        return f"FAILED 웹 썸네일 레퍼런스 검색 실패: {e}"
