"""브라우저 세션 관리.

- 비밀번호를 저장하지 않습니다. 영구 프로필(PROFILE_DIR)에 사용자가 직접 로그인한 쿠키만 남습니다.
- 도구를 호출할 때만 브라우저를 열고 끝나면 닫습니다. 그래서 MCP 서버가 켜질 때 느려지지 않고,
  로그인 창과 프로필을 두고 충돌하지도 않습니다.
- 한 번에 하나의 작업만 실행하도록 잠급니다.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from playwright.async_api import BrowserContext, Page, async_playwright

from ... import config
from . import selectors as S

log = logging.getLogger(__name__)

LOGIN_URL = "https://nid.naver.com/nidlogin.login?mode=form&url=https%3A%2F%2Fblog.naver.com%2F"
AUTH_COOKIES = {"NID_AUT", "NID_SES"}

_lock = asyncio.Lock()


class NotLoggedInError(RuntimeError):
    pass


def publish_guard_js() -> str:
    """발행 버튼 클릭을 캡처 단계에서 막는 스크립트.

    자동화 브라우저 안에서는 사람이든 코드든 발행 버튼을 누를 수 없습니다.
    발행은 사용자가 평소 쓰는 브라우저에서 임시저장 글을 열어 직접 합니다.
    """
    sels = json.dumps(", ".join(S.PUBLISH_BLOCKLIST))
    return f"""
(() => {{
  if (window.__nbwGuard) return;
  const SEL = {sels};
  const block = (e) => {{
    const t = e.target && e.target.closest ? e.target.closest(SEL) : null;
    if (t) {{
      e.preventDefault(); e.stopImmediatePropagation();
      window.__nbwBlocked = (window.__nbwBlocked || 0) + 1;
      console.warn('[nbw] publish click blocked');
    }}
  }};
  for (const ev of ['pointerdown', 'mousedown', 'mouseup', 'click', 'auxclick']) {{
    window.addEventListener(ev, block, true);
  }}
  window.__nbwGuard = true;
}})();
"""


class ProfileBusyError(RuntimeError):
    pass


# macOS: 자동화 크롬은 백그라운드 프로세스(Claude Desktop의 하위 프로세스)가 띄우므로 Claude Desktop 창 뒤에 열립니다.
# 사용자가 작업을 지켜볼 수 있게 그 크롬 프로세스를 앞으로 가져옵니다(앱 활성화라 추가 권한이 필요 없습니다).
_ACTIVATE_JXA = """
ObjC.import('AppKit');
function run(argv) {
  const app = $.NSRunningApplication.runningApplicationWithProcessIdentifier(parseInt(argv[0]));
  if (!app || app.isNil()) return 'none';
  app.activateWithOptions($.NSApplicationActivateIgnoringOtherApps);
  return 'ok';
}
"""


def _browser_pid(profile_dir: str) -> int | None:
    """이 서버 전용 프로필로 실행된 크롬 메인 프로세스의 PID."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition(" ")
        if f"--user-data-dir={profile_dir}" in cmd and "--type=" not in cmd and "Helper" not in cmd:
            return int(pid)
    return None


def _bring_to_front_sync(profile_dir: str) -> str:
    pid = _browser_pid(profile_dir)
    if not pid:
        return "pid-not-found"
    try:
        r = subprocess.run(["osascript", "-l", "JavaScript", "-e", _ACTIVATE_JXA, str(pid)],
                           capture_output=True, text=True, timeout=5)
        return (r.stdout or r.stderr).strip()
    except Exception as e:
        return f"error: {e}"


async def bring_to_front() -> None:
    if sys.platform != "darwin":
        return
    res = await asyncio.to_thread(_bring_to_front_sync, str(config.PROFILE_DIR))
    log.info("브라우저 창 앞으로 가져오기: %s", res)


