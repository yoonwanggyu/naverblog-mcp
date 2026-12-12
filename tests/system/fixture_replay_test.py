"""L3 시스템 무결성 테스트: 실환경 실패 DOM 픽스처 재현 회귀 테스트.

실제 Claude Desktop 운영 중 발생한 실패 사례를 익명화 HTML 픽스처(tests/fixtures/)로
고정해 두고, 동일한 DOM 구조에서 배너 추출·원본 추적 URL 유지·위젯 오탐 방지를 검증합니다.

    BROWSER_CHANNEL=chrome uv run python tests/system/fixture_replay_test.py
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
from pathlib import Path
from unittest.mock import patch

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"

tmp = Path(tempfile.mkdtemp(prefix="nbw_fixture_replay_"))
os.environ["NBW_NO_DOTENV"] = "1"
os.environ.update(
    NBW_HOME=str(tmp / "home"),
    YOUTUBE_GUIDE_DIR=str(tmp / "home"),
    MEDIA_ROOTS=str(tmp / "media"),
    NAVER_BLOG_ID="testblog",
    HEADLESS="true",
)
(tmp / "media").mkdir(parents=True, exist_ok=True)

_buf = io.BytesIO()
Image.new("RGB", (200, 60), (250, 140, 50)).save(_buf, format="PNG")
BANNER_PNG = _buf.getvalue()

_warn_buf = io.BytesIO()
Image.new("RGB", (132, 80), (230, 230, 230)).save(_warn_buf, format="PNG")
WARNING_PNG = _warn_buf.getvalue()

_dq_buf = io.BytesIO()
Image.new("RGB", (311, 97), (255, 240, 220)).save(_dq_buf, format="JPEG")
FOOTER_JPG = _dq_buf.getvalue()

WARNING_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="70" height="59"><rect width="70" height="59" fill="#ddd"/></svg>'

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


class FixtureServerHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        return

    def _send(self, status: int, body: bytes, ctype: str = "text/html; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path.startswith("/_sp/wgs.php") or self.path.startswith("/dq-sponsor/banner.png") or self.path == "/wrong-widget.png":
            self._send(200, BANNER_PNG, "image/png")
            return
        if self.path == "/reviews/image/999001_footer.jpg":
            self._send(200, FOOTER_JPG, "image/jpeg")
            return
        if self.path == "/static/warning.png":
            self._send(200, WARNING_PNG, "image/png")
            return
        if self.path == "/static/warning.svg":
            self._send(200, WARNING_SVG, "image/svg+xml")
            return
        if self.path.startswith("/slow-pixel"):
            time.sleep(0.35)
            self._send(200, BANNER_PNG, "image/png")
            return
        if self.path == "/gangnam-tab-campaign":
            raw = (FIXTURES_DIR / "gangnam_tab_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/dinnerqueen-invitation":
            raw = (FIXTURES_DIR / "dinnerqueen_clip_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/dinnerqueen-voucher-unused":
            raw = (FIXTURES_DIR / "dinnerqueen_voucher_unused.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/dinnerqueen-post-use":
            raw = (FIXTURES_DIR / "dinnerqueen_post_use_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path.startswith("/naver-nexearch"):
            raw = (FIXTURES_DIR / "naver_nexearch_ai_briefing.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path.startswith("/naver-blog-tab"):
            raw = (FIXTURES_DIR / "naver_blog_tab_top10.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path == "/generic-clipboard-attr":
            html_page = (
                "<!doctype html><html lang='ko'><body>"
                "<a href='/logout'>로그아웃</a>"
                "<section><h2>공정위 배너</h2><p>글 맨 아래에 배너를 넣어 주세요.</p>"
                f"<button type='button' data-clipboard-text=\"&lt;a href='{base}/go/gen'&gt;"
                f"&lt;img src='{base}/dq-sponsor/banner.png?g=1' alt='체험단 협찬'&gt;&lt;/a&gt;\">배너 소스 복사</button>"
                "</section></body></html>"
            )
            self._send(200, html_page.encode("utf-8"))
            return
        self._send(404, b"not found")


httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FixtureServerHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{httpd.server_address[1]}"


async def main() -> int:
    from naver_blog_writer import config
    from naver_blog_writer.core.analysis import search_keywords as sk
    from naver_blog_writer.core.analysis import sponsor_banner as sb
    from naver_blog_writer.core.editor.browser import browser_session
    from naver_blog_writer.tools.blog import write_post

    orig_forbidden = sb._is_forbidden_ip

    def allow_only_loopback(ip_str: str) -> bool:
        return False if ip_str == "127.0.0.1" else orig_forbidden(ip_str)

    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback):
        async with browser_session(headless=True) as (ctx, page):
            res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/gangnam-tab-campaign")

    banner = res.get("banner") or {}
    expected_tracking_url = f"{BASE}/_sp/wgs.php?ctf=demo123"
    check(
        "실패 재현 픽스처 1: 비활성 '캠페인가이드' 탭 안 스폰서배너 추출 성공(숨김 모달 #widget 오탐 없음)",
        res.get("status") == "ok"
        and banner.get("image_url") == expected_tracking_url
        and banner.get("link_url") is None
        and banner.get("alt_text") == "#협찬"
        and "wrong-widget" not in str(banner),
        f"status={res.get('status')}, banner={banner}",
    )

    if res.get("banner_ref"):
        # 링크 없는 추적 이미지 HTML 조립 시 원본 tracking URL이 그대로 유지되어야 함
        html_str = sb.build_banner_html(banner["image_url"], link_url=banner.get("link_url"), alt_text=banner.get("alt_text", ""))
        check(
            "실패 재현 픽스처 2: 링크 없는 추적 배너 HTML이 원본 _sp/wgs.php URL을 유지",
            expected_tracking_url in html_str and "<a " not in html_str and html_str.startswith("<img "),
            html_str,
        )
        # HEADLESS=false(실사용 기본)에서 write_post가 로컬 업로드가 아니라 clipboard_paste를 선택해야 함
        with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback), patch.object(config, "HEADLESS", False):
            blk = write_post.Block(type="banner", banner_ref=res["banner_ref"])
            resolved = (await write_post._resolve_banners([blk]))[0]
        check(
            "실패 재현 픽스처 3: 실사용(HEADLESS=false) 시 write_post가 clipboard_paste(원본 URL 유지) 선택",
            resolved.get("mode") == "clipboard_paste"
            and resolved.get("image_url") == expected_tracking_url
            and resolved.get("link_url") is None,
            str(resolved)[:140],
        )
    else:
        check("실패 재현 픽스처 2: 링크 없는 추적 배너 HTML이 원본 _sp/wgs.php URL을 유지", False, "banner_ref 미생성(선행 추출 실패)")
        check("실패 재현 픽스처 3: 실사용(HEADLESS=false) 시 write_post가 clipboard_paste(원본 URL 유지) 선택", False, "banner_ref 미생성(선행 추출 실패)")

    # 4. 디너의여왕 초대권 및 범용 clipboard.js 패턴(숨김 textarea + data-clipboard-target + 지연 서브리소스 경합)
    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback):
        async with browser_session(headless=True) as (ctx, page):
            dq_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/dinnerqueen-invitation")
            gen_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/generic-clipboard-attr")
    dq_banner = dq_res.get("banner") or {}
    check(
        "실패 재현 픽스처 4: 디너의여왕 초대권 숨김 textarea(data-clipboard-target) 스폰서 소스 추출 및 위젯 제외",
        dq_res.get("status") == "ok"
        and dq_banner.get("image_url") == f"{BASE}/dq-sponsor/banner.png?c=1648730"
        and dq_banner.get("link_url") == f"{BASE}/go/dq-campaign-1648730"
        and dq_banner.get("position_hint") == "top"
        and "wrong-widget" not in str(dq_banner),
        f"status={dq_res.get('status')}, banner={dq_banner}",
    )
    gen_banner = gen_res.get("banner") or {}
    check(
        "실패 재현 픽스처 5: 범용 체험단 data-clipboard-text 속성 배너 HTML 추출 및 하단 위치 힌트",
        gen_res.get("status") == "ok"
        and gen_banner.get("image_url") == f"{BASE}/dq-sponsor/banner.png?g=1"
        and gen_banner.get("link_url") == f"{BASE}/go/gen"
        and gen_banner.get("position_hint") == "bottom",
        f"status={gen_res.get('status')}, banner={gen_banner}",
    )

    # 6~7. 실환경 초대권 사용처리 전(voucher_unused) 및 사용처리 후(순수 이미지 URL + 경고 이미지 공존)
    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback):
        async with browser_session(headless=True) as (ctx, page):
            unused_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/dinnerqueen-voucher-unused")
            post_use_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/dinnerqueen-post-use")
    check(
        "실패 재현 픽스처 6: 미사용 초대권('초대권 사용처리' 버튼·배너 없음) → voucher_unused 감지 및 가이드라인 확보",
        unused_res.get("status") == "voucher_unused"
        and unused_res.get("needs_login") is False
        and unused_res.get("action_required") == "STOP_AND_WAIT_FOR_USER_ACTION"
        and unused_res.get("voucher_button_text") == "초대권 사용처리"
        and "60분 체험권" in (unused_res.get("guidelines_summary") or ""),
        f"status={unused_res.get('status')}, action={unused_res.get('action_required')}, btn={unused_res.get('voucher_button_text')}",
    )
    post_banner = post_use_res.get("banner") or {}
    check(
        "실패 재현 픽스처 7: 사용처리 후 숨김 <pre> 순수 이미지 URL 배너 추출 및 경고 PNG/SVG·키워드 오탐 0건",
        post_use_res.get("status") == "ok"
        and post_banner.get("image_url") == f"{BASE}/reviews/image/999001_footer.jpg"
        and post_banner.get("link_url") is None
        and post_banner.get("position_hint") == "top"
        and "warning" not in str(post_banner),
        f"status={post_use_res.get('status')}, banner={post_banner}",
    )

    # 8. 네이버 통합검색 AI 브리핑·출처 패널·블로그 탭 상위 10개 익명화 픽스처 리플레이
    orig_nex, orig_blog = sk.NEXEARCH_URL, sk.BLOG_TAB_URL
    try:
        sk.NEXEARCH_URL = f"{BASE}/naver-nexearch?query={{query}}"
        sk.BLOG_TAB_URL = f"{BASE}/naver-blog-tab?query={{query}}"
        async with browser_session(headless=True) as (_ctx, page):
            rec, block = await sk.analyze_single_keyword(page, "종로3가 키테", ai_wait_s=0.3)
    finally:
        sk.NEXEARCH_URL, sk.BLOG_TAB_URL = orig_nex, orig_blog
    cited_sources = (rec or {}).get("cited_sources") or []
    check(
        "실패 재현 픽스처 8: 네이버 통합검색 AI 브리핑 요약·출처 12건 패널 확장(불릿 오분류 0건)·블로그 탭 상위 카드·내 블로그 3위 파싱",
        block is None
        and rec is not None
        and rec.get("has_ai_briefing") is True
        and len(rec.get("summary_bullets") or []) == 4
        and len(cited_sources) == 4
        and not any("인기 메뉴로" in s.get("snippet", "") for s in cited_sources)
        and not any("·" in s.get("snippet", "") for s in cited_sources)
        and any(s.get("author") == "스블파" and s.get("is_blog") for s in cited_sources)
        and len(rec.get("top_posts") or []) == 5
        and rec.get("my_rank") == 3
        and "종로3가" in (rec["top_posts"][0].get("highlighted_terms") or []),
        f"block={block}, my_rank={rec.get('my_rank') if rec else None}, bullets={len(rec.get('summary_bullets') or []) if rec else 0}, sources={len(cited_sources)}",
    )

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
