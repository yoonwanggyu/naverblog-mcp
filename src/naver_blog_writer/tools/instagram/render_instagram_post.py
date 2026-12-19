"""render_instagram_post: 선택한 디자인으로 캐러셀을 렌더해 글 폴더의 `_insta_ready/`에 이미지·캡션을 저장합니다."""

import asyncio
import io
import json

from mcp.server.fastmcp import Image
from mcp.types import ToolAnnotations
from PIL import Image as PILImage

from naver_blog_writer.core.instagram import caption as cap
from naver_blog_writer.core.instagram import render, staging, styles
from naver_blog_writer.core.writing import thumbnail, writing_packet

ANNOTATIONS = ToolAnnotations(title="인스타 게시물 렌더·저장(_insta_ready)", readOnlyHint=False, destructiveHint=False,
                              idempotentHint=False, openWorldHint=False)


async def render_instagram_post(
    folder: str,
    style_id: str,
    slides: list[dict],
    caption: str,
    hashtags: dict,
    wordmark: str,
    is_sponsored: bool = False,
    packet_id: str = "",
    handle: str = "",
    aspect: str = "4:5",
) -> list:
    """인스타 게시물 만들기 2단계. plan_instagram_post에서 사용자가 고른 style_id로 렌더해 `<폴더>/_insta_ready/`에 저장합니다(업로드는 하지 않음).

    - slides: 첫 장은 {"kind":"cover","photos":[1장],"title":"2줄 이내, 줄당 16자"}. 이어서
      {"kind":"photo","photos":[1장],"text":"선택, 2줄·줄당 22자","label":"메뉴명 · 가격(선택)"}, {"kind":"split","photos":[2장]},
      마지막 {"kind":"info","rows":[["PLACE","상호"],["HOURS",".."],["ORDER",".."],["TIP",".."]],"cta":"저장 유도 1줄"}. 최대 20장.
      본문 장의 30~50%만 글자를 넣고 나머지는 무텍스트 화보로 둡니다. 장마다 "alt"(대체 텍스트, 125자 이내)를 넣을 수 있습니다.
    - caption: 블로그 최종 원고의 사실만으로 쓴 인스타 캡션(해시태그 없이). hashtags: {"name","region","category","niche","brand"} 정확히 5개.
    - is_sponsored(또는 packet_id의 협찬 여부)면 캡션 앞 두 줄에 협찬 표기 필수, '내돈내산' 금지.
    - 기존 `_insta_ready`는 `_insta_ready_이전`으로 1세대 보관 후 교체합니다. preview_grid.jpg를 macOS 미리보기로 띄웁니다.
    """
    if aspect not in render.ASPECTS:
        raise ValueError(f"aspect는 {list(render.ASPECTS)} 중 하나입니다.")
    styles.get_style(style_id)
    post_dir = staging.resolve_post_folder(folder)
    if not wordmark.strip():
        raise ValueError("wordmark가 필요합니다(예: 'FOOD.zip | 상암 DMC').")

    place_names: tuple[str, ...] = ()
    if packet_id:
        p = writing_packet.get(packet_id)
        place_names = p.place_names
        is_sponsored = is_sponsored or p.is_sponsored
    tags = cap.normalize_hashtags(hashtags)
    linted = cap.lint_caption(caption, is_sponsored=is_sponsored, place_names=place_names)
    caption_file = cap.compose_caption_file(linted["text"], tags)

    parsed = render.parse_slides(slides, lambda raw: staging.photo_in_folder(post_dir, raw))
    W, H = render.ASPECTS[aspect]
    assets, lum = await asyncio.to_thread(render.prepare_assets_sync, style_id, parsed, W, H)
    jpgs, blocked = await render.render_slides(style_id, parsed, assets, lum, aspect=aspect, wordmark=wordmark, handle=handle)
    grid = await asyncio.to_thread(render.build_grid_sync, jpgs)

    files: dict[str, bytes] = {f"{i:02d}{'_cover' if i == 1 else ''}.jpg": data for i, data in enumerate(jpgs, 1)}
    files["preview_grid.jpg"] = grid
    files["caption.txt"] = caption_file.encode("utf-8")
    alts = [f"{i:02d}: {s.alt}" for i, s in enumerate(parsed, 1) if s.alt]
    if alts:
        files["alt_text.txt"] = ("\n".join(alts) + "\n").encode("utf-8")
    meta = {"style_id": style_id, "aspect": aspect, "wordmark": wordmark, "is_sponsored": is_sponsored,
            "slides": [{"kind": s.kind, "photos": [p.name for p in s.photos]} for s in parsed]}
    files["post.json"] = json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8")
    ready = await asyncio.to_thread(staging.write_ready, post_dir, files)
    await asyncio.to_thread(staging.append_history, folder=post_dir.name, style_id=style_id, slides=len(parsed))
    opened = await asyncio.to_thread(thumbnail.open_preview_in_macos_sync, ready / "preview_grid.jpg")

    warnings = list(linted["warnings"])
    used = {p.name for s in parsed for p in s.photos}
    unused = [ph["name"] for ph in await asyncio.to_thread(staging.list_photos, post_dir) if ph["name"] not in used]
    body = [s for s in parsed[1:] if s.kind in ("photo", "split")]
    texted = [s for s in body if s.text or s.label]
    if body and len(texted) / len(body) > 0.6:
        warnings.append(f"본문 {len(body)}장 중 {len(texted)}장에 글자가 있습니다. 30~50%만 남기고 나머지는 무텍스트 화보로 두면 덜 AI스럽습니다.")
    if parsed[-1].kind != "info":
        warnings.append("마지막 장에 정보 카드(info)가 없습니다. 저장을 부르는 실용 정보 카드를 권장합니다.")
    if len(parsed) > 10:
        warnings.append("10장을 넘어 공식 API 게시는 불가합니다(앱에서 직접 업로드하면 20장까지 가능).")
    if any(len(s.alt) > 125 for s in parsed):
        warnings.append("대체 텍스트는 125자 이내를 권장합니다.")

    out = {
        "status": "saved_local",
        "ready_dir": str(ready),
        "files": sorted(files),
        "slides": len(parsed),
        "style_id": style_id,
        "hashtags": tags,
        "unused_photos": unused,
        "warnings": warnings,
        "blocked_external_requests": blocked,
        "preview_opened": opened,
        "next": ("사용자에게 preview_grid로 검토를 받고, 수정 요청이 있으면 같은 도구로 다시 렌더하세요. 업로드는 사용자가 휴대폰 "
                 "Google Drive 앱에서 _insta_ready 이미지를 저장해 인스타 앱에서 직접 합니다(caption.txt 복사, 협찬이면 앱의 "
                 "'유료 광고 파트너십' 라벨, 위치 태그·대체 텍스트는 앱의 고급 설정). unused_photos가 있으면 이유와 함께 보고하세요."),
    }
    return [json.dumps(out, ensure_ascii=False), Image(data=await asyncio.to_thread(_thumb, grid), format="jpeg")]


def _thumb(data: bytes) -> bytes:
    with PILImage.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        im.thumbnail((1024, 1024))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        return buf.getvalue()