@asynccontextmanager
async def browser_session(headless: bool | None = None) -> AsyncIterator[tuple[BrowserContext, Page]]:
    if _lock.locked():
        raise ProfileBusyError("다른 블로그 작업이 진행 중입니다. 끝난 뒤 다시 시도하세요.")
    async with _lock:
        config.ensure_dirs()
        pw = await async_playwright().start()
        kwargs: dict = dict(
            user_data_dir=str(config.PROFILE_DIR),
            headless=config.HEADLESS if headless is None else headless,
            locale="ko-KR",
            timezone_id="Asia/Seoul",
            viewport={"width": 1400, "height": 1000},
            slow_mo=config.SLOW_MO_MS,
            args=["--disable-blink-features=AutomationControlled"],
        )
        if config.BROWSER_CHANNEL:
            kwargs["channel"] = config.BROWSER_CHANNEL
        try:
            ctx = await pw.chromium.launch_persistent_context(**kwargs)
        except Exception as e:
            await pw.stop()
            msg = str(e)
            if "ProcessSingleton" in msg or "lock" in msg.lower() or "already" in msg.lower():
                raise ProfileBusyError(
                    "브라우저 프로필이 사용 중입니다. 로그인 창(naver-blog-login)이 열려 있다면 닫고 다시 시도하세요."
                ) from e
            raise
        try:
            # 발행 차단 가드: 모든 페이지와 iframe에 로드 시점부터 설치됩니다.
            await ctx.add_init_script(publish_guard_js())
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            if not kwargs["headless"]:
                await bring_to_front()
            yield ctx, page
        finally:
            try:
                await ctx.close()
            finally:
                await pw.stop()


async def has_auth_cookie(ctx: BrowserContext) -> bool:
    cookies = await ctx.cookies(["https://nid.naver.com", "https://blog.naver.com"])
    names = {c["name"] for c in cookies if "naver.com" in c.get("domain", "")}
    return bool(AUTH_COOKIES & names)


async def check_login(page: Page) -> dict:
    """쿠키 확인 후 로그인이 꼭 필요한 글쓰기 주소에 들어가 봅니다.

    공개 블로그 주소(blog.naver.com/<ID>)는 로그인이 만료돼도 열리므로 확인에 쓰지 않습니다.
    글쓰기 주소는 만료된 경우 몇 초 뒤 로그인 페이지(nid.naver.com)로 넘어가므로 최대 10초 지켜봅니다.
    아무것도 입력하거나 저장하지 않습니다.
    """
    if not await has_auth_cookie(page.context):
        return {"logged_in": False, "reason": "네이버 로그인 쿠키가 없습니다."}
    target = (S.WRITE_URLS[0].format(blog_id=config.BLOG_ID) if config.BLOG_ID
              else "https://blog.naver.com/MyBlog.naver")
    await page.goto(target, wait_until="domcontentloaded", timeout=30000)
    for _ in range(20):
        if "nid.naver.com" in page.url:
            return {"logged_in": False, "reason": "로그인 페이지로 이동했습니다. 세션이 만료됐습니다."}
        await asyncio.sleep(0.5)
    return {"logged_in": True, "url": page.url}


async def interactive_login(timeout_sec: int = 300) -> dict:
    """화면이 보이는 브라우저를 열고 사용자가 직접 로그인할 때까지 기다립니다.

    아이디, 비밀번호, 2단계 인증, 캡차 모두 사람이 처리합니다.
    '로그인 상태 유지'를 체크하면 쿠키가 오래 유지됩니다.
    """
    async with browser_session(headless=False) as (ctx, page):
        if await has_auth_cookie(ctx):
            res = await check_login(page)
            if res["logged_in"]:
                return {"logged_in": True, "message": "이미 로그인되어 있습니다."}
        await page.goto(LOGIN_URL, wait_until="domcontentloaded")
        log.info("로그인 창을 열었습니다. %s초 안에 로그인하세요.", timeout_sec)
        waited = 0.0
        while waited < timeout_sec:
            try:
                if page.is_closed():
                    return {"logged_in": False, "message": "로그인 창이 닫혔습니다. 다시 open_login_window를 호출하세요."}
                if await has_auth_cookie(ctx) and "nid.naver.com" not in page.url:
                    await asyncio.sleep(2)  # 쿠키가 디스크에 기록될 시간
                    return {"logged_in": True, "message": "로그인 완료."}
            except Exception:  # 사용자가 브라우저 창 자체를 닫은 경우
                return {"logged_in": False, "message": "로그인 창이 닫혔습니다. 다시 open_login_window를 호출하세요."}
            await asyncio.sleep(1.5)
            waited += 1.5
        return {"logged_in": False, "message": f"{timeout_sec}초 안에 로그인이 완료되지 않았습니다."}


