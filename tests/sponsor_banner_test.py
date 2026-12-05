"""협찬 체험단 배너·가이드 수집(sponsor_banner) 및 SSRF·캐시·패킷 연동 회귀 테스트.

로컬 mock HTTP 서버로 외부 네트워크 없이 실행됩니다.

    BROWSER_CHANNEL=chrome uv run python tests/sponsor_banner_test.py
"""

from __future__ import annotations

import asyncio
import http.server
import io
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
        if self.path == "/banner.png":
            self._send(200, BANNER_PNG, "image/png")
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
                plan_hl = __import__("json").loads(dr_hl[1])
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
                plan_vis = __import__("json").loads(dr_vis[1])
                b0_vis = plan_vis["blocks"][0]
                check(
                    "HEADLESS=False + banner_ref → write_post가 clipboard_paste 확정",
                    b0_vis["mode"] == "clipboard_paste" and "file" not in b0_vis,
                    str(b0_vis),
                )

    # 6. 캐시 TTL 만료 정리 검증
    exp_ref = sb.save_banner_cache_sync({"image_url": "https://example.com/a.png"})
    exp_file = sb.banner_cache_dir() / f"{exp_ref}.json"
    rec = sb.load_banner_ref_sync(exp_ref)
    rec["expires_at"] = time.time() - 10
    sb._atomic_write_bytes(exp_file, (__import__("json").dumps(rec)).encode("utf-8"))
    try:
        sb.load_banner_ref_sync(exp_ref)
        check("만료된 banner_ref 자동 거부 및 삭제", False)
    except ValueError as e:
        check("만료된 banner_ref 자동 거부 및 삭제", "만료" in str(e) and not exp_file.exists(), str(e))

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


sys.exit(asyncio.run(main()))
