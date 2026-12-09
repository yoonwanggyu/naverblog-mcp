"""import_canva_thumbnail: 사용자가 승인한 Canva MCP export-design 썸네일 URL을 안전하게 로컬 캐시로 내려받습니다."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from mcp.server.fastmcp import Image
from mcp.types import ToolAnnotations

from naver_blog_writer.common import media
from naver_blog_writer.core.writing import thumbnail as core
from naver_blog_writer.core.writing import writing_sources

ANNOTATIONS = ToolAnnotations(
    title="Canva 썸네일 가져오기",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)


async def import_canva_thumbnail(
    export_url: str,
    guide_ref: str | None = None,
    save_to_folder: str | None = None,
    user_approved_final: bool = False,
) -> list:
    """사용자가 Canva 편집 링크에서 최종 확인('캔바 완료')한 뒤에만 Canva MCP export-design URL을 내려받아 저장합니다.

    - 필수 최종 검토 게이트: user_approved_final=False(기본)로 호출하면 다운로드를 거부하고 STOP_AND_WAIT_FOR_CANVA_REVIEW를 반환합니다.
      반드시 Canva 편집 링크를 사용자에게 보여 주고, 사용자가 직접 확인·수정 후 '캔바 완료'라고 답한 다음 턴에만 user_approved_final=True로 호출하세요.
    - Canva 공식 HTTPS 도메인(*.canva.com, *.canva-static.com, *.canva.cn)만 허용하며 SSRF(사설·루프백·메타데이터 IP·리다이렉트)를 차단합니다.
    - GPS/EXIF를 제거한 JPEG를 CACHE_DIR/thumbnails/에 원자적으로 저장하고,
      save_to_folder(미지정 시 직전 plan_thumbnail의 글 폴더 자동 사용)가 확인되면 그 아래 '썸네일/' 하위 폴더에도 사본 1부를 자동 저장합니다(폴더 미확인 시 캐시만 저장).
    - 반환된 thumbnail_path는 write_post의 첫 번째 image 블록(대표사진)의 path로 그대로 사용합니다.
    """
    if not user_approved_final:
        gate = {
            "status": "needs_user_review",
            "action_required": "STOP_AND_WAIT_FOR_CANVA_REVIEW",
            "message": (
                "사용자의 Canva 최종 확인 없이 썸네일을 임의로 반영할 수 없습니다. "
                "지금 턴을 멈추고 사용자에게 Canva 편집 링크를 보여 준 뒤, "
                "수정할 부분을 고치고 '캔바 완료'라고 답하면 그때 export-design 결과로 "
                "import_canva_thumbnail(export_url=..., user_approved_final=True)을 다시 호출하세요."
            ),
        }
        return [json.dumps(gate, ensure_ascii=False, indent=2)]

    try:
        res = await asyncio.to_thread(core.download_canva_thumbnail_sync, export_url, save_to_folder)
    except (ValueError, media.MediaAccessError, FileNotFoundError):
        raise
    except Exception as e:
        return [f"FAILED Canva 썸네일 가져오기 실패: {e}"]

    thumb_path = res["thumbnail_path"]
    saved_copy = res.get("saved_copy_path")
    preview_bytes = res.pop("preview_jpeg")
    if guide_ref:
        try:
            writing_sources.collection(guide_ref).previews([(Path(thumb_path), preview_bytes)], "photo")
        except Exception:
            pass

    copy_note = f" (Google Drive '썸네일/' 폴더 사본 저장 완료: {saved_copy})" if saved_copy else ""
    meta = {
        "status": "ok",
        **res,
        "next_step": (
            f"write_post 호출 시 첫 번째 image 블록의 path에 '{thumb_path}'를 넣으면 "
            f"네이버 블로그 대표사진(썸네일)으로 자동 지정됩니다.{copy_note}"
        ),
    }
    return [
        json.dumps(meta, ensure_ascii=False, indent=2),
        Image(data=preview_bytes, format="jpeg"),
    ]
