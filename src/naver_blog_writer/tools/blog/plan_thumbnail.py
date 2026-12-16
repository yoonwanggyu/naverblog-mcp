"""plan_thumbnail: 대표 이미지 기반 반반 6안(선호 3 + 역동/조합 3 · 다중사진 2~3안) 제안 및 Canva 멀티 시안 브리프 · 2~4장 개별 에셋 터널을 준비합니다."""

from __future__ import annotations

import asyncio

from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import thumbnail as core

ANNOTATIONS = ToolAnnotations(
    title="대표 썸네일 기획 · 멀티 시안 브리프",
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
    style_ids: list[str] | None = None,
    is_collection: bool = False,
    custom_design_note: str = "",
    extra_source_paths: list[str] | None = None,
    reference_image_path: str | None = None,
    compose_split: bool = False,
    reroll: bool = False,
    show_all_styles: bool = False,
    user_confirmed: bool = False,
) -> dict:
    """사용자가 지정한 대표 사진으로 네이버 블로그 1080×1080 썸네일을 기획·확인하고 Canva MCP 제작 정보를 준비합니다.

    - 반드시 2단계 확인 흐름으로 호출합니다:
      1단계(user_confirmed=False): 대표 사진과 같은 글 폴더의 보조 사진(2장 이상일 때 자동 선별)으로
      **반반 6안(기존 선호 3안 + 역동·이모지·다중사진 신규/조합 3안, 폴더 사진 2장+ 시 다중사진 2~3안 포함)** 시각 비교 시트를
      로컬에서 생성해 macOS 미리보기(Preview)로 띄우고(외부 전송 없음, `STOP_AND_ASK_USER_CONFIRMATION`), 제안 문구·번호별 시안을 보여 준 뒤 확인을 받습니다.
      사용자가 마음에 안 들어 '다시 추천해 줘 / 새 디자인 찾아줘'라고 하면 우선 discover_thumbnail_refs로 웹 썸네일 레퍼런스 10개를 검색해 보여 주고,
      외부 검색 불가 시 `reroll=True`로 이전 안을 제외한 새 6안을 생성합니다.
      특정 예시 번호는 `style_ids=["05", "19", "31"]`, 선호 17종 전체는 `show_all_styles=True`로 볼 수 있습니다.
      2단계(user_confirmed=True): 사용자가 1단계에서 고른 번호(단일 `style_id` 또는 복수 `style_ids` 최대 3개)와 문구를 확정한 뒤 호출합니다.
      다중 사진 스타일이 포함되면 1단계에서 확인된 `split_source_paths`를 반드시 `extra_source_paths`로 명시 전달하세요(2단계 자동 재수집 금지).
      단일 `cloudflared` 터널의 독립 192비트 난수 경로로 내 사진 2~4장을 **개별 원본 에셋(`tunnel.upload_assets`)**으로 올려
      Canva에서 사진별 위치·크롭·스티커 삭제를 자유롭게 수정할 수 있게 합니다(기존 합친 1장 폴백은 단일 스타일에 한해 `compose_split=True`).
      discover_thumbnail_refs에서 저장한 외부 레퍼런스대로 제작할 때는 `reference_image_path`를 전달하세요(터널 업로드 없이 브리프 참조 전용).
    - Canva MCP 제작 직후에는 반드시 멈추고 사용자에게 Canva 편집 링크(복수 선택 시 1~3개 전부)를 보여 주어 최종 검토('캔바 완료')를 받으세요.
      같은 턴에서 export-design이나 import_canva_thumbnail을 미리 호출하면 안 됩니다.
    - Canva MCP에서 로그인/인증 오류가 나면 Claude Desktop 설정 → 커넥터(Connectors)에서 Canva 계정에 로그인한 뒤
      '로그인 완료'라고 답해 달라고 안내하고 멈추세요(임의 아티팩트/로컬 이미지 대체 금지).
    - 사용자가 Canva에서 직접 수정 후 '캔바 완료'라고 답한 다음 턴에만 export-design URL을 받아
      import_canva_thumbnail(export_url=..., user_approved_final=True)로 해당 글의 '썸네일/' 하위 폴더에 자동 저장하고
      write_post의 첫 image 블록으로 배치합니다.
    """
    checked_path, clean_lines, clean_sub, clean_badge, clean_note = await asyncio.to_thread(
        core.validate_thumbnail_inputs,
        source_path,
        title_lines,
        subtitle,
        badge_text,
        custom_design_note,
    )
    await asyncio.to_thread(core.save_last_plan_sync, checked_path)

    if not user_confirmed:
        hist = await asyncio.to_thread(core.load_style_history_sync)
        recent_confirmed = hist.get("recent_confirmed", [])
        exclude_ids: set[str] = set()
        if reroll:
            exclude_ids = set(core.get_shown_styles_for_source_sync(checked_path, hist=hist))

        if extra_source_paths is not None:
            split_extras = await asyncio.to_thread(
                core.validate_extra_source_paths_sync,
                checked_path,
                extra_source_paths,
            )
        else:
            split_extras = await asyncio.to_thread(core.collect_sibling_photos_sync, checked_path)

        allow_multi = bool(split_extras)
        candidates, wrapped = core.recommend_style_candidates(
            topic=topic,
            style_id=style_id,
            style_ids=style_ids,
            is_collection=is_collection,
            show_all=show_all_styles,
            allow_multi_photo=allow_multi,
            exclude_ids=exclude_ids,
            recent_confirmed=recent_confirmed,
        )
        primary_style = candidates[0]
        await asyncio.to_thread(
            core.record_shown_styles_sync,
            checked_path,
            [s.style_id for s in candidates],
            reset=wrapped or not reroll,
        )

        preview_path = await asyncio.to_thread(
            core.render_style_preview_sheet_sync,
            checked_path,
            candidates,
            clean_lines,
            clean_sub,
            clean_badge,
            split_extras,
        )
        preview_opened = await asyncio.to_thread(core.open_preview_in_macos_sync, preview_path)
        proposal = core.build_thumbnail_proposal(
            source_path=checked_path,
            topic=topic,
            style=primary_style,
            title_lines=clean_lines,
            subtitle=clean_sub,
            badge_text=clean_badge,
            candidate_styles=candidates,
            split_source_paths=split_extras,
            custom_design_note=clean_note,
            preview_sheet_path=preview_path,
            preview_opened=preview_opened,
        )
        proposal["rerolled"] = bool(reroll)
        proposal["pool_wrapped"] = bool(wrapped)
        return proposal

    # 2단계: 선택 스타일 1~3개 확정 (복수 style_ids 지원 + 단일 style_id 하위 호환)
    selected_styles: list[core.ThumbnailStyle] = []
    seen_sids: set[str] = set()
    raw_ids: list[str] = []
    if style_ids:
        raw_ids.extend(x for x in style_ids if x and x.strip())
    if style_id and style_id.strip():
        raw_ids.insert(0, style_id.strip())
    for raw_sid in raw_ids:
        st = core.resolve_style(topic, style_id=raw_sid, is_collection=is_collection)
        if st.style_id not in seen_sids:
            seen_sids.add(st.style_id)
            selected_styles.append(st)
    if not selected_styles:
        selected_styles = [core.resolve_style(topic, style_id=None, is_collection=is_collection)]
    if len(selected_styles) > core.MAX_STAGE2_STYLES:
        raise ValueError(f"2단계에서 동시에 Canva로 제작할 스타일은 최대 {core.MAX_STAGE2_STYLES}개까지 선택할 수 있습니다.")
    if compose_split and len(selected_styles) > 1:
        raise ValueError("compose_split=True는 단일 스타일 하위 호환 전용입니다. 복수 스타일 제작 시에는 개별 에셋 모드(기본)를 사용하세요.")

    primary_style = selected_styles[0]
    checked_ref = await asyncio.to_thread(core.validate_reference_image_path_sync, reference_image_path)

    # 2단계 자동 재수집 금지: 다중 사진 스타일이 포함되면 extra_source_paths 명시 전달 필수
    confirmed_extra_paths = await asyncio.to_thread(
        core.validate_extra_source_paths_sync,
        checked_path,
        extra_source_paths,
    )
    any_multi = any(s.needs_multi_photos for s in selected_styles)
    if any_multi and not confirmed_extra_paths:
        multi_names = ", ".join(f"{s.name}({s.style_id})" for s in selected_styles if s.needs_multi_photos)
        raise ValueError(
            f"다중 사진 스타일({multi_names})을 확정할 때는 1단계에서 확인한 보조 사진 목록"
            "(split_source_paths)을 extra_source_paths로 명시해 주세요. "
            "미승인 사진의 외부 업로드를 막기 위해 2단계에서는 폴더를 자동 재수집하지 않습니다."
        )

    if any_multi:
        max_extra_needed = max(s.target_photo_count - 1 for s in selected_styles if s.needs_multi_photos)
        used_extra_paths = confirmed_extra_paths[:max_extra_needed]
    elif checked_ref is not None and confirmed_extra_paths:
        # 외부 레퍼런스가 다중 컷 구도일 때 사용자가 넘긴 보조 사진도 개별 에셋으로 함께 업로드 허용
        used_extra_paths = confirmed_extra_paths[: core.MAX_EXTRA_PHOTOS]
    else:
        used_extra_paths = []

    upload_individual = not compose_split
    tunnel_info = await asyncio.to_thread(
        core.start_oneshot_photo_tunnel_sync,
        checked_path,
        extra_paths=used_extra_paths or None,
        layout_mode=primary_style.layout_mode,
        upload_individual=upload_individual,
        compose_split=compose_split,
    )
    for st in selected_styles:
        await asyncio.to_thread(core.record_confirmed_style_sync, st.style_id)

    avail_photos = 1 + len(used_extra_paths)
    ref_name = checked_ref.name if checked_ref is not None else ""
    canva_briefs = core.build_canva_briefs(
        topic=topic,
        styles=selected_styles,
        title_lines=clean_lines,
        subtitle=clean_sub,
        badge_text=clean_badge,
        custom_design_note=clean_note,
        available_photo_count=avail_photos,
        upload_individual=upload_individual,
        reference_image_name=ref_name,
    )
    asset_cnt = len(tunnel_info.get("upload_assets") or [])
    if tunnel_info.get("upload_url"):
        step1_txt = (
            f"1) Canva MCP의 upload-asset-from-url로 tunnel.upload_assets의 개별 원본 사진 {asset_cnt}장 URL을 각각 업로드해 개별 asset_id를 받습니다."
            if asset_cnt >= 2
            else "1) Canva MCP의 upload-asset-from-url에 tunnel.upload_url을 넘겨 대표사진 asset_id를 받습니다."
        )
    else:
        step1_txt = "1) cloudflared 일회용 URL을 열지 못했으므로 Canva 디자인 틀 생성 후 사용자가 대표사진을 드래그해 넣도록 안내합니다."

    design_cnt = len(canva_briefs)
    step2_txt = (
        f"2) Canva MCP로 선택한 {design_cnt}개 시안(canva_briefs) 각각을 실제 로그인된 사용자 Canva 계정에 1080x1080 편집 가능한 디자인으로 만들고 편집 링크 {design_cnt}개를 나란히 전달합니다(Claude 아티팩트 생성 금지; 텍스트·이모지·스티커·개별 사진은 분리 레이어로 유지)."
        if design_cnt > 1
        else "2) Canva MCP(generate-design / create-design-from-candidate 및 필요 시 편집 트랜잭션)로 실제 로그인된 사용자 Canva 계정에 1080x1080 편집 가능한 썸네일을 만들고 Canva 편집 링크를 전달합니다(Claude 아티팩트 생성 금지; 텍스트·이모지·스티커·개별 사진은 분리 레이어로 유지)."
    )

    return {
        "status": "ready_for_canva",
        "action_required": "CREATE_IN_CANVA_MCP_AND_WAIT_USER_APPROVAL",
        "source_path": str(checked_path),
        "split_source_paths": [str(p) for p in used_extra_paths],
        "reference_image_path": str(checked_ref) if checked_ref is not None else None,
        "style": {
            "style_id": primary_style.style_id,
            "ref_no": primary_style.ref_no,
            "tier": primary_style.tier,
            "archetype": primary_style.archetype,
            "name": primary_style.name,
            "needs_multi_photos": primary_style.needs_multi_photos,
            "emoji_accents": list(primary_style.emoji_accents),
            "deco_mode": primary_style.deco_mode,
            "remix_sources": list(primary_style.remix_sources),
            "summary": primary_style.summary,
        },
        "selected_styles": [
            {
                "style_id": s.style_id,
                "name": s.name,
                "tier": s.tier,
                "archetype": s.archetype,
                "needs_multi_photos": s.needs_multi_photos,
                "target_photo_count": s.target_photo_count,
            }
            for s in selected_styles
        ],
        "copy": {
            "title_lines": clean_lines,
            "subtitle": clean_sub,
            "badge_text": clean_badge,
            "custom_design_note": clean_note,
        },
        "tunnel": tunnel_info,
        "canva_prompt": canva_briefs[0]["canva_prompt"],
        "canva_briefs": canva_briefs,
        "canva_steps": [
            step1_txt,
            step2_txt,
            "3) 만약 Canva MCP에서 인증/로그인 오류가 나면 즉시 멈추고 'Claude Desktop 설정 → 커넥터(Connectors)에서 Canva 계정에 로그인(연결)한 뒤 로그인 완료라고 답해 주세요'라고 요청합니다.",
            "4) [필수 중단] Canva 디자인을 만든 직후에는 같은 턴에서 export-design이나 import_canva_thumbnail을 호출하지 말고 반드시 멈추어 사용자에게 Canva 편집 링크를 보여 주고 최종 점검을 요청합니다.",
            "5) 사용자가 Canva 링크에서 문구·이모지·스티커·사진 배치를 직접 확인·수정하고 '캔바 완료'(복수 시안이면 'N번 캔바 완료')라고 답한 다음 턴에만 Canva MCP export-design(PNG/JPG)으로 다운로드 URL을 받아 import_canva_thumbnail(export_url=..., user_approved_final=True)을 호출하세요(자동으로 글 폴더의 '썸네일/' 하위 폴더에 저장되고 블로그 대표사진에 연결됩니다).",
        ],
    }