# ---------------------------------------------------------------- 백그라운드 로그인
# open_login_window가 로그인 완료까지 도구 호출을 붙잡고 있으면 Claude Desktop의 응답 시간 제한에 걸릴 수 있습니다.
# 그래서 창만 띄우고 바로 돌아오며, 기다리는 일은 서버 안의 백그라운드 작업이 합니다.

_login_task: asyncio.Task | None = None
_login_result: dict | None = None


def start_background_login(timeout_sec: int) -> dict:
    global _login_task, _login_result
    if _login_task and not _login_task.done():
        return {"status": "waiting", "message": "로그인 창이 이미 열려 있습니다. 창에서 로그인을 마쳐 주세요."}
    if _lock.locked():
        raise ProfileBusyError("다른 블로그 작업이 진행 중입니다. 끝난 뒤 다시 시도하세요.")
    _login_result = None

    async def run() -> None:
        global _login_result
        try:
            _login_result = await interactive_login(timeout_sec=timeout_sec)
        except Exception as e:  # pragma: no cover - 브라우저 실행 실패 등
            _login_result = {"logged_in": False, "message": f"로그인 창 실행 실패: {e}"}

    _login_task = asyncio.get_running_loop().create_task(run())
    return {"status": "opened", "message": f"화면에 네이버 로그인 창을 열었습니다. {timeout_sec}초 안에 직접 로그인하세요. "
            "'로그인 상태 유지'를 체크하면 오래 유지됩니다. 로그인을 마친 뒤 login_status로 확인합니다."}


def background_login_state() -> dict | None:
    """백그라운드 로그인 진행 상태. 진행한 적이 없으면 None."""
    if _login_task is None:
        return None
    if not _login_task.done():
        return {"logged_in": False, "status": "waiting", "message": "로그인 창이 열려 있습니다. 사용자가 로그인하는 중입니다."}
    return {"status": "finished", **(_login_result or {"logged_in": False, "message": "결과 없음"})}


# ---------------------------------------------------------------- 외부 사이트(체험단) 백그라운드 로그인
# 네이버 로그인 상태(_login_task/_login_result)와 분리해 관리합니다.
# 종료 조건은 2가지뿐입니다: ① 사용자가 창을 직접 닫음 ② 다음 fetch_sponsor_banner 호출 시 close_site_login_if_waiting() 호출.
# 소셜(네이버·카카오 등) OAuth 로그인은 '자동로그인' 체크박스 없이 세션 전용 쿠키(expires=-1)만 발급하는 경우가 많아
# ctx.close() 때 사라지지 않도록 대상 체험단 도메인 한정으로 만료 시각(14일)을 부여해 영구 프로필에 유지합니다.

SITE_SESSION_COOKIE_TTL_SEC = 14 * 86400
_NEVER_PROMOTE_DOMAINS = frozenset({
    "naver.com",
    "kakao.com",
    "daum.net",
    "google.com",
    "apple.com",
    "instagram.com",
    "facebook.com",
    "meta.com",
})
_OAUTH_HOST_SUFFIXES = (
    "nid.naver.com",
    "kauth.kakao.com",
    "accounts.google.com",
    "appleid.apple.com",
    "api.instagram.com",
)
_VALID_SAME_SITE = frozenset({"Strict", "Lax", "None"})

