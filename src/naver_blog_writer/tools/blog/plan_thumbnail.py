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
    show_all_styles: bool = False,
    open_preview: bool = True,
) -> dict[str, Any]:
    """사용자가 지정한 대표 이미지로 Canva 썸네일을 만들기 전 반드시 3단계 확인 절차를 수행합니다.

    - 1단계(user_confirmed=False, 기본): 터널이나 Canva 제작을 시작하지 않고, 실제 대표사진에 추천 3종(show_all_styles=True면 7종 전체)
      스타일과 제안 문구를 입힌 시각 비교 시트를 로컬에서 생성해 macOS 미리보기(Preview) 창으로 띄운 뒤 STOP_AND_ASK_USER_CONFIRMATION을 반환합니다.
      반드시 사용자에게 예시 번호(1~3안)와 문구를 확인받으세요.
    - 2단계(user_confirmed=True): 사용자가 스타일과 문구를 확정한 뒤 호출하면,
      GPS가 제거된 대표사진 1장용 cloudflared 일회용 HTTPS URL(120초·최대 5회 GET 자동 종료, 동일 사진 재호출 시 기존 터널 재사용으로 429 방지)과
      Canva MCP 제작 브리프를 반환합니다.
    - Canva MCP로 제작을 마친 직후에는 반드시 현재 턴을 중단하고 사용자에게 Canva 편집 링크를 보여 주어 최종 검토('캔바 완료')를 받으세요.
      같은 턴에서 export-design이나 import_canva_thumbnail을 미리 호출하면 안 됩니다.
    - Canva MCP 호출 시 미로그인/인증 오류가 발생하면 즉시 중단하고
      "Claude Desktop 설정 → 커넥터(Connectors)에서 Canva 계정에 로그인(연결)한 뒤 '로그인 완료'라고 답해 주세요"라고 안내하세요.
    - 3단계: 사용자가 Canva에서 직접 확인·수정한 뒤 '캔바 완료'라고 답하면 Canva MCP export-design 결과 URL을
      import_canva_thumbnail(export_url=..., user_approved_final=True)로 받아 해당 글의 '썸네일/' 하위 폴더에 자동 저장하고
      write_post의 첫 번째 image 블록(대표사진)에 넣습니다.
    """
    checked_path, clean_lines, clean_sub, clean_badge = await asyncio.to_thread(
        core.validate_thumbnail_inputs,
        source_path,
        title_lines,
        subtitle,
        badge_text,
    )
    await asyncio.to_thread(core.save_last_plan_sync, checked_path)
    candidates = core.recommend_style_candidates(
        topic,
        style_id=style_id,
        is_collection=is_collection,
        show_all=show_all_styles,
    )
    style = candidates[0]

    if not user_confirmed:
        preview_path = await asyncio.to_thread(
            core.render_style_preview_sheet_sync,
            checked_path,
            candidates,
            clean_lines,
            clean_sub,
            clean_badge,
        )
        preview_opened = (
            await asyncio.to_thread(core.open_preview_in_macos_sync, preview_path)
            if open_preview
            else False
        )
        return core.build_thumbnail_proposal(
            source_path=checked_path,
            topic=topic,
            style=style,
            title_lines=clean_lines,
            subtitle=clean_sub,
            badge_text=clean_badge,
            candidate_styles=candidates,
            preview_sheet_path=preview_path,
            preview_opened=preview_opened,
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
            "4) [필수 중단] Canva 디자인을 만든 직후에는 같은 턴에서 export-design이나 import_canva_thumbnail을 호출하지 말고 반드시 멈추어 사용자에게 Canva 편집 링크를 보여 주고 최종 점검을 요청합니다.",
            "5) 사용자가 Canva 링크에서 문구·배치·배경을 직접 확인·수정하고 '캔바 완료'라고 답한 다음 턴에만 Canva MCP export-design(PNG/JPG)으로 다운로드 URL을 받아 import_canva_thumbnail(export_url=..., user_approved_final=True)을 호출하세요(자동으로 글 폴더의 '썸네일/' 하위 폴더에 저장되고 블로그 대표사진에 연결됩니다).",
        ],
    }
