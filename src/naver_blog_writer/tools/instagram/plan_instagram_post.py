"""plan_instagram_post: 인스타 글 폴더를 찾고 사진 목록과 디자인 후보 3개의 표지 비교 시트를 보여 줍니다."""

import asyncio
import json
from pathlib import Path

from mcp.server.fastmcp import Image
from mcp.types import ToolAnnotations

from naver_blog_writer.common import folders, media
from naver_blog_writer.core.instagram import render, staging, styles
from naver_blog_writer.core.writing import thumbnail, writing_packet

from ... import config

ANNOTATIONS = ToolAnnotations(title="인스타 게시물 기획(폴더·사진·디자인 후보)", readOnlyHint=False, openWorldHint=False)

# 같은 폴더에서 이미 보여 준 후보(reroll 시 제외). 서버 프로세스 동안만 유지합니다.
_shown: dict[str, set[str]] = {}


async def plan_instagram_post(
    query: str,
    user_confirmed: bool = False,
    packet_id: str = "",
    cover_photo: str = "",
    cover_title: str = "",
    wordmark: str = "",
    reroll: bool = False,
    aspect: str = "4:5",
) -> list:
    """인스타 게시물 만들기 1단계. 블로그 임시저장 뒤 사용자가 인스타도 원할 때(또는 /insta) 호출합니다.

    - query: 장소명·날짜(예: '히카루 상암') 또는 Google Drive '인스타/<장소>' 폴더 경로. needs_confirmation이면
      STOP_AND_ASK_USER_CONFIRMATION과 confirm_question을 돌려주니 그대로 묻고, 맞다고 하면 같은 query로 user_confirmed=True 재호출.
    - packet_id: 같은 대화의 블로그 prepare_writing_packet 결과(1시간 유효). 협찬 여부·상호를 이어받습니다(협찬이면 인스타도 협찬 표기 필수).
    - 최근 3개 게시물에 쓴 디자인 패밀리를 피해 후보 3개를 실제 사진 표지로 렌더한 비교 시트를 macOS 미리보기로 띄웁니다.
      마음에 안 들면 reroll=True(남은 패밀리), 그래도 아니면 Drive '인스타_예시' 레퍼런스나 load_research('인스타 디자인 트렌드')를 참고합니다.
    - 다음: view_images로 사진 확인(얼굴·휴대폰 화면 반사 등 개인정보 점검) → 사용자 후보 선택 → render_instagram_post.
    """
    if aspect not in render.ASPECTS:
        raise ValueError(f"aspect는 {list(render.ASPECTS)} 중 하나입니다(기본 4:5: 공식 API·피드 호환, 3:4: 앱 수동 업로드 전용).")
    roots = staging.require_roots()

    candidate_path = Path(query).expanduser()
    if query.strip() and candidate_path.is_dir():
        folder = staging.resolve_post_folder(candidate_path)
    else:
        res = await asyncio.to_thread(folders.search_folders, roots, query, None, True)
        if res["match"] == "list" or not res["best"]:
            listed = res.get("folders") or res.get("candidates") or []
            return [json.dumps({
                "status": "STOP_AND_ASK_USER_CONFIRMATION",
                "message": "인스타 폴더를 특정하지 못했습니다. 아래 목록에서 고르게 하세요.",
                "folders": [{"path": f["path"], "relative": f["relative"], "images": f["images"]} for f in listed[:10]],
                "confirm_question": res.get("confirm_question"),
            }, ensure_ascii=False)]
        if res["needs_confirmation"] and not user_confirmed:
            return [json.dumps({
                "status": "STOP_AND_ASK_USER_CONFIRMATION",
                "confirm_question": res["confirm_question"],
                "best": {"path": res["best"]["path"], "relative": res["best"]["relative"]},
                "next": "confirm_question을 그대로 보여 주고, 맞다고 하면 같은 query로 user_confirmed=True 재호출하세요.",
            }, ensure_ascii=False)]
        folder = staging.resolve_post_folder(res["best"]["path"])

    photos = await asyncio.to_thread(staging.list_photos, folder)
    if not photos:
        raise ValueError(f"폴더에 사진이 없습니다: {folder} (영상·릴스는 아직 지원하지 않습니다)")

    facts: dict = {}
    if packet_id:
        p = writing_packet.get(packet_id)
        facts = {"place_names": list(p.place_names), "is_sponsored": p.is_sponsored}

    key = str(folder)
    if not reroll:
        _shown.pop(key, None)
    cands = styles.pick_candidates(staging.recent_style_ids(), n=3, exclude=_shown.get(key))
    _shown.setdefault(key, set()).update(c.style_id for c in cands)

    cover = staging.photo_in_folder(folder, cover_photo) if cover_photo else Path(photos[0]["path"])
    label = folders.parse_folder_name(folder.name)["label"] or folder.name
    title = render._lines(cover_title) or [label[:render.LIMITS["title_chars"]]]
    slide = render.parse_slides([{"kind": "cover", "photos": [str(cover)], "title": title}], lambda x: Path(x))
    W, H = render.ASPECTS[aspect]
    covers: list[tuple[str, str, bytes]] = []
    for i, c in enumerate(cands):
        assets, lum = await asyncio.to_thread(render.prepare_assets_sync, c.style_id, slide, W, H)
        jpgs, _ = await render.render_slides(c.style_id, slide, assets, lum, aspect=aspect, wordmark=wordmark or label)
        covers.append((f"{chr(65 + i)}. {c.name}", c.best_for, jpgs[0]))
    sheet = await asyncio.to_thread(render.build_candidate_sheet_sync, covers)
    config.ensure_dirs()
    sheet_path = config.CACHE_DIR / "instagram" / "style_candidates.jpg"
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    await asyncio.to_thread(sheet_path.write_bytes, sheet)
    opened = await asyncio.to_thread(thumbnail.open_preview_in_macos_sync, sheet_path)

    ready = folder / config.INSTA_READY_DIRNAME
    out = {
        "status": "STOP_AND_ASK_USER_STYLE",
        "folder": str(folder),
        "photo_count": len(photos),
        "photos": photos,
        "too_many_photos": len(photos) > staging.MAX_SLIDES,
        "blog_facts": facts,
        "candidates": [{"label": chr(65 + i), "style_id": c.style_id, "name": c.name, "desc": c.desc,
                        "best_for": c.best_for} for i, c in enumerate(cands)],
        "recent_styles": staging.recent_style_ids()[-styles.RECENT_AVOID:],
        "sheet_path": str(sheet_path),
        "preview_opened": opened,
        "existing_ready": ready.is_dir(),
        "next": ("후보 A~C 중 하나를 사용자에게 고르게 하세요(마음에 안 들면 reroll=True). 사진은 서버가 줄이지 않습니다: "
                 "20장 초과면 어떤 사진을 뺄지 사용자에게 묻고, 흐림·중복·개인정보(얼굴·휴대폰 화면 반사) 사진만 제외 사유와 함께 보고하세요. "
                 "그다음 style/instagram_style.md 규칙으로 슬라이드와 캡션을 짜서 render_instagram_post를 호출합니다."),
    }
    preview = await asyncio.to_thread(media.preview_jpeg, sheet_path, 1024)
    return [json.dumps(out, ensure_ascii=False), Image(data=preview, format="jpeg")]
