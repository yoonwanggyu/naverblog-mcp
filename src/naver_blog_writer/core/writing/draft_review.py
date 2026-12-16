"""Gemini 원고 점검: 치명(critical)과 경미(minor) 분류, 그리고 Claude가 Gemini 원고를 얼마나 바꿨는지 비교합니다.

흐름(gemini 모드): Gemini 1차 원고 → 서버 점검(review_draft) → 문제가 있으면 Claude ↔ Gemini 수정 토의 → Gemini 2차 원고
→ 경미한 문제는 그대로 저장, 치명 항목만 Claude가 고쳐 저장(write_post의 critical_edits로 사유를 밝힘).
더타코부스 글에서 Claude가 Gemini 원고 66줄 중 56줄을 다시 쓴 일(2026-12-02) 때문에 수정 범위를 서버가 확인합니다.
"""

from __future__ import annotations

import unicodedata

from naver_blog_writer.core.editor import archive

from . import formatting

# Claude가 Gemini 원고를 고쳐도 되는 사유(치명 항목). 이 밖의 사유로는 고치지 않습니다.
CRITICAL_REASONS = ("타인 문장", "사실 오류", "촬영 시각 추정", "메타 문구", "협찬 표기", "저장 거부 규칙", "사용자 요청")
# 치명 항목과 같은 내용을 말하는 경고(경미 목록에서 뺌). formatting.lint와 archive.overlap_warnings의 문구 앞부분입니다.
_CRITICAL_WARNING_PREFIXES = ("독자에게 필요 없는 줄", "사진 촬영 날짜·시각으로 방문 시기", "같은 장소의 다른 사람 리뷰와 거의 같은 문장",
                              "협찬 글 제목에 '내돈내산'")


def place_names(blocks: list[dict], extra: tuple[str, ...] = ()) -> tuple[str, ...]:
    """상호명 후보: 지도 블록 검색어와 마지막 단어(동네 이름)를 뺀 것, 자료 묶음의 장소 이름."""
    out: list[str] = list(extra)
    for b in blocks:
        q = (b.get("query") or "").strip() if b.get("type") == "place" else ""
        if q:
            out += [q, q.rsplit(" ", 1)[0]] if " " in q else [q]
    return tuple(dict.fromkeys(x for x in out if x))


def _suggestions(blocks: list[dict]) -> list[str]:
    return [formatting.clean_line(s) for b in blocks if b.get("type") == "fill" for s in (b.get("suggestions") or []) if s.strip()]


def critical_issues(
    title: str,
    blocks: list[dict],
    place_names: tuple[str, ...] = (),
    sponsored: str | None = None,
    *,
    is_sponsored: bool = False,
) -> list[dict]:
    """서버가 판단하는 치명 항목: 사진·배치 설명과 작업 과정 줄, 촬영 시각 추정 줄, 다른 사람 리뷰와 거의 같은 문장, 협찬 제목의 '내돈내산'(sponsored·is_sponsored·[협찬] 기준)."""
    out = [{"reason": "메타 문구", "line": ln} for ln in formatting.meta_lines(blocks)]
    out += [{"reason": "촬영 시각 추정", "line": ln} for ln in formatting.text_lines(blocks) if formatting.is_capture_guess(ln)]
    body = "\n".join(formatting.text_lines(blocks) + _suggestions(blocks))
    out += [{"reason": "타인 문장", "line": ln} for ln in archive.copied_lines(body, place_names)]
    if formatting.sponsor_self_paid_title(title, sponsored, is_sponsored=is_sponsored):
        out.append({"reason": "협찬 표기", "line": title})
    return out


def classify(warnings: list[str]) -> list[str]:
    """경고 목록에서 치명 항목과 겹치는 경고를 빼고 경미한 경고만 남깁니다(경미한 것은 고치지 않고 저장)."""
    return [w for w in warnings if not w.startswith(_CRITICAL_WARNING_PREFIXES)]


def review_draft(
    title: str,
    blocks: list[dict],
    place_names: tuple[str, ...] = (),
    *,
    is_sponsored: bool = False,
) -> dict:
    """Gemini 원고 한 편을 점검합니다(디스크를 읽으므로 asyncio.to_thread로 부릅니다). 태그·협찬 문구는 write_post 단계에서 봅니다.

    AI 상투어·키워드 반복 경고는 _CRITICAL_WARNING_PREFIXES에 없으므로 경미(minor)로 분류됩니다.
    """
    subtitles = [formatting.clean_line(b.get("text") or "") for b in blocks if b.get("type") == "subtitle"]
    body = "\n".join(formatting.text_lines(blocks) + _suggestions(blocks))
    inferred_kw = formatting.infer_keyword(title, blocks)
    kw = inferred_kw if inferred_kw is not None else (place_names[0] if len(place_names) == 1 else None)
    warnings = formatting.lint(title, blocks, None, None, main_keyword=kw, is_sponsored=is_sponsored) + archive.overlap_warnings(title, None, None, subtitles, body, place_names)
    critical = critical_issues(title, blocks, place_names, is_sponsored=is_sponsored)
    minor = classify(warnings)
    return {"critical": critical, "minor": minor, "issues": len(critical) + len(minor)}


def _norm_line(line: str) -> str:
    return formatting.visible(formatting.clean_line(unicodedata.normalize("NFC", line or ""))).strip()


def _lines(title: str, blocks: list[dict]) -> list[str]:
    """비교 대상 줄: 제목, 글·소제목·마무리 상자 줄, 추천 문구. 가게 정보 줄(📍 📞 ⏰ 등)과 하단 추천 글 고정 안내 줄은 뺍니다."""
    lines = [title] + formatting.text_lines(blocks) + _suggestions(blocks)
    return [
        ln for ln in lines
        if _norm_line(ln) and not formatting.fact_line(ln) and not formatting.is_own_link_intro_line(ln)
    ]


def edit_report(base_title: str, base_blocks: list[dict], title: str, blocks: list[dict], critical_edits: list[dict]) -> dict:
    """최신 Gemini 원고 대비 Claude가 바꾸거나 더한 줄. critical_edits에 없는 줄은 unexplained입니다(실제 저장 거부)."""
    base = {_norm_line(x) for x in _lines(base_title, base_blocks)}
    final = _lines(title, blocks)
    final_norm = {_norm_line(x) for x in final}
    changed = [x for x in final if _norm_line(x) not in base]
    explained = {_norm_line(e.get("line", "")) for e in critical_edits}
    return {
        "changed": len(changed),
        "removed": len(base - final_norm),
        "kept": len(base & final_norm),
        "unexplained": [x for x in changed if _norm_line(x) not in explained],
        "edits": critical_edits,
    }
