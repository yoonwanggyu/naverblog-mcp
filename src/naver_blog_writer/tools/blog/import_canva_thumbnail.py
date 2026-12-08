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
) -> list:
    """Canva MCP의 export-design이 반환한 다운로드 URL에서 완성 썸네일을 안전하게 로컬 캐시로 가져옵니다.

    - Canva 공식 HTTPS 도메인(*.canva.com, *.canva-static.com, *.canva.cn)만 허용하며 SSRF(사설·루프백·메타데이터 IP·리다이렉트)를 차단합니다.
    - GPS/EXIF를 제거한 JPEG를 CACHE_DIR/thumbnails/에 원자적으로 저장하고, 미리보기 Image와 thumbnail_path를 함께 반환합니다.
    - 반환된 thumbnail_path는 write_post의 첫 번째 image 블록(대표사진)의 path로 그대로 사용합니다.
    - save_to_folder를 지정하면 허용된 MEDIA_ROOTS 폴더에도 사본 1부를 저장합니다(선택).
    """
    try:
        res = await asyncio.to_thread(core.download_canva_thumbnail_sync, export_url, save_to_folder)
    except (ValueError, media.MediaAccessError, FileNotFoundError):
        raise
    except Exception as e:
        return [f"FAILED Canva 썸네일 가져오기 실패: {e}"]

    thumb_path = res["thumbnail_path"]
    preview_bytes = res.pop("preview_jpeg")
    if guide_ref:
        try:
            writing_sources.collection(guide_ref).previews([(Path(thumb_path), preview_bytes)], "photo")
        except Exception:
            pass

    meta = {
        "status": "ok",
        **res,
        "next_step": (
            f"write_post 호출 시 첫 번째 image 블록의 path에 '{thumb_path}'를 넣으면 "
            "네이버 블로그 대표사진(썸네일)으로 자동 지정됩니다."
        ),
    }
    return [
        json.dumps(meta, ensure_ascii=False, indent=2),
        Image(data=preview_bytes, format="jpeg"),
    ]