_site_login_task: asyncio.Task | None = None
_site_login_stop: asyncio.Event | None = None


def _host_matches_suffix(host: str, suffixes: Sequence[str] | frozenset[str]) -> bool:
    norm = (host or "").strip().lower().lstrip(".").rstrip(".")
    if not norm:
        return False
    return any(norm == s or norm.endswith("." + s) for s in suffixes)


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def _extract_target_hosts(target_urls: Sequence[str]) -> set[str]:
    """http/https URL 목록에서 쿠키 영구화 대상 호스트 집합을 추출합니다(네이버·소셜 제공자 제외)."""
    hosts: set[str] = set()
    for raw in target_urls:
        u = (raw or "").strip()
        if not u:
            continue
        parsed = urlparse(u)
        if parsed.scheme.lower() not in ("http", "https"):
            continue
        host = (parsed.hostname or "").strip().lower().rstrip(".")
        if not host or _host_matches_suffix(host, _NEVER_PROMOTE_DOMAINS):
            continue
        hosts.add(host)
    return hosts


def _cookie_matches_hosts(cookie_domain: str, target_hosts: set[str]) -> bool:
    """RFC 6265 상위 도메인 규칙으로 쿠키 도메인이 대상 호스트에 속하는지 확인합니다."""
    cd = (cookie_domain or "").strip().lower().lstrip(".").rstrip(".")
    if not cd or _host_matches_suffix(cd, _NEVER_PROMOTE_DOMAINS):
        return False
    for host in target_hosts:
        if _is_ip_literal(host):
            if cd == host:
                return True
        elif cd == host or (host.endswith("." + cd) and "." in cd):
            return True
    return False


def _build_persistent_cookie(cookie: dict, expires_ts: int) -> dict | None:
    """세션 전용 쿠키(expires <= 0)를 ctx.add_cookies()용 영구 쿠키 dict로 변환합니다.

    - 이미 만료 시각이 있는 영구 쿠키(expires > 0)는 건드리지 않고 None을 반환합니다.
    - `__Host-` 접두사 쿠키는 RFC 6265bis 조건(secure=True, path="/", host-only)을
      모두 충족할 때만 `url` 형식으로 변환하며, 조건 미충족 시 None으로 건너뜁니다.
    - `__Secure-` 접두사 쿠키는 secure=True가 아니면 None으로 건너뜁니다.
    """
    try:
        if float(cookie.get("expires", -1)) > 0:
            return None
    except (TypeError, ValueError):
        pass
    name = (cookie.get("name") or "").strip()
    domain = (cookie.get("domain") or "").strip()
    if not name or not domain:
        return None
    raw_path = (cookie.get("path") or "/").strip() or "/"
    path = raw_path if raw_path.startswith("/") else "/" + raw_path
    secure = bool(cookie.get("secure", False))
    http_only = bool(cookie.get("httpOnly", False))
    same_site = cookie.get("sameSite")
    is_host_only = not domain.startswith(".")

    payload: dict = {
        "name": name,
        "value": cookie.get("value", ""),
        "expires": expires_ts,
        "httpOnly": http_only,
        "secure": secure,
    }
    if same_site in _VALID_SAME_SITE and not (same_site == "None" and not secure):
        payload["sameSite"] = same_site

    if name.startswith("__Host-"):
        if not secure or path != "/" or not is_host_only:
            return None
        payload["url"] = f"https://{domain}/"
        return payload
    if name.startswith("__Secure-") and not secure:
        return None
    payload["domain"] = domain
    payload["path"] = path
    return payload


