"""L2 통합 테스트: 네이버 키워드 10개+ 사전 검색 비동기 흐름, 100% 캐시 빠른 경로, 브라우저 점유 차단, CAPTCHA 중단, guide_ref 만료 내성."""

from __future__ import annotations

import asyncio
import http.server
import json
import os
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"

tmp = Path(tempfile.mkdtemp(prefix="nbw_sk_flow_"))
os.environ["NBW_NO_DOTENV"] = "1"
os.environ.update(
    NBW_HOME=str(tmp / "home"),
    YOUTUBE_GUIDE_DIR=str(tmp / "home"),
    MEDIA_ROOTS=str(tmp / "media"),
    NAVER_BLOG_ID="testblog",
    HEADLESS="true",
)
(tmp / "media").mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO_ROOT / "src"))

NEX_AI_HTML = (FIXTURES_DIR / "naver_nexearch_ai_briefing.html").read_text(encoding="utf-8")
BLOG_TOP10_HTML = (FIXTURES_DIR / "naver_blog_tab_top10.html").read_text(encoding="utf-8")
NEX_NO_AI_HTML = """<!doctype html><html lang="ko"><body>
<section class="sc_new"><h2>플레이스</h2><p>장소 목록</p></section>
<section class="sc_new"><h2>블로그</h2><p>관련 후기</p></section>
</body></html>"""
CAPTCHA_HTML = """<!doctype html><html lang="ko"><body><h1>비정상적인 접근이 감지되었습니다</h1><p>보안문자를 입력해 주세요</p></body></html>"""

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


class MockSearchHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        return

    def _send(self, status: int, body: bytes, ctype: str = "text/html; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        q = (qs.get("query") or qs.get("q") or [""])[0]
        if parsed.path == "/ac":
            payload = {"items": [[["종로3가 키테 예약", "0"], ["종로3가 키테 메뉴", "0"]]]}
            self._send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            return
        if "차단테스트" in q:
            self._send(429, CAPTCHA_HTML.encode("utf-8"))
            return
        if parsed.path == "/blog":
            self._send(200, BLOG_TOP10_HTML.encode("utf-8"))
            return
        if parsed.path == "/nexearch":
            if "노브리핑" in q:
                self._send(200, NEX_NO_AI_HTML.encode("utf-8"))
            else:
                self._send(200, NEX_AI_HTML.encode("utf-8"))
            return
        self._send(404, b"not found")


httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockSearchHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{httpd.server_address[1]}"


async def main() -> int:
    from naver_blog_writer import config
    from naver_blog_writer.core.analysis import search_keywords as core
    from naver_blog_writer.core.editor import browser
    from naver_blog_writer.core.writing import writing_sources
    from naver_blog_writer.tools.blog.search_keywords import search_keywords as sk_tool
    from naver_blog_writer.tools.blog.search_keywords_status import search_keywords_status as sk_status

    core.NEXEARCH_URL = BASE + "/nexearch?query={query}"
    core.BLOG_TAB_URL = BASE + "/blog?query={query}"
    core.AUTOCOMPLETE_URL = BASE + "/ac?q={query}"
    core.DELAY_MIN_S = 0.0
    core.DELAY_MAX_S = 0.0
    core.BATCH_COOLDOWN_MIN_S = 0.0
    core.BATCH_COOLDOWN_MAX_S = 0.0
    core.AI_BRIEFING_WAIT_S = 0.2

    guide_ref = writing_sources.remember("guide", {"topic": "맛집", "guide": "g", "read_other_blogs": True})

    # 1. 브라우저 점유 중 사전 ProfileBusyError 차단
    kws_10 = [f"종로3가 키테 {i}" if i <= 7 else f"노브리핑 키워드 {i}" for i in range(1, 11)]
    busy_blocked = False
    with patch.object(browser, "is_busy", return_value=True):
        try:
            await sk_tool(kws_10, guide_ref=guide_ref, place_name="키테")
        except browser.ProfileBusyError:
            busy_blocked = True
    check("1) 브라우저 점유 중 search_keywords 호출 시 즉시 ProfileBusyError", busy_blocked)

    # 2. 정상 10개 키워드 비동기 접수 → 폴링 완료 + 출처 패널 클릭 + 블로그 탭 상위 10개 + evidence 부착
    receipt = await sk_tool(kws_10, guide_ref=guide_ref, place_name="키테")
    check("2) 미적중 10개 키워드 비동기 접수(status=running, search_id 반환)", receipt.get("status") == "running" and bool(receipt.get("search_id")), str(receipt))
    final = await sk_status(receipt["search_id"], wait_seconds=10)
    for _ in range(5):
        if final.get("status") != "running":
            break
        final = await sk_status(receipt["search_id"], wait_seconds=10)
    summ = final.get("summary") or {}
    ev_list = [e for e in writing_sources.collection(guide_ref).evidence if e.get("kind") == "search_keywords"]
    check(
        "3) 10개 검색 완료: AI 브리핑 7개/미노출 3개 · 출처 패널 확장 · 내 블로그 3위 · report_markdown·추천 키워드·evidence 1건 부착",
        final.get("status") == "ready"
        and final.get("evidence_attached") is True
        and "report_markdown" in (final.get("next") or "")
        and len(summ.get("ai_briefing_keywords") or []) == 7
        and len(summ.get("no_ai_briefing_keywords") or []) == 3
        and len(summ.get("analyzed_keywords") or []) == 10
        and len(summ.get("unsearched_keywords") or []) == 0
        and bool(summ.get("recommended_title_keywords"))
        and "AI 브리핑 분석 결과" in (summ.get("report_markdown") or "")
        and any("스블파" == s.get("author") for s in (summ.get("ai_cited_blog_snippets") or []))
        and any(r.get("rank") == 3 for r in (summ.get("top_title_patterns", {}).get("my_rankings") or []))
        and "종로3가 키테 예약" in (summ.get("autocomplete_suggestions") or [])
        and len(ev_list) == 1
        and "report_markdown" not in (ev_list[0].get("summary") or {}),
        f"status={final.get('status')}, ai={len(summ.get('ai_briefing_keywords') or [])}, ev={len(ev_list)}",
    )

    # 3. 100% 캐시 적중 빠른 경로: browser_session 미호출 + 즉시 ready + evidence replace(중복 누적 0)
    with patch("naver_blog_writer.tools.blog.search_keywords.browser_session", side_effect=AssertionError("캐시 100%인데 Chrome을 열면 안 됨")):
        fast = await sk_tool(kws_10, guide_ref=guide_ref, place_name="키테")
    ev_after = [e for e in writing_sources.collection(guide_ref).evidence if e.get("kind") == "search_keywords"]
    fast_sc = (fast.get("summary") or {}).get("keyword_scorecard") or []
    check(
        "4) 100% 캐시 적중 시 Chrome 미실행 즉시 ready + from_cache=True + report_markdown·next + evidence 교체(중복 0)",
        fast.get("status") == "ready"
        and fast.get("cached_all") is True
        and "report_markdown" in (fast.get("next") or "")
        and len(fast_sc) == 10
        and all(row.get("from_cache") is True for row in fast_sc)
        and len(ev_after) == 1,
        f"fast_status={fast.get('status')}, ev_count={len(ev_after)}",
    )

    # 4. CAPTCHA/HTTP 429 감지 시 즉시 중단(status=blocked) + 앞선 완료분 보존
    kws_block = ["신규정상1", "차단테스트2", *[f"미실행{i}" for i in range(3, 11)]]
    r_blk = await sk_tool(kws_block, guide_ref=guide_ref, place_name="키테", expand_autocomplete=False)
    st_blk = await sk_status(r_blk["search_id"], wait_seconds=10)
    for _ in range(5):
        if st_blk.get("status") != "running":
            break
        st_blk = await sk_status(r_blk["search_id"], wait_seconds=10)
    blk_sum = st_blk.get("summary") or {}
    check(
        "5) HTTP 429/CAPTCHA 감지 시 우회 없이 즉시 중단(status=blocked) 및 완료 1건/미검색 9건 분리 보존",
        st_blk.get("status") == "blocked"
        and blk_sum.get("analyzed_count") == 1
        and blk_sum.get("analyzed_keywords") == ["신규정상1"]
        and len(blk_sum.get("unsearched_keywords") or []) == 9
        and "중단·미검색 (9개)" in (blk_sum.get("report_markdown") or "")
        and "차단테스트2" in (blk_sum.get("blocked_reason") or ""),
        f"status={st_blk.get('status')}, analyzed={blk_sum.get('analyzed_count')}, unsearched={len(blk_sum.get('unsearched_keywords') or [])}",
    )

    # 5. 완료 시점 guide_ref 만료 내성 (잡 failed 금지, evidence_attached=False 경고만)
    exp_ref = writing_sources.remember("guide", {"topic": "맛집", "guide": "g", "read_other_blogs": True})
    kws_exp = [f"만료테스트{i}" for i in range(1, 11)]
    r_exp = await sk_tool(kws_exp, guide_ref=exp_ref, place_name="키테", expand_autocomplete=False)
    # 실행 중 guide_ref 만료 시뮬레이션
    writing_sources._sources.pop(exp_ref, None)
    writing_sources._collections.pop(exp_ref, None)
    st_exp = await sk_status(r_exp["search_id"], wait_seconds=10)
    for _ in range(5):
        if st_exp.get("status") != "running":
            break
        st_exp = await sk_status(r_exp["search_id"], wait_seconds=10)
    check(
        "6) 완료 시 guide_ref 만료돼도 잡은 ready 유지 + evidence_attached=False 경고",
        st_exp.get("status") == "ready"
        and st_exp.get("evidence_attached") is False
        and bool(st_exp.get("warning"))
        and (st_exp.get("summary") or {}).get("analyzed_count") == 10,
        f"status={st_exp.get('status')}, attached={st_exp.get('evidence_attached')}",
    )

    # 6. 전건 예외 실패 시 status='failed' 반환 및 기존 유효 evidence 덮어쓰기 방지 + 조기 차단 시 cache_hits<=analyzed_count
    prev_ev = [e for e in writing_sources.collection(guide_ref).evidence if e.get("kind") == "search_keywords"]
    kws_fail = [f"전건실패{i}" for i in range(1, 11)]
    with patch.object(core, "analyze_single_keyword", side_effect=RuntimeError("네트워크 단절")):
        r_fail = await sk_tool(kws_fail, guide_ref=guide_ref, place_name="키테", expand_autocomplete=False)
        st_fail = await sk_status(r_fail["search_id"], wait_seconds=10)
        for _ in range(5):
            if st_fail.get("status") != "running":
                break
            st_fail = await sk_status(r_fail["search_id"], wait_seconds=10)
    after_fail_ev = [e for e in writing_sources.collection(guide_ref).evidence if e.get("kind") == "search_keywords"]
    check(
        "7) 전건 예외 실패 시 status=failed 반환 및 기존 유효 evidence 보존(빈 요약 덮어쓰기 금지)",
        st_fail.get("status") == "failed"
        and st_fail.get("evidence_attached") is False
        and after_fail_ev == prev_ev,
        f"status={st_fail.get('status')}, attached={st_fail.get('evidence_attached')}",
    )

    # 조기 차단 시 뒷부분 캐시 적중 키워드가 actual_cache_hits에 과다 집계되지 않아야 함
    kws_early_blk = ["차단테스트_첫번째", *kws_10[:9]]
    r_eb = await sk_tool(kws_early_blk, guide_ref=guide_ref, place_name="키테", expand_autocomplete=False)
    st_eb = await sk_status(r_eb["search_id"], wait_seconds=10)
    for _ in range(5):
        if st_eb.get("status") != "running":
            break
        st_eb = await sk_status(r_eb["search_id"], wait_seconds=10)
    eb_sum = st_eb.get("summary") or {}
    check(
        "8) 첫 키워드 차단 시 cache_hits <= analyzed_count 정합성 유지",
        st_eb.get("status") == "blocked"
        and eb_sum.get("analyzed_count") == 0
        and eb_sum.get("cache_hits") == 0,
        f"analyzed={eb_sum.get('analyzed_count')}, cache_hits={eb_sum.get('cache_hits')}",
    )

    # 7. READ_OTHER_BLOGS=false 생략
    with patch.object(config, "READ_OTHER_BLOGS", False):
        skipped = await sk_tool(kws_10, guide_ref=guide_ref)
    check("9) READ_OTHER_BLOGS=false 시 skipped=True 반환", skipped.get("skipped") is True)

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
