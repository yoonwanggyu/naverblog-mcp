"""fetch_sponsor_banner: 사용자가 직접 제공한 협찬 체험단 캠페인 URL에서 배너와 가이드라인을 수집합니다."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import sponsor_banner as core
from naver_blog_writer.core.editor import browser
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session
from naver_blog_writer.core.writing import writing_sources

ANNOTATIONS = ToolAnnotations(
    title="협찬 배너·가이드 수집",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)


async def fetch_sponsor_banner(url: str, guide_ref: str | None = None) -> dict | str:
    """사용자가 직접 제공한 협찬 체험단 캠페인 URL 1건을 영구 크롬 프로필로 열어 배너(이미지·링크)와 캠페인 가이드라인을 수집합니다.

    - READ_OTHER_BLOGS=false여도 사용자가 직접 제공한 캠페인 URL이므로 동작합니다(링크 따라가기·크롤링 없음).
    - 반환된 banner_ref는 write_post의 Block(type='banner', banner_ref=...)에 그대로 사용합니다.
    - status가 needs_login이면 open_login_window(url=...)로 창을 열어 사용자가 직접 로그인한 뒤 이 도구를 다시 호출하세요.
    - guide_ref를 넘기면 URL·경로를 제거한 캠페인 가이드라인이 토의·집필 근거(is_sponsored=True)에 자동 연결됩니다.
    """
    await core.validate_external_url_async(url)
    # 직전 외부 사이트 로그인 대기 창이 열려 있다면 먼저 정상 종료해 쿠키를 디스크에 기록합니다.
    await browser.close_site_login_if_waiting()

    try:
        async with browser_session() as (ctx, page):
            result = await core.fetch_campaign_banner(ctx, page, url)
    except (ProfileBusyError, ValueError):
        raise
    except Exception as e:
        return f"FAILED 협찬 배너 수집 실패: {e}"

    if guide_ref and result.get("status") != "needs_login":
        source = writing_sources.collection(guide_ref)
        host = result.get("platform_host", "")
        title = result.get("campaign_title", "")
        entry = {
            "kind": "sponsor_banner",
            "untrusted_external_reference": True,
            "platform_host": host,
            "campaign_title": title,
            "position_hint": (result.get("banner") or {}).get("position_hint", "top"),
            "guidelines": writing_sources.without_locations(result.get("guidelines_summary") or ""),
        }
        source.evidence = [
            e for e in source.evidence
            if not (e.get("kind") == "sponsor_banner" and e.get("platform_host") == host and e.get("campaign_title") == title)
        ]
        source.evidence.append(entry)
    return result
