"""read_my_posts: 사용자가 준 글 주소(또는 글 번호)로 내 블로그 글의 본문 전문을 읽습니다."""

from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import parse_qs, urlparse

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import blog_reader
from naver_blog_writer.core.editor.browser import browser_session

from ... import config

ANNOTATIONS = ToolAnnotations(title="내 블로그 글 본문 읽기", readOnlyHint=True, openWorldHint=True)
_MAX_POSTS = 5
_TOTAL_S = 65   # Claude Desktop이 80초에 끊기 전에 읽은 글이라도 돌려준다
_HOSTS = {"blog.naver.com", "m.blog.naver.com"}


def _log_no(ref: str) -> str:
    """글 주소나 글 번호에서 logNo를 꺼냅니다. 내 블로그 글이 아니면 거부합니다."""
    ref = (ref or "").strip()
    if re.fullmatch(r"\d{6,}", ref):
        return ref
    u = urlparse(ref)
    if u.scheme not in ("http", "https") or u.hostname not in _HOSTS:
        raise ValueError(f"네이버 블로그 글 주소가 아닙니다: {ref}")
    parts = [p for p in u.path.split("/") if p]
    qs = parse_qs(u.query)
    if len(parts) == 2:
        blog_id, log_no = parts
    else:
        # PostView.naver?blogId=…&logNo=… 또는 <블로그 ID>?Redirect=Log&logNo=…
        blog_id = qs.get("blogId", parts if len(parts) == 1 else [""])[0]
        log_no = qs.get("logNo", [""])[0]
    if not re.fullmatch(r"\d{6,}", log_no):
        raise ValueError(f"주소에서 글 번호를 찾지 못했습니다: {ref}")
    if blog_id.lower() != config.BLOG_ID.lower():
        raise ValueError(f"내 블로그({config.BLOG_ID}) 글만 읽습니다: {ref}")
    return log_no


async def read_my_posts(urls: list[str], ctx: Context | None = None) -> dict | str:
    """사용자가 준 내 블로그 글 주소(또는 글 번호) 1~5개의 본문 전문을 읽습니다. 예전 글을 인스타 글 등으로 다시 쓸 때 호출합니다.

    내 블로그(NAVER_BLOG_ID) 글만 읽고 다른 사람 글 주소는 거부합니다. 읽기 전용이며 최근 글 기록과 '내 스타일'은 바꾸지 않습니다.
    읽지 못한 글은 errors에 담깁니다. 읽지 못한 글의 내용은 추측해 쓰지 않습니다.
    """
    if not config.BLOG_ID:
        raise ValueError("NAVER_BLOG_ID가 비어 있습니다.")
    log_nos = list(dict.fromkeys(_log_no(u) for u in urls))
    if not 1 <= len(log_nos) <= _MAX_POSTS:
        raise ValueError(f"글 주소는 한 번에 1~{_MAX_POSTS}개만 받습니다.")
    posts: list[dict] = []
    errors: list[str] = []
    deadline = time.monotonic() + _TOTAL_S
    try:
        async with browser_session() as (_browser, page):
            for i, no in enumerate(log_nos):
                if ctx is not None:
                    await ctx.report_progress(i, len(log_nos), f"내 글 읽는 중 {i + 1}/{len(log_nos)}")
                left = deadline - time.monotonic()
                if left <= 0:
                    errors.append(f"{no}: 시간이 부족해 읽지 못했습니다. 이 글만 다시 요청하세요.")
                    continue
                try:
                    p = await asyncio.wait_for(blog_reader.read_post(page, config.BLOG_ID, {"log_no": no}), left)
                except Exception as e:
                    errors.append(f"{no}: {str(e).splitlines()[0] if str(e) else type(e).__name__}")
                    continue
                if not p["body"]:
                    errors.append(f"{no}: 본문을 찾지 못했습니다(삭제·비공개 글이거나 로그인이 필요합니다).")
                    continue
                posts.append({k: p[k] for k in ("url", "title", "date", "subtitles", "tags", "image_count", "char_count", "body")})
    except Exception as e:
        return f"FAILED 내 블로그 글 읽기 실패: {e}"
    return {"blog_id": config.BLOG_ID, "count": len(posts), "posts": posts, "errors": errors}
