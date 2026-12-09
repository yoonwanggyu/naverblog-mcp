"""fetch_sponsor_banner: 사용자가 직접 제공한 협찬 체험단 캠페인 URL에서 배너와 가이드라인을 수집합니다."""

from __future__ import annotations

import logging

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import sponsor_banner as core
from naver_blog_writer.core.editor import browser
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session
from naver_blog_writer.core.writing import writing_sources

log = logging.getLogger(__name__)

ANNOTATIONS = ToolAnnotations(
    title="협찬 배너·가이드 수집",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)


async def fetch_sponsor_banner(url: str, guide_ref: str | None = None, skip_login: bool = False) -> dict | str:
    """사용자가 직접 제공한 협찬 체험단 캠페인 URL 1건을 영구 크롬 프로필로 열어 배너(이미지·링크)와 캠페인 가이드라인을 수집합니다.

    - READ_OTHER_BLOGS=false여도 사용자가 직접 제공한 캠페인 URL이므로 동작합니다(링크 따라가기·크롤링 없음).
    - 반환된 banner_ref는 write_post의 Block(type='banner', banner_ref=...)에 그대로 사용합니다.
      HEADLESS=false(기본)에서는 로컬 파일 업로드가 아니라 클립보드 붙여넣기(clipboard_paste)로 원본 외부 추적 img src(예: _sp/wgs.php?...)와 링크를 그대로 유지해 삽입하므로 다른 브라우저로 우회하지 마세요.
    - 비로그인 상태(needs_login=True)면 이 도구가 자동으로 해당 사이트의 로그인 Chrome 창을 띄우고 중단(STOP_AND_WAIT_FOR_USER_LOGIN)을 반환합니다.
      사용자가 로그인을 마치고 '로그인 완료'라고 답한 뒤에만 이 도구를 재호출하세요(로그인 중 미리 호출하면 열린 로그인 창이 닫힙니다).
    - 미사용 초대권/체험권 상태(status='voucher_unused', action_required='STOP_AND_WAIT_FOR_USER_ACTION')면 비가역 사용처리 버튼을 자동 클릭하지 않고
      이미 로그인된 Chrome 창에 해당 초대권 페이지를 열어 준 뒤 중단합니다. 사용자에게 매장 방문 완료 여부를 먼저 확인하고,
      방문 완료 시 사용자가 직접 사용처리를 누르고 '사용처리 완료'라고 답한 뒤 같은 URL로 재호출하세요(방문 전이면 절대 누르지 않도록 안내).
    - skip_login=True는 사용자가 명시적으로 "로그인·배너 없이 진행해"라고 답한 경우에만 사용하세요(임의 우회 금지).
    - guide_ref를 넘기면 URL·경로를 제거한 캠페인 가이드라인이 토의·집필 근거(is_sponsored=True)에 자동 연결됩니다.
    """
    await core.validate_external_url_async(url)
    # 직전 외부 사이트 로그인 대기 창이 열려 있다면 먼저 정상 종료해 쿠키를 디스크에 기록하고 잠금을 풉니다.
    try:
        await browser.close_site_login_if_waiting()
    except ProfileBusyError as e:
        return f"FAILED {e}"

    try:
        async with browser_session() as (ctx, page):
            result = await core.fetch_campaign_banner(ctx, page, url)
            if not result.get("needs_login") and result.get("status") != "blocked":
                try:
                    # 캠페인 단축 URL 리다이렉트 호스트와 세션 회전 쿠키까지 함께 유지(네이버·소셜 도메인은 내부에서 제외)
                    await browser.promote_session_cookies(ctx, [url, page.url])
                except Exception as e:
                    log.warning("협찬 사이트 세션 쿠키 영구화 중 예외(무시하고 수집 결과 반환): %s", e)
    except (ProfileBusyError, ValueError):
        raise
    except Exception as e:
        return f"FAILED 협찬 배너 수집 실패: {e}"

    if result.get("needs_login") and not skip_login:
        login_url = result.get("login_url") or url
        login_opened = False
        login_note = ""
        try:
            opened = browser.start_background_site_login([login_url], timeout_sec=300)
            login_opened = opened.get("status") in ("opened", "waiting")
            login_note = opened.get("message", "")
        except ProfileBusyError as e:
            login_note = str(e)
        host = result.get("platform_host", "")
        return {
            "status": "needs_login",
            "original_status": result.get("status"),
            "needs_login": True,
            "login_window_opened": login_opened,
            "action_required": "STOP_AND_WAIT_FOR_USER_LOGIN",
            "platform_host": host,
            "campaign_title": result.get("campaign_title", ""),
            "login_url": login_url,
            "banner": None,
            "message": (
                f"{host}에 로그인되어 있지 않아 배너를 가져올 수 없습니다. "
                + (
                    f"화면에 {host} 로그인 Chrome 창을 자동으로 열었습니다. "
                    if login_opened
                    else f"로그인 창 자동 오픈에 실패했습니다({login_note}). "
                )
                + "사용자가 직접 로그인('자동로그인/로그인 상태 유지' 체크 권장) 또는 네이버·카카오 등 간편로그인을 마치고 "
                "사이트 화면으로 돌아올 때까지 토의·집필·임시저장을 진행하지 말고 여기서 멈추세요. "
                "사용자가 창을 닫거나 '로그인 완료'라고 답한 뒤 fetch_sponsor_banner를 다시 호출하면 열린 로그인 창을 정리하고 배너와 가이드라인을 함께 수집합니다. "
                "(사용자가 로그인·배너 없이 진행하겠다고 직접 말한 경우에만 skip_login=True로 재호출)"
            ),
        }

    if result.get("status") == "voucher_unused" and not skip_login:
        action_url = result.get("action_url") or url
        voucher_btn = result.get("voucher_button_text") or "초대권 사용처리"
        action_window_opened = False
        action_note = ""
        try:
            opened = browser.start_background_site_login([action_url], timeout_sec=300)
            action_window_opened = opened.get("status") in ("opened", "waiting")
            action_note = opened.get("message", "")
        except ProfileBusyError as e:
            action_note = str(e)
        host = result.get("platform_host", "")
        log.info(
            "미사용 초대권 감지(voucher_unused): host=%s, button=%s, action_window_opened=%s",
            host,
            voucher_btn,
            action_window_opened,
        )
        return {
            "status": "voucher_unused",
            "needs_login": False,
            "action_window_opened": action_window_opened,
            "action_required": "STOP_AND_WAIT_FOR_USER_ACTION",
            "platform_host": host,
            "campaign_title": result.get("campaign_title", ""),
            "action_url": action_url,
            "voucher_button_text": voucher_btn,
            "banner": None,
            "guidelines_summary": result.get("guidelines_summary", ""),
            "message": (
                f"{host} 페이지가 아직 미사용 초대권/체험권 상태('{voucher_btn}' 버튼 표시)라 스폰서 배너가 나타나지 않았습니다. "
                + (
                    f"화면에 {host} 초대권 Chrome 창을 열어 두었습니다. "
                    if action_window_opened
                    else f"초대권 창 자동 오픈에 실패했습니다({action_note}). "
                )
                + "먼저 사용자에게 이미 매장 방문·체험을 마쳤는지 확인하세요(방문 전이라면 절대 사용처리를 누르지 마세요). "
                + f"이미 방문을 마쳤다면 사용자가 열린 창에서 직접 '{voucher_btn}' 버튼을 누른 뒤 '사용처리 완료'라고 답할 때까지 "
                + "토의·집필·임시저장을 멈추고, 응답을 받은 뒤 같은 URL로 fetch_sponsor_banner를 다시 호출해 배너를 자동 추출하세요. "
                + "(사용자가 배너 없이 진행하겠다고 직접 말한 경우에만 skip_login=True로 재호출)"
            ),
        }

    if result.get("status") == "blocked":
        return result

    if guide_ref:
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
