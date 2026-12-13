"""토큰 사용량 자동 계측 원장(Token Usage Ledger) 및 요약 유틸리티.

- MCP 도구 호출(텍스트·이미지 추정 토큰, 폴링 횟수), Gemini ACP 집필·토의, 코드 리뷰 실측/추정 토큰을
  ~/.naver-blog-writer/telemetry/token_ledger.jsonl에 원자적 JSONL로 누적합니다.
- 개인정보·프롬프트 원문·블로그 본문·쿠키는 절대 저장하지 않고, 메타데이터와 크기/토큰 수치만 기록합니다.
- 이 모듈은 common/ 계층 규칙을 지켜 config와 표준 라이브러리·Pillow만 사용합니다(core/mcp 미참조).
"""

from __future__ import annotations

import io
import json
import logging
import math
import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image as PILImage

from .. import config

log = logging.getLogger(__name__)

KST = timezone(timedelta(hours=9))
SESSION_ID = f"mcp_{datetime.now(KST).strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:4]}"

# 최적화 전(2026-12-13 실측) 기준선 — 최적화 전/후 절감률 비교용
BASELINE_SNAPSHOT: dict[str, Any] = {
    "measured_at": "2026-12-13",
    "fixed_instructions_chars": 15338,
    "fixed_tools_schema_chars": 54439,
    "fixed_total_chars": 69777,
    "default_view_max_side": 1024,
    "default_status_wait_seconds": 10,
}


def ledger_path() -> Path:
    return config.TELEMETRY_DIR / "token_ledger.jsonl"


def estimate_text_tokens(chars: int) -> int:
    """한국어·JSON 혼합 텍스트의 보수적 추정 토큰 수(약 2.2자/토큰)."""
    if chars <= 0:
        return 0
    return int(math.ceil(chars / 2.2))


def estimate_image_tokens_from_dims(width: int, height: int) -> int:
    """Anthropic 공식 Vision 토큰 근사식: max(85, round(W * H / 750))."""
    if width <= 0 or height <= 0:
        return 0
    return max(85, round((width * height) / 750))


def estimate_image_tokens_from_bytes(raw: bytes) -> int:
    """이미지 바이트에서 해상도를 읽어 추정 비전 토큰을 계산합니다(실패 시 바이트 근사)."""
    if not raw:
        return 0
    try:
        with PILImage.open(io.BytesIO(raw)) as im:
            w, h = im.size
        return estimate_image_tokens_from_dims(w, h)
    except Exception:
        return max(85, round(len(raw) / 120))


def _measure_payload(obj: Any) -> tuple[int, int, int]:
    """도구 요청/응답 객체에서 (텍스트 문자 수, 이미지 장수, 추정 이미지 토큰)을 계산합니다."""
    if obj is None:
        return 0, 0, 0
    if isinstance(obj, str):
        return len(obj), 0, 0
    if isinstance(obj, (int, float, bool)):
        return len(str(obj)), 0, 0
    if isinstance(obj, bytes):
        return len(obj), 0, 0
    # mcp.server.fastmcp.Image 호환 (덕 타이핑 — common/은 mcp를 import하지 않음)
    if hasattr(obj, "data") and isinstance(getattr(obj, "data", None), bytes) and hasattr(obj, "_mime_type"):
        raw = obj.data
        return 0, 1, estimate_image_tokens_from_bytes(raw)
    if isinstance(obj, dict):
        chars = 2
        imgs = 0
        img_toks = 0
        for k, v in obj.items():
            c1, i1, t1 = _measure_payload(k)
            c2, i2, t2 = _measure_payload(v)
            chars += c1 + c2 + 4
            imgs += i1 + i2
            img_toks += t1 + t2
        return chars, imgs, img_toks
    if isinstance(obj, (list, tuple, set)):
        chars = 2
        imgs = 0
        img_toks = 0
        for item in obj:
            c, i, t = _measure_payload(item)
            chars += c + 2
            imgs += i
            img_toks += t
        return chars, imgs, img_toks
    if hasattr(obj, "model_dump"):
        try:
            return _measure_payload(obj.model_dump())
        except Exception:
            pass
    return len(str(obj)), 0, 0


