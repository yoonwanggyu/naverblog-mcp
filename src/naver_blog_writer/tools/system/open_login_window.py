"""open_login_window: 사용자가 직접 로그인하는 창을 엽니다(네이버 또는 협찬 체험단 사이트)."""

from __future__ import annotations

from typing import Literal

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import sponsor_banner
from naver_blog_writer.core.editor import browser

ANNOTATIONS = ToolAnnotations(title="로그인 창 열기", readOnlyHint=False, openWorldHint=True)


async def open_login_window(
    timeout_sec: int = 300,
    url: str | None = None,
    preset: Literal["sponsor_sites"] | None = None,
) -> dict:
    """화면에 브라우저를 띄워 사용자가 직접 로그인하게 합니다. 비밀번호는 저장하지 않습니다.

    - url과 preset을 모두 비우면 네이버 로그인 창을 열고, 로그인 후 login_status로 확인합니다.
    - url을 지정하면 해당 협찬 체험단 사이트 1곳을 영구 프로필 크롬으로 엽니다.
    - preset='sponsor_sites'를 지정하면 주요 체험단 7곳(서울오빠·포블로그·리뷰노트·강남맛집·디너의여왕·리뷰플레이스·포포몬)의
      로그인 페이지를 한 Chrome 창에 7개 탭으로 띄워 최초 1회 일괄 로그인할 수 있게 합니다(쿠키 영구 프로필 저장).
    - 로그인을 마친 뒤 브라우저 창을 닫거나 '로그인 완료'라고 답하면 다음 fetch_sponsor_banner 호출 시 열린 창을 정리하고 수집합니다.
    """
    has_url = bool(url and url.strip())
    if has_url and preset is not None:
        raise ValueError("url과 preset은 동시에 지정할 수 없습니다. 하나만 선택하세요.")
    if preset == "sponsor_sites":
        preset_urls = [u for _name, u in sponsor_banner.SPONSOR_SITE_LOGIN_URLS]
        res = browser.start_background_site_login(preset_urls, timeout_sec=min(max(timeout_sec, 600), 900))
        res["sites"] = [{"name": name, "login_url": u} for name, u in sponsor_banner.SPONSOR_SITE_LOGIN_URLS]
        return res
    clamped = max(60, min(timeout_sec, 900))
    if has_url:
        valid_url = await sponsor_banner.validate_external_url_async(url or "")
        return browser.start_background_site_login([valid_url], timeout_sec=clamped)
    return browser.start_background_login(timeout_sec=clamped)
