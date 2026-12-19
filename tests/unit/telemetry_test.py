"""L1 단위 테스트: 토큰 사용량 자동 계측 원장(telemetry) 및 5대 토큰 최적화 설정 검증."""

from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from PIL import Image as PILImage

tmp = Path(tempfile.mkdtemp(prefix="nbw_telemetry_test_"))
os.environ["NBW_NO_DOTENV"] = "1"
os.environ.update(
    NBW_HOME=str(tmp / "home"),
    YOUTUBE_GUIDE_DIR=str(tmp / "home"),
    MEDIA_ROOTS=str(tmp / "media"),
    NAVER_BLOG_ID="testblog",
)
(tmp / "media").mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _make_jpeg(w: int, h: int) -> bytes:
    buf = io.BytesIO()
    PILImage.new("RGB", (w, h), (120, 160, 200)).save(buf, format="JPEG")
    return buf.getvalue()


async def main() -> int:
    from mcp.server.fastmcp import Image as FastMCPImage

    from naver_blog_writer import config, server
    from naver_blog_writer.common import telemetry
    from naver_blog_writer.tools.blog import draft_status, get_style_guide, search_keywords_status, view_images
    from naver_blog_writer.tools.writing import discussion_status, gemini_draft_status
    from naver_blog_writer.tools.youtube import youtube_sync_status

    # 1. 텍스트·비전 토큰 추정식 검증 (512px vs 1024px 4배 절감)
    tok_1024 = telemetry.estimate_image_tokens_from_bytes(_make_jpeg(1024, 768))
    tok_512 = telemetry.estimate_image_tokens_from_bytes(_make_jpeg(512, 384))
    check(
        "이미지 비전 토큰 추정(512px가 1024px 대비 ~75% 절감)",
        tok_1024 >= 950 and tok_512 <= 300 and tok_512 * 3 < tok_1024,
        f"1024px={tok_1024}, 512px={tok_512}",
    )
    check(
        "한국어 텍스트 토큰 보수적 추정(2.2자/토큰)",
        telemetry.estimate_text_tokens(0) == 0 and telemetry.estimate_text_tokens(220) == 100,
    )

    # 2. MCP 도구 호출 자동 기록(이미지 + 폴링 대기 감지 + 개인정보/본문 미저장)
    ledger = tmp / "home" / "telemetry" / "token_ledger.jsonl"
    fake_img = FastMCPImage(data=_make_jpeg(512, 384), format="jpeg")
    ev1 = telemetry.record_mcp_tool_call(
        "view_images",
        {"paths": ["/secret/path/photo.jpg"], "guide_ref": "g1"},
        ["[1] photo (V1)", fake_img],
        elapsed_ms=120,
        path=ledger,
    )
    ev2 = telemetry.record_mcp_tool_call(
        "search_keywords_status",
        {"search_id": "s1", "wait_seconds": 45},
        {"status": "running", "done": 3, "total": 10},
        elapsed_ms=45000,
        path=ledger,
    )
    ev3 = telemetry.record_event(
        category="peer_review",
        name="peer_review.diff.r1",
        model="gemini-4-neon-high",
        req_chars=22000,
        resp_chars=1100,
        input_tokens=10000,
        output_tokens=500,
        cost_usd=0.0,
        tokens_exact=False,
        elapsed_ms=8000,
        path=ledger,
    )
    raw_ledger = ledger.read_text(encoding="utf-8")
    check(
        "토큰 원장 JSONL 기록(이미지 토큰·폴링 감지·경로/본문 원문 미저장)",
        ev1["image_count"] == 1
        and ev1["image_est_tokens"] == tok_512
        and (ev2.get("meta") or {}).get("polling_running") is True
        and ev3["category"] == "peer_review"
        and "/secret/path/photo.jpg" not in raw_ledger,
        f"img_tok={ev1['image_est_tokens']}, lines={len(raw_ledger.splitlines())}",
    )

    # 3. 24시간 집계 및 check_setup 요약 문자열 검증
    summary = telemetry.summarize_ledger(hours=24.0, path=ledger, now_ts=time.time() + 1)
    line = telemetry.format_summary_line(summary)
    check(
        "원장 24시간 요약 집계(카테고리·상위 도구·폴링·이미지)",
        summary["total_events"] == 3
        and summary["total_images"] == 1
        and summary["polling_running_hits"] == 1
        and summary["top_mcp_tools"][0]["tool"] == "view_images"
        and "MCP 2회" in line
        and "리뷰 1회" in line,
        line[:120],
    )

    # 4. 5대 토큰 최적화 설정 검증
    import inspect

    check(
        "view_images 기본 max_side=512 (2단계 점진적 비전 해상도)",
        inspect.signature(view_images.view_images).parameters["max_side"].default == 512,
    )
    wait_defaults = {
        "search_keywords_status": inspect.signature(search_keywords_status.search_keywords_status).parameters["wait_seconds"].default,
        "gemini_draft_status": inspect.signature(gemini_draft_status.gemini_draft_status).parameters["wait_seconds"].default,
        "discussion_status": inspect.signature(discussion_status.discussion_status).parameters["wait_seconds"].default,
        "youtube_sync_status": inspect.signature(youtube_sync_status.youtube_sync_status).parameters["wait_seconds"].default,
    }
    draft_default = inspect.signature(draft_status.draft_status).parameters["wait_seconds"].default
    check(
        "비동기 상태 조회 5종 롱폴링 기본값(4종=45초, draft_status=job_id 시 45초·생략 시 0초)",
        all(v == 45 for v in wait_defaults.values()) and draft_default is None,
        f"{wait_defaults}, draft_status={draft_default}",
    )

    # 5. 고정 MCP 오버헤드 Baseline(69,777자) 대비 유의미 절감 & MCP_TOOL_PROFILE(full/blog/youtube) 분리 검증
    full_app = server.build_server()
    full_tools = await full_app.list_tools()
    full_prompts = await full_app.list_prompts()
    with patch.object(config, "MCP_TOOL_PROFILE", "blog"):
        blog_app = server.build_server()
        blog_tools = await blog_app.list_tools()
        blog_prompts = await blog_app.list_prompts()
    with patch.object(config, "MCP_TOOL_PROFILE", "youtube"):
        yt_app = server.build_server()
        yt_tools = await yt_app.list_tools()
        yt_prompts = await yt_app.list_prompts()
    yt_tool_names = {t.name for t in yt_tools}
    expected_yt_tools = {
        "manage_youtube_channels",
        "fetch_youtube_updates",
        "youtube_sync_status",
        "discuss_youtube_strategy",
        "discussion_status",
        "save_youtube_guide_updates",
    }
    check(
        "MCP_TOOL_PROFILE 분리: full(39/4)·blog(34/3)·youtube(6/1, 경량 지침)",
        len(full_tools) == 39
        and len(full_prompts) == 4
        and len(blog_tools) == 34
        and {p.name for p in blog_prompts} == {"write", "research", "insta"}
        and yt_tool_names == expected_yt_tools
        and {p.name for p in yt_prompts} == {"sync_youtube"}
        and yt_app.name == "naver-blog-youtube"
        and len(server.YOUTUBE_INSTRUCTIONS) < 1000,
        f"full={len(full_tools)}/{len(full_prompts)}, blog={len(blog_tools)}/{len(blog_prompts)}, youtube={len(yt_tools)}/{len(yt_prompts)} ({len(server.YOUTUBE_INSTRUCTIONS)}자)",
    )
    check(
        "server.INSTRUCTIONS 최적화 전(15,338자) 대비 경량화",
        len(server.INSTRUCTIONS) < 10000,
        f"INSTRUCTIONS={len(server.INSTRUCTIONS):,}자 (기준선 15,338자)",
    )

    # 6. DRAFT_WRITER=gemini 역할별 컨텍스트 격리 (Claude엔 경량 요약, full=True엔 전체 반환)
    with patch.object(config, "DRAFT_WRITER", "gemini"):
        digest_res = await get_style_guide.get_style_guide(topic="맛집", refresh=False)
        full_res = await get_style_guide.get_style_guide(topic="맛집", refresh=False, full=True)
    check(
        "DRAFT_WRITER=gemini 시 get_style_guide 경량 요약 반환(full=True 시 전체 반환)",
        digest_res["guide_mode"] == "coordinator_digest"
        and full_res["guide_mode"] == "full"
        and len(digest_res["guide"]) < len(full_res["guide"]) * 0.6,
        f"digest={len(digest_res['guide']):,}자 vs full={len(full_res['guide']):,}자",
    )

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