def _is_oauth_in_progress(ctx: BrowserContext) -> bool:
    """열린 탭 중 OAuth 제공자 인증 화면이나 소셜 팝업 콜백이 진행 중이면 True."""
    try:
        pages = list(ctx.pages)
    except Exception:
        return False
    for p in pages:
        try:
            if p.is_closed():
                continue
            parsed = urlparse(p.url or "")
        except Exception:
            continue
        host = (parsed.hostname or "").strip().lower()
        path = (parsed.path or "").lower()
        if _host_matches_suffix(host, _OAUTH_HOST_SUFFIXES) or "/plugin/social/popup" in path:
            return True
    return False


async def promote_session_cookies(
    ctx: BrowserContext,
    target_urls: Sequence[str],
    ttl_sec: int = SITE_SESSION_COOKIE_TTL_SEC,
) -> int:
    """대상 외부 사이트의 세션 전용 쿠키(expires <= 0)에 만료 시각을 부여해 재시작 후에도 유지합니다.

    네이버·카카오·구글 등 인증 제공자 도메인의 쿠키는 절대 변경하지 않으며 쿠키 값은 로깅하지 않습니다.
    """
    target_hosts = _extract_target_hosts(target_urls)
    if not target_hosts:
        return 0
    all_cookies = await ctx.cookies()
    expires_ts = int(time.time()) + ttl_sec
    to_add: list[dict] = []
    for c in all_cookies:
        if not _cookie_matches_hosts(c.get("domain", ""), target_hosts):
            continue
        built = _build_persistent_cookie(c, expires_ts)
        if built is not None:
            to_add.append(built)
    if not to_add:
        return 0
    promoted = 0
    try:
        await ctx.add_cookies(to_add)
        promoted = len(to_add)
    except Exception:
        for item in to_add:
            try:
                await ctx.add_cookies([item])
                promoted += 1
            except Exception as e:
                log.debug("세션 쿠키 개별 영구화 건너뜀(%s): %s", item.get("name", ""), type(e).__name__)
    if promoted:
        log.info("외부 사이트 세션 쿠키 영구화: %d건 (%s)", promoted, ", ".join(sorted(target_hosts)))
    return promoted


async def _interactive_site_login(urls: list[str], timeout_sec: int, stop_event: asyncio.Event) -> dict:
    async with browser_session(headless=False) as (ctx, page):
        scope_urls: list[str] = list(urls)
        for idx, u in enumerate(urls):
            tab = page if idx == 0 else await ctx.new_page()
            try:
                await tab.goto(u, wait_until="domcontentloaded", timeout=25000)
                if tab.url and tab.url not in scope_urls:
                    scope_urls.append(tab.url)
            except Exception as e:
                log.warning("외부 사이트 로그인 탭 열기 실패(%s): %s", u, e)
        log.info("외부 사이트 로그인 창을 열었습니다(%d개 탭). 최대 %s초 대기합니다.", len(urls), timeout_sec)
        waited = 0.0
        try:
            while waited < timeout_sec:
                if stop_event.is_set():
                    return {"status": "closed_for_fetch", "message": "로그인 창을 닫고 수집을 진행합니다."}
                try:
                    if not ctx.pages or all(p.is_closed() for p in ctx.pages):
                        return {"status": "closed_by_user", "message": "사용자가 로그인 창을 닫았습니다."}
                except Exception:
                    return {"status": "closed_by_user", "message": "사용자가 로그인 창을 닫았습니다."}
                if not _is_oauth_in_progress(ctx):
                    try:
                        await promote_session_cookies(ctx, scope_urls)
                    except Exception as e:
                        log.debug("대기 중 세션 쿠키 영구화 일시 생략: %s", type(e).__name__)
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    waited += 1.0
            return {"status": "timeout", "message": f"{timeout_sec}초가 지나 로그인 창을 닫았습니다."}
        finally:
            try:
                await promote_session_cookies(ctx, scope_urls)
            except Exception as e:
                log.debug("외부 사이트 로그인 종료 시 세션 쿠키 영구화 생략: %s", type(e).__name__)


