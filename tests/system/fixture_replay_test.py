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

_pm_buf = io.BytesIO()
Image.new("RGB", (450, 100), (245, 240, 255)).save(_pm_buf, format="PNG")
POPOMON_BANNER_PNG = _pm_buf.getvalue()

_thumb_buf = io.BytesIO()
Image.new("RGB", (400, 400), (180, 150, 120)).save(_thumb_buf, format="PNG")
THUMB_PNG = _thumb_buf.getvalue()

_sb_buf = io.BytesIO()
Image.new("RGB", (450, 77), (245, 245, 245)).save(_sb_buf, format="PNG")
SEOULOUBA_PNG = _sb_buf.getvalue()

_fb_buf = io.BytesIO()
Image.new("RGB", (301, 62), (255, 235, 235)).save(_fb_buf, format="JPEG")
FOURBLOG_JPG = _fb_buf.getvalue()

_rn_buf = io.BytesIO()
Image.new("RGB", (100, 51), (235, 245, 255)).save(_rn_buf, format="WEBP")
REVIEWNOTE_WEBP = _rn_buf.getvalue()

_gn_live_buf = io.BytesIO()
Image.new("RGB", (86, 35), (240, 240, 240)).save(_gn_live_buf, format="PNG")
GANGNAM_LIVE_PNG = _gn_live_buf.getvalue()

_rp_buf = io.BytesIO()
Image.new("RGB", (300, 70), (250, 235, 230)).save(_rp_buf, format="PNG")
REVIEWPLACE_PNG = _rp_buf.getvalue()

