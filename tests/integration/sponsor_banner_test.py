"""협찬 체험단 배너·가이드 수집(sponsor_banner) 및 SSRF·캐시·패킷 연동 회귀 테스트.

로컬 mock HTTP 서버로 외부 네트워크 없이 실행됩니다.

    BROWSER_CHANNEL=chrome uv run python tests/integration/sponsor_banner_test.py
"""

from __future__ import annotations

import asyncio
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

from PIL import Image

tmp = Path(tempfile.mkdtemp(prefix="nbw_banner_test_"))
os.environ["NBW_NO_DOTENV"] = "1"
os.environ.update(
    NBW_HOME=str(tmp / "home"),
    YOUTUBE_GUIDE_DIR=str(tmp / "home"),
    MEDIA_ROOTS=str(tmp / "media"),
    NAVER_BLOG_ID="testblog",
    HEADLESS=os.environ.get("HEADLESS", "true"),
)
(tmp / "media").mkdir(parents=True, exist_ok=True)

# 200x60 PNG 배너 이미지 바이트 생성
_buf = io.BytesIO()
Image.new("RGB", (200, 60), (240, 120, 40)).save(_buf, format="PNG")
BANNER_PNG = _buf.getvalue()

LARGE_DECO_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="80"><rect width="320" height="80" fill="#eee"/></svg>'

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


class MockCampaignHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        return

    def _send(self, status: int, body: bytes, ctype: str = "text/html; charset=utf-8", headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        host = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/banner.png" or self.path == "/store-photo.png" or self.path == "/images/warning.png" or self.path.startswith("/bottomImgView/"):
            self._send(200, BANNER_PNG, "image/png")
            return
        if self.path == "/large-deco.svg":
            self._send(200, LARGE_DECO_SVG, "image/svg+xml")
            return
        if self.path == "/redirect-ok":
            self._send(302, b"", headers={"Location": "/banner.png"})
            return
        if self.path == "/redirect-ssrf":
            self._send(302, b"", headers={"Location": "http://169.254.169.254/latest/meta-data/"})
            return
        if self.path == "/bad-image":
            self._send(200, b"<html>not an image</html>", "text/html; charset=utf-8")
            return
        if self.path == "/4blog":
            html_body = f"""<!doctype html><html><head><title>부오상회 을지로점 체험단 | 포블로그</title></head><body>
            <header><a href="/login">로그인</a></header>
            <div id="widget" class="modal fade" style="display:none">
              <textarea id="widget-code">&lt;a href="{host}/wrong-widget"&gt;&lt;img src="{host}/banner.png"&gt;&lt;/a&gt;</textarea>
            </div>
            <main>
              <h1>[서울/을지로] 부오상회 을지로점</h1>
              <p>제공 내역: 점심 한상 2인 제공</p>
              <p>필수 키워드: 을지로 점심 맛집, 힙지로 맛집</p>
              <p>가이드라인: 사진 15장 이상, 1000자 이상 작성</p>
              <div class="sponsor-banner-wrap disclosure-banner-wrap">
                <a class="disclosure-banner-preview" href="{host}/sponsor-landing" title="포블로그">
                  <img src="{host}/banner.png" alt="포블로그 블로그 체험단 협찬" width="200" height="60">
                </a>
                <button type="button" id="copySponsorBannerBtn" data-banner-src="{host}/banner.png" data-banner-alt="포블로그 블로그 체험단 협찬">배너 복사하기</button>
                <p class="sponsor-banner-hint">복사 후 블로그 글 본문 맨 위에 붙여넣기 하세요</p>
              </div>
            </main>
            </body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/gangnam":
            html_body = f"""<!doctype html><html><head><title>강남맛집 체험단</title></head><body>
            <header><a href="/login">로그인</a></header>
            <ul id="head_banner" class="head_banner slick-slider">
              <li><a href="{host}/business/"><img src="{host}/banner.png" width="200" height="60"></a></li>
            </ul>
            <main>
              <h1>[서울 종로] 키테</h1>
              <p>3만원 체험권 (2인 기준)</p>
              <p>키워드: 관철동술집, 종로이자카야</p>
              <p>가이드라인: 사진 15장 이상, 지도 위치 링크 필수, 텍스트 1000자 이상</p>
            </main>
            </body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/reviewnote":
            self._send(302, b"", headers={"Location": "/sns/login"})
            return
        if self.path == "/sns/login":
            self._send(200, b"<!doctype html><html><head><title>Login</title></head><body><form><input type='password'><button>Login</button></form></body></html>")
            return
        if self.path == "/textarea-site":
            snippet = f'&lt;a href="{host}/revu-link"&gt;&lt;img src="{host}/redirect-ok" alt="레뷰 협찬 배너"&gt;&lt;/a&gt;'
            html_body = f"""<!doctype html><html><head><title>레뷰 캠페인</title></head><body>
            <main>
              <h1>성수동 카페 체험단</h1>
              <p>제공 내역: 아메리카노 2잔 + 디저트 1종</p>
              <section>
                <h2>공정위 배너 코드</h2>
                <p>아래 코드를 복사해 블로그 본문 하단에 붙여넣기 해주세요</p>
                <textarea rows="3" cols="60">{snippet}</textarea>
              </section>
            </main>
            </body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/gangnam-loggedin":
            filler = "안내문구 " * 90  # 450자 이상 큰 래퍼 오탐 방지 검증용
            html_body = f"""<!doctype html><html><head><title>강남맛집 체험단</title></head><body>
            <header><a href="/logout">로그아웃</a><a href="/mypage">마이페이지</a></header>
            <main>
              <div class="huge-page-wrap">
                <p>{filler} 스폰서배너 안내가 있는 큰 래퍼</p>
                <a href="{host}/wrong-big"><img src="{host}/banner.png" width="200" height="60"></a>
                <button type="button">복사</button>
              </div>
              <table>
                <tr><th>키워드</th><td><a href="{host}/wrong-kw"><img src="{host}/banner.png" width="200" height="60"></a><button type="button">복사</button></td></tr>
                <tr><th>스폰서배너</th><td><a href="{host}/gn-sponsor-link"><img src="{host}/banner.png" alt="#협찬" width="200" height="60"></a><button type="button">복사</button></td></tr>
              </table>
            </main>
            </body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/forbidden":
            self._send(403, b"<!doctype html><html><head><title>403 Forbidden</title></head><body>403 Forbidden</body></html>")
            return
        if self.path.startswith("/oauth-login"):
            keep_open = "keep_open=1" in self.path
            popup_url = "/plugin/social/popup?provider=naver" + ("&keep_open=1" if keep_open else "")
            html_body = (
                "<!doctype html><html><head><title>소셜 로그인</title></head><body>"
                f"<button id='naver_oauth_btn' onclick=\"window.open('{popup_url}', 'oauth_pop', 'width=500,height=600')\">네이버 로그인</button>"
                "</body></html>"
            )
            self._send(200, html_body.encode("utf-8"), headers={"Set-Cookie": "PHPSESSID=guest_sess; Path=/; HttpOnly"})
            return
        if self.path.startswith("/plugin/social/popup"):
            keep_open = "keep_open=1" in self.path
            close_js = "" if keep_open else "setTimeout(() => window.close(), 150);"
            html_body = (
                "<!doctype html><html><head><title>OAuth Callback</title></head><body>OAuth OK"
                f"<script>if (window.opener) {{ window.opener.location = '/oauth-campaign'; }} {close_js}</script>"
                "</body></html>"
            )
            self._send(
                200,
                html_body.encode("utf-8"),
                headers={"Set-Cookie": "PHPSESSID=oauth_ok_sess; Path=/; HttpOnly; SameSite=Lax"},
            )
            return
        if self.path.startswith("/oauth-campaign"):
            cookie_hdr = self.headers.get("Cookie", "")
            is_ok = "PHPSESSID=oauth_ok_sess" in cookie_hdr
            is_rotated = "PHPSESSID=rotated_sess" in cookie_hdr
            if is_ok or is_rotated:
                title = "ROTATED_SESSION_OK" if is_rotated else "OAUTH_SESSION_OK"
                extra_headers = (
                    {"Set-Cookie": "PHPSESSID=rotated_sess; Path=/; HttpOnly; SameSite=Lax"}
                    if ("rotate=1" in self.path and is_ok)
                    else None
                )
                html_body = f"""<!doctype html><html><head><title>{title}</title></head><body>
                <header><a href="/logout">로그아웃</a><a href="/mypage">마이페이지</a></header>
                <main>
                  <h1>강남맛집 OAuth 캠페인</h1>
                  <p>제공 내역: 디너 코스 2인</p>
                  <table>
                    <tr><th>스폰서배너</th><td><a href="{host}/oauth-banner-link"><img src="{host}/banner.png" alt="#협찬" width="200" height="60"></a><button type="button">복사</button></td></tr>
                  </table>
                </main>
                </body></html>"""
                self._send(200, html_body.encode("utf-8"), headers=extra_headers)
                return
            html_body = """<!doctype html><html><head><title>강남맛집 비로그인</title></head><body>
            <header><a href="/oauth-login">로그인</a></header>
            <main><h1>강남맛집 OAuth 캠페인</h1><p>제공 내역: 디너 코스 2인</p></main>
            </body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/voucher-unused":
            html_body = """<!doctype html><html><head><title>샘플 초대권</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <h1>샘플 체험단 방문 초대권</h1>
              <p>제공 내역: 2인 세트 체험권</p>
              <p>리뷰어 미션: 사진 10장 이상</p>
              <button type="button" onclick="do_use()">초대권 사용처리</button>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/voucher-used-false-positive":
            html_body = """<!doctype html><html><head><title>체험 완료 페이지</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <h1>샘플 체험단</h1>
              <p>가이드라인: 방문 후 작성해 주세요.</p>
              <button type="button">초대권 사용완료</button>
              <a href="/history">이용권 사용내역</a>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/clipboard-proto-rel":
            proto_rel = f"//127.0.0.1:{self.server.server_port}/banner.png"
            html_body = f"""<!doctype html><html><head><title>프로토콜 상대 배너</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <section>
                <p>스폰서 배너를 본문 최상단에 넣어 주세요.</p>
                <button type="button" data-clipboard-target="#bannerUrl">스폰서배너 코드 복사</button>
                <pre id="bannerUrl" style="display:none">{proto_rel}</pre>
              </section>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/nested-mobile-overlay":
            html_body = f"""<!doctype html><html><head><title>모바일 오버레이 배너</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <div class="section-row">
                <div><h2>🏳 스폰서 배너</h2></div>
                <div class="col">
                  <div class="flex-col">
                    <p>블로그 게시물 내 스폰서 배너를 삽입해 주세요</p>
                    <div class="rounded overflow-hidden">
                      <div class="relative">
                        <div class="overlay">우측 복사하기 버튼을 이용해주세요.</div>
                        <img src="{host}/bottomImgView/355998/777" width="450" height="100" alt="">
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/nested-php-td":
            html_body = f"""<!doctype html><html><head><title>중첩 테이블 배너</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <table>
                <tr>
                  <th>스폰서배너</th>
                  <td><div class="img-box"><a href="{host}/php-nested-link"><img src="{host}/banner.png" width="200" height="60" alt=""></a></div></td>
                </tr>
              </table>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/multi-img-guard":
            html_body = f"""<!doctype html><html><head><title>다중 이미지 오탐 방지</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <div class="compact-wrapper">
                <div class="photo-box"><img src="{host}/store-photo.png" width="300" height="200" alt="매장 사진"></div>
                <div class="sponsor-box">
                  <p>스폰서 배너를 본문 하단에 넣어 주세요.</p>
                  <div class="svg-deco"><img src="{host}/large-deco.svg" width="320" height="80" alt="스폰서 배너 장식"></div>
                  <div class="img-frame"><a href="{host}/real-banner-link"><img src="{host}/banner.png" width="200" height="60" alt=""></a></div>
                </div>
              </div>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/dinnerqueen-warning-guard":
            html_body = f"""<!doctype html><html><head><title>디너의여왕 캠페인 상세</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <div class="sponsor-notice">
                <div class="warning-title">
                  <img src="{host}/images/warning.png" width="132" height="80" alt="주의">
                  <span>스폰서 배너를 반드시 삽입하세요</span>
                </div>
                <p>실제 배너는 초대권 페이지에 있습니다.</p>
              </div>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/dummy-anchor-dataset":
            html_body = f"""<!doctype html><html><head><title>더미 앵커 데이터셋 테스트</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <div class="sponsor-banner-wrap">
                <a href="#" class="copy-btn" data-banner-src="{host}/banner.png">배너 복사하기</a>
                <a href="javascript:void(0)" class="help-btn">도움말</a>
                <a href="{host}/real-sponsor-link"><img src="{host}/banner.png" width="200" height="60" alt="협찬"></a>
              </div>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/hidden-multi-unloaded-guard":
            html_body = f"""<!doctype html><html><head><title>숨김 탭 다중 미로드 이미지 오탐 방지</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <div class="tab-panel" style="display:none">
                <p>스폰서 배너 안내</p>
                <div class="lazy-photo-wrap"><img src="{host}/_sp/unloaded_store.png" alt=""></div>
                <div class="other-lazy-wrap"><img src="{host}/other_photo.png" alt=""></div>
              </div>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        if self.path == "/long-section-depth0":
            long_tail = "상세 유의사항 및 안내 문구입니다. " * 30  # 총 500자 초과
            html_body = f"""<!doctype html><html><head><title>긴 섹션 depth 0 배너</title></head><body>
            <header><a href="/logout">로그아웃</a></header>
            <main>
              <section>
                <p>스폰서 배너를 본문 최상단에 꼭 삽입해 주세요.</p>
                <a href="{host}/long-sec-link"><img src="{host}/banner.png" width="200" height="60" alt=""></a>
                <p>{long_tail}</p>
              </section>
            </main></body></html>"""
            self._send(200, html_body.encode("utf-8"))
            return
        self._send(404, b"not found")


httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockCampaignHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
PORT = httpd.server_address[1]
BASE = f"http://127.0.0.1:{PORT}"


async def main() -> int:
    from naver_blog_writer import config
    from naver_blog_writer.core.analysis import sponsor_banner as sb
    from naver_blog_writer.core.editor.browser import browser_session
    from naver_blog_writer.core.writing import writing_packet, writing_sources
    from naver_blog_writer.core.writing.writing_packet import Brief, Slot
    from naver_blog_writer.tools.blog import fetch_sponsor_banner as tool_mod

    # 1. SSRF URL 검증 (실제 정책 그대로 — 127.0.0.1 포함 전부 차단)
    bad_urls = [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://127.0.0.1:8080/a",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://192.168.1.1/router",
        "http://[::1]/loop",
        "https://user:pass@example.com/cp",
    ]
    blocked_all = True
    for u in bad_urls:
        try:
            sb.validate_external_url_sync(u)
            blocked_all = False
            check("SSRF 차단", False, f"통과됨: {u}")
        except ValueError:
            pass
    check("SSRF URL 차단(비허용 스킴·루프백·사설·메타데이터·자격증명)", blocked_all)

    # 1-1. NAT64(64:ff9b::/96)·IPv4-mapped(::ffff:0:0/96) 공인 IP 허용 및 사설/메타데이터/CGNAT 내장 차단
    gn_url = "https://xn--939au0g4vj8sq.net/cp/?id=2370851"
    with patch.object(sb, "_resolve_host_ips", return_value=["64:ff9b::deef:f8b3", "222.239.248.179"]):
        nat64_pub_ok = sb.validate_external_url_sync(gn_url) == gn_url
    with patch.object(sb, "_resolve_host_ips", return_value=["::ffff:222.239.248.179"]):
        v4mapped_pub_ok = sb.validate_external_url_sync(gn_url) == gn_url
    check(
        "NAT64(64:ff9b::/96)·IPv4-mapped 공인 IPv4 합성 주소 허용(강남맛집 실환경 재현)",
        nat64_pub_ok and v4mapped_pub_ok,
    )
    nat64_bad_ips = [
        "100.64.0.1",
        "64:ff9b::7f00:1",
        "64:ff9b::a9fe:a9fe",
        "64:ff9b::a00:1",
        "64:ff9b::c0a8:101",
        "64:ff9b::6440:1",
        "64:ff9b:1::deef:f8b3",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "::ffff:100.64.0.1",
    ]
    nat64_bad_blocked = True
    for bad_ip in nat64_bad_ips:
        with patch.object(sb, "_resolve_host_ips", return_value=[bad_ip]):
            try:
                sb.validate_external_url_sync(gn_url)
                nat64_bad_blocked = False
                check("NAT64/CGNAT 사설 차단", False, f"통과됨: {bad_ip}")
            except ValueError:
                pass
    check("NAT64·IPv4-mapped 내장 사설·루프백·메타데이터·CGNAT 및 RFC 8215 로컬 NAT64 차단", nat64_bad_blocked)

    # 2. HTML 화이트리스트 재조립 (XSS/속성 탈출 방지)
    safe_html = sb.build_banner_html(
        'https://cdn.example.com/a.jpg?x=1&y=2',
        link_url='https://example.com/" onclick="alert(1)',
        alt_text='협찬<script>alert(1)</script>"배너',
    )
    check(
        "build_banner_html XSS·속성 이스케이프",
        "<script>" not in safe_html and '&quot; onclick=&quot;' in safe_html and safe_html.startswith("<a href="),
        safe_html[:100],
    )
    try:
        sb.build_banner_html("javascript:alert(1)")
        check("build_banner_html 비허용 스킴 거부", False)
    except ValueError:
        check("build_banner_html 비허용 스킴 거부", True)

    # 3. 백업 이미지 검증(비이미지·초과 크기 거부) 및 경로 탈출 banner_ref 거부
    try:
        sb._verify_and_save_image_sync(b"<html>not image</html>")
        check("비이미지 바이트 거부", False)
    except ValueError:
        check("비이미지 바이트 거부", True)
    try:
        sb._verify_and_save_image_sync(b"0" * (sb.MAX_BANNER_BYTES + 1))
        check("5MiB 초과 이미지 거부", False)
    except ValueError:
        check("5MiB 초과 이미지 거부", True)
    try:
        sb.load_banner_ref_sync("../etc/passwd")
        check("경로 탈출 banner_ref 거부", False)
    except ValueError:
        check("경로 탈출 banner_ref 거부", True)

    # 4. 로컬 mock HTTP 서버 테스트 (127.0.0.1만 허용, 169.254.169.254·10.x 등은 계속 실제 차단!)
    orig_forbidden = sb._is_forbidden_ip

    def allow_only_test_loopback(ip_str: str) -> bool:
        if ip_str == "127.0.0.1":
            return False
        return orig_forbidden(ip_str)

    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_test_loopback):
        async with browser_session(headless=True) as (ctx, page):
            # 4-1. 포블로그형: 숨김 #widget 무시, .disclosure-banner-wrap 정확 추출 + 백업 저장 + top 힌트
            r_4blog = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/4blog")
            check(
                "포블로그형 추출(숨김 #widget 무시·배너 링크·top 힌트·백업 이미지)",
                r_4blog["status"] == "ok"
                and r_4blog["banner"]["link_url"] == f"{BASE}/sponsor-landing"
                and r_4blog["banner"]["image_url"] == f"{BASE}/banner.png"
                and r_4blog["banner"]["position_hint"] == "top"
                and bool(r_4blog["banner"]["cached_image_path"])
                and Path(r_4blog["banner"]["cached_image_path"]).is_file()
                and "을지로 점심 맛집" in r_4blog["guidelines_summary"],
                str(r_4blog.get("banner"))[:120],
            )
            loaded = sb.load_banner_ref_sync(r_4blog["banner_ref"])
            check("banner_ref 캐시 로드 성공", loaded["link_url"] == f"{BASE}/sponsor-landing")

            # 4-2. 강남맛집형: #head_banner 캐러셀 무시 + banner_not_found_maybe_login + 가이드라인 반환
            r_gn = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/gangnam")
            check(
                "강남맛집형(#head_banner 무시·비로그인 안내·가이드라인 추출)",
                r_gn["status"] == "banner_not_found_maybe_login"
                and r_gn["needs_login"] is True
                and r_gn["banner"] is None
                and "관철동술집" in r_gn["guidelines_summary"],
                r_gn["status"],
            )

            # 4-3. 리뷰노트형: /sns/login 리다이렉트 → needs_login
            r_rn = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/reviewnote")
            check(
                "리뷰노트형(/sns/login 리다이렉트 → needs_login)",
                r_rn["status"] == "needs_login" and r_rn["needs_login"] is True,
                r_rn["status"],
            )

            # 4-4. Tier 2 textarea HTML 스니펫형 + 정상 302 리다이렉트 + bottom 힌트
            r_ta = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/textarea-site")
            check(
                "Tier 2 textarea 스니펫 추출(하단 힌트·302 이미지 백업 성공)",
                r_ta["status"] == "ok"
                and r_ta["banner"]["link_url"] == f"{BASE}/revu-link"
                and r_ta["banner"]["position_hint"] == "bottom"
                and Path(r_ta["banner"]["cached_image_path"]).is_file(),
                str(r_ta.get("banner"))[:120],
            )

            # 4-4b. 강남맛집 로그인 상태 PHP 테이블('스폰서배너' + 단순 '복사' 버튼 + '#협찬' alt; 400자 초과 래퍼·키워드 복사 무시)
            r_gn_in = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/gangnam-loggedin")
            check(
                "PHP 테이블 스폰서배너 + 단순 '복사' 버튼 추출(큰 래퍼·키워드 복사 무시)",
                r_gn_in["status"] == "ok"
                and r_gn_in["banner"]["link_url"] == f"{BASE}/gn-sponsor-link"
                and r_gn_in["banner"]["alt_text"] == "#협찬",
                str(r_gn_in.get("banner"))[:120],
            )

            # 4-4c. HTTP 403 응답 시 status='blocked' + STOP_AND_ASK_USER 반환
            r_403 = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/forbidden")
            check(
                "HTTP 403 차단 판정(blocked + STOP_AND_ASK_USER)",
                r_403["status"] == "blocked"
                and r_403.get("action_required") == "STOP_AND_ASK_USER"
                and r_403.get("needs_login") is False,
                str(r_403)[:100],
            )

            # 4-5. 이미지 다운로드 SSRF 리다이렉트 차단 (max_redirects=0 수동 검증)
            try:
                await sb._download_banner_image(ctx, f"{BASE}/redirect-ssrf", referer=f"{BASE}/4blog")
                check("이미지 다운로드 302 → 메타데이터 IP(169.254.169.254) SSRF 차단", False, "통과됨")
            except ValueError as e:
                check("이미지 다운로드 302 → 메타데이터 IP(169.254.169.254) SSRF 차단", "사설" in str(e) or "메타데이터" in str(e), str(e))

            # 4-6. 이미지 다운로드 비이미지 응답 거부
            try:
                await sb._download_banner_image(ctx, f"{BASE}/bad-image", referer=f"{BASE}/4blog")
                check("이미지 다운로드 HTML 오류 응답 거부", False)
            except ValueError:
                check("이미지 다운로드 HTML 오류 응답 거부", True)

        # 5. READ_OTHER_BLOGS=False에서도 fetch_sponsor_banner 정상 동작 + guide_ref → Packet.is_sponsored=True & LOCAL_OR_URL 무훼손
        guide_ref = writing_sources.remember("guide", {"guide": "가이드", "topic": "맛집", "read_other_blogs": False})

        @asynccontextmanager
        async def _mock_session():
            async with browser_session(headless=True) as pair:
                yield pair

        with patch.object(config, "READ_OTHER_BLOGS", False), \
                patch.object(config, "DRAFT_WRITER", "claude"), \
                patch.object(tool_mod, "browser_session", _mock_session):
            res_tool = await tool_mod.fetch_sponsor_banner(f"{BASE}/4blog", guide_ref=guide_ref)
            check(
                "READ_OTHER_BLOGS=false에서도 fetch_sponsor_banner 정상 동작",
                isinstance(res_tool, dict) and res_tool.get("status") == "ok",
                str(res_tool)[:80],
            )
            ev = [e for e in writing_sources.collection(guide_ref).evidence if e.get("kind") == "sponsor_banner"]
            check(
                "guide_ref evidence 연결(URL 제거·untrusted_external_reference 표기)",
                len(ev) == 1
                and ev[0].get("untrusted_external_reference") is True
                and "http://" not in ev[0].get("guidelines", ""),
                str(ev)[:100],
            )
            pkt = writing_packet.freeze(Brief(
                request="을지로 부오상회 협찬 후기 작성",
                guide_ref=guide_ref,
                facts=["을지로3가역 도보 5분"],
                user_updates=[],
                web_findings=[],
                visual_count=0,
                slots=[Slot(kind="text", hint="도입"), Slot(kind="quote", hint="마무리")],
            ))
            check("fetch_sponsor_banner 연결 시 Packet.is_sponsored=True 전파", pkt.is_sponsored is True)
            check("writing_packet OUTPUT에 외부 캠페인 안내문 인젝션 방어 문구 포함", "외부 캠페인 안내문" in pkt.text)
            check("header 로그인 문구가 guidelines_summary에서 제외됨", "로그인" not in ev[0].get("guidelines", ""), ev[0].get("guidelines", "")[:80])

            # 5-2. write_post(dry_run=True)에서 HEADLESS=True / HEADLESS=False별 banner_ref 결정적 경로 검증
            from naver_blog_writer.core.analysis import blog_reader
            from naver_blog_writer.tools.blog.write_post import Block, write_post

            blog_reader.save_cache({"blog_id": "testblog", "synced_ts": time.time(), "posts": []})
            bn_ref = res_tool["banner_ref"]
            bn_blocks = [
                Block(type="banner", banner_ref=bn_ref),
                Block(type="text", text="을지로 점심 다녀왔어요"),
                Block(type="quote", text="을지로 점심 추천해요\n댓글 남겨 주세요"),
            ]
            with patch.object(config, "HEADLESS", True):
                dr_hl = await write_post(
                    title="🍲 FOOD.zip | 을지로3가 점심 부오상회, 가성비 한정식 후기",
                    blocks=bn_blocks,
                    sponsored="본 포스팅은 포블로그를 통해 제공받아 작성했습니다.",
                    dry_run=True,
                )
                plan_hl = json.loads(dr_hl[1])
                b0_hl = plan_hl["blocks"][0]
                check(
                    "HEADLESS=True + banner_ref → write_post가 upload_and_link + 캐시 이미지 경로 확정",
                    b0_hl["mode"] == "upload_and_link"
                    and bool(b0_hl.get("file"))
                    and Path(b0_hl["file"]).is_file(),
                    str(b0_hl),
                )
            with patch.object(config, "HEADLESS", False):
                dr_vis = await write_post(
                    title="🍲 FOOD.zip | 을지로3가 점심 부오상회, 가성비 한정식 후기",
                    blocks=bn_blocks,
                    sponsored="본 포스팅은 포블로그를 통해 제공받아 작성했습니다.",
                    dry_run=True,
                )
                plan_vis = json.loads(dr_vis[1])
                b0_vis = plan_vis["blocks"][0]
                check(
                    "HEADLESS=False + banner_ref → write_post가 clipboard_paste 확정",
                    b0_vis["mode"] == "clipboard_paste" and "file" not in b0_vis,
                    str(b0_vis),
                )

            # 5-3. 비로그인(강남맛집형) → fetch_sponsor_banner가 자동 로그인 창 오픈 + guidelines_summary 제거 + evidence 미적재 + STOP 반환
            from naver_blog_writer.core.editor import browser as browser_mod
            from naver_blog_writer.tools.system.open_login_window import open_login_window

            fresh_ref = writing_sources.remember("guide", {"guide": "가이드", "topic": "맛집", "read_other_blogs": False})
            opened_calls: list[tuple[list[str], int]] = []

            def fake_start_site_login(urls: list[str], timeout_sec: int) -> dict:
                opened_calls.append((list(urls), timeout_sec))
                return {"status": "opened", "url": urls[0], "urls": list(urls), "message": "opened"}

            with patch.object(browser_mod, "start_background_site_login", side_effect=fake_start_site_login):
                res_gn_stop = await tool_mod.fetch_sponsor_banner(f"{BASE}/gangnam", guide_ref=fresh_ref)
                check(
                    "비로그인 강남맛집형: 로그인 창 자동 오픈·STOP·guidelines 미노출·evidence 미적재",
                    isinstance(res_gn_stop, dict)
                    and res_gn_stop["status"] == "needs_login"
                    and res_gn_stop["login_window_opened"] is True
                    and res_gn_stop["action_required"] == "STOP_AND_WAIT_FOR_USER_LOGIN"
                    and "guidelines_summary" not in res_gn_stop
                    and len(opened_calls) == 1
                    and len(writing_sources.collection(fresh_ref).evidence) == 0,
                    str(res_gn_stop)[:120],
                )
                # HTTP 403 blocked도 evidence 미적재
                res_403_tool = await tool_mod.fetch_sponsor_banner(f"{BASE}/forbidden", guide_ref=fresh_ref)
                check(
                    "HTTP 403 blocked 시 evidence 미적재",
                    isinstance(res_403_tool, dict)
                    and res_403_tool["status"] == "blocked"
                    and len(writing_sources.collection(fresh_ref).evidence) == 0,
                    str(res_403_tool)[:100],
                )
                # skip_login=True 시 로그인 창 미오픈 + 공개 가이드라인 반환 및 evidence 적재
                res_skip = await tool_mod.fetch_sponsor_banner(f"{BASE}/gangnam", guide_ref=fresh_ref, skip_login=True)
                check(
                    "skip_login=True: 로그인 창 미오픈·공개 가이드라인 반환 및 evidence 적재",
                    isinstance(res_skip, dict)
                    and len(opened_calls) == 1
                    and "관철동술집" in res_skip.get("guidelines_summary", "")
                    and len(writing_sources.collection(fresh_ref).evidence) == 1,
                    str(res_skip)[:100],
                )

                # open_login_window(preset="sponsor_sites") 7개 일괄 오픈 + 타임아웃 보정 + 상호배타 검증
                opened_calls.clear()
                preset_res = await open_login_window(timeout_sec=120, preset="sponsor_sites")
                check(
                    "open_login_window(preset='sponsor_sites') 7개 로그인 탭·최소 600초 보정",
                    preset_res["status"] == "opened"
                    and len(opened_calls) == 1
                    and len(opened_calls[0][0]) == 7
                    and opened_calls[0][1] == 600
                    and len(preset_res.get("sites", [])) == 7,
                    str(opened_calls),
                )
                try:
                    await open_login_window(url=f"{BASE}/gangnam", preset="sponsor_sites")
                    check("open_login_window url+preset 동시 지정 거부", False)
                except ValueError:
                    check("open_login_window url+preset 동시 지정 거부", True)

            # 5-4. STOP 이후 재개 경로: 대기 중인 _site_login_task가 있을 때 fetch_sponsor_banner 재호출 → 정상 종료 후 수집 성공
            stop_ev = asyncio.Event()

            async def fake_waiting_login():
                await stop_ev.wait()
                return {"status": "closed_for_fetch"}

            waiting_task = asyncio.create_task(fake_waiting_login())
            browser_mod._site_login_task = waiting_task
            browser_mod._site_login_stop = stop_ev
            try:
                res_resume = await tool_mod.fetch_sponsor_banner(f"{BASE}/4blog")
                check(
                    "외부 로그인 창 대기 중 → fetch_sponsor_banner 재호출 시 창 정리 후 수집 성공",
                    waiting_task.done() and stop_ev.is_set() and isinstance(res_resume, dict) and res_resume.get("status") == "ok",
                    f"done={waiting_task.done()}, status={res_resume.get('status') if isinstance(res_resume, dict) else res_resume}",
                )
            finally:
                browser_mod._site_login_task = None
                browser_mod._site_login_stop = None

            # 5-4b. 직전 로그인 창 종료 중 예외가 발생해도 로그만 남기고 이번 배너 수집 계속 진행
            stop_ev_err = asyncio.Event()

            async def failing_close_login():
                await stop_ev_err.wait()
                raise RuntimeError("mock playwright context close error")

            err_task = asyncio.create_task(failing_close_login())
            browser_mod._site_login_task = err_task
            browser_mod._site_login_stop = stop_ev_err
            try:
                res_after_err = await tool_mod.fetch_sponsor_banner(f"{BASE}/4blog")
                check(
                    "직전 로그인 창 종료 예외 발생해도 배너 수집 정상 진행",
                    err_task.done() and isinstance(res_after_err, dict) and res_after_err.get("status") == "ok",
                    str(res_after_err)[:80],
                )
            finally:
                browser_mod._site_login_task = None
                browser_mod._site_login_stop = None

            # 5-5. close_site_login_if_waiting 타임아웃 시 ProfileBusyError 및 fetch_sponsor_banner FAILED 문자열 반환 검증
            async def hanging_login():
                await asyncio.sleep(5)

            hang_task = asyncio.create_task(hanging_login())
            browser_mod._site_login_task = hang_task
            browser_mod._site_login_stop = asyncio.Event()
            try:
                try:
                    await browser_mod.close_site_login_if_waiting(wait_sec=0.05)
                    check("close_site_login_if_waiting 타임아웃 시 ProfileBusyError", False, "예외 없음")
                except browser_mod.ProfileBusyError as e:
                    check("close_site_login_if_waiting 타임아웃 시 ProfileBusyError", "로그인 창" in str(e), str(e)[:70])
                with patch.object(browser_mod, "close_site_login_if_waiting", side_effect=browser_mod.ProfileBusyError("창 닫기 시간 초과")):
                    res_busy = await tool_mod.fetch_sponsor_banner(f"{BASE}/4blog")
                    check(
                        "close_site_login_if_waiting 타임아웃 시 fetch_sponsor_banner는 FAILED 문자열 반환",
                        isinstance(res_busy, str) and res_busy.startswith("FAILED "),
                        str(res_busy),
                    )
            finally:
                hang_task.cancel()
                try:
                    await hang_task
                except asyncio.CancelledError:
                    pass
                browser_mod._site_login_task = None
                browser_mod._site_login_stop = None

    # 5-6. 주요 7개 도메인 known_login_url 정규화(www 포함/제외·대소문자) + _infer_position UI 문구 + _banner_not_found_message 검증
    check(
        "known_login_url 7개 주요 도메인 매칭(4blog.net 포함)",
        sb.known_login_url("WWW.SEOULOUBA.CO.KR") == "https://www.seoulouba.co.kr/bbs/login.php"
        and sb.known_login_url("www.4blog.net") == "https://4blog.net/"
        and sb.known_login_url("xn--939au0g4vj8sq.net") == "https://xn--939au0g4vj8sq.net/bbs/login.php"
        and sb.known_login_url("reviewnote.co.kr") == "https://www.reviewnote.co.kr/sns/login"
        and sb.known_login_url("www.popomon.com") == "https://popomon.com/next/login"
        and sb.known_login_url("dinnerqueen.net") == "https://dinnerqueen.net/login/form_new"
        and sb.known_login_url("reviewplace.co.kr") == "https://www.reviewplace.co.kr/bbs/login.php"
        and sb.known_login_url("unknown-site.example") is None,
    )
    check(
        "_infer_position UI 복사 문구 오탐 차단('하단의 링크를 복사'→top, '상단의 코드를 복사해 본문 하단에'→bottom)",
        sb._infer_position("스폰서배너를 직접 삽입하시려면 하단의 링크를 복사해서 사용해주세요.") == "top"
        and sb._infer_position("아래 코드를 복사해 블로그 본문 하단에 붙여넣기 해주세요.") == "bottom"
        and sb._infer_position("상단의 코드를 복사해 블로그 본문 하단에 붙여넣기 해주세요.") == "bottom"
        and sb._infer_position("글 맨 아래에 배너를 넣어 주세요.") == "bottom",
    )
    check(
        "_banner_not_found_message 플랫폼별 전용 경로 안내(리뷰플레이스 wrv·디너의여왕 초대권·포포몬·4blog)",
        "request=wrv" in sb._banner_not_found_message("www.reviewplace.co.kr", "/pr/", "id=123")
        and "초대권" in sb._banner_not_found_message("dinnerqueen.net", "/taste/123", "")
        and "/next/campaign/" in sb._banner_not_found_message("popomon.com", "/next/mycampaign", "state=choice")
        and "/campaign/" in sb._banner_not_found_message("4blog.net", "/user/reviewPage/123", ""),
    )

    # 5-7. 소셜(OAuth) 세션 쿠키 영구화 순수 함수 단위 검증
    from naver_blog_writer.core.editor import browser as browser_mod

    extracted_hosts = browser_mod._extract_target_hosts([
        "https://www.reviewnote.co.kr/sns/login",
        "https://xn--939au0g4vj8sq.net/bbs/login.php",
        "https://nid.naver.com/oauth2.0/authorize",
        "https://kauth.kakao.com/oauth/authorize",
        "https://accounts.google.com/o/oauth2/v2/auth",
        "about:blank",
        "chrome://settings",
        "",
    ])
    check(
        "_extract_target_hosts: 체험단 호스트만 추출(네이버·소셜·about:blank 제외)",
        extracted_hosts == {"www.reviewnote.co.kr", "xn--939au0g4vj8sq.net"},
        str(extracted_hosts),
    )
    check(
        "_cookie_matches_hosts: 정확·상위 도메인 허용, 타 도메인·네이버 차단, IP 정확 일치",
        browser_mod._cookie_matches_hosts("www.reviewnote.co.kr", extracted_hosts)
        and browser_mod._cookie_matches_hosts(".reviewnote.co.kr", extracted_hosts)
        and browser_mod._cookie_matches_hosts(".xn--939au0g4vj8sq.net", extracted_hosts)
        and not browser_mod._cookie_matches_hosts("evil-reviewnote.co.kr", extracted_hosts)
        and not browser_mod._cookie_matches_hosts(".naver.com", {"blog.naver.com", "www.reviewnote.co.kr"})
        and not browser_mod._cookie_matches_hosts("nid.naver.com", {"nid.naver.com"})
        and browser_mod._cookie_matches_hosts("127.0.0.1", {"127.0.0.1"})
        and not browser_mod._cookie_matches_hosts("127.0.0.2", {"127.0.0.1"}),
    )
    exp_ts = int(time.time()) + 86400
    c_host_ok = browser_mod._build_persistent_cookie(
        {"name": "__Host-next-auth.csrf-token", "value": "v", "domain": "www.reviewnote.co.kr", "path": "/", "expires": -1, "secure": True, "httpOnly": True, "sameSite": "Lax"},
        exp_ts,
    )
    c_host_bad = browser_mod._build_persistent_cookie(
        {"name": "__Host-bad", "value": "v", "domain": ".reviewnote.co.kr", "path": "/", "expires": -1, "secure": True, "httpOnly": True, "sameSite": "Lax"},
        exp_ts,
    )
    c_sec_bad = browser_mod._build_persistent_cookie(
        {"name": "__Secure-bad", "value": "v", "domain": "www.reviewnote.co.kr", "path": "/", "expires": -1, "secure": False, "httpOnly": True, "sameSite": "Lax"},
        exp_ts,
    )
    c_persist_skip = browser_mod._build_persistent_cookie(
        {"name": "PHPSESSID", "value": "v", "domain": ".xn--939au0g4vj8sq.net", "path": "/", "expires": exp_ts, "secure": True, "httpOnly": False, "sameSite": "None"},
        exp_ts,
    )
    c_subpath = browser_mod._build_persistent_cookie(
        {"name": "PHPSESSID", "value": "v", "domain": "example.com", "path": "/bbs", "expires": -1, "secure": True, "httpOnly": True, "sameSite": "Lax"},
        exp_ts,
    )
    check(
        "_build_persistent_cookie: __Host- url 변환·조건 미충족 거부·영구 쿠키 제외·경로 유지",
        c_host_ok is not None
        and c_host_ok.get("url") == "https://www.reviewnote.co.kr/"
        and "domain" not in c_host_ok
        and c_host_bad is None
        and c_sec_bad is None
        and c_persist_skip is None
        and c_subpath is not None
        and c_subpath.get("domain") == "example.com"
        and c_subpath.get("path") == "/bbs",
        str((c_host_ok, c_host_bad, c_sec_bad, c_persist_skip, c_subpath))[:140],
    )

    # 5-8. 실브라우저 OAuth 세션 쿠키 영구화 통합 검증 (격리 프로필 3종: closed_for_fetch / closed_by_user+팝업잔류 / 세션회전+네이버격리)
    orig_browser_session = browser_mod.browser_session

    @asynccontextmanager
    async def _headless_real_session(headless: bool | None = None):
        async with orig_browser_session(headless=True) as pair:
            yield pair

    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_test_loopback), \
            patch.object(browser_mod, "browser_session", side_effect=_headless_real_session):
        # 5-8a. 팝업 OAuth → close_site_login_if_waiting(closed_for_fetch) → 새 browser_session에서 로그인 유지 + 배너 수집
        prof_a = tmp / "oauth_prof_a"
        with patch.object(config, "PROFILE_DIR", prof_a):
            stop_a = asyncio.Event()
            seen_ctx: list = []

            @asynccontextmanager
            async def _capture_ctx_session(headless: bool | None = None):
                async with orig_browser_session(headless=True) as (c, p):
                    seen_ctx.append((c, p))
                    yield c, p

            with patch.object(browser_mod, "browser_session", side_effect=_capture_ctx_session):
                task_a = asyncio.create_task(browser_mod._interactive_site_login([f"{BASE}/oauth-login"], 30, stop_a))
                for _ in range(50):
                    if seen_ctx and "/oauth-login" in (seen_ctx[0][1].url or ""):
                        break
                    await asyncio.sleep(0.1)
                ctx_a, page_a = seen_ctx[0]
                # 네이버 세션 쿠키도 함께 심어 격리 여부 검증
                await ctx_a.add_cookies([{"name": "NID_TMP", "value": "x", "domain": ".naver.com", "path": "/", "secure": True}])
                await page_a.click("#naver_oauth_btn")
                for _ in range(40):
                    if "/oauth-campaign" in (page_a.url or ""):
                        break
                    await asyncio.sleep(0.1)
                browser_mod._site_login_task = task_a
                browser_mod._site_login_stop = stop_a
                try:
                    res_oauth = await tool_mod.fetch_sponsor_banner(f"{BASE}/oauth-campaign?rotate=1")
                finally:
                    browser_mod._site_login_task = None
                    browser_mod._site_login_stop = None
            check(
                "OAuth 팝업 로그인(closed_for_fetch) → 새 세션 재시작 후 로그인 유지 및 배너 수집",
                isinstance(res_oauth, dict)
                and res_oauth.get("status") == "ok"
                and (res_oauth.get("banner") or {}).get("link_url") == f"{BASE}/oauth-banner-link",
                str(res_oauth)[:120],
            )
            # 5-8b. 방금 호출(?rotate=1)에서 회전된 세션 쿠키(rotated_sess)도 다음 세션까지 유지 + 네이버 세션 쿠키 미승격
            res_rot = await tool_mod.fetch_sponsor_banner(f"{BASE}/oauth-campaign")
            async with orig_browser_session(headless=True) as (chk_ctx, _):
                naver_cookies = [c for c in await chk_ctx.cookies() if "naver.com" in c.get("domain", "")]
            check(
                "fetch_sponsor_banner 중 회전된 세션 쿠키 유지 및 네이버 세션 쿠키 미승격 격리",
                isinstance(res_rot, dict)
                and res_rot.get("status") == "ok"
                and res_rot.get("campaign_title") == "ROTATED_SESSION_OK"
                and not any(c.get("name") == "NID_TMP" for c in naver_cookies),
                f"title={res_rot.get('campaign_title') if isinstance(res_rot, dict) else res_rot}, naver={len(naver_cookies)}",
            )

        # 5-8c. 팝업이 /plugin/social/popup에 남은 채 사용자가 모든 탭을 닫음(closed_by_user) → 새 세션 로그인 유지 확인
        prof_b = tmp / "oauth_prof_b"
        with patch.object(config, "PROFILE_DIR", prof_b):
            stop_b = asyncio.Event()
            seen_ctx_b: list = []

            @asynccontextmanager
            async def _capture_ctx_session_b(headless: bool | None = None):
                async with orig_browser_session(headless=True) as (c, p):
                    seen_ctx_b.append((c, p))
                    yield c, p

            with patch.object(browser_mod, "browser_session", side_effect=_capture_ctx_session_b):
                task_b = asyncio.create_task(
                    browser_mod._interactive_site_login([f"{BASE}/oauth-login?keep_open=1"], 30, stop_b)
                )
                for _ in range(50):
                    if seen_ctx_b and "/oauth-login" in (seen_ctx_b[0][1].url or ""):
                        break
                    await asyncio.sleep(0.1)
                ctx_b, page_b = seen_ctx_b[0]
                await page_b.click("#naver_oauth_btn")
                for _ in range(40):
                    if "/oauth-campaign" in (page_b.url or "") and len(ctx_b.pages) >= 2:
                        break
                    await asyncio.sleep(0.1)
                # 팝업이 /plugin/social/popup에 남아 있는 상태에서 모든 탭을 닫아 closed_by_user 시뮬레이션
                for p_open in list(ctx_b.pages):
                    await p_open.close()
                res_b_login = await task_b
            res_b_fetch = await tool_mod.fetch_sponsor_banner(f"{BASE}/oauth-campaign")
            check(
                "OAuth 팝업 잔류 상태 수동 창 닫기(closed_by_user) → 새 세션 로그인 유지 및 배너 수집",
                res_b_login.get("status") == "closed_by_user"
                and isinstance(res_b_fetch, dict)
                and res_b_fetch.get("status") == "ok"
                and res_b_fetch.get("campaign_title") == "OAUTH_SESSION_OK",
                f"login={res_b_login.get('status')}, fetch={res_b_fetch.get('status') if isinstance(res_b_fetch, dict) else res_b_fetch}",
            )

        # 5-9. 범용 미사용 초대권 게이트(voucher_unused) 창 오픈·skip_login 우회·비오탐·프로토콜 상대 URL 검증
        async with orig_browser_session(headless=True) as (v_ctx, v_page):
            r_fp = await sb.fetch_campaign_banner(v_ctx, v_page, f"{BASE}/voucher-used-false-positive")
            r_proto = await sb.fetch_campaign_banner(v_ctx, v_page, f"{BASE}/clipboard-proto-rel")
        check(
            "미사용 초대권 비오탐('초대권 사용완료'·'이용권 사용내역' → banner_not_found)",
            r_fp.get("status") == "banner_not_found" and r_fp.get("action_required") is None,
            f"status={r_fp.get('status')}, action={r_fp.get('action_required')}",
        )
        check(
            "클립보드 순수 이미지 URL 프로토콜 상대 경로(//host/banner.png) urljoin·SSRF 추출",
            r_proto.get("status") == "ok"
            and (r_proto.get("banner") or {}).get("image_url") == f"{BASE}/banner.png"
            and (r_proto.get("banner") or {}).get("link_url") is None,
            str(r_proto.get("banner"))[:120],
        )

        # 5-9b. 중첩 래퍼(모바일 오버레이·PHP td>div) 추출 및 다중 대형 이미지·대형 SVG 오탐 차단 검증
        async with browser_session(headless=True) as (n_ctx, n_page):
            r_mob = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/nested-mobile-overlay")
            r_php = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/nested-php-td")
            r_multi = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/multi-img-guard")
            r_hid_multi = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/hidden-multi-unloaded-guard")
            r_long_d0 = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/long-section-depth0")
            r_dq_warn = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/dinnerqueen-warning-guard")
            r_dummy_a = await sb.fetch_campaign_banner(n_ctx, n_page, f"{BASE}/dummy-anchor-dataset")
        check(
            "디너의여왕 warning.png(132x80·.warning-title) 단독 존재 시 배너 오탐 차단",
            r_dq_warn.get("status") == "banner_not_found",
            f"status={r_dq_warn.get('status')}, banner={r_dq_warn.get('banner')}",
        )
        check(
            "tier1_dataset 더미 앵커(#/javascript:) 배제 후 실제 이미지 감싼 <a href> 링크 선택",
            r_dummy_a.get("status") == "ok"
            and (r_dummy_a.get("banner") or {}).get("link_url") == f"{BASE}/real-sponsor-link",
            str(r_dummy_a.get("banner"))[:120],
        )
        check(
            "포포몬 모바일 오버레이 중첩 div 배너(alt='') 상향 문맥 탐색 추출",
            r_mob.get("status") == "ok"
            and (r_mob.get("banner") or {}).get("image_url") == f"{BASE}/bottomImgView/355998/777"
            and (r_mob.get("banner") or {}).get("link_url") is None,
            str(r_mob.get("banner"))[:120],
        )
        check(
            "PHP 테이블 <tr><th>스폰서배너</th><td><div><img></div></td></tr> 중첩 래퍼 추출",
            r_php.get("status") == "ok"
            and (r_php.get("banner") or {}).get("image_url") == f"{BASE}/banner.png"
            and (r_php.get("banner") or {}).get("link_url") == f"{BASE}/php-nested-link",
            str(r_php.get("banner"))[:120],
        )
        check(
            "다중 대형 이미지 공존·대형 SVG 오탐 차단(매장 사진·SVG 배제, 실제 배너만 추출)",
            r_multi.get("status") == "ok"
            and (r_multi.get("banner") or {}).get("image_url") == f"{BASE}/banner.png"
            and (r_multi.get("banner") or {}).get("link_url") == f"{BASE}/real-banner-link"
            and (r_multi.get("banner") or {}).get("position_hint") == "bottom",
            str(r_multi.get("banner"))[:120],
        )
        check(
            "숨김 탭 다중 미로드 이미지(width/height 없음) 공존 시 상향 문맥 전염 오탐 차단",
            r_hid_multi.get("status") == "banner_not_found",
            f"status={r_hid_multi.get('status')}, banner={r_hid_multi.get('banner')}",
        )
        check(
            "depth 0 긴 섹션(400자 초과·앞부분에 스폰서 배너 문구) 기존 앞 400자 매칭 회귀 방지",
            r_long_d0.get("status") == "ok"
            and (r_long_d0.get("banner") or {}).get("image_url") == f"{BASE}/banner.png"
            and (r_long_d0.get("banner") or {}).get("link_url") == f"{BASE}/long-sec-link",
            str(r_long_d0.get("banner"))[:120],
        )

        opened_urls: list[list[str]] = []

        def _fake_open_action(urls: list[str], timeout_sec: int = 300) -> dict:
            opened_urls.append(list(urls))
            return {"status": "opened", "message": "ok"}

        with patch.object(browser_mod, "start_background_site_login", side_effect=_fake_open_action):
            r_v_tool = await tool_mod.fetch_sponsor_banner(f"{BASE}/voucher-unused")
        check(
            "fetch_sponsor_banner 미사용 초대권(voucher_unused) → 초대권 창 오픈 및 사용자 직접 사용처리 대기",
            isinstance(r_v_tool, dict)
            and r_v_tool.get("status") == "voucher_unused"
            and r_v_tool.get("action_required") == "STOP_AND_WAIT_FOR_USER_ACTION"
            and r_v_tool.get("action_window_opened") is True
            and opened_urls == [[f"{BASE}/voucher-unused"]],
            f"opened={opened_urls}, res={str(r_v_tool)[:120]}",
        )
        opened_urls.clear()
        v_guide_ref = writing_sources.remember("guide", {"guide": "가이드", "topic": "맛집", "read_other_blogs": False})
        with patch.object(browser_mod, "start_background_site_login", side_effect=_fake_open_action):
            r_v_skip = await tool_mod.fetch_sponsor_banner(
                f"{BASE}/voucher-unused", guide_ref=v_guide_ref, skip_login=True
            )
        v_ev = writing_sources.collection(v_guide_ref).evidence
        check(
            "fetch_sponsor_banner 미사용 초대권 skip_login=True → 창 미오픈 + guide_ref 가이드라인 연결",
            isinstance(r_v_skip, dict)
            and r_v_skip.get("status") == "voucher_unused"
            and opened_urls == []
            and any("2인 세트 체험권" in (e.get("guidelines") or "") for e in v_ev),
            f"opened={opened_urls}, ev_len={len(v_ev)}",
        )

        # 5-10. write_post 배너 position_hint 위치 불일치 코드 가드(파일명 _footer 착시 포함)
        from naver_blog_writer.tools.blog import write_post as wp_mod

        top_ref = sb.save_banner_cache_sync(
            {
                "image_url": f"{BASE}/reviews/image/1648730_footer.jpg",
                "link_url": None,
                "alt_text": "",
                "position_hint": "top",
                "cached_image_path": r_4blog["banner"]["cached_image_path"],
            }
        )
        bot_ref = sb.save_banner_cache_sync(
            {
                "image_url": f"{BASE}/banner.png",
                "link_url": f"{BASE}/sponsor-landing",
                "alt_text": "하단 배너",
                "position_hint": "bottom",
                "cached_image_path": r_4blog["banner"]["cached_image_path"],
            }
        )
        nohint_ref = sb.save_banner_cache_sync(
            {
                "image_url": f"{BASE}/banner.png",
                "link_url": None,
                "alt_text": "",
                "cached_image_path": r_4blog["banner"]["cached_image_path"],
            }
        )
        sample_quote = wp_mod.Block(type="quote", style="quotation_bubble", text="방문 추천해요\n공감과 댓글 부탁해요")
        sample_body = wp_mod.Block(type="text", text="본문 내용이에요 :)")

        # top 배너를 quote 뒤에 잘못 배치 → 오류 감지
        bad_top_blocks = [sample_body, sample_quote, wp_mod.Block(type="banner", banner_ref=top_ref)]
        bad_top_errs = wp_mod._banner_position_errors(bad_top_blocks, await wp_mod._resolve_banners(bad_top_blocks))
        # top 배너를 blocks[0] 또는 연속 상단에 정상 배치 → 통과
        ok_top_blocks = [
            wp_mod.Block(type="banner", banner_ref=top_ref),
            wp_mod.Block(type="banner", banner_ref=top_ref),
            sample_body,
            sample_quote,
        ]
        ok_top_errs = wp_mod._banner_position_errors(ok_top_blocks, await wp_mod._resolve_banners(ok_top_blocks))
        # bottom 배너를 blocks[0]에 잘못 배치 → 오류 감지, quote 뒤 / quote 없는 글 끝 → 통과
        bad_bot_blocks = [wp_mod.Block(type="banner", banner_ref=bot_ref), sample_body, sample_quote]
        bad_bot_errs = wp_mod._banner_position_errors(bad_bot_blocks, await wp_mod._resolve_banners(bad_bot_blocks))
        ok_bot_blocks = [sample_body, sample_quote, wp_mod.Block(type="banner", banner_ref=bot_ref)]
        ok_bot_errs = wp_mod._banner_position_errors(ok_bot_blocks, await wp_mod._resolve_banners(ok_bot_blocks))
        ok_bot_no_quote = [sample_body, wp_mod.Block(type="banner", banner_ref=bot_ref)]
        ok_bot_nq_errs = wp_mod._banner_position_errors(ok_bot_no_quote, await wp_mod._resolve_banners(ok_bot_no_quote))
        # position_hint 없는 구형/수동 캐시는 건너뜀
        nohint_blocks = [sample_body, sample_quote, wp_mod.Block(type="banner", banner_ref=nohint_ref)]
        nohint_errs = wp_mod._banner_position_errors(nohint_blocks, await wp_mod._resolve_banners(nohint_blocks))

        check(
            "배너 position_hint 위치 가드(top 하단 오배치 차단 · blocks[0] 허용 · bottom 상단 차단 · quote 없음/미기재 호환)",
            bool(bad_top_errs)
            and "position_hint='top'" in bad_top_errs[0]
            and not ok_top_errs
            and bool(bad_bot_errs)
            and not ok_bot_errs
            and not ok_bot_nq_errs
            and not nohint_errs,
            f"bad_top={len(bad_top_errs)}, ok_top={len(ok_top_errs)}, bad_bot={len(bad_bot_errs)}",
        )

        # write_post(dry_run=True) 경고 노출 + write_post(dry_run=False) ValueError 저장 거부 확인
        from naver_blog_writer.core.analysis import blog_reader

        blog_reader.save_cache({"blog_id": "testblog", "synced_ts": time.time(), "posts": []})
        dry_out = await wp_mod.write_post(
            title="🍜 FOOD.zip | 청담 다이어트 체험단 방문 후기",
            blocks=bad_top_blocks,
            sponsored="본 포스팅은 체험단을 통해 제공받아 작성했습니다.",
            dry_run=True,
        )
        dry_meta = json.loads(dry_out[1])
        check(
            "write_post(dry_run=True) top 배너 하단 오배치 시 lint_warnings 경고 노출",
            any("position_hint='top'" in w for w in dry_meta.get("lint_warnings", [])),
            str(dry_meta.get("lint_warnings", []))[:120],
        )
        top_rejected = False
        with patch.object(config, "DAILY_DRAFT_LIMIT", 0):
            try:
                await wp_mod.write_post(
                    title="🍜 FOOD.zip | 청담 다이어트 체험단 방문 후기",
                    blocks=bad_top_blocks,
                    sponsored="본 포스팅은 체험단을 통해 제공받아 작성했습니다.",
                    dry_run=False,
                )
            except ValueError as e:
                top_rejected = "position_hint='top'" in str(e) and "blocks[0]" in str(e)
        check("write_post(dry_run=False) top 배너 하단 오배치 시 ValueError 저장 거부", top_rejected)

    # 6. 캐시 TTL 만료 정리 검증
    exp_ref = sb.save_banner_cache_sync({"image_url": "https://example.com/a.png"})
    exp_file = sb.banner_cache_dir() / f"{exp_ref}.json"
    rec = sb.load_banner_ref_sync(exp_ref)
    rec["expires_at"] = time.time() - 10
    sb._atomic_write_bytes(exp_file, json.dumps(rec).encode("utf-8"))
    try:
        sb.load_banner_ref_sync(exp_ref)
        check("만료된 banner_ref 자동 거부 및 삭제", False)
    except ValueError as e:
        check("만료된 banner_ref 자동 거부 및 삭제", "만료" in str(e) and not exp_file.exists(), str(e))

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


sys.exit(asyncio.run(main()))
