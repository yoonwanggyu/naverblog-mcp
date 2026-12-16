"""협찬 체험단 캠페인 페이지에서 공정위 배너(이미지·링크)와 가이드라인을 읽기 전용으로 수집합니다.

- 사용자가 직접 제공한 캠페인 URL 1건만 열어 해당 페이지와 배너 이미지만 수집합니다(링크 따라가기·크롤링·외부 버튼 클릭 금지).
- SSRF 방어: http/https 스킴만 허용하고, DNS 해석 및 page.route·이미지 다운로드(max_redirects=0 수동 리다이렉트 재검증)에서
  사설·루프백·링크로컬·메타데이터 IP를 차단합니다.
  (참고: 브라우저 자체 DNS 해석 특성상 고도화된 DNS 리바인딩까지 100% 막지는 못합니다.)
- 보안: 외부 사이트의 원본 HTML을 그대로 복사하지 않고, 검증된 image_url·link_url·alt_text로 안전한 <a><img></a>를 재조립합니다.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import io
import ipaddress
import json
import logging
import os
import re
import socket
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse
from uuid import uuid4

from PIL import Image
from playwright.async_api import BrowserContext, Page, Route

from naver_blog_writer import config
from naver_blog_writer.core.writing import writing_sources

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- 정책·추출 상수 (단일 원본)

BANNER_CACHE_TTL_S = 86400
MAX_BANNER_BYTES = 5 * 1024 * 1024
MAX_GUIDELINES_CHARS = 3500
MAX_ALT_CHARS = 120
MAX_REDIRECTS = 3
MIN_BANNER_WIDTH = 75
MIN_BANNER_HEIGHT = 28

_BANNER_REF_RE = re.compile(r"^banner_[0-9a-f]{16}$")
_LOGIN_PATH_RE = re.compile(r"/(?:sns/)?(?:login|signin|sign-in|auth|member/login|accounts/login)(?:[/?#]|$)", re.I)
_UI_COPY_HINT_RE = re.compile(
    r"(?:상단|위|하단|아래)(?:의|에\s*있는)?\s*(?:링크|버튼|코드|소스|이미지|배너)(?:를|을)?\s*(?:복사|클릭|터치)",
    re.I,
)
_BOTTOM_HINT_RE = re.compile(r"(?:본문\s*)?(?:맨\s*아래|최하단|하단|끝\s*부분|제일\s*아래|글\s*끝)", re.I)
_TOP_HINT_RE = re.compile(r"(?:본문\s*)?(?:맨\s*위|최상단|상단|첫\s*줄|제일\s*위|글\s*시작)", re.I)

# 주요 체험단 사이트 로그인 URL (일괄 로그인 프리셋 및 비로그인 시 로그인 페이지 바로 열기용; 지원 플랫폼 제한 없음)
SPONSOR_SITE_LOGIN_URLS: tuple[tuple[str, str], ...] = (
    ("서울오빠", "https://www.seoulouba.co.kr/bbs/login.php"),
    ("포블로그", "https://4blog.net/"),
    ("리뷰노트", "https://www.reviewnote.co.kr/sns/login"),
    ("강남맛집", "https://xn--939au0g4vj8sq.net/bbs/login.php"),
    ("디너의여왕", "https://dinnerqueen.net/login/form_new"),
    ("리뷰플레이스", "https://www.reviewplace.co.kr/bbs/login.php"),
    ("포포몬", "https://popomon.com/next/login"),
)
_KNOWN_LOGIN_BY_HOST: dict[str, str] = {
    (urlparse(u).hostname or "").lower().removeprefix("www."): u
    for _name, u in SPONSOR_SITE_LOGIN_URLS
}


def known_login_url(host: str) -> str | None:
    """주요 체험단 도메인의 공식 로그인 페이지 URL을 반환합니다(없으면 None)."""
    norm = (host or "").strip().lower().removeprefix("www.")
    if norm in _KNOWN_LOGIN_BY_HOST:
        return _KNOWN_LOGIN_BY_HOST[norm]
    for domain, login_u in _KNOWN_LOGIN_BY_HOST.items():
        if norm.endswith("." + domain):
            return login_u
    return None


# DOM 추출 규칙 상수 (브라우저 평가 스크립트에 JSON으로 주입)
_DOM_EXTRACT_CONFIG: dict[str, Any] = {
    "tier1Selectors": [
        "#sponsorBanner",
        ".sponsor-banner-wrap",
        ".disclosure-banner-wrap",
        "[id*='sponsorBanner' i]",
        "[class*='sponsor-banner' i]",
        "[class*='sponsor_banner' i]",
        "[class*='disclosure-banner' i]",
        "[class*='disclosure_banner' i]",
    ],
    "copyButtonRe": r"(?:배너|스폰서|공정위|협찬|제공|대가성|통계코드|소스\s*코드).*(?:복사|copy)|배너\s*복사",
    "plainCopyButtonRe": r"^(?:복사|복사하기|copy)$",
    "sponsorSectionRe": r"(?:공정위|협찬\s*배너|스폰서\s*배너|스폰서\s*소스|경제적\s*이해관계|체험단\s*배너|대가성\s*라벨|통계코드|본문.*붙여넣기|disclosure|sponsor.?banner)",
    "unusedVoucherButtonRe": r"^\s*(?:초대권|체험권|방문권|이용권)\s*사용(?:처리|하기)?\s*$",
    "plainImageUrlRe": r"^(?:https?://|/)[^\s<>\"']+\.(?:jpe?g|png|gif|webp)(?:[?#][^\s<>\"']*)?$",
    "excludeTextRe": r"(?:위젯|widget|레퍼럴|추천\s*링크|사이드바|블로그\s*스킨)",
    "excludeCopyContextRe": r"(?:키워드|해시태그|주소|매장\s*정보|위젯|widget|레퍼럴|추천\s*링크)",
    "excludeIdClassRe": r"(?:widget|referral|head_banner|main_banner|top_banner|promo|ad_banner|slick-slider|swiper|warning-title|warning_title)",
    "excludeImgUrlRe": r"(?:^|/)(?:icons?|ico_[^/]*|warning[^/]*|exclamation[^/]*)(?:[/.?_-]|$)",
    "bannerUrlAllowRe": r"(?:_sp/|traking_code|blog_traffic|gongjeong|bottomImgView|sponsor|disclosure|fairtrade|banner)",
    "excludeAncestorSelector": "header, nav, footer, .slick-slider, .swiper, .modal:not(.show)",
    "containerSelector": "tr, li, dl, fieldset, section, article, div",
    "plainCopyMaxContextLen": 400,
    "minWidth": MIN_BANNER_WIDTH,
    "minHeight": MIN_BANNER_HEIGHT,
}

_FORMAT_TO_EXT = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "GIF": ".gif",
    "WEBP": ".webp",
    "BMP": ".bmp",
}


# ---------------------------------------------------------------- URL · SSRF 검증

_NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            addr = addr.ipv4_mapped
        elif addr in _NAT64_WELL_KNOWN_PREFIX:
            # RFC 6052 Well-Known Prefix(64:ff9b::/96)는 Python ipaddress에서 is_reserved=True로 분류되므로
            # 하위 32비트 내장 IPv4를 꺼내 공인 여부와 사설·루프백·메타데이터·CGNAT 차단을 정확히 판정합니다.
            addr = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
    return bool(
        not addr.is_global
        or addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def _resolve_host_ips(host: str, port: int) -> list[str]:
    """호스트의 IP 주소 목록을 해석합니다(테스트에서 DNS 모킹 지점)."""
    try:
        # IP 리터럴이면 DNS 조회 없이 바로 반환
        ipaddress.ip_address(host.strip("[]"))
        return [host.strip("[]")]
    except ValueError:
        pass
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(info[4][0] for info in infos if info[4]))


def validate_external_url_sync(url: str) -> str:
    """외부 http/https 공개 URL만 허용하고 사설·루프백·메타데이터 주소를 차단합니다."""
    raw = (url or "").strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("올바른 http/https 주소가 아닙니다.")
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(f"허용되지 않는 URL 스킴입니다({parsed.scheme or '없음'}). http/https만 허용합니다.")
    if parsed.username or parsed.password:
        raise ValueError("인증 정보(아이디/비밀번호)가 포함된 URL은 허용하지 않습니다.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL에 호스트 이름이 없습니다.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"로컬/내부 호스트는 접근할 수 없습니다: {host}")
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        ips = _resolve_host_ips(host, port)
    except OSError as e:
        raise ValueError(f"호스트 주소를 확인할 수 없습니다({host}): {e}") from None
    if not ips:
        raise ValueError(f"호스트의 IP 주소를 확인할 수 없습니다: {host}")
    for ip in ips:
        if _is_forbidden_ip(ip):
            log.warning("SSRF 차단: host=%s, ip=%s", host, ip)
            raise ValueError(f"보안상 사설·로컬·메타데이터 주소에는 접근할 수 없습니다: {host}")
    return raw


async def validate_external_url_async(url: str) -> str:
    return await asyncio.to_thread(validate_external_url_sync, url)


async def install_ssrf_route(page: Page):
    """페이지 탐색·리다이렉트·서브리소스 요청마다 사설/로컬/메타데이터 IP를 차단합니다. 해제용 핸들러를 반환합니다.

    호스트별 DNS 검증 결과를 페이지 수명 동안 캐시하고, unroute·페이지 종료 경합 중 발생하는
    Route is already handled / TargetClosedError를 안전하게 무시합니다.
    전제: 이 page에는 SSRF 라우트 하나만 등록하며, 해제 시 page.unroute_all(behavior="ignoreErrors")를 사용합니다.
    """
    host_cache: dict[tuple[str, int], bool] = {}

    async def _safe_continue(route: Route) -> None:
        try:
            if not page.is_closed():
                await route.continue_()
        except Exception:
            pass

    async def _safe_abort(route: Route) -> None:
        try:
            if not page.is_closed():
                await route.abort("blockedbyclient")
        except Exception:
            pass

    async def _guard(route: Route) -> None:
        if page.is_closed():
            return
        req_url = route.request.url
        parsed = urlparse(req_url)
        scheme = parsed.scheme.lower()
        if scheme in ("data", "blob", "about"):
            await _safe_continue(route)
            return
        if scheme not in ("http", "https"):
            log.warning("SSRF route 차단(비허용 스킴): %s", req_url[:120])
            await _safe_abort(route)
            return
        host = (parsed.hostname or "").strip().lower()
        port = parsed.port or (443 if scheme == "https" else 80)
        cache_key = (host, port)
        cached = host_cache.get(cache_key)
        if cached is True:
            await _safe_continue(route)
            return
        if cached is False:
            await _safe_abort(route)
            return
        try:
            await validate_external_url_async(req_url)
            host_cache[cache_key] = True
        except ValueError as e:
            host_cache[cache_key] = False
            log.warning("SSRF route 차단: %s (%s)", req_url[:120], e)
            await _safe_abort(route)
            return
        await _safe_continue(route)

    await page.route("**/*", _guard)
    return _guard


# ---------------------------------------------------------------- HTML 파싱 & 안전한 재조립

class _SnippetParser(HTMLParser):
    """<textarea>/<code> 속 배너 HTML 스니펫에서 첫 유효 <a>/<img src> 쌍만 안전하게 파싱합니다."""

    def __init__(self) -> None:
        super().__init__()
        self._href_stack: list[str] = []
        self.candidates: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "").strip() for k, v in attrs}
        if t == "a":
            self._href_stack.append(amap.get("href", ""))
        elif t == "img":
            src = amap.get("src") or amap.get("data-src") or ""
            if src:
                href = next((h for h in reversed(self._href_stack) if h), "")
                self.candidates.append({
                    "image_url": src,
                    "link_url": href,
                    "alt_text": amap.get("alt", ""),
                })

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href_stack:
            self._href_stack.pop()


def parse_banner_snippet_html(snippet: str, base_url: str) -> dict[str, str] | None:
    parser = _SnippetParser()
    try:
        parser.feed(snippet)
        parser.close()
    except Exception:
        return None
    for cand in parser.candidates:
        img = urljoin(base_url, cand["image_url"])
        if not img.lower().startswith(("http://", "https://")):
            continue
        link = urljoin(base_url, cand["link_url"]) if cand["link_url"] else ""
        if link and not link.lower().startswith(("http://", "https://")):
            link = ""
        return {
            "image_url": img,
            "link_url": link,
            "alt_text": cand["alt_text"][:MAX_ALT_CHARS],
        }
    return None


def build_banner_html(image_url: str, link_url: str | None = None, alt_text: str = "") -> str:
    """검증된 URL과 텍스트만으로 안전한 배너 HTML(<a><img></a> 또는 <img>)을 재조립합니다."""
    img = (image_url or "").strip()
    if not img.lower().startswith(("http://", "https://")):
        raise ValueError("배너 이미지 주소는 http/https만 허용합니다.")
    clean_alt = re.sub(r"[\r\n\t\x00-\x1f]+", " ", (alt_text or "").strip())[:MAX_ALT_CHARS]
    img_tag = f'<img src="{html.escape(img, quote=True)}" alt="{html.escape(clean_alt, quote=True)}">'
    link = (link_url or "").strip()
    if link:
        if not link.lower().startswith(("http://", "https://")):
            raise ValueError("배너 링크 주소는 http/https만 허용합니다.")
        title_attr = f' title="{html.escape(clean_alt, quote=True)}"' if clean_alt else ""
        return f'<a href="{html.escape(link, quote=True)}" target="_blank" rel="noopener"{title_attr}>{img_tag}</a>'
    return img_tag


# ---------------------------------------------------------------- 캐시 및 백업 이미지 저장

def banner_cache_dir() -> Path:
    d = config.CACHE_DIR / "sponsor_banners"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _atomic_write_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp_name, dest)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _verify_and_save_image_sync(raw: bytes) -> dict[str, Any]:
    if not raw:
        raise ValueError("배너 이미지 응답이 비어 있습니다.")
    if len(raw) > MAX_BANNER_BYTES:
        raise ValueError(f"배너 이미지 크기가 {MAX_BANNER_BYTES // (1024 * 1024)}MiB를 초과합니다.")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            fmt = (im.format or "").upper()
            width, height = im.size
    except Exception as e:
        raise ValueError(f"유효한 이미지 파일이 아닙니다: {e}") from None
    ext = _FORMAT_TO_EXT.get(fmt)
    if not ext:
        raise ValueError(f"지원하지 않는 배너 이미지 형식입니다: {fmt or '알 수 없음'}")
    digest = hashlib.sha256(raw).hexdigest()[:16]
    dest = banner_cache_dir() / f"img_{digest}{ext}"
    _atomic_write_bytes(dest, raw)
    return {"path": str(dest), "width": width, "height": height, "format": fmt}


async def _download_banner_image(ctx: BrowserContext, image_url: str, referer: str) -> dict[str, Any]:
    """배너 백업 이미지를 다운로드합니다. max_redirects=0으로 리다이렉트마다 SSRF 재검증을 수행합니다."""
    cur_url = await validate_external_url_async(image_url)
    for hop in range(MAX_REDIRECTS + 1):
        resp = await ctx.request.get(
            cur_url,
            headers={"Referer": referer},
            max_redirects=0,
            timeout=15000,
        )
        status = resp.status
        if 300 <= status < 400:
            loc = resp.headers.get("location") or resp.headers.get("Location")
            if not loc or hop >= MAX_REDIRECTS:
                raise ValueError(f"배너 이미지 리다이렉트가 허용 한도({MAX_REDIRECTS}회)를 초과했거나 대상이 없습니다.")
            cur_url = await validate_external_url_async(urljoin(cur_url, loc.strip()))
            continue
        if status < 200 or status >= 300:
            raise ValueError(f"배너 이미지를 내려받지 못했습니다(HTTP {status}).")
        clen = resp.headers.get("content-length") or resp.headers.get("Content-Length")
        if clen and clen.strip().isdigit() and int(clen.strip()) > MAX_BANNER_BYTES:
            raise ValueError(f"배너 이미지 크기가 {MAX_BANNER_BYTES // (1024 * 1024)}MiB를 초과합니다.")
        body = await resp.body()
        return await asyncio.to_thread(_verify_and_save_image_sync, body)
    raise ValueError("배너 이미지 리다이렉트 처리에 실패했습니다.")


def _cleanup_expired_cache_sync(now: float) -> None:
    d = banner_cache_dir()
    for p in d.glob("banner_*.json"):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if float(rec.get("expires_at", 0)) <= now:
                p.unlink(missing_ok=True)
        except Exception:
            continue


def save_banner_cache_sync(payload: dict[str, Any]) -> str:
    now = time.time()
    _cleanup_expired_cache_sync(now)
    banner_ref = f"banner_{uuid4().hex[:16]}"
    rec = {
        **payload,
        "banner_ref": banner_ref,
        "created_at": now,
        "expires_at": now + BANNER_CACHE_TTL_S,
    }
    dest = banner_cache_dir() / f"{banner_ref}.json"
    _atomic_write_bytes(dest, json.dumps(rec, ensure_ascii=False, indent=2).encode("utf-8"))
    return banner_ref


def load_banner_ref_sync(banner_ref: str) -> dict[str, Any]:
    ref = (banner_ref or "").strip()
    if not _BANNER_REF_RE.match(ref):
        raise ValueError(f"올바르지 않은 banner_ref 형식입니다: {ref}")
    p = banner_cache_dir() / f"{ref}.json"
    if not p.is_file():
        raise ValueError(f"협찬 배너 참조({ref})를 찾을 수 없습니다. fetch_sponsor_banner를 다시 호출하세요.")
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"협찬 배너 캐시 파일이 손상되었습니다({ref}): {e}") from None
    if float(rec.get("expires_at", 0)) <= time.time():
        p.unlink(missing_ok=True)
        raise ValueError(f"협찬 배너 참조({ref})가 만료되었습니다(24시간). fetch_sponsor_banner를 다시 호출하세요.")
    return rec


def resolve_cached_banner_image_sync(cached_path: str) -> Path:
    """서버가 sponsor_banners 캐시 폴더에 저장한 배너 백업 이미지 경로를 검증합니다."""
    p = Path(cached_path).expanduser().resolve(strict=True)
    cache_root = banner_cache_dir().resolve()
    if not p.is_relative_to(cache_root):
        raise ValueError(f"협찬 배너 캐시 폴더 밖의 이미지 경로는 사용할 수 없습니다: {p}")
    return p


# ---------------------------------------------------------------- 범용 DOM 추출 (읽기 전용)

_EXTRACT_DOM_JS = """
(cfg) => {
  const copyRe = new RegExp(cfg.copyButtonRe, 'i');
  const plainCopyRe = new RegExp(cfg.plainCopyButtonRe, 'i');
  const sponsorRe = new RegExp(cfg.sponsorSectionRe, 'i');
  const unusedVoucherRe = new RegExp(cfg.unusedVoucherButtonRe, 'i');
  const plainImgUrlRe = new RegExp(cfg.plainImageUrlRe, 'i');
  const svgUrlRe = /\\.svg(?:[?#]|$)/i;
  const excludeTextRe = new RegExp(cfg.excludeTextRe, 'i');
  const excludeCopyCtxRe = new RegExp(cfg.excludeCopyContextRe, 'i');
  const excludeIdClassRe = new RegExp(cfg.excludeIdClassRe, 'i');
  const excludeImgUrlRe = new RegExp(cfg.excludeImgUrlRe, 'i');
  const bannerUrlAllowRe = new RegExp(cfg.bannerUrlAllowRe, 'i');
  const isExcludedImgSrc = (src) => {
    if (!src || svgUrlRe.test(src)) return true;
    return excludeImgUrlRe.test(src) && !bannerUrlAllowRe.test(src);
  };
  const containerSel = cfg.containerSelector || 'tr, li, dl, fieldset, section, article, div';
  const plainMaxLen = cfg.plainCopyMaxContextLen || 400;

  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    const style = window.getComputedStyle(el);
    if (!style || style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0) return false;
    if (el.closest('.modal:not(.show), [aria-hidden="true"], [hidden]')) return false;
    return true;
  };

  const isExcluded = (el) => {
    if (!el) return true;
    if (cfg.excludeAncestorSelector && el.closest(cfg.excludeAncestorSelector)) return true;
    let cur = el;
    for (let depth = 0; depth < 4 && cur && cur !== document.body; depth++) {
      const idCls = `${cur.id || ''} ${typeof cur.className === 'string' ? cur.className : ''}`;
      if (excludeIdClassRe.test(idCls)) return true;
      cur = cur.parentElement;
    }
    return false;
  };

  const imgSrc = (el) => (el.currentSrc || el.src || el.getAttribute('data-src') || '').trim();

  const imgRecord = (img, containerText, sourceTier) => {
    const src = imgSrc(img);
    if (!src) return null;
    const rect = img.getBoundingClientRect();
    const w = img.naturalWidth || Math.round(rect.width);
    const h = img.naturalHeight || Math.round(rect.height);
    const a = img.closest('a[href]');
    const href = a ? (a.href || a.getAttribute('href') || '').trim() : '';
    return {
      tier: sourceTier,
      image_url: src,
      link_url: href,
      alt_text: (img.alt || (a && a.title) || '').trim(),
      width: w,
      height: h,
      hint: (containerText || '').replace(/\\s+/g, ' ').trim().slice(0, 220),
    };
  };

  // Tier 1: 명시적 배너 래퍼 또는 보이는 배너 복사 버튼의 dataset / 인접 컨테이너
  const tier1 = [];
  for (const sel of cfg.tier1Selectors) {
    for (const wrap of document.querySelectorAll(sel)) {
      if (!isVisible(wrap) || isExcluded(wrap)) continue;
      const txt = (wrap.innerText || '').trim();
      if (excludeTextRe.test(txt) && !sponsorRe.test(txt)) continue;
      for (const img of wrap.querySelectorAll('img')) {
        if (!isVisible(img)) continue;
        const src = imgSrc(img);
        if (isExcludedImgSrc(src)) continue;
        const rec = imgRecord(img, txt, 'tier1_wrapper');
        if (rec) tier1.push(rec);
      }
      const validWrapLinks = Array.from(wrap.querySelectorAll('a[href]')).filter(a => {
        const rawHref = (a.getAttribute('href') || '').trim().toLowerCase();
        return Boolean(rawHref) && !rawHref.startsWith('#') && !rawHref.startsWith('javascript:');
      });
      const wrapLinkEl = validWrapLinks.find(a => Boolean(a.querySelector('img'))) || validWrapLinks[0] || null;
      const wrapFallbackLink = wrapLinkEl ? (wrapLinkEl.href || wrapLinkEl.getAttribute('href') || '').trim() : '';
      for (const btn of wrap.querySelectorAll('button, a')) {
        if (!isVisible(btn)) continue;
        const ds = btn.dataset || {};
        const dSrc = ds.bannerSrc || ds.src || ds.imageUrl || '';
        const dLink = ds.bannerLink || ds.href || ds.url || wrapFallbackLink;
        if (dSrc) {
          tier1.push({
            tier: 'tier1_dataset',
            image_url: dSrc,
            link_url: dLink,
            alt_text: ds.bannerAlt || ds.alt || '',
            width: 0,
            height: 0,
            hint: txt.replace(/\\s+/g, ' ').slice(0, 220),
          });
        }
      }
    }
  }
  for (const btn of document.querySelectorAll('button, input[type="button"], a')) {
    if (!isVisible(btn) || isExcluded(btn)) continue;
    const btxt = (btn.innerText || btn.value || '').trim();
    if (!btxt || excludeTextRe.test(btxt)) continue;
    const isExplicitCopy = copyRe.test(btxt);
    const isPlainCopy = !isExplicitCopy && plainCopyRe.test(btxt);
    if (!isExplicitCopy && !isPlainCopy) continue;
    const ds = btn.dataset || {};
    const wrap = btn.closest(containerSel) || btn.parentElement;
    const wtxt = wrap ? (wrap.innerText || '').trim() : btxt;
    if (isPlainCopy) {
      if (!wrap || wtxt.length > plainMaxLen || !sponsorRe.test(wtxt) || excludeCopyCtxRe.test(wtxt)) continue;
    }
    if (ds.bannerSrc || ds.src || ds.imageUrl) {
      tier1.push({
        tier: 'tier1_button_dataset',
        image_url: ds.bannerSrc || ds.src || ds.imageUrl || '',
        link_url: ds.bannerLink || ds.href || ds.url || '',
        alt_text: ds.bannerAlt || ds.alt || '',
        width: 0,
        height: 0,
        hint: wtxt.replace(/\\s+/g, ' ').slice(0, 220),
      });
    }
    if (wrap && !isExcluded(wrap)) {
      // 복사 버튼 주변의 경고·장식 아이콘(.svg·아이콘 경로·최소 크기 미만) 오탐을 차단하고 실제 배너 후보만 수집
      for (const img of wrap.querySelectorAll('img')) {
        if (!isVisible(img)) continue;
        const src = imgSrc(img);
        if (isExcludedImgSrc(src)) continue;
        const rect = img.getBoundingClientRect();
        const rw = Math.round(rect.width) || img.naturalWidth || 0;
        const rh = Math.round(rect.height) || img.naturalHeight || 0;
        if ((rw > 0 && rw < cfg.minWidth) || (rh > 0 && rh < cfg.minHeight)) continue;
        const rec = imgRecord(img, wtxt, 'tier1_button_wrap');
        if (rec) tier1.push(rec);
      }
    }
  }

  // Tier 2: HTML 코드 박스(<textarea>, <code>, <pre>, <input>) 및 범용 clipboard.js 복사 속성(HTML 스니펫 + 순수 이미지 URL)
  const tier2Snippets = [];
  const tier2ClipboardUrls = [];
  const seenSnippets = new Set();
  const seenClipUrls = new Set();
  const pushSnippet = (rawVal, hintText) => {
    const val = (rawVal || '').trim();
    if (!/<img\\b/i.test(val)) return;
    if (seenSnippets.has(val)) return;
    seenSnippets.add(val);
    tier2Snippets.push({
      snippet: val.slice(0, 2000),
      hint: (hintText || '').replace(/\\s+/g, ' ').slice(0, 220),
    });
  };
  const pushPlainUrl = (rawVal, hintText) => {
    const val = (rawVal || '').trim();
    if (!val || /<img\\b/i.test(val) || !plainImgUrlRe.test(val)) return;
    if (seenClipUrls.has(val)) return;
    seenClipUrls.add(val);
    tier2ClipboardUrls.push({
      tier: 'tier2_clipboard_url',
      image_url: val,
      link_url: '',
      alt_text: '',
      width: 0,
      height: 0,
      hint: (hintText || '').replace(/\\s+/g, ' ').slice(0, 220),
    });
  };
  // 2-A: 복사 버튼의 data-clipboard-text / data-clipboard-target / data-copy / data-html 속성 (범용 체험단)
  for (const btn of document.querySelectorAll('[data-clipboard-text], [data-clipboard-target], [data-copy], [data-html]')) {
    if (isExcluded(btn)) continue;
    const btxt = (btn.textContent || btn.value || '').trim();
    const wrap = btn.closest(containerSel) || btn.parentElement;
    const wtxt = wrap ? (wrap.textContent || '').replace(/\\s+/g, ' ').trim() : btxt;
    if (excludeTextRe.test(wtxt) && !sponsorRe.test(wtxt)) continue;
    const allowPlainUrl = copyRe.test(btxt) || (sponsorRe.test(wtxt) && !excludeCopyCtxRe.test(wtxt));
    const ds = btn.dataset || {};
    for (const direct of [ds.clipboardText, ds.copy, ds.html]) {
      if (!direct) continue;
      if (/<img\\b/i.test(direct)) {
        pushSnippet(direct, wtxt || btxt);
      } else if (allowPlainUrl) {
        pushPlainUrl(direct, wtxt || btxt);
      }
    }
    const targetSel = (ds.clipboardTarget || '').trim();
    if (targetSel) {
      try {
        const tgt = document.querySelector(targetSel);
        if (tgt && !isExcluded(tgt)) {
          const tval = (tgt.value !== undefined && tgt.value !== '' ? tgt.value : (tgt.textContent || '')).trim();
          if (/<img\\b/i.test(tval)) {
            pushSnippet(tval, wtxt || btxt);
          } else if (allowPlainUrl) {
            pushPlainUrl(tval, wtxt || btxt);
          }
        }
      } catch (e) {}
    }
  }
  // 2-B: 보이는 HTML 코드 박스(<textarea>, <code>, <pre>, <input>)
  for (const el of document.querySelectorAll('textarea, code, pre, input[type="text"], input[readonly]')) {
    if (!isVisible(el) || isExcluded(el)) continue;
    const val = (el.value !== undefined && el.value !== '' ? el.value : (el.textContent || '')).trim();
    if (!/<img\\b/i.test(val)) continue;
    const parentTxt = ((el.parentElement && el.parentElement.innerText) || '').trim();
    if (excludeTextRe.test(parentTxt) && !sponsorRe.test(parentTxt)) continue;
    pushSnippet(val, parentTxt);
  }
  // 2-C: 숨겨진 <textarea>/<input type="hidden"> 중 주변에 협찬/스폰서 문구가 있는 배너 HTML 스니펫
  for (const el of document.querySelectorAll('textarea, input[type="hidden"]')) {
    if (isVisible(el) || isExcluded(el)) continue;
    if (el.closest('.modal:not(.show), [role="dialog"]:not(.show)')) continue;
    const val = (el.value !== undefined && el.value !== '' ? el.value : (el.textContent || '')).trim();
    if (!/<img\\b/i.test(val)) continue;
    const wrap = el.closest(containerSel) || el.parentElement;
    const wtxt = wrap ? (wrap.textContent || '').replace(/\\s+/g, ' ').trim() : '';
    if (excludeTextRe.test(wtxt) && !sponsorRe.test(wtxt)) continue;
    if (sponsorRe.test(wtxt) || /_sp\\/|sponsor|disclosure|fairtrade|공정위|협찬/i.test(val)) {
      pushSnippet(val, wtxt);
    }
  }

  // 공용 상향 문맥 탐색: Tailwind/React 이미지 래퍼 <div> 등 중첩 컨테이너에서 가장 가까운 스폰서 문맥 탐색
  // (400자 초과·다른 배너 크기 이미지 공존·제외 영역 도달 시 중단하여 매장 사진/썸네일 오탐 차단)
  const isBannerSizedImg = (el, hidden) => {
    if (!el || isExcluded(el)) return false;
    const src = imgSrc(el);
    if (isExcludedImgSrc(src)) return false;
    if (hidden) {
      const w = el.naturalWidth || parseInt(el.getAttribute('width') || '0', 10) || 0;
      const h = el.naturalHeight || parseInt(el.getAttribute('height') || '0', 10) || 0;
      return !((w > 0 && w < cfg.minWidth) || (h > 0 && h < cfg.minHeight));
    }
    if (!isVisible(el)) return false;
    const rect = el.getBoundingClientRect();
    return Math.round(rect.width) >= cfg.minWidth && Math.round(rect.height) >= cfg.minHeight;
  };

  const hasOtherBannerImg = (root, selfImg, hidden) => {
    const selfSrc = imgSrc(selfImg);
    for (const candidate of root.querySelectorAll('img')) {
      if (candidate === selfImg) continue;
      if (!isBannerSizedImg(candidate, hidden)) continue;
      if (imgSrc(candidate) === selfSrc) continue;
      return true;
    }
    return false;
  };

  const findSponsorContext = (img, hidden) => {
    let cur = img.closest(containerSel) || img.parentElement;
    let firstTxt = '';
    for (let depth = 0; depth < 6 && cur && cur !== document.body && cur !== document.documentElement; depth++, cur = cur.parentElement) {
      if (cur.tagName === 'MAIN' || isExcluded(cur)) break;
      if (hidden && cur.closest('.modal:not(.show), [role="dialog"]:not(.show)')) break;
      const rawTxt = hidden ? (cur.textContent || '') : (cur.innerText || '');
      const txt = rawTxt.replace(/\\s+/g, ' ').trim();
      if (depth === 0) firstTxt = txt;
      if (txt.length > plainMaxLen) break;
      if (depth > 0 && hasOtherBannerImg(cur, img, hidden)) break;
      if (excludeTextRe.test(txt) && !sponsorRe.test(txt)) {
        if (depth === 0 || !firstTxt) return { excluded: true, matched: false, text: txt.slice(0, plainMaxLen) };
        break;
      }
      if (sponsorRe.test(txt)) {
        return { excluded: false, matched: true, text: txt };
      }
    }
    const baseTxt = firstTxt.slice(0, plainMaxLen);
    return {
      excluded: !!(excludeTextRe.test(baseTxt) && !sponsorRe.test(baseTxt)),
      matched: sponsorRe.test(baseTxt),
      text: baseTxt,
    };
  };

  // Tier 3: 협찬/공정위 문구가 포함된 일반 섹션·테이블 행·중첩 래퍼 DOM의 배너 이미지
  const tier3 = [];
  for (const img of document.querySelectorAll('img')) {
    if (!isVisible(img) || isExcluded(img)) continue;
    const src = imgSrc(img);
    if (isExcludedImgSrc(src)) continue;
    const rect = img.getBoundingClientRect();
    const rw = Math.round(rect.width);
    const rh = Math.round(rect.height);
    // 1x1 추적 픽셀·아이콘 등 실제 표시 크기가 배너보다 작은 이미지는 naturalWidth가 커도 제외
    if (rw < cfg.minWidth || rh < cfg.minHeight) continue;
    const alt = (img.alt || '').trim();
    const ctx = findSponsorContext(img, false);
    if (ctx.excluded) continue;
    if (sponsorRe.test(alt) || /^#?협찬/i.test(alt) || ctx.matched || /sponsor|disclosure|fairtrade|공정위/i.test(src)) {
      const rec = imgRecord(img, ctx.text, 'tier3_section');
      if (rec) tier3.push(rec);
    }
  }

  // Fallback: 비활성 탭 패널(예: '캠페인가이드' display:none) 안의 스폰서배너 (모달·위젯·헤더/푸터는 엄격 차단)
  const tabFallback = [];
  const isHiddenNonModal = (el) => {
    if (!el || el.nodeType !== 1) return false;
    if (isVisible(el) || isExcluded(el)) return false;
    if (el.closest('.modal:not(.show), [role="dialog"]:not(.show)')) return false;
    return true;
  };
  for (const btn of document.querySelectorAll('button, input[type="button"], a')) {
    if (!isHiddenNonModal(btn)) continue;
    const btxt = (btn.textContent || btn.value || '').trim();
    if (!btxt || excludeTextRe.test(btxt)) continue;
    const isExplicitCopy = copyRe.test(btxt);
    const isPlainCopy = !isExplicitCopy && plainCopyRe.test(btxt);
    if (!isExplicitCopy && !isPlainCopy) continue;
    const wrap = btn.closest(containerSel) || btn.parentElement;
    if (!wrap || isExcluded(wrap) || wrap.closest('.modal:not(.show), [role="dialog"]:not(.show)')) continue;
    const wtxt = (wrap.textContent || '').replace(/\\s+/g, ' ').trim();
    if (isPlainCopy) {
      if (wtxt.length > plainMaxLen || !sponsorRe.test(wtxt) || excludeCopyCtxRe.test(wtxt)) continue;
    } else if (excludeTextRe.test(wtxt) && !sponsorRe.test(wtxt)) {
      continue;
    }
    for (const img of wrap.querySelectorAll('img')) {
      if (isExcluded(img)) continue;
      const rec = imgRecord(img, wtxt, 'tab_fallback_button_wrap');
      if (rec) tabFallback.push(rec);
    }
  }
  for (const img of document.querySelectorAll('img')) {
    if (!isHiddenNonModal(img)) continue;
    const src = imgSrc(img);
    if (isExcludedImgSrc(src)) continue;
    const w = img.naturalWidth || parseInt(img.getAttribute('width') || '0', 10) || 0;
    const h = img.naturalHeight || parseInt(img.getAttribute('height') || '0', 10) || 0;
    if ((w > 0 && w < cfg.minWidth) || (h > 0 && h < cfg.minHeight)) continue;
    const alt = (img.alt || '').trim();
    const ctx = findSponsorContext(img, true);
    if (ctx.excluded) continue;
    if (
      /^#?협찬/i.test(alt)
      || sponsorRe.test(alt)
      || (ctx.matched && /_sp\\/|sponsor|disclosure|fairtrade|공정위/i.test(src))
    ) {
      const rec = imgRecord(img, ctx.text, 'tab_fallback_section');
      if (rec) tabFallback.push(rec);
    }
  }

  // 로그인 신호 및 캠페인 본문 텍스트 (header/nav/footer 제외로 로그인 닉네임·메뉴 노이즈 차단)
  const bodyText = (document.body ? document.body.innerText : '') || '';
  let contentText = bodyText;
  if (document.body) {
    const clone = document.body.cloneNode(true);
    for (const rm of clone.querySelectorAll('header, nav, footer, script, style, noscript, .modal:not(.show)')) {
      rm.remove();
    }
    const cleaned = (clone.innerText || clone.textContent || '').trim();
    if (cleaned) contentText = cleaned;
  }
  const hasPasswordInput = !!document.querySelector('input[type="password"]');
  const loginLinkVisible = Array.from(document.querySelectorAll('a, button')).some(el => {
    if (!isVisible(el)) return false;
    const t = (el.innerText || '').trim();
    return /^(로그인|회원가입|간편\\s*로그인|카카오\\s*로그인|네이버\\s*로그인)$/.test(t);
  });
  const logoutLinkVisible = Array.from(document.querySelectorAll('a, button')).some(el => {
    if (!isVisible(el)) return false;
    const t = (el.innerText || '').trim();
    return /^(로그아웃|마이페이지|내\\s*캠페인)$/.test(t);
  });
  let unusedVoucherButton = '';
  for (const el of document.querySelectorAll('button, input[type="button"], a')) {
    if (!isVisible(el) || isExcluded(el)) continue;
    const t = (el.innerText || el.value || '').trim();
    if (t && unusedVoucherRe.test(t)) {
      unusedVoucherButton = t;
      break;
    }
  }

  return {
    finalUrl: location.href,
    title: (document.title || '').trim(),
    bodyText: bodyText.trim(),
    contentText: contentText.trim(),
    hasPasswordInput,
    loginLinkVisible,
    logoutLinkVisible,
    unusedVoucherButton,
    tier1,
    tier2Snippets,
    tier2ClipboardUrls,
    tier3,
    tabFallback,
  };
}
"""


def _infer_position(hint: str) -> str:
    cleaned = _UI_COPY_HINT_RE.sub(" ", hint or "")
    if _TOP_HINT_RE.search(cleaned):
        return "top"
    if _BOTTOM_HINT_RE.search(cleaned):
        return "bottom"
    return "top"


async def _reveal_lazy_images(page: Page) -> None:
    """클릭·이동 없이 읽기 전용 스크롤만으로 뷰포트 아래 loading=lazy 배너 이미지를 로드·디코딩합니다."""
    try:
        has_lazy = await page.evaluate(
            """() => {
                const imgs = Array.from(document.querySelectorAll('img'));
                return imgs.some(i => i.loading === 'lazy' || !i.complete || i.naturalWidth === 0);
            }"""
        )
        if not has_lazy:
            return
        await page.evaluate(
            """async () => {
                const docH = Math.max(
                    document.body ? document.body.scrollHeight : 0,
                    document.documentElement ? document.documentElement.scrollHeight : 0
                );
                const vh = window.innerHeight || 900;
                if (docH > vh) {
                    const steps = Math.min(4, Math.max(2, Math.ceil(docH / vh)));
                    for (let i = 1; i <= steps; i++) {
                        window.scrollTo(0, Math.round((docH * i) / steps));
                        await new Promise(r => setTimeout(r, 140));
                    }
                }
                const deadline = Date.now() + 1200;
                while (Date.now() < deadline) {
                    const pending = Array.from(document.querySelectorAll('img')).some(
                        i => i.loading === 'lazy' && !i.complete && i.getClientRects().length > 0
                    );
                    if (!pending) break;
                    await new Promise(r => setTimeout(r, 100));
                }
                window.scrollTo(0, 0);
            }"""
        )
    except Exception:
        pass


def _banner_not_found_message(host: str, final_path: str, final_query: str) -> str:
    norm_host = (host or "").lower().removeprefix("www.")
    low_path = (final_path or "").lower()
    low_query = (final_query or "").lower()
    if norm_host == "reviewplace.co.kr" and low_path.startswith("/pr") and "request=wrv" not in low_query:
        return (
            f"{host} 캠페인 가이드라인은 읽었지만, 리뷰플레이스는 일반 공고(/pr/?id=...)가 아니라 "
            "'마이페이지 > 선정된 캠페인 > 리뷰등록' 페이지(/pr/?id=...&request=wrv)에만 스폰서 배너가 표시됩니다. "
            "해당 리뷰등록 페이지 주소를 전달해 주시면 바로 자동 추출합니다."
        )
    if norm_host == "dinnerqueen.net" and low_path.startswith("/taste/"):
        return (
            f"{host} 캠페인 가이드라인은 읽었지만, 디너의여왕은 캠페인 소개 페이지(/taste/...)가 아니라 "
            "알림·마이페이지의 '초대권 확인' 링크(diq.kr/i/... 또는 dinnerqueen.net/i2/...)에서 사용처리 후 리뷰 등록 전에만 배너가 표시됩니다. "
            "해당 초대권 주소를 전달해 주시면 바로 자동 추출합니다."
        )
    if norm_host == "popomon.com" and low_path.startswith("/next/mycampaign"):
        return (
            f"{host} 목록 페이지(/next/mycampaign)에는 스폰서 배너가 없습니다. "
            "선정된 개별 캠페인 상세 페이지(/next/campaign/{id}) 주소를 전달해 주시면 바로 자동 추출합니다."
        )
    if norm_host == "4blog.net" and low_path.startswith("/user/reviewpage/"):
        return (
            f"{host} 리뷰 등록 페이지(/user/reviewPage/...)에는 스폰서 배너가 없습니다. "
            "캠페인 상세 페이지(/campaign/{id}/) 주소를 전달해 주시면 바로 자동 추출합니다."
        )
    return (
        f"{host} 캠페인 가이드라인은 읽었지만 이 페이지(모집 공고 등)에는 협찬 배너가 없습니다. "
        "배너가 '마이페이지 > 선정된 캠페인 > 초대권(사용처리 후 하단) / 리뷰등록 / 배너 등록 가이드' 또는 당첨 안내 메일에 따로 있다면 "
        "그 페이지 주소를 알려 주시면 바로 자동 추출합니다(또는 배너 이미지 파일 path + link_url 직접 지정 가능)."
    )


def _clean_guidelines(raw_text: str) -> str:
    text = re.sub(r"[ \t]+", " ", raw_text or "")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = writing_sources.without_locations(text)
    if len(text) > MAX_GUIDELINES_CHARS:
        text = text[:MAX_GUIDELINES_CHARS].rstrip() + "\n…(이하 생략)"
    return text


async def _pick_valid_banner(dom: dict[str, Any], base_url: str) -> dict[str, Any] | None:
    """Tier 1 → Tier 2 → Tier 3 순으로 첫 유효 배너(SSRF 검증 통과)를 고릅니다."""
    # Tier 1: wrapper/dataset 결과 병합(같은 image_url에 link_url이 한쪽에만 있는 경우 보완)
    tier1_merged: dict[str, dict[str, Any]] = {}
    for item in dom.get("tier1") or []:
        raw_img = (item.get("image_url") or "").strip()
        if not raw_img:
            continue
        img_url = urljoin(base_url, raw_img)
        raw_link = (item.get("link_url") or "").strip()
        link_url = urljoin(base_url, raw_link) if raw_link else ""
        prev = tier1_merged.get(img_url)
        if prev is None:
            tier1_merged[img_url] = {**item, "image_url": img_url, "link_url": link_url}
        else:
            if not prev.get("link_url") and link_url:
                prev["link_url"] = link_url
            if not prev.get("alt_text") and item.get("alt_text"):
                prev["alt_text"] = item["alt_text"]
            if (item.get("width") or 0) > (prev.get("width") or 0):
                prev["width"], prev["height"] = item.get("width", 0), item.get("height", 0)

    tier1_explicit: list[dict[str, Any]] = []
    tier1_wrap: list[dict[str, Any]] = []
    for item in tier1_merged.values():
        if item.get("tier") == "tier1_button_wrap":
            tier1_wrap.append(item)
        else:
            tier1_explicit.append(item)

    # 우선순위: 명시적 래퍼/dataset → 클립보드 HTML 스니펫·순수 이미지 URL → 복사 버튼 인접 이미지 → Tier 3 → 비활성 탭
    candidates: list[dict[str, Any]] = list(tier1_explicit)

    # Tier 2: HTML 코드 박스 스니펫 및 클립보드 순수 이미지 URL
    for box in dom.get("tier2Snippets") or []:
        parsed = parse_banner_snippet_html(box.get("snippet") or "", base_url)
        if parsed:
            candidates.append({
                "tier": "tier2_snippet",
                "image_url": parsed["image_url"],
                "link_url": parsed["link_url"],
                "alt_text": parsed["alt_text"],
                "width": 0,
                "height": 0,
                "hint": box.get("hint") or "",
            })
    for item in dom.get("tier2ClipboardUrls") or []:
        raw_img = (item.get("image_url") or "").strip()
        if not raw_img:
            continue
        candidates.append({
            **item,
            "image_url": urljoin(base_url, raw_img),
            "link_url": "",
        })

    candidates.extend(tier1_wrap)

    # Tier 3: 협찬/공정위 섹션 DOM
    for item in dom.get("tier3") or []:
        raw_img = (item.get("image_url") or "").strip()
        if not raw_img:
            continue
        raw_link = (item.get("link_url") or "").strip()
        candidates.append({
            **item,
            "image_url": urljoin(base_url, raw_img),
            "link_url": urljoin(base_url, raw_link) if raw_link else "",
        })

    # Fallback: 비활성 탭 패널(모달·위젯 제외) — 보이는 배너 후보가 없을 때만 뒤순위 검토
    for item in dom.get("tabFallback") or []:
        raw_img = (item.get("image_url") or "").strip()
        if not raw_img:
            continue
        raw_link = (item.get("link_url") or "").strip()
        candidates.append({
            **item,
            "image_url": urljoin(base_url, raw_img),
            "link_url": urljoin(base_url, raw_link) if raw_link else "",
        })

    for cand in candidates:
        try:
            valid_img = await validate_external_url_async(cand["image_url"])
        except ValueError:
            continue
        valid_link: str | None = None
        if cand.get("link_url"):
            try:
                valid_link = await validate_external_url_async(cand["link_url"])
            except ValueError:
                valid_link = None
        hint = (cand.get("hint") or "").strip()
        return {
            "source_tier": cand.get("tier", ""),
            "image_url": valid_img,
            "link_url": valid_link,
            "alt_text": (cand.get("alt_text") or "").strip()[:MAX_ALT_CHARS],
            "width": int(cand.get("width") or 0),
            "height": int(cand.get("height") or 0),
            "position_hint": _infer_position(hint),
            "position_note": hint,
        }
    return None


def _needs_login_response(host: str, title: str, target_url: str, login_url: str) -> dict[str, Any]:
    return {
        "status": "needs_login",
        "needs_login": True,
        "action_required": "STOP_AND_WAIT_FOR_USER_LOGIN",
        "platform_host": host,
        "campaign_title": title,
        "login_url": login_url,
        "banner": None,
        "guidelines_summary": "",
        "message": (
            f"{host} 페이지는 로그인이 필요합니다. 로그인 창({login_url})에서 사용자가 직접 로그인을 마친 뒤 "
            "'로그인 완료'라고 답하면 fetch_sponsor_banner를 다시 호출하세요(로그인 전에는 글 작성을 진행하지 않습니다)."
        ),
    }


async def fetch_campaign_banner(ctx: BrowserContext, page: Page, url: str) -> dict[str, Any]:
    """단일 체험단 캠페인 URL을 열어 배너와 가이드라인을 추출합니다(읽기 전용, 버튼 클릭·크롤링 없음)."""
    target_url = await validate_external_url_async(url)
    await install_ssrf_route(page)
    http_status: int | None = None
    try:
        resp = await page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
        http_status = resp.status if resp is not None else None
        try:
            await page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        await page.wait_for_timeout(1200)

        final_url = await validate_external_url_async(page.url)
        await _reveal_lazy_images(page)
        dom = await page.evaluate(_EXTRACT_DOM_JS, _DOM_EXTRACT_CONFIG)
    finally:
        try:
            await page.unroute_all(behavior="ignoreErrors")
        except Exception:
            pass

    body_text = dom.get("bodyText") or ""
    content_text = dom.get("contentText") or body_text
    host = (urlparse(final_url).hostname or "").lower()
    title = (dom.get("title") or "").strip()
    guidelines = _clean_guidelines(content_text)

    # 0. HTTP 403 등 접근 차단 판정 (자동 재시도 없음)
    if http_status == 403 or "403 forbidden" in title.lower():
        headless_hint = " 현재 HEADLESS=true 설정이므로 HEADLESS=false로 화면 Chrome을 켜야 접근되는 사이트일 수 있습니다." if config.HEADLESS else ""
        return {
            "status": "blocked",
            "needs_login": False,
            "action_required": "STOP_AND_ASK_USER",
            "http_status": http_status,
            "platform_host": host,
            "campaign_title": title,
            "banner": None,
            "guidelines_summary": "",
            "message": (
                f"{host} 페이지가 접근을 차단했습니다(HTTP 403). 자동 재시도하지 않습니다.{headless_hint} "
                "사용자에게 상황을 알리고, 배너 이미지 파일(path)과 링크를 직접 받아 진행할지 확인하세요."
            ),
        }

    # 1. 명확한 로그인 경로 리다이렉트 판정
    parsed_final = urlparse(final_url)
    final_path = parsed_final.path or ""
    final_query = parsed_final.query or ""
    if _LOGIN_PATH_RE.search(final_path):
        return _needs_login_response(host, title, target_url, final_url)

    # 로그인 창을 열 때 쓸 2단계 단순 URL(주요 7개 사이트 로그인 URL 우선, 그 외는 캠페인 URL)
    resolved_login_url = known_login_url(host) or target_url

    # 2. 배너 후보 추출 (Tier 1 → 2 → 3)
    picked = await _pick_valid_banner(dom, final_url)
    if picked is None:
        has_campaign_hints = any(k in content_text for k in ("가이드라인", "제공", "키워드", "미션", "체험"))
        is_short_login_gate = dom.get("hasPasswordInput") or (
            len(body_text) < 300 and dom.get("loginLinkVisible") and not has_campaign_hints
        )
        if is_short_login_gate:
            return _needs_login_response(host, title, target_url, resolved_login_url)
        logged_out = bool(dom.get("loginLinkVisible") and not dom.get("logoutLinkVisible"))
        if logged_out:
            return {
                "status": "banner_not_found_maybe_login",
                "needs_login": True,
                "action_required": "STOP_AND_WAIT_FOR_USER_LOGIN",
                "platform_host": host,
                "campaign_title": title,
                "login_url": resolved_login_url,
                "banner": None,
                "guidelines_summary": guidelines,
                "message": (
                    f"{host} 페이지가 비로그인 상태라 협찬 배너를 찾지 못했습니다. "
                    f"로그인 창({resolved_login_url})에서 사용자가 먼저 로그인한 뒤 '로그인 완료'라고 답하면 "
                    "fetch_sponsor_banner를 다시 호출하세요."
                ),
            }
        unused_btn = (dom.get("unusedVoucherButton") or "").strip()
        if unused_btn:
            return {
                "status": "voucher_unused",
                "needs_login": False,
                "action_required": "STOP_AND_WAIT_FOR_USER_ACTION",
                "platform_host": host,
                "campaign_title": title,
                "action_url": final_url,
                "voucher_button_text": unused_btn,
                "banner": None,
                "guidelines_summary": guidelines,
                "message": (
                    f"{host} 캠페인 가이드라인은 읽었지만, 현재 페이지가 미사용 초대권/체험권 상태('{unused_btn}' 버튼 표시)라 "
                    "스폰서 배너가 아직 생성되지 않았습니다. 이미 매장 체험을 마치셨다면 사용자가 직접 사용처리를 누른 뒤 "
                    "같은 URL로 fetch_sponsor_banner를 다시 호출하세요(방문 전이라면 절대 미리 누르지 마세요)."
                ),
            }
        return {
            "status": "banner_not_found",
            "needs_login": False,
            "platform_host": host,
            "campaign_title": title,
            "banner": None,
            "guidelines_summary": guidelines,
            "message": _banner_not_found_message(host, final_path, final_query),
        }

    # 3. 백업 이미지 다운로드 및 캐시 저장
    cached_image_path: str | None = None
    backup_error: str | None = None
    try:
        saved_img = await _download_banner_image(ctx, picked["image_url"], referer=final_url)
        cached_image_path = saved_img["path"]
        if not picked["width"] and saved_img.get("width"):
            picked["width"] = saved_img["width"]
            picked["height"] = saved_img["height"]
    except Exception as e:
        backup_error = str(e)
        log.warning("협찬 배너 백업 이미지 저장 실패(%s): %s", picked["image_url"], e)

    banner_meta = {
        "platform_host": host,
        "campaign_title": title,
        "image_url": picked["image_url"],
        "link_url": picked["link_url"],
        "alt_text": picked["alt_text"],
        "width": picked["width"],
        "height": picked["height"],
        "position_hint": picked["position_hint"],
        "position_note": picked["position_note"],
        "cached_image_path": cached_image_path,
        "source_tier": picked["source_tier"],
    }
    banner_ref = await asyncio.to_thread(save_banner_cache_sync, banner_meta)

    result: dict[str, Any] = {
        "status": "ok",
        "needs_login": False,
        "banner_ref": banner_ref,
        "platform_host": host,
        "campaign_title": title,
        "banner": {
            "image_url": picked["image_url"],
            "link_url": picked["link_url"],
            "alt_text": picked["alt_text"],
            "width": picked["width"],
            "height": picked["height"],
            "cached_image_path": cached_image_path,
            "position_hint": picked["position_hint"],
            "position_note": picked["position_note"],
        },
        "guidelines_summary": guidelines,
        "placement_guide": (
            "write_post 호출 시 sponsored(텍스트 협찬 표기)는 반드시 그대로 채우고, "
            "이미지 파일명('_footer' 등)에 현혹되지 말고 반드시 position_hint에 따라 배치하세요: "
            "position_hint='top'이면 blocks[0](sponsored 직후)에, 'bottom'이면 마무리 상자(quote) 뒤에 "
            f"Block(type='banner', banner_ref='{banner_ref}')을 배치해야 합니다(위치 불일치 시 write_post가 저장을 거부합니다). "
            "HEADLESS=false(기본)에서는 로컬 파일 업로드가 아니라 클립보드 HTML 붙여넣기(clipboard_paste)로 "
            "원본 외부 추적 img src와 링크를 그대로 유지해 삽입합니다."
        ),
    }
    if backup_error:
        result["backup_image_warning"] = f"백업 이미지 저장 실패({backup_error}). 화면 모드 붙여넣기는 그대로 가능합니다."
    return result
