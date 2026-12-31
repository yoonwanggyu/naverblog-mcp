"""V-모델 4계층 무결성 테스트 통합 실행기 (ruff + L1 단위 → L2 통합 → L3 시스템).

사용 예시:
    BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py
    BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer system
    BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --live
    BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
KST = timezone(timedelta(hours=9))


@dataclass(frozen=True)
class SuiteItem:
    layer: str
    name: str
    rel_path: str
    needs_chrome: bool = False
    extra_args: tuple[str, ...] = ()
    live_only: bool = False
    purpose: str = ""


SUITES: tuple[SuiteItem, ...] = (
    # L1: 단위 테스트
    SuiteItem("unit", "formatting_test", "tests/unit/formatting_test.py", purpose="본문 정리·제목·협찬·배너 위치·AI 티·draft_review"),
    SuiteItem("unit", "archive_test", "tests/unit/archive_test.py", purpose="겹침 경고·치명 분류·수정 범위"),
    SuiteItem("unit", "folders_test", "tests/unit/folders_test.py", purpose="폴더 찾기·EXIF 촬영시각 정렬·카메라 컷"),
    SuiteItem("unit", "peer_review_test", "tests/unit/peer_review_test.py", purpose="리뷰 요청·reviewer hook·커밋 전 기록·Gemini 의견"),
    SuiteItem("unit", "thumbnail_test", "tests/unit/thumbnail_test.py", purpose="선호 17종+역동 6종+조합 12종·반반 6안·아키타입·이모지·NFD·GPS 제거·SSRF+NAT64 차단"),
    SuiteItem("unit", "search_keywords_test", "tests/unit/search_keywords_test.py", purpose="네이버 키워드 10~15개 검증·24h 캐시·25KiB 압축·차단 감지·표절 한정"),
    SuiteItem("unit", "instagram_test", "tests/unit/instagram_test.py", purpose="인스타 디자인 5종 로테이션·해시태그 정확히 5개·캡션 린트·슬라이드 제한·_insta_ready 교체 저장"),
    SuiteItem("unit", "telemetry_test", "tests/unit/telemetry_test.py", purpose="토큰 원장 JSONL 계측·512px 비전·45초 롱폴링·컨텍스트 격리·프로필 분리"),
    # L2: 통합 테스트
    SuiteItem("integration", "youtube_guide_test", "tests/integration/youtube_guide_test.py", purpose="유튜브 수집·Map-Reduce·style/ 격리"),
    SuiteItem("integration", "gemini_writer_test", "tests/integration/gemini_writer_test.py", purpose="마케팅/유튜브 토의·1·2차 집필·40개 도구 순서"),
    SuiteItem("integration", "thumbnail_flow_test", "tests/integration/thumbnail_flow_test.py", purpose="반반 6안·복수 Canva 브리프·단일 터널 다중 개별 에셋·좀비/도달성 가드·write_post 연동"),
    SuiteItem("integration", "thumbnail_refs_test", "tests/integration/thumbnail_refs_test.py", needs_chrome=True, purpose="네이버 SERP 썸네일 10개 수집·5×2 시트·NFD '썸네일 예시' 순번 저장·CAPTCHA/SSRF 차단"),
    SuiteItem("integration", "instagram_render_test", "tests/integration/instagram_render_test.py", needs_chrome=True, purpose="인스타 후보 3안 시트·캐러셀 렌더·EXIF 제거·_insta_ready_이전 보관·외부 요청 차단"),
    SuiteItem("integration", "place_blog_test", "tests/integration/place_blog_test.py", needs_chrome=True, purpose="장소·내 글·리뷰·구역 표현·협찬·경향 분석"),
    SuiteItem("integration", "search_keywords_flow_test", "tests/integration/search_keywords_flow_test.py", needs_chrome=True, purpose="네이버 키워드 10개+ 비동기 검색·100% 캐시 빠른 경로·CAPTCHA 중단·guide_ref 만료 내성"),
    SuiteItem("integration", "sponsor_banner_test", "tests/integration/sponsor_banner_test.py", needs_chrome=True, purpose="협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화"),
    SuiteItem("integration", "mock_editor_test", "tests/integration/mock_editor_test.py", needs_chrome=True, purpose="가짜 에디터·발행 이중 차단·협찬/배너 가드"),
    SuiteItem("integration", "draft_job_test", "tests/integration/draft_job_test.py", needs_chrome=True, purpose="stdio MCP 비동기 임시저장·재시작 복구"),
    # L3: 시스템·무결성 테스트
    SuiteItem("system", "mcp_contract_test", "tests/system/mcp_contract_test.py", purpose="MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증"),
    SuiteItem("system", "fixture_replay_test", "tests/system/fixture_replay_test.py", needs_chrome=True, purpose="실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증"),
    SuiteItem("system", "live_readonly_smoke", "tests/system/live_readonly_smoke.py", needs_chrome=True, extra_args=("--live",), live_only=True, purpose="실환경 읽기 전용 사이트 도달성·가드 오탐 점검"),
)


def _find_ruff() -> list[str] | None:
    if shutil.which("ruff"):
        return ["ruff"]
    cache_root = Path.home() / ".cache" / "uv" / "archive-v0"
    if cache_root.is_dir():
        for cand in cache_root.glob("*/bin/ruff"):
            if cand.is_file():
                return [str(cand)]
    if shutil.which("uvx"):
        return ["uvx", "ruff"]
    return None


def _git_short_head() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _tail_summary(stdout: str, stderr: str) -> str:
    lines = [ln.strip() for ln in (stdout + "\n" + stderr).splitlines() if ln.strip()]
    for ln in reversed(lines):
        if "통과" in ln or "All checks passed" in ln:
            clean = ln.split("{", 1)[0].strip().removeprefix("PASS").strip()
            return (clean or ln)[:60]
    pass_cnt = sum(1 for ln in lines if ln.startswith("PASS "))
    if pass_cnt:
        return f"{pass_cnt}개 항목 통과"
    return lines[-1][:60] if lines else "-"


def _run_cmd(cmd: list[str], env: dict[str, str]) -> tuple[bool, float, str]:
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    dt = time.monotonic() - t0
    ok = proc.returncode == 0
    note = _tail_summary(proc.stdout, proc.stderr)
    if not ok:
        fails = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if "FAIL" in ln or "Error" in ln]
        if fails:
            note = " | ".join(fails[:2])[:140]
    return ok, dt, note


def _render_auto_table(rows: list[tuple[str, str, str, str, str]]) -> str:
    lines = [
        "| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |",
        "|---|---|---|---|---|",
    ]
    for layer, name, purpose, status, detail in rows:
        lines.append(f"| {layer} | `{name}` | {purpose} | **{status}** | {detail} |")
    return "\n".join(lines)


def _count_unchecked_l4(report_path: Path) -> int:
    """latest_report.md의 L4 체크리스트 섹션에 남은 미완료(`[ ]`) 항목 개수를 셉니다."""
    if not report_path.is_file():
        return 0
    in_l4 = False
    count = 0
    for line in report_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("## ") and "L4" in s:
            in_l4 = True
            continue
        if in_l4 and s.startswith("## "):
            break
        if in_l4 and s.startswith("- [ ] "):
            count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="V-모델 무결성 테스트 통합 실행기")
    parser.add_argument("--layer", choices=("all", "unit", "integration", "system"), default="all")
    parser.add_argument("--live", action="store_true", help="실환경 읽기 전용 스모크(--live) 포함 실행")
    parser.add_argument("--skip-ruff", action="store_true", help="ruff 린트 생략")
    parser.add_argument("--write-report", action="store_true", help="tests/reports/latest_report.md 자동 결과 표 갱신")
    args = parser.parse_args()

    env = dict(os.environ)
    env.setdefault("BROWSER_CHANNEL", "chrome")

    rows: list[tuple[str, str, str, str, str]] = []
    any_failed = False

    if not args.skip_ruff:
        ruff_cmd = _find_ruff()
        if ruff_cmd:
            ok, dt, note = _run_cmd([*ruff_cmd, "check", "src", "tests", ".claude"], env)
            rows.append(("정적·린트", "ruff", "문법·미사용 코드·스타일 린트", "PASS" if ok else "FAIL", f"{dt:.1f}s · {note}"))
            print(f"[{'PASS' if ok else 'FAIL'}] ruff ({dt:.1f}s) — {note}")
            if not ok:
                any_failed = True
        else:
            rows.append(("정적·린트", "ruff", "문법·미사용 코드·스타일 린트", "SKIP", "ruff 실행 파일 없음"))

    layer_label = {"unit": "L1·단위", "integration": "L2·통합", "system": "L3·시스템"}
    for item in SUITES:
        if args.layer != "all" and item.layer != args.layer:
            continue
        if item.live_only and not args.live:
            rows.append((layer_label[item.layer], item.name, item.purpose, "SKIP", "--live 미지정(선택 실행)"))
            print(f"[SKIP] {item.layer}/{item.name} (--live 미지정)")
            continue
        cmd = [sys.executable, str(REPO_ROOT / item.rel_path), *item.extra_args]
        ok, dt, note = _run_cmd(cmd, env)
        status = "PASS" if ok else "FAIL"
        rows.append((layer_label[item.layer], item.name, item.purpose, status, f"{dt:.1f}s · {note}"))
        print(f"[{status}] {item.layer}/{item.name} ({dt:.1f}s) — {note}")
        if not ok:
            any_failed = True

    if args.write_report:
        now_str = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
        commit = _git_short_head()
        report_path = REPO_ROOT / "tests" / "reports" / "latest_report.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        auto_block = (
            f"<!-- AUTO_RESULTS_START -->\n"
            f"- **실행 일시**: {now_str} | **기준 커밋**: `{commit}` | **전체 판정**: **{'FAIL (수정 필요)' if any_failed else 'PASS (L1~L3 통과)'}**\n\n"
            f"{_render_auto_table(rows)}\n"
            f"<!-- AUTO_RESULTS_END -->"
        )
        if report_path.is_file():
            old = report_path.read_text(encoding="utf-8")
            start_tag, end_tag = "<!-- AUTO_RESULTS_START -->", "<!-- AUTO_RESULTS_END -->"
            if start_tag in old and end_tag in old:
                before = old.split(start_tag, 1)[0]
                after = old.split(end_tag, 1)[1]
                report_path.write_text(before + auto_block + after, encoding="utf-8")
            else:
                report_path.write_text(auto_block + "\n\n" + old, encoding="utf-8")
        else:
            report_path.write_text(f"# 무결성 검증 리포트 (최신)\n\n{auto_block}\n", encoding="utf-8")

    passed = sum(1 for r in rows if r[3] == "PASS")
    failed = sum(1 for r in rows if r[3] == "FAIL")
    skipped = sum(1 for r in rows if r[3] == "SKIP")
    print(f"\n=== 무결성 테스트 요약: PASS {passed} / FAIL {failed} / SKIP {skipped} ===")
    unchecked_l4 = _count_unchecked_l4(REPO_ROOT / "tests" / "reports" / "latest_report.md")
    if unchecked_l4:
        print(
            f"[L4 Soft-Gate 알림] 직전 작업의 L4 사람 확인 항목 {unchecked_l4}건이 아직 미완료([ ])입니다 "
            "→ tests/reports/latest_report.md 확인 필요"
        )
    return 1 if any_failed else 0


if __name__ == "__main__":
    sys.exit(main())