def _log_site_login_done(task: asyncio.Task) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        log.warning("외부 사이트 로그인 백그라운드 작업 예외: %s", exc)


def start_background_site_login(urls: list[str], timeout_sec: int) -> dict:
    global _site_login_task, _site_login_stop
    clean_urls = [u.strip() for u in urls if u and u.strip()]
    if not clean_urls:
        raise ValueError("로그인 창으로 열 URL이 비어 있습니다.")
    if _site_login_task and not _site_login_task.done():
        return {
            "status": "waiting",
            "urls": clean_urls,
            "message": "외부 사이트 로그인 창이 이미 열려 있습니다. 로그인을 마친 뒤 창을 닫거나 '로그인 완료'라고 말씀해 주세요.",
        }
    if _login_task and not _login_task.done():
        raise ProfileBusyError("네이버 로그인 창이 열려 있습니다. 네이버 로그인을 마치거나 창을 닫은 뒤 다시 시도하세요.")
    if _lock.locked():
        raise ProfileBusyError("다른 블로그 작업이 진행 중입니다. 끝난 뒤 다시 시도하세요.")
    stop_event = asyncio.Event()
    _site_login_stop = stop_event
    _site_login_task = asyncio.get_running_loop().create_task(_interactive_site_login(clean_urls, timeout_sec, stop_event))
    _site_login_task.add_done_callback(_log_site_login_done)
    if len(clean_urls) == 1:
        msg = (
            f"화면에 외부 사이트 로그인 창({clean_urls[0]})을 열었습니다. 비밀번호는 저장하지 않으며 로그인 쿠키만 영구 프로필에 남습니다. "
            "직접 로그인('자동로그인' 체크 권장) 또는 네이버·카카오 등 간편로그인을 마치고 사이트 화면으로 돌아온 것을 확인한 뒤 "
            "창을 닫거나 '로그인 완료'라고 말씀해 주시면 배너 수집을 재개합니다."
        )
    else:
        msg = (
            f"화면에 체험단 사이트 로그인 창({len(clean_urls)}개 탭)을 열었습니다. 비밀번호는 저장하지 않으며 로그인 쿠키만 영구 프로필에 남습니다. "
            "각 탭에서 한 번씩 로그인(직접 로그인 또는 네이버·카카오 등 간편로그인)을 마치고 사이트 화면으로 돌아온 것을 확인한 뒤 "
            "브라우저 창을 닫거나 '로그인 완료'라고 말씀해 주세요."
        )
    return {
        "status": "opened",
        "url": clean_urls[0],
        "urls": clean_urls,
        "message": msg,
    }


def is_busy() -> bool:
    """브라우저 프로필 잠금 또는 백그라운드 로그인 창이 활성화돼 있으면 True."""
    return (
        _lock.locked()
        or (_login_task is not None and not _login_task.done())
        or (_site_login_task is not None and not _site_login_task.done())
    )


async def close_site_login_if_waiting(wait_sec: float = 8.0) -> bool:
    """대기 중인 외부 사이트 로그인 창이 있으면 정상 종료시켜 쿠키를 디스크에 기록하고 프로필 잠금을 풉니다."""
    task = _site_login_task
    stop = _site_login_stop
    if task is None or task.done():
        return False
    if stop is not None:
        stop.set()
    try:
        await asyncio.wait_for(asyncio.shield(task), timeout=wait_sec)
    except asyncio.TimeoutError:
        log.warning("외부 사이트 로그인 창 종료 대기 시간 초과(%.1fs)", wait_sec)
        raise ProfileBusyError(
            f"열려 있는 외부 사이트 로그인 창을 {wait_sec:.0f}초 안에 닫지 못했습니다. "
            "화면에 열린 Chrome 로그인 창을 직접 닫은 뒤 다시 시도하세요."
        ) from None
    except Exception as e:
        log.warning("외부 사이트 로그인 창 종료 중 예외(무시하고 수집 진행): %s", e)
    return True
