"""외부 URL SSRF·NAT64 검증, 리다이렉트 안전 다운로드, 원자적 파일 쓰기 공용 가드.

- sponsor_banner, thumbnail, thumbnail_refs가 동일한 SSRF+NAT64(64:ff9b::/96)·IPv4-mapped 차단 규칙을 공유합니다.
- resolve_fn / forbidden_ip_fn 콜백 주입을 지원해 기존 모듈 단위 테스트의 DNS·IP 모킹과 100% 호환됩니다.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import socket
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.parse import urljoin, urlparse

log = logging.getLogger(__name__)

NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")
_STREAM_CHUNK_BYTES = 65536


def is_forbidden_ip(ip_str: str) -> bool:
    """사설·루프백·링크로컬·멀티캐스트·예약·CGNAT(비공인) IP를 차단합니다.

    RFC 6052 Well-Known NAT64(64:ff9b::/96) 및 IPv4-mapped(::ffff:0:0/96)는 하위 32비트 IPv4를 꺼내 재판정합니다.
    """
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            addr = addr.ipv4_mapped
        elif addr in NAT64_WELL_KNOWN_PREFIX:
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


def resolve_host_ips(host: str, port: int) -> list[str]:
    """호스트의 IP 주소 목록을 해석합니다(IP 리터럴은 DNS 조회 없이 반환)."""
    stripped = host.strip("[]")
    try:
        ipaddress.ip_address(stripped)
        return [stripped]
    except ValueError:
        pass
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(info[4][0] for info in infos if info[4]))


def _is_allowed_domain(host: str, allowed_base_domains: Iterable[str]) -> bool:
    norm = (host or "").strip().lower().rstrip(".")
    if not norm:
        return False
    return any(norm == d or norm.endswith("." + d) for d in allowed_base_domains)


def validate_http_url_sync(
    url: str,
    *,
    allowed_schemes: tuple[str, ...] = ("http", "https"),
    allowed_base_domains: Iterable[str] | None = None,
    domain_err_msg: str = "",
    resolve_fn: Callable[[str, int], list[str]] | None = None,
    forbidden_ip_fn: Callable[[str], bool] | None = None,
    log_prefix: str = "SSRF 차단",
) -> str:
    """외부 http/https 공개 URL만 허용하고 사설·루프백·메타데이터·CGNAT 주소를 차단합니다."""
    raw = (url or "").strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("올바른 http/https 주소가 아닙니다.")
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme not in allowed_schemes:
        allowed_txt = "/".join(allowed_schemes)
        raise ValueError(f"허용되지 않는 URL 스킴입니다({parsed.scheme or '없음'}). {allowed_txt}만 허용합니다.")
    if parsed.username or parsed.password:
        raise ValueError("인증 정보(아이디/비밀번호)가 포함된 URL은 허용하지 않습니다.")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("URL에 호스트 이름이 없습니다.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"로컬/내부 호스트는 접근할 수 없습니다: {host}")
    if allowed_base_domains is not None and not _is_allowed_domain(host, allowed_base_domains):
        raise ValueError(domain_err_msg or f"허용되지 않은 도메인입니다: {host}")
    port = parsed.port or (443 if scheme == "https" else 80)
    resolver = resolve_fn or resolve_host_ips
    ip_checker = forbidden_ip_fn or is_forbidden_ip
    try:
        ips = resolver(host, port)
    except OSError as e:
        raise ValueError(f"호스트 주소를 확인할 수 없습니다({host}): {e}") from None
    if not ips:
        raise ValueError(f"호스트의 IP 주소를 확인할 수 없습니다: {host}")
    for ip in ips:
        if ip_checker(ip):
            log.warning("%s: host=%s, ip=%s", log_prefix, host, ip)
            raise ValueError(f"보안상 사설·로컬·메타데이터 주소에는 접근할 수 없습니다: {host}")
    return raw


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download_external_bytes_sync(
    url: str,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    max_redirects: int = 3,
    timeout_sec: float = 8.0,
    referer: str = "",
    allowed_schemes: tuple[str, ...] = ("http", "https"),
    allowed_base_domains: Iterable[str] | None = None,
    domain_err_msg: str = "",
    resolve_fn: Callable[[str, int], list[str]] | None = None,
    forbidden_ip_fn: Callable[[str], bool] | None = None,
    user_agent: str = "naver-blog-writer/1.0",
) -> tuple[bytes, str]:
    """리다이렉트 매 홉마다 SSRF+NAT64를 재검증하고 청크 스트리밍으로 max_bytes 상한을 강제해 바이트를 받습니다."""
    cur_url = validate_http_url_sync(
        url,
        allowed_schemes=allowed_schemes,
        allowed_base_domains=allowed_base_domains,
        domain_err_msg=domain_err_msg,
        resolve_fn=resolve_fn,
        forbidden_ip_fn=forbidden_ip_fn,
    )
    opener = urllib.request.build_opener(_NoRedirectHandler())
    headers = {"User-Agent": user_agent}
    if referer:
        headers["Referer"] = referer

    for hop in range(max_redirects + 1):
        req = urllib.request.Request(cur_url, headers=headers)
        try:
            resp = opener.open(req, timeout=timeout_sec)
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400:
                loc = e.headers.get("Location") or e.headers.get("location")
                e.close()
                if not loc or hop >= max_redirects:
                    raise ValueError(f"리다이렉트가 허용 한도({max_redirects}회)를 초과했거나 대상이 없습니다.") from None
                cur_url = validate_http_url_sync(
                    urljoin(cur_url, loc.strip()),
                    allowed_schemes=allowed_schemes,
                    allowed_base_domains=allowed_base_domains,
                    domain_err_msg=domain_err_msg,
                    resolve_fn=resolve_fn,
                    forbidden_ip_fn=forbidden_ip_fn,
                )
                continue
            code = e.code
            e.close()
            raise ValueError(f"외부 이미지를 내려받지 못했습니다(HTTP {code}).") from None
        except Exception as e:
            raise ValueError(f"외부 이미지 요청 실패: {e}") from None

        with resp:
            status = getattr(resp, "status", 200)
            if status < 200 or status >= 300:
                raise ValueError(f"외부 이미지를 내려받지 못했습니다(HTTP {status}).")
            clen = resp.headers.get("Content-Length") or resp.headers.get("content-length")
            if clen and clen.strip().isdigit() and int(clen.strip()) > max_bytes:
                raise ValueError(f"파일 크기가 상한({max_bytes // (1024 * 1024)}MiB)을 초과합니다.")
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = resp.read(_STREAM_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"파일 크기가 상한({max_bytes // (1024 * 1024)}MiB)을 초과합니다.")
                chunks.append(chunk)
            return b"".join(chunks), cur_url

    raise ValueError("리다이렉트 처리에 실패했습니다.")


def atomic_write_bytes(dest: Path, data: bytes) -> None:
    """임시 파일 작성 후 os.replace로 원자적으로 저장합니다."""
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
