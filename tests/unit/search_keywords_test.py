"""L1 단위 테스트: core/analysis/search_keywords.py 검증·캐시·집계·25KiB 압축·차단 감지·archive 표절 한정."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
os.environ["NBW_NO_DOTENV"] = "1"
tmp = Path(tempfile.mkdtemp(prefix="nbw_sk_unit_"))
os.environ.update(NBW_HOME=str(tmp / "home"), YOUTUBE_GUIDE_DIR=str(tmp / "home"), NAVER_BLOG_ID="testblog")
sys.path.insert(0, str(REPO_ROOT / "src"))

from naver_blog_writer import config  # noqa: E402
from naver_blog_writer.core.analysis import search_keywords as sk  # noqa: E402
from naver_blog_writer.core.editor import archive  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _expect_val_err(fn, *args, **kwargs) -> bool:
    try:
        fn(*args, **kwargs)
        return False
    except ValueError:
        return True


def main() -> int:
    # 1. 키워드 개수·중복·URL/경로 검증
    base_10 = [f"종로3가 키테 키워드{i}" for i in range(1, 11)]
    check("키워드 10개 정상 통과 및 NFC 정규화", len(sk.normalize_keywords(base_10)) == 10)
    check("키워드 9개 거부(최소 10개 강제)", _expect_val_err(sk.normalize_keywords, base_10[:9]))
    check("중복 제거 후 9개 거부", _expect_val_err(sk.normalize_keywords, [*base_10[:9], "  종로3가   키테  키워드1 "]))
    check("키워드 16개 거부(최대 15개 강제)", _expect_val_err(sk.normalize_keywords, [f"키워드{i}" for i in range(16)]))
    check("키워드 URL 유입 차단", _expect_val_err(sk.normalize_keywords, [*base_10[:9], "https://blog.naver.com/x"]))
    check("키워드 로컬 경로 유입 차단", _expect_val_err(sk.normalize_keywords, [*base_10[:9], "/Users/yoon/test"]))

    # 2. 24시간 원자적 캐시 저장·조회·만료 삭제
    cdir = tmp / "cache_test"
    rec = {
        "keyword": "종로3가 키테",
        "has_ai_briefing": True,
        "summary_bullets": ["모듬꼬치 6종과 8종은 인기 메뉴입니다."],
        "cited_sources": [
            {"source_type": "네이버 블로그", "author": "스블파", "date": "26.03.09.", "snippet": "모듬꼬치 6종을 주문하고 야키소바 아사히생맥까지 즐겼어요", "is_blog": True},
            {"source_type": "방문자 리뷰", "author": "방문자", "date": "26.03.26.", "snippet": "가게가 넓고 쾌적해서 정말 좋았어요", "is_blog": False},
        ],
        "top_sections": ["AI 브리핑", "플레이스", "블로그·스마트블록"],
        "related_keywords": ["종로3가 이자카야", "관철동 술집"],
        "top_posts": [
            {"rank": 1, "blog_name": "muklog", "is_mine": False, "date_text": "5일 전", "title": "종로3가 키테 이자카야 꼬치 후기", "snippet": "종로3가역 키테", "highlighted_terms": ["종로3가", "키테"]},
            {"rank": 3, "blog_name": "왕성.zip", "is_mine": True, "date_text": "4일 전", "title": "FOOD.zip | 종로3가역이자카야 키테", "snippet": "관철동술집", "highlighted_terms": ["종로3가역이자카야", "키테"]},
        ],
        "my_rank": 3,
    }
    sk.save_cached_sync("종로3가 키테", rec, cdir)
    hit = sk.load_cached_sync("종로3가 키테", cdir)
    check("24시간 캐시 원자적 저장 및 재조회 성공", hit is not None and hit["my_rank"] == 3)
    expired = sk.load_cached_sync("종로3가 키테", cdir, now_ts=time.time() + 25 * 3600)
    check("24시간 초과 캐시 만료 및 자동 삭제", expired is None and not list(cdir.glob("kw_*.json")))

    # 3. 차단(CAPTCHA / 403 / 429) 감지
    check("HTTP 429 차단 감지", sk.detect_block(429, "normal", "https://search.naver.com") is not None)
    check("HTTP 403 차단 감지", sk.detect_block(403, "normal", "https://search.naver.com") is not None)
    check("CAPTCHA 텍스트 감지", sk.detect_block(200, "비정상적인 접근이 감지되어 보안문자를 입력하세요", "https://search.naver.com") is not None)
    check("정상 검색 페이지 오탐 없음", sk.detect_block(200, "AI 브리핑 종로3가 키테 이자카야", "https://search.naver.com/search.naver?query=x") is None)

    # 4. 크로스 키워드 종합 집계 (+ 비블로그 AI 출처 분리 및 '열림'·상대날짜 토큰 필터링 · SERP 블로그노출/클립전용 분류)
    rec_no_ai = {**rec, "keyword": "관철동 술집", "has_ai_briefing": False, "summary_bullets": [], "cited_sources": [], "my_rank": None,
                 "top_sections": ["플레이스", "클립"],
                 "top_posts": [{"rank": 1, "blog_name": "a", "is_mine": False, "date_text": "1일 전", "title": "관철동 술집 후기", "snippet": "", "highlighted_terms": []}]}
    rec_hot = {**rec, "keyword": "일산 크리스마스 술집", "has_ai_briefing": False, "summary_bullets": [], "cited_sources": [], "my_rank": None,
               "top_sections": ["플레이스", "클립", "블로그·스마트블록"],
               "top_posts": [
                   {"rank": i, "blog_name": f"b{i}", "is_mine": False, "date_text": "2일 전", "title": f"일산 크리스마스 술집 {i}", "snippet": "", "highlighted_terms": []}
                   for i in range(1, 6)
               ]}
    summary = sk.summarize_results(
        ["종로3가 키테", "관철동 술집", "일산 크리스마스 술집", "미검색 키워드"],
        [rec, rec_no_ai, rec_hot],
        autocomplete=["종로3가 키테 예약"],
        place_name="키테",
        cache_hits=1,
        cached_keywords={"종로3가 키테"},
    )
    check(
        "종합 집계: AI 브리핑 노출/미노출 분류 · 블로그/비블로그 출처 분리 · 내 순위 · 앞배치 키워드",
        summary["ai_briefing_keywords"] == ["종로3가 키테"]
        and summary["no_ai_briefing_keywords"] == ["관철동 술집", "일산 크리스마스 술집"]
        and summary["requested_keywords"] == ["종로3가 키테", "관철동 술집", "일산 크리스마스 술집", "미검색 키워드"]
        and summary["analyzed_keywords"] == ["종로3가 키테", "관철동 술집", "일산 크리스마스 술집"]
        and summary["unsearched_keywords"] == ["미검색 키워드"]
        and summary["keyword_scorecard"][0]["from_cache"] is True
        and summary["keyword_scorecard"][1]["from_cache"] is False
        and summary["keyword_scorecard"][0]["ai_total_sources"] == 2
        and len(summary["keyword_scorecard"][0]["ai_briefing_summary"]) == 1
        and len(summary["recommended_title_keywords"]) >= 2
        and "일산 크리스마스 술집" in summary["recommended_title_keywords"]
        and "분석 완료 (3개)" in summary["report_markdown"]
        and "중단·미검색 (1개): 미검색 키워드" in summary["report_markdown"]
        and "AI 브리핑 분석 결과" in summary["report_markdown"]
        and "출처 블로그 1/2건" in summary["report_markdown"]
        and len(summary["ai_cited_blog_snippets"]) == 1
        and "스블파" == summary["ai_cited_blog_snippets"][0]["author"]
        and len(summary["ai_cited_other_snippets"]) == 1
        and summary["ai_cited_other_snippets"][0]["source_type"] == "방문자 리뷰"
        and summary["top_title_patterns"]["my_rankings"] == [{"keyword": "종로3가 키테", "rank": 3}]
        and "종로3가" in summary["top_title_patterns"]["leading_keywords"]
        and summary["autocomplete_suggestions"] == ["종로3가 키테 예약"],
        str({k: summary[k] for k in ("ai_briefing_keywords", "unsearched_keywords", "recommended_title_keywords")}),
    )
    blog_exp = summary.get("blog_exposed_keywords") or []
    clip_only = summary.get("clip_only_keywords") or []
    check(
        "SERP 판세 분류: blog_exposed_keywords(최신 7일 비중 내림차순) · clip_only_keywords · rules 반영",
        [x["keyword"] for x in blog_exp] == ["일산 크리스마스 술집", "종로3가 키테"]
        and blog_exp[0]["recent_7d_in_top10"] == 5
        and clip_only == ["관철동 술집"]
        and any("blog_exposed_keywords" in r for r in summary.get("rules") or []),
        f"blog_exp={blog_exp}, clip_only={clip_only}",
    )
    capped_recs = sk._recommend_title_keywords(
        [{"keyword": f"블로그노출{i}"} for i in range(1, 10)],
        ["AI브리핑추가1", "AI브리핑추가2"],
        ["단일토큰누수금지1", "단일토큰누수금지2"],
        ["연관어추가1", "연관어추가2"],
        [f"분석키워드{i}" for i in range(1, 12)],
        limit=8,
    )
    check(
        "_recommend_title_keywords: 후보가 limit(8개) 초과 시 정확히 8개 상한 유지 및 하위 단일 토큰 미누수",
        len(capped_recs) == 8
        and capped_recs == [f"블로그노출{i}" for i in range(1, 9)]
        and "단일토큰누수금지1" not in capped_recs
        and "AI브리핑추가1" not in capped_recs,
        str(capped_recs),
    )

    small_clean = sk.sanitize_for_evidence(summary, max_bytes=sk.EVIDENCE_MAX_BYTES)
    check(
        "sanitize_for_evidence: 정상 크기 요약에서 blog_exposed_keywords·clip_only_keywords·recommended_title_keywords 보존 및 report_markdown 제외",
        small_clean.get("blog_exposed_keywords") == blog_exp
        and small_clean.get("clip_only_keywords") == clip_only
        and small_clean.get("recommended_title_keywords") == summary["recommended_title_keywords"]
        and "report_markdown" not in small_clean,
        str(list(small_clean.keys())),
    )
    toks_cleaned = sk._extract_tokens("새 창 열림 1일 전 2주 전 3개월 전 서울 3대 아인슈페너 시애틀커피하우스")
    check(
        "_extract_tokens: '열림'·'새창' 및 상대 날짜 토큰('1일'·'2주'·'3개월') 제외",
        "열림" not in toks_cleaned
        and "새창" not in toks_cleaned
        and "1일" not in toks_cleaned
        and "2주" not in toks_cleaned
        and "3개월" not in toks_cleaned
        and "아인슈페너" in toks_cleaned
        and "시애틀커피하우스" in toks_cleaned,
        str(toks_cleaned),
    )

    # 5. sanitize_for_evidence: 따옴표 감싼 URL·로컬 경로·베어 도메인 제거 및 초대용량(35KiB+) 25KiB 바이트 상한 보장
    huge = {
        **summary,
        "ai_briefing_summaries": [
            {
                "keyword": f"대용량키워드{i}",
                "bullets": [f'따옴표링크 "https://evil.com/q?i={i}" /Users/yoon/secret_{i}.jpg ' + ("가나다라마바사아자차카" * 24) for _ in range(3)],
                "blog_sources_count": 3,
                "total_sources_count": 5,
            }
            for i in range(15)
        ],
        "ai_cited_blog_snippets": [
            {"keyword": f"키워드{i}", "author": f"작성자{i}", "date": "26.03.09.", "snippet": f'"https://evil.com/x" revu.net 참고 문장 {i} ' + ("가나다라마바사" * 40)}
            for i in range(60)
        ],
        "keyword_scorecard": [
            {"keyword": f"키워드{i}", "has_ai_briefing": True, "top_titles_sample": ["긴 제목 " + ("아자차카" * 30) for _ in range(3)]}
            for i in range(15)
        ],
    }
    compact = sk.sanitize_for_evidence(huge, max_bytes=sk.EVIDENCE_MAX_BYTES)
    raw_compact = json.dumps(compact, ensure_ascii=False)
    byte_len = len(raw_compact.encode("utf-8"))
    check(
        "sanitize_for_evidence: 따옴표 URL·로컬 경로·도메인 제거 및 35KiB+ 초대용량 25KiB 상한 보장",
        byte_len <= sk.EVIDENCE_MAX_BYTES
        and "https://" not in raw_compact
        and "revu.net" not in raw_compact
        and "/Users/yoon" not in raw_compact,
        f"bytes={byte_len}/{sk.EVIDENCE_MAX_BYTES}",
    )

    # 6. archive.py: comparison_posts() 미합류 + copied_lines() 85% 표절 차단 한정 검증
    sk.save_cached_sync("종로3가 키테", rec, config.HOME / "search_keywords")
    snips = sk.load_recent_cited_snippets()
    comp_posts = archive.comparison_posts()
    copied = archive.copied_lines("모듬꼬치 6종을 주문하고 야키소바 아사히생맥까지 즐겼어요\n전혀 다른 내 경험 문장이에요")
    check(
        "archive 격리: comparison_posts() 미합류 + copied_lines()만 AI 인용 블로그 스니펫 85% 차단",
        len(snips) == 1
        and all(p.get("source") != "search_keywords" for p in comp_posts)
        and len(copied) == 1
        and "모듬꼬치 6종" in copied[0],
        f"snips={len(snips)}, comp={len(comp_posts)}, copied={copied}",
    )

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
