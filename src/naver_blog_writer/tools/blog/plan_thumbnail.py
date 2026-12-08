"""plan_thumbnail: 대표 이미지 기반 썸네일 디자인을 제안·확인받고 Canva MCP 제작 브리프와 일회용 업로드 URL을 준비합니다."""

from __future__ import annotations

import asyncio
from typing import Any

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import thumbnail as core

ANNOTATIONS = ToolAnnotations(
    title="썸네일 기획 · Canva 업로드 준비",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)


async def plan_thumbnail(
    source_path: str,
    title_lines: list[str],
    topic: str = "맛집",
    subtitle: str = "",
    badge_text: str = "",
    style_id: str | None = None,
    is_collection: bool = False,
    user_confirmed: bool = False,
) -> dict[str, Any]:
    """사용자가 지정한 대표 이미지로 Canva 썸네일을 만들기 전 반드시 2단계 확인을 수행합니다.

    - 임의 생성 금지: 1단계(user_confirmed=False, 기본)에서는 터널이나 제작을 시작하지 않고
      주제별 추천 디자인·문구·대안 스타일 목록과 함께 STOP_AND_ASK_USER_CONFIRMATION을 반환합니다.
      반드시 사용자에게 "이 문구와 스타일로 진행할까요?"라고 되물어 확인을 받으세요.
    - 2단계(user_confirmed=True): 사용자가 승인(또는 문구·스타일 수정)한 뒤 호출하면,
      GPS가 제거된 대표사진 1장용 cloudflared 일회용 HTTPS URL(120초·최대 5회 GET 자동 종료, 동일 사진 재호출 시 기존 터널 재사용으로 429 방지)과
      Canva MCP 제작 브리프를 반환합니다.
    - Canva MCP 호출 시 미로그인/인증 오류가 발생하면 즉시 중단하고
      "Claude Desktop 설정 → 커넥터(Connectors)에서 Canva 계정에 로그인(연결)한 뒤 '로그인 완료'라고 답해 주세요"라고 안내하세요.
    - 사용자가 Canva에서 최종 확인·수정을 마친 뒤에는 Canva MCP의 export-design 결과 URL을
      import_canva_thumbnail(export_url=...)로 받아 write_post의 첫 번째 image 블록(대표사진)에 넣습니다.
    """
    checked_path, clean_lines, clean_sub, clean_badge = await asyncio.to_thread(
        core.validate_thumbnail_inputs,
        source_path,
        title_lines,
        subtitle,
        badge_text,
    )
    style = core.resolve_style(topic, style_id=style_id, is_collection=is_collection)

    if not user_confirmed:
        return core.build_thumbnail_proposal(
            source_path=checked_path,
            topic=topic,
            style=style,
            title_lines=clean_lines,
            subtitle=clean_sub,
            badge_text=clean_badge,
        )

    tunnel_info = await asyncio.to_thread(core.start_oneshot_photo_tunnel_sync, checked_path)
    canva_prompt = core.build_canva_prompt(
        topic=topic,
        style=style,
        title_lines=clean_lines,
        subtitle=clean_sub,
        badge_text=clean_badge,
    )
    return {
        "status": "ready_for_canva",
        "action_required": "CREATE_IN_CANVA_MCP_AND_WAIT_USER_APPROVAL",
        "source_path": str(checked_path),
        "style": {"style_id": style.style_id, "name": style.name, "summary": style.summary},
        "copy": {"title_lines": clean_lines, "subtitle": clean_sub, "badge_text": clean_badge},
        "tunnel": tunnel_info,
        "canva_prompt": canva_prompt,
        "canva_steps": [
            (
                "1) Canva MCP의 upload-asset-from-url에 tunnel.upload_url을 넘겨 대표사진 asset_id를 받습니다."
                if tunnel_info.get("upload_url")
                else "1) cloudflared 일회용 URL을 열지 못했으므로 Canva 디자인 틀 생성 후 사용자가 대표사진을 드래그해 넣도록 안내합니다."
            ),
            "2) Canva MCP(generate-design / create-design-from-candidate 및 필요 시 편집 트랜잭션)로 실제 로그인된 사용자 Canva 계정에 1080x1080 편집 가능한 썸네일을 만들고 Canva 편집 링크를 전달합니다(Claude 아티팩트 생성 금지).",
            "3) 만약 Canva MCP에서 인증/로그인 오류가 나면 즉시 멈추고 'Claude Desktop 설정 → 커넥터(Connectors)에서 Canva 계정에 로그인(연결)한 뒤 로그인 완료라고 답해 주세요'라고 요청합니다.",
            "4) 사용자가 Canva 링크에서 문구·디자인을 직접 확인·수정하고 '캔바 완료'라고 답하면, Canva MCP export-design(PNG/JPG)으로 다운로드 URL을 받아 import_canva_thumbnail(export_url=...)을 호출해 블로그 대표사진에 연결합니다.",
        ],
    }