def record_event(
    *,
    category: str,
    name: str,
    model: str = "",
    req_chars: int = 0,
    resp_chars: int = 0,
    image_count: int = 0,
    image_est_tokens: int = 0,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    cache_read_tokens: int = 0,
    cache_creation_tokens: int = 0,
    cost_usd: float = 0.0,
    tokens_exact: bool = False,
    elapsed_ms: int = 0,
    session_id: str | None = None,
    meta: dict[str, Any] | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    """토큰 원장에 단일 이벤트를 기록합니다(I/O 오류 시 도구 실행을 방해하지 않음)."""
    now = time.time()
    in_tok = estimate_text_tokens(req_chars) if input_tokens is None else int(input_tokens)
    out_tok = estimate_text_tokens(resp_chars) if output_tokens is None else int(output_tokens)
    entry: dict[str, Any] = {
        "ts": round(now, 3),
        "iso": datetime.fromtimestamp(now, tz=KST).isoformat(timespec="seconds"),
        "category": category,
        "session_id": session_id or SESSION_ID,
        "name": name,
        "model": model,
        "req_chars": int(req_chars),
        "resp_chars": int(resp_chars),
        "image_count": int(image_count),
        "image_est_tokens": int(image_est_tokens),
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cache_read_tokens": int(cache_read_tokens),
        "cache_creation_tokens": int(cache_creation_tokens),
        "cost_usd": round(float(cost_usd), 6),
        "tokens_exact": bool(tokens_exact),
        "elapsed_ms": int(elapsed_ms),
    }
    if meta:
        entry["meta"] = meta

    target = path or ledger_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except OSError as exc:
        log.debug("토큰 원장 기록 생략(%s): %s", target, exc)
    return entry


def record_mcp_tool_call(
    tool_name: str,
    kwargs: dict[str, Any],
    result: Any,
    *,
    elapsed_ms: int,
    error: str | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    """MCP 도구 호출 1건의 요청·응답 크기, 이미지 비전 토큰, 폴링 대기 여부를 자동 기록합니다."""
    req_chars, _, _ = _measure_payload(kwargs)
    resp_chars, img_cnt, img_toks = _measure_payload(result)
    is_polling_running = False
    if isinstance(result, dict) and result.get("status") == "running":
        is_polling_running = True
    elif isinstance(result, list) and result and isinstance(result[0], str) and '"status": "running"' in result[0]:
        is_polling_running = True
    meta: dict[str, Any] = {}
    if is_polling_running:
        meta["polling_running"] = True
    if error:
        meta["error"] = error[:80]
    return record_event(
        category="mcp_tool",
        name=tool_name,
        model="claude-desktop",
        req_chars=req_chars,
        resp_chars=resp_chars,
        image_count=img_cnt,
        image_est_tokens=img_toks,
        tokens_exact=False,
        elapsed_ms=elapsed_ms,
        meta=meta or None,
        path=path,
    )


def summarize_ledger(
    *,
    hours: float = 24.0,
    path: Path | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """최근 N시간 토큰 원장을 집계해 도구별 점유율·이미지 토큰·폴링 횟수·리뷰 실측 비용을 반환합니다."""
    target = path or ledger_path()
    now = time.time() if now_ts is None else now_ts
    cutoff = now - hours * 3600.0
    events: list[dict[str, Any]] = []
    if target.is_file():
        try:
            for raw in target.read_text(encoding="utf-8").splitlines():
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    ev = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if float(ev.get("ts", 0)) >= cutoff:
                    events.append(ev)
        except OSError:
            pass

    by_category: dict[str, dict[str, Any]] = {}
    tool_tokens: Counter[str] = Counter()
    tool_calls: Counter[str] = Counter()
    total_img_tokens = 0
    total_images = 0
    polling_running_hits = 0
    total_cost_usd = 0.0

    for ev in events:
        cat = str(ev.get("category") or "other")
        bucket = by_category.setdefault(
            cat,
            {"calls": 0, "input_tokens": 0, "output_tokens": 0, "image_tokens": 0, "cache_read_tokens": 0, "cost_usd": 0.0},
        )
        in_t = int(ev.get("input_tokens") or 0)
        out_t = int(ev.get("output_tokens") or 0)
        img_t = int(ev.get("image_est_tokens") or 0)
        cr_t = int(ev.get("cache_read_tokens") or 0)
        cost = float(ev.get("cost_usd") or 0.0)
        bucket["calls"] += 1
        bucket["input_tokens"] += in_t
        bucket["output_tokens"] += out_t
        bucket["image_tokens"] += img_t
        bucket["cache_read_tokens"] += cr_t
        bucket["cost_usd"] = round(bucket["cost_usd"] + cost, 6)

        total_img_tokens += img_t
        total_images += int(ev.get("image_count") or 0)
        total_cost_usd += cost
        if (ev.get("meta") or {}).get("polling_running"):
            polling_running_hits += 1
        if cat == "mcp_tool":
            tname = str(ev.get("name") or "unknown")
            tool_tokens[tname] += in_t + out_t + img_t
            tool_calls[tname] += 1

    top_tools = [
        {"tool": name, "calls": tool_calls[name], "est_tokens": toks}
        for name, toks in tool_tokens.most_common(5)
    ]
    return {
        "ledger_path": str(target),
        "window_hours": hours,
        "total_events": len(events),
        "by_category": by_category,
        "top_mcp_tools": top_tools,
        "total_images": total_images,
        "total_image_est_tokens": total_img_tokens,
        "polling_running_hits": polling_running_hits,
        "recorded_cost_usd": round(total_cost_usd, 6),
        "baseline_snapshot": BASELINE_SNAPSHOT,
    }


def format_summary_line(summary: dict[str, Any]) -> str:
    """check_setup 표시용 1줄 요약 문자열을 만듭니다."""
    total = summary.get("total_events", 0)
    if total == 0:
        return f"원장 준비됨 ({summary['ledger_path']}, 최근 {int(summary['window_hours'])}시간 기록 없음)"
    by_cat = summary.get("by_category") or {}
    mcp = by_cat.get("mcp_tool") or {}
    pr = by_cat.get("peer_review") or {}
    mcp_tok = int(mcp.get("input_tokens", 0)) + int(mcp.get("output_tokens", 0)) + int(mcp.get("image_tokens", 0))
    parts = [f"최근 {int(summary['window_hours'])}h {total}건"]
    if mcp.get("calls"):
        parts.append(
            f"MCP {mcp['calls']}회(~{mcp_tok:,}tok, 이미지 {summary['total_images']}장 ~{summary['total_image_est_tokens']:,}tok, 폴링대기 {summary['polling_running_hits']}회)"
        )
    if pr.get("calls"):
        pr_tok = int(pr.get("input_tokens", 0)) + int(pr.get("output_tokens", 0))
        cost_part = f", ${pr['cost_usd']:.4f}" if pr.get("cost_usd") else ""
        parts.append(f"리뷰 {pr['calls']}회({pr_tok:,}tok{cost_part})")
    top = summary.get("top_mcp_tools") or []
    if top:
        top_str = ", ".join(f"{t['tool']}({t['est_tokens']:,})" for t in top[:3])
        parts.append(f"상위: {top_str}")
    return " · ".join(parts)