_ico_buf = io.BytesIO()
Image.new("RGB", (80, 40), (200, 200, 200)).save(_ico_buf, format="WEBP")
ICON_WEBP = _ico_buf.getvalue()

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
        if self.path == "/_sp/wgs.php?ctf=live86x35":
            self._send(200, GANGNAM_LIVE_PNG, "image/png")
            return
        if self.path.startswith("/_sp/wgs.php") or self.path.startswith("/dq-sponsor/banner.png") or self.path == "/wrong-widget.png":
            self._send(200, BANNER_PNG, "image/png")
            return
        if self.path.startswith("/traking_code/"):
            self._send(200, SEOULOUBA_PNG, "image/png")
            return
        if self.path.startswith("/public/pr/"):
            self._send(200, FOURBLOG_JPG, "image/jpeg")
            return
        if self.path.startswith("/gongjeong/v1/image.webp"):
            self._send(200, REVIEWNOTE_WEBP, "image/webp")
            return
        if self.path.startswith("/blog_traffic.php"):
            self._send(200, REVIEWPLACE_PNG, "image/png")
            return
        if self.path.startswith("/icon/") or self.path.startswith("/img/mobile/ico_"):
            self._send(200, ICON_WEBP, "image/webp")
            return
        if self.path == "/reviews/image/999001_footer.jpg":
            self._send(200, FOOTER_JPG, "image/jpeg")
            return
        if self.path == "/static/warning.png":
            self._send(200, WARNING_PNG, "image/png")
            return
        if self.path == "/static/warning.svg" or self.path == "/static/exclamation_icon.svg" or self.path == "/static/commonBanner.svg":
            self._send(200, WARNING_SVG, "image/svg+xml")
            return
        if self.path.startswith("/bottomImgView/"):
            self._send(200, POPOMON_BANNER_PNG, "image/png")
            return
        if self.path == "/static/thumb.png":
            self._send(200, THUMB_PNG, "image/png")
            return
        if self.path.startswith("/slow-pixel"):
            time.sleep(0.35)
            self._send(200, BANNER_PNG, "image/png")
            return
        if self.path.startswith("/naver-nexearch-place-ai"):
            raw = (FIXTURES_DIR / "naver_nexearch_place_ai.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path.startswith("/naver-nexearch-inline-ai"):
            raw = (FIXTURES_DIR / "naver_nexearch_fender_inline_ai.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path.startswith("/naver-blog-tab-date-link"):
            raw = (FIXTURES_DIR / "naver_blog_tab_date_link.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path.startswith("/naver-nexearch-fender"):
            raw = (FIXTURES_DIR / "naver_nexearch_fender_ai.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
            return
        if self.path.startswith("/naver-blog-tab-fender"):
            raw = (FIXTURES_DIR / "naver_blog_tab_fender.html").read_text(encoding="utf-8")
            self._send(200, raw.encode("utf-8"))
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
        if self.path == "/popomon-campaign":
            raw = (FIXTURES_DIR / "popomon_campaign_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/seoulouba-campaign":
            raw = (FIXTURES_DIR / "seoulouba_campaign_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/fourblog-campaign":
            raw = (FIXTURES_DIR / "fourblog_campaign_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/reviewnote-campaign":
            raw = (FIXTURES_DIR / "reviewnote_campaign_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/gangnam-live-campaign":
            raw = (FIXTURES_DIR / "gangnam_live_banner.html").read_text(encoding="utf-8")
            self._send(200, raw.replace("{{BASE}}", base).encode("utf-8"))
            return
        if self.path == "/reviewplace-wrv-campaign":
            raw = (FIXTURES_DIR / "reviewplace_wrv_banner.html").read_text(encoding="utf-8")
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

    # 9. 포포몬 Next.js/Tailwind 중첩 div 래퍼(innerText 빈 래퍼 + div 복사 버튼 + alt="" + bottomImgView PNG) 재현
    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback):
        async with browser_session(headless=True) as (ctx, page):
            pm_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/popomon-campaign")
    pm_banner = pm_res.get("banner") or {}
    expected_pm_url = f"{BASE}/bottomImgView/999002/10001"
    pm_clip_ok = False
    if pm_res.get("banner_ref"):
        with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback), patch.object(config, "HEADLESS", False):
            pm_blk = write_post.Block(type="banner", banner_ref=pm_res["banner_ref"])
            pm_resolved = (await write_post._resolve_banners([pm_blk]))[0]
            pm_clip_ok = (
                pm_resolved.get("mode") == "clipboard_paste"
                and pm_resolved.get("image_url") == expected_pm_url
                and pm_resolved.get("link_url") == expected_pm_url
            )
    check(
        "실패 재현 픽스처 9: 포포몬 중첩 div 스폰서 배너(alt=''·bottomImgView PNG) 추출·원본 URL 유지·썸네일/SVG 오탐 0건",
        pm_res.get("status") == "ok"
        and pm_banner.get("image_url") == expected_pm_url
        and pm_banner.get("link_url") == expected_pm_url
        and pm_banner.get("width") == 450
        and pm_banner.get("height") == 100
        and pm_banner.get("position_hint") == "top"
        and pm_clip_ok
        and "thumb" not in str(pm_banner)
        and "svg" not in str(pm_banner),
        f"status={pm_res.get('status')}, banner={pm_banner}, clip_ok={pm_clip_ok}",
    )

    # 10~14. 7개 체험단 전수 실DOM 픽스처 리플레이 (서울오빠·4BLOG lazy·리뷰노트 100x51 lazy WEBP·강남맛집 실크기 86x35·리뷰플레이스 wrv)
    with patch.object(sb, "_is_forbidden_ip", side_effect=allow_only_loopback):
        async with browser_session(headless=True) as (ctx, page):
            so_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/seoulouba-campaign")
            fb_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/fourblog-campaign")
            rn_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/reviewnote-campaign")
            gn_live_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/gangnam-live-campaign")
            rp_res = await sb.fetch_campaign_banner(ctx, page, f"{BASE}/reviewplace-wrv-campaign")
    so_b = so_res.get("banner") or {}
    check(
        "실패 재현 픽스처 10: 서울오빠 대가성 라벨(450x77·중복 #form_apply·복사버튼 없음) 추출",
        so_res.get("status") == "ok"
        and so_b.get("image_url") == f"{BASE}/traking_code/?key=ZGVtbzEyMw=="
        and so_b.get("link_url") is None
        and so_b.get("width") == 450,
        f"status={so_res.get('status')}, banner={so_b}",
    )
    fb_b = fb_res.get("banner") or {}
    check(
        "실패 재현 픽스처 11: 4BLOG 뷰포트 하단 loading=lazy 배너(301x62) 스크롤 로드·링크 병합·top 힌트 추출",
        fb_res.get("status") == "ok"
        and fb_b.get("image_url") == f"{BASE}/public/pr/999001/demo.jpg"
        and fb_b.get("link_url") == f"{BASE}/4blog-home"
        and fb_b.get("position_hint") == "top",
        f"status={fb_res.get('status')}, banner={fb_b}",
    )
    rn_b = rn_res.get("banner") or {}
    check(
        "실패 재현 픽스처 12: 리뷰노트 뷰포트 하단 loading=lazy width=0 100x51 WEBP 배너 추출(VISIT.webp 오탐 0건)",
        rn_res.get("status") == "ok"
        and rn_b.get("image_url") == f"{BASE}/gongjeong/v1/image.webp?applyId=999001"
        and rn_b.get("width") == 100
        and rn_b.get("height") == 51
        and "VISIT" not in str(rn_b),
        f"status={rn_res.get('status')}, banner={rn_b}",
    )
    gn_b = gn_live_res.get("banner") or {}
    check(
        "실패 재현 픽스처 13: 강남맛집 실크기 86x35 #협찬 배지(_sp/wgs.php) 추출 및 헤더 회원가입 placeholder 무시",
        gn_live_res.get("status") == "ok"
        and gn_b.get("image_url") == f"{BASE}/_sp/wgs.php?ctf=live86x35"
        and gn_b.get("width") == 86
        and gn_b.get("height") == 35,
        f"status={gn_live_res.get('status')}, banner={gn_b}",
    )
    rp_b = rp_res.get("banner") or {}
    check(
        "실패 재현 픽스처 14: 리뷰플레이스 wrv 배너(300x70·blog_traffic.php) 추출 및 '하단의 링크' top 유지(ico_blog 오탐 0건)",
        rp_res.get("status") == "ok"
        and rp_b.get("image_url") == f"{BASE}/blog_traffic.php?key=ZGVtbzEyMw=="
        and rp_b.get("position_hint") == "top"
        and "ico_blog" not in str(rp_b),
        f"status={rp_res.get('status')}, banner={rp_b}",
    )

    # 15. 네이버 Fender/SDS 실DOM 3대 버그 재현 (span.blind '새 창 열림'·<a href="#"> 출처 토글·data-sds-comp="Header" 관련 검색어)
    orig_nex2, orig_blog2 = sk.NEXEARCH_URL, sk.BLOG_TAB_URL
    try:
        sk.NEXEARCH_URL = f"{BASE}/naver-nexearch-fender?query={{query}}"
        sk.BLOG_TAB_URL = f"{BASE}/naver-blog-tab-fender?query={{query}}"
        async with browser_session(headless=True) as (_ctx, page):
            frec, fblock = await sk.analyze_single_keyword(page, "서울 3대 아인슈페너", ai_wait_s=0.3)
    finally:
        sk.NEXEARCH_URL, sk.BLOG_TAB_URL = orig_nex2, orig_blog2
    fsum = sk.summarize_results(["서울 3대 아인슈페너"], [frec]) if frec else {}
    f_posts = (frec or {}).get("top_posts") or []
    f_sources = (frec or {}).get("cited_sources") or []
    f_rel = (frec or {}).get("related_keywords") or []
    f_lead = (fsum.get("top_title_patterns") or {}).get("leading_keywords") or []
    check(
        "실패 재현 픽스처 15: 네이버 Fender/SDS '새 창 열림' 제거·<a href='#'> 출처 토글·관련 검색어·작성자/날짜·내 순위 3위",
        fblock is None
        and frec is not None
        and len(f_posts) == 3
        and not any("새 창 열림" in p.get("title", "") for p in f_posts)
        and f_posts[0].get("blog_name") == "커피산책"
        and f_posts[0].get("date_text") == "1일 전"
        and f_posts[1].get("date_text") == "2주 전"
        and frec.get("my_rank") == 3
        and "열림" not in f_lead
        and "1일" not in f_lead
        and "2주" not in f_lead
        and "서울" in f_lead
        and len(f_sources) == 2
        and any(s.get("author") == "yeonisfree" and s.get("is_blog") for s in f_sources)
        and len(fsum.get("ai_cited_other_snippets") or []) == 1
        and f_rel == ["청계천 카페", "종각 아인슈페너", "시애틀커피하우스 메뉴"]
        and "자동완성함정키워드" not in f_rel,
        f"posts={len(f_posts)}, lead={f_lead[:5]}, sources={len(f_sources)}, rel={f_rel}",
    )

    # 16~18. 실사용(노말키친 혜화) 3대 SERP 버그 재현:
    # 16) 블로그 탭 날짜 링크('1일 전'·'12시간 전') 제목 탈취 + '오늘도 뜬 썬' 날짜 오탐 방지
    # 17) 플레이스 통합검색 비동기 AI 브리핑: 인기 메뉴 순위('1 순위 변동 없음') 오추출 차단 + 실제 요약/출처 2건 추출
    # 18) Fender 인라인 AI 브리핑(<li>/<p> 0개, div.sds-comps-text-type-body1): 요약 문단 추출 + 플레이스 카드 제외
    orig_nex3, orig_blog3 = sk.NEXEARCH_URL, sk.BLOG_TAB_URL
    try:
        sk.NEXEARCH_URL = f"{BASE}/naver-nexearch-place-ai?query={{query}}"
        sk.BLOG_TAB_URL = f"{BASE}/naver-blog-tab-date-link?query={{query}}"
        async with browser_session(headless=True) as (_ctx, page):
            prec, pblock = await sk.analyze_single_keyword(page, "노말키친 혜화", ai_wait_s=1.2)
            sk.NEXEARCH_URL = f"{BASE}/naver-nexearch-inline-ai?query={{query}}"
            irec, iblock = await sk.analyze_single_keyword(page, "대학로 데이트 코스", ai_wait_s=0.6)
    finally:
        sk.NEXEARCH_URL, sk.BLOG_TAB_URL = orig_nex3, orig_blog3

    p_posts = (prec or {}).get("top_posts") or []
    p_sum = sk.summarize_results(["노말키친 혜화"], [prec]) if prec else {}
    p_lead = (p_sum.get("top_title_patterns") or {}).get("leading_keywords") or []
    check(
        "실패 재현 픽스처 16: 블로그 탭 날짜 링크('1일 전'·'12시간 전') 제목 탈취 차단·'오늘도 뜬 썬' 날짜('5일 전') 정확 추출",
        pblock is None
        and len(p_posts) == 3
        and p_posts[0].get("title", "").startswith("혜화역 파스타 노말키친")
        and p_posts[1].get("title", "").startswith("대학로 파스타 소개팅")
        and p_posts[2].get("title", "").startswith("성균관대 혜화역 파스타")
        and p_posts[0].get("date_text") == "1일 전"
        and p_posts[1].get("date_text") == "12시간 전"
        and p_posts[2].get("date_text") == "5일 전"
        and "혜화역" in p_lead
        and "파스타" in p_lead,
        f"titles={[p.get('title') for p in p_posts]}, dates={[p.get('date_text') for p in p_posts]}, lead={p_lead[:5]}",
    )

    p_bullets = (prec or {}).get("summary_bullets") or []
    p_sources = (prec or {}).get("cited_sources") or []
    check(
        "실패 재현 픽스처 17: 플레이스 AI 브리핑 비동기 대기·인기 메뉴 순위('1 순위 변동 없음') 오추출 0건·실제 요약 3건+출처 2건 추출",
        pblock is None
        and (prec or {}).get("has_ai_briefing") is True
        and len(p_bullets) == 3
        and not any("순위" in b or "대표 애플고르곤졸라" in b for b in p_bullets)
        and all("+2" not in b for b in p_bullets)
        and any("양식 레스토랑" in b for b in p_bullets)
        and len(p_sources) == 2
        and any(s.get("author") == "매리" and "리조또" in s.get("snippet", "") for s in p_sources)
        and any(s.get("author") == "오늘도 뜬 썬" and s.get("snippet", "").startswith("오늘도 2인 테이블") for s in p_sources),
        f"has_ai={(prec or {}).get('has_ai_briefing')}, bullets={p_bullets[:2]}, sources={len(p_sources)}",
    )

    i_bullets = (irec or {}).get("summary_bullets") or []
    check(
        "실패 재현 픽스처 18: Fender 인라인 AI 브리핑(<li>/<p> 0개, div 본문) 요약 3건 추출·인라인 배지 및 플레이스 카드 제외",
        iblock is None
        and (irec or {}).get("has_ai_briefing") is True
        and len(i_bullets) == 3
        and any("낙산공원 산책" in b for b in i_bullets)
        and all("유체이 +1" not in b and "쎄려니 +7" not in b for b in i_bullets)
        and not any("샘플레스토랑" in b for b in i_bullets),
        f"has_ai={(irec or {}).get('has_ai_briefing')}, bullets={i_bullets[:2]}",
    )

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
