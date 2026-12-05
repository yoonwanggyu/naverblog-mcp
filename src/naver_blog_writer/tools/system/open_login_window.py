"""open_login_window: 사용자가 직접 로그인하는 창을 엽니다(네이버 또는 협찬 체험단 사이트)."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import sponsor_banner
from naver_blog_writer.core.editor.browser import start_background_login, start_background_site_login

ANNOTATIONS = ToolAnnotations(title="로그인 창 열기", readOnlyHint=False, openWorldHint=True)


async def open_login_window(timeout_sec: int = 300, url: str | None = None) -> dict:
    """화면에 브라우저를 띄워 사용자가 직접 로그인하게 합니다. 비밀번호는 저장하지 않습니다.

    - url을 비우면 네이버 로그인 창을 열고, 로그인 후 login_status로 확인합니다.
    - url을 지정하면 해당 협찬 체험단 사이트를 영구 프로필 크롬으로 엽니다(fetch_sponsor_banner에서 needs_login일 때 사용).
      사용자가 로그인을 마치고 창을 닫거나 '로그인 완료'라고 하면 fetch_sponsor_banner를 다시 호출합니다.
    """
    clamped = max(60, min(timeout_sec, 900))
    if url and url.strip():
        valid_url = await sponsor_banner.validate_external_url_async(url)
        return start_background_site_login(valid_url, timeout_sec=clamped)
    return start_background_login(timeout_sec=clamped)
