"""search_keywords: 글쓰기 전 네이버 통합검색(AI 브리핑·출처)·블로그 탭 상위 10개를 10~15개 키워드로 사전 분석합니다."""

from __future__ import annotations

import asyncio

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import search_keywords as core
from naver_blog_writer.core.editor import browser
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session
from naver_blog_writer.core.writing import writing_sources

from ... import config

ANNOTATIONS = ToolAnnotations(title="네이버 키워드·AI 브리핑 사전 검색", readOnlyHint=True, openWorldHint=True)


def _attach_to_guide(guide_ref: str, summary: dict) -> bool:
    """검색 요약을 25KiB 상한·URL/도메인 제거 상태로 guide_ref evidence에 교체 부착합니다."""
    try:
        source = writing_sources.collection(guide_ref)
    except ValueError:
        return False
    compact = core.sanitize_for_evidence(writing_sources.without_locations(summary))
    entry = {"kind": "search_keywords", "summary": compact}
    source.evidence = [e for e in source.evidence if e.get("kind") != "search_keywords"]
    source.evidence.append(entry)
    return True


def _load_cache_map(keywords: list[str]) -> dict[str, dict]:
    core.purge_expired_sync()
    hits: dict[str, dict] = {}
    for kw in keywords:
        rec = core.load_cached_sync(kw)
        if rec is not None:
            hits[kw] = rec
    return hits


async def search_keywords(
    keywords: list[str],
    guide_ref: str,
    place_name: str = "",
    expand_autocomplete: bool = True,
) -> dict:
    """장소·주제 글의 제목과 전략을 정하기 전(place_reviews 직후, discuss_post_plan 전)에 호출합니다.
    최소 10개~최대 15개 후보 키워드를 네이버 통합검색(AI 브리핑 요약·출처 스니펫·연관어)과 블로그 탭 상위 10개(제목·스니펫·강조 키워드·내 순위)로
    사전 분석합니다(타인 블로그 본문은 열지 않음).
    - 완료 결과(summary.report_markdown)에는 검색 키워드 목록(완료/미검색 구분), 키워드별 검색 결과 표, AI 브리핑 분석 결과, 제목 앞배치 추천 키워드가 포함되므로
      완료 직후 사용자에게 반드시 보고하세요. 비협찬 글은 추천 키워드 앞배치 초안을 제시하고 실제 경험·이득 포인트를 되물은 뒤 토의(discuss_post_plan)로 진행합니다.
    - 모든 키워드가 24시간 캐시에 적중하면 Chrome을 열지 않고 즉시 status='ready' 결과를 반환합니다.
    - 미적중 키워드가 있으면 키워드 간 랜덤 휴식·5개마다 배치 휴식으로 백그라운드 실행하고 즉시 search_id를 반환하므로
      search_keywords_status(search_id, wait_seconds=45)로 완료까지 조회하세요(실행 중 다른 브라우저 도구 동시 호출 금지).
    - READ_OTHER_BLOGS=false면 건너뜁니다. CAPTCHA/차단 감지 시 우회 없이 즉시 중단하고 status='blocked'를 반환합니다."""
    if not config.READ_OTHER_BLOGS:
        return {"skipped": True, "note": "READ_OTHER_BLOGS=false라 네이버 키워드·AI 브리핑 사전 검색을 생략합니다."}
    clean_kws = core.normalize_keywords(keywords)
    writing_sources.collection(guide_ref)  # guide_ref 유효성 사전 확인

    cached = await asyncio.to_thread(_load_cache_map, clean_kws)
    if len(cached) == len(clean_kws):
        ordered = [cached[k] for k in clean_kws]
        summary = core.summarize_results(
            clean_kws,
            ordered,
            place_name=place_name.strip(),
            cache_hits=len(cached),
            cached_keywords=set(clean_kws),
        )
        attached = _attach_to_guide(guide_ref, summary)
        return {
            "status": "ready",
            "cached_all": True,
            "evidence_attached": attached,
            "summary": summary,
            "next": core.next_report_instruction(from_cache=True),
        }

    # 백그라운드 태스크 생성 전에 활성 검색 잡과 브라우저 잠금을 먼저 확인
    if (running := core.active_job()) is not None:
        raise ProfileBusyError(
            f"다른 네이버 키워드 검색 작업이 진행 중입니다. search_keywords_status(search_id='{running.search_id}', wait_seconds=45)로 확인하세요."
        )
    if browser.is_busy():
        raise ProfileBusyError("다른 브라우저 작업이나 로그인 창이 실행 중입니다. 완료된 뒤 search_keywords를 호출하세요.")

    p_name = place_name.strip()

    async def work(job: core.SearchJob) -> None:
        async with browser_session() as (_ctx, page):
            status, summary = await core.run_keyword_batch(
                page,
                clean_kws,
                cached_records=cached,
                place_name=p_name,
                expand_autocomplete=expand_autocomplete,
                on_progress=job.progress,
            )
        attached = _attach_to_guide(guide_ref, summary) if summary.get("analyzed_count", 0) > 0 else False
        err_msg = "; ".join(summary.get("errors") or [])[:200] if status == "failed" else None
        job.finish(status, summary, evidence_attached=attached, error=err_msg)

    job = core.start_job(clean_kws, guide_ref, p_name, work)
    return {
        "search_id": job.search_id,
        "status": "running",
        "total": len(clean_kws),
        "cache_hits": len(cached),
        "next": (
            f"네이버 키워드 {len(clean_kws)}개(캐시 {len(cached)}개) 사전 검색을 시작했습니다. "
            f"search_keywords_status(search_id='{job.search_id}', wait_seconds=45)로 완료까지 조회하세요. "
            "진행 중에는 다른 브라우저 도구를 동시에 호출하지 마세요."
        ),
    }
