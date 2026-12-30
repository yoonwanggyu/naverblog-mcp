"""가짜 agy/claude 프로세스로 .claude/skills/peer-review/scripts/peer_review.py의 양방향 리뷰·동적 라운드·오류 Fallback을 검증합니다. 외부 연결 없음."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "peer-review"
SCRIPT = SKILL_DIR / "scripts" / "peer_review.py"


def fake_agy() -> None:
    scenario_file = Path(sys.argv[2])
    args = sys.argv[3:]
    assert args[0] == "acp"
    assert "--sandbox" in args
    assert "--disable-telemetry" in args
    assert "--include-default-customizations=false" in args
    assert "--dangerously-skip-permissions" not in args
    assert "MEDIA_ROOTS" not in os.environ
    assert not list(Path.cwd().iterdir()), "리뷰어 작업 폴더는 비어 있어야 합니다"

    cli_dir = args[args.index("--cli_dir_name") + 1]
    settings = Path.home() / ".gemini" / "antigravity-cli" / cli_dir / "settings.json"
    deny = json.loads(settings.read_text(encoding="utf-8"))["permissions"]["deny"]
    assert "write_file(*)" in deny and "command(*)" in deny and "mcp(*)" in deny

    scenario = scenario_file.read_text(encoding="utf-8").strip()

    def request(method: str) -> dict:
        msg = json.loads(sys.stdin.readline())
        assert msg["method"] == method, f"expected {method}, got {msg}"
        return msg

    def send(data: dict) -> None:
        print(json.dumps({"jsonrpc": "2.0", **data}, ensure_ascii=False), flush=True)

    init = request("initialize")
    send({"id": init["id"], "result": {"protocolVersion": 1, "agentCapabilities": {}}})
    new = request("session/new")
    assert not new["params"]["mcpServers"]
    models = [] if scenario == "no_model" else [{"modelId": "gemini-test"}, {"modelId": "gemini-4-neon-high"}]
    send({"id": new["id"], "result": {"sessionId": "s1", "models": {"availableModels": models}}})
    if scenario == "no_model":
        assert not sys.stdin.readline()
        return

    set_m = request("session/set_model")
    assert set_m["params"]["sessionId"] == "s1" and set_m["params"]["modelId"] in ("gemini-test", "gemini-4-neon-high")
    send({"id": set_m["id"], "result": {}})

    req = request("session/prompt")
    prompt = req["params"]["prompt"][0]["text"]
    assert "20년차 시니어" in prompt
    if scenario == "approve_plan_r1":
        # 경로가 틀리면 _read_doc이 빈 문자열을 반환하므로 가이드 본문이 실제로 들어왔는지 확인합니다.
        guide = (SKILL_DIR / "reviewer_guide.md").read_text(encoding="utf-8")
        assert guide in prompt and "=== CLAUDE.md ===" in prompt

    if scenario == "permission":
        send({"id": 99, "method": "session/request_permission", "params": {"sessionId": "s1"}})
        reply = json.loads(sys.stdin.readline())
        assert reply["result"]["outcome"]["outcome"] == "cancelled"
        return

    if scenario == "tool_call":
        send({
            "method": "session/update",
            "params": {"sessionId": "s1", "update": {"sessionUpdate": "tool_call", "name": "read_file"}},
        })
        return

    if scenario == "approve_plan_r1":
        payload = {
            "phase": "plan",
            "round": 1,
            "verdict": "APPROVE",
            "summary": "범위가 적절하고 단순합니다.",
            "blocking": [],
            "simplifications": [],
            "nits": ["에러 문구를 조금 더 구체적으로 작성하면 좋습니다."],
            "follow_up_needed": False,
        }
    elif scenario == "inconsistent_approve":
        payload = {
            "phase": "diff",
            "round": 1,
            "verdict": "APPROVE",
            "summary": "대체로 괜찮지만 1건 수정이 필요합니다.",
            "blocking": [{
                "file": "scripts/peer_review.py:10",
                "category": "bug",
                "issue": "타임아웃이 0일 때 예외 처리 누락",
                "suggestion": "양수 검증을 추가하세요.",
            }],
            "simplifications": [],
            "nits": [],
            "follow_up_needed": False,
        }
    else:
        raise AssertionError(f"unknown scenario: {scenario}")

    text = "검토 결과입니다.\n```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"
    send({
        "method": "session/update",
        "params": {
            "sessionId": "s1",
            "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}},
        },
    })
    send({"id": req["id"], "result": {"stopReason": "end_turn"}})


def fake_claude() -> None:
    scenario_file = Path(sys.argv[2])
    args = sys.argv[3:]
    assert "-p" in args
    assert "--safe-mode" in args
    assert "--no-session-persistence" in args
    assert args[args.index("--output-format") + 1] == "json"
    assert args[args.index("--tools") + 1] == ""
    assert args[args.index("--permission-prompts") + 1] == "none"
    assert args[args.index("--model") + 1] == os.environ.get("EXPECT_CLAUDE_MODEL", "claude-opus-5-5")
    assert args[args.index("--effort") + 1] == "medium"
    assert "MEDIA_ROOTS" not in os.environ
    assert not list(Path.cwd().iterdir()), "리뷰어 작업 폴더는 비어 있어야 합니다"

    prompt = sys.stdin.read()
    assert prompt.strip(), "프롬프트는 stdin으로 전달되어야 합니다"

    scenario = scenario_file.read_text(encoding="utf-8").strip()
    if scenario == "cli_error":
        print("auth expired", file=sys.stderr)
        raise SystemExit(1)

    if scenario == "envelope_error":
        print(json.dumps({"type": "result", "is_error": True, "result": "rate limit exceeded"}))
        return

    if scenario == "approve_plan_r1":
        inner = {
            "phase": "plan",
            "round": 1,
            "verdict": "APPROVE",
            "summary": "설계가 단순하고 안전합니다.",
            "blocking": [],
            "simplifications": [],
            "nits": [],
            "follow_up_needed": False,
        }
    elif scenario == "revise_diff_r1":
        assert "alpha_change_sentinel" in prompt
        inner = {
            "phase": "diff",
            "round": 1,
            "verdict": "REVISE",
            "summary": "중복 분기와 경계값 버그가 있습니다.",
            "blocking": [{
                "file": "app.py:42",
                "category": "bug",
                "issue": "빈 입력에서 IndexError 가능",
                "suggestion": "빈 목록 가드를 추가하세요.",
            }],
            "simplifications": ["중복 helper를 하나로 합치세요."],
            "nits": [],
            "follow_up_needed": True,
        }
    elif scenario == "approve_diff_r2":
        assert "이전 Round 1 리뷰 결과" in prompt
        inner = {
            "phase": "diff",
            "round": 2,
            "verdict": "APPROVE",
            "summary": "Round 1 지적이 깔끔하게 반영되었습니다.",
            "blocking": [],
            "simplifications": [],
            "nits": [],
            "follow_up_needed": False,
        }
    elif scenario == "revise_diff_r2":
        inner = {
            "phase": "diff",
            "round": 2,
            "verdict": "REVISE",
            "summary": "아직 설계 트레이드오프 이견이 남아 있습니다.",
            "blocking": [{
                "file": "app.py:12",
                "category": "scope",
                "issue": "불필요한 캐시 레이어",
                "suggestion": "단순 호출로 축소하세요.",
            }],
            "simplifications": [],
            "nits": [],
            "follow_up_needed": False,
        }
    else:
        raise AssertionError(f"unknown scenario: {scenario}")

    envelope = {
        "type": "result",
        "is_error": False,
        "result": json.dumps(inner, ensure_ascii=False),
        "modelUsage": {"claude-sonnet-test": {"inputTokens": 100}},
    }
    print(json.dumps(envelope, ensure_ascii=False))


def _make_wrapper(tmp: Path, name: str, mode_flag: str, scenario_file: Path) -> Path:
    if os.name == "nt":
        wrapper = tmp / f"{name}.cmd"
        wrapper.write_text(
            f'@echo off\r\n"{sys.executable}" "{Path(__file__).resolve()}" {mode_flag} "{scenario_file}" %*\r\n',
            encoding="utf-8",
        )
        return wrapper
    wrapper = tmp / name
    wrapper.write_text(
        f"#!/bin/sh\nexec {sys.executable} {Path(__file__).resolve()} {mode_flag} {scenario_file} \"$@\"\n",
        encoding="utf-8",
    )
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    return wrapper


def _run_cli(args: list[str], env: dict[str, str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
        timeout=30,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_tests() -> None:
    with tempfile.TemporaryDirectory(prefix="nbw_pr_test_") as td:
        tmp = Path(td)
        fake_home = tmp / "home"
        fake_home.mkdir()
        scenario_file = tmp / "scenario.txt"
        agy_bin = _make_wrapper(tmp, "fake_agy", "--fake-agy", scenario_file)
        claude_bin = _make_wrapper(tmp, "fake_claude", "--fake-claude", scenario_file)

        # 임시 git repo 생성 (auto-diff 및 untracked 파일 수집 테스트용)
        git_repo = tmp / "repo"
        git_repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=git_repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=git_repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=git_repo, check=True)
        (git_repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "app.py"], cwd=git_repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=git_repo, check=True)
        (git_repo / "app.py").write_text("x = 'alpha_change_sentinel'\n", encoding="utf-8")
        (git_repo / "new_helper.py").write_text("def hi(): return 1\n", encoding="utf-8")
        (git_repo / "한글메모.md").write_text("한글_경로_본문\n", encoding="utf-8")
        (git_repo / "aaa_notes.md").write_text("# doc\n", encoding="utf-8")
        guide_copy = git_repo / SKILL_DIR.relative_to(REPO_ROOT) / "reviewer_guide.md"
        guide_copy.parent.mkdir(parents=True)
        guide_copy.write_text("EMBEDDED_DOC_BODY\n", encoding="utf-8")
        (git_repo / ".env").write_text("SECRET=do_not_leak\n", encoding="utf-8")

        base_env = {
            **os.environ,
            "HOME": str(fake_home),
            "NBW_HOME": str(tmp / "nbw_home"),
            "NBW_NO_DOTENV": "1",
            "MEDIA_ROOTS": "/should/not/leak",
            "AGY_PATH": str(agy_bin),
            "AGY_MODEL": "gemini-test",
            "CLAUDE_PATH": str(claude_bin),
        }
        # Claude CLI 백엔드 단위 테스트용(코드 기본값은 PIN_GEMINI_REVIEWER=True)
        claude_enabled_env = {**base_env, "PEER_REVIEW_CLAUDE_QUOTA_EXHAUSTED": "false"}

        def set_scenario(name: str) -> None:
            scenario_file.write_text(name, encoding="utf-8")

        # 0. 코드 기본값(PIN_GEMINI_REVIEWER=True): 상태 파일·환경변수 없이 --reviewer auto/claude 모두
        #    독립 세션 gemini-4-neon-high로 고정 실행
        code, out, err = _run_cli(["--show-mode"], base_env)
        assert code == 0, f"{out} {err}"
        default_mode = json.loads(out)
        assert default_mode["claude_quota_exhausted"] is True and default_mode["fallback_model"] == "gemini-4-neon-high"
        set_scenario("approve_plan_r1")
        for req_rev in ("auto", "claude"):
            code, out, err = _run_cli(
                ["--reviewer", req_rev, "--mode", "plan", "--round", "1", "--context", "코드 기본값 확인"],
                base_env,
            )
            assert code == 0, f"expected 0 for {req_rev}, got {code}: {out} {err}"
            res = json.loads(out)
            assert res["reviewer"] == "gemini" and res["model"] == "gemini-4-neon-high", res
            assert res.get("routed_reason") == "claude_quota_exhausted_pinned_neon_high", res
        # 잘못된 CLAUDE_EFFORT는 Claude CLI를 부르지 않고 실패로 보고
        code, out, err = _run_cli(
            ["--reviewer", "claude", "--mode", "plan", "--round", "1", "--context", "effort 검증"],
            {**claude_enabled_env, "CLAUDE_EFFORT": "turbo"},
        )
        assert code != 0 and "CLAUDE_EFFORT" in out, f"{code} {out} {err}"

        # 1. Gemini Plan Round 1 APPROVE -> next_action == "done"
        set_scenario("approve_plan_r1")
        save_r1 = tmp / "plan_r1.json"
        code, out, err = _run_cli(
            [
                "--reviewer", "gemini",
                "--mode", "plan",
                "--round", "1",
                "--request", "피어 리뷰 구현",
                "--context", "단순 CLI 스크립트와 테스트만 추가합니다.",
                "--save", str(save_r1),
            ],
            base_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["status"] == "ok" and res["next_action"] == "done"
        assert res["review"]["verdict"] == "APPROVE"
        assert json.loads(save_r1.read_text(encoding="utf-8")) == res

        # 2. Claude Diff Round 1 REVISE (auto-diff + .env 미노출 확인) -> next_action == "round_2"
        set_scenario("revise_diff_r1")
        diff_r1 = tmp / "diff_r1.json"
        code, out, err = _run_cli(
            [
                "--reviewer", "claude",
                "--mode", "diff",
                "--round", "1",
                "--repo", str(git_repo),
                "--request", "app.py 변경",
                "--save", str(diff_r1),
            ],
            claude_enabled_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["status"] == "ok" and res["next_action"] == "round_2"
        assert res["model"] == "claude-sonnet-test"
        assert len(res["review"]["blocking"]) == 1
        # diff 리뷰는 커밋 전 hook이 읽을 기록을 남긴다(앞선 plan 리뷰는 남기지 않음).
        assert res["review_recorded"] is True
        record = json.loads((git_repo / ".git" / "peer_review_record.json").read_text(encoding="utf-8"))
        assert {"app.py", "new_helper.py"} <= set(record["files"]) and record["files"]["app.py"][1] == "REVISE"

        # 3. Claude Diff Round 2 APPROVE with --prev-review -> next_action == "done"
        set_scenario("approve_diff_r2")
        code, out, err = _run_cli(
            [
                "--reviewer", "claude",
                "--mode", "diff",
                "--round", "2",
                "--repo", str(git_repo),
                "--prev-review", str(diff_r1),
                "--context", "빈 목록 가드 추가 완료",
            ],
            claude_enabled_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["status"] == "ok" and res["next_action"] == "done"

        # 4. Claude Diff Round 2 REVISE -> next_action == "finalize_with_tradeoffs" (무한 루프 방지)
        set_scenario("revise_diff_r2")
        code, out, err = _run_cli(
            [
                "--reviewer", "claude",
                "--mode", "diff",
                "--round", "2",
                "--repo", str(git_repo),
                "--prev-review", str(diff_r1),
            ],
            claude_enabled_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["status"] == "ok" and res["next_action"] == "finalize_with_tradeoffs"

        # 5. --round 3 거부 (exit code 2)
        code, _out, err = _run_cli(
            ["--reviewer", "gemini", "--mode", "plan", "--round", "3", "--context", "x"],
            base_env,
        )
        assert code == 2 and "1 또는 2" in err

        # 6. APPROVE + blocking 비어있지 않음 -> 자동으로 REVISE & round_2로 정규화
        set_scenario("inconsistent_approve")
        code, out, err = _run_cli(
            [
                "--reviewer", "gemini",
                "--mode", "diff",
                "--round", "1",
                "--repo", str(git_repo),
            ],
            base_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["review"]["verdict"] == "REVISE" and res["next_action"] == "round_2"

        # 7. Gemini 권한 요청 차단 -> status == "failed" + fallback 안내
        set_scenario("permission")
        code, out, _err = _run_cli(
            ["--reviewer", "gemini", "--mode", "plan", "--round", "1", "--context", "계획"],
            base_env,
        )
        assert code == 1
        res = json.loads(out)
        assert res["status"] == "failed" and "상호 코드 리뷰 미완료" in res["fallback"]

        # 8. Gemini tool_call 차단 -> status == "failed"
        set_scenario("tool_call")
        code, out, _err = _run_cli(
            ["--reviewer", "gemini", "--mode", "plan", "--round", "1", "--context", "계획"],
            base_env,
        )
        assert code == 1 and json.loads(out)["status"] == "failed"

        # 9. Claude CLI 오류 / JSON 에러 봉투 / 실행 파일 없음 -> 모두 안전 Fallback
        for scen, extra in [
            ("cli_error", {}),
            ("envelope_error", {}),
            ("revise_diff_r1", {"CLAUDE_PATH": str(tmp / "missing_claude")}),
        ]:
            set_scenario(scen)
            code, out, _err = _run_cli(
                ["--reviewer", "claude", "--mode", "plan", "--round", "1", "--context", "계획"],
                {**claude_enabled_env, **extra},
            )
            assert code == 1
            res = json.loads(out)
            assert res["status"] == "failed" and "상호 코드 리뷰 미완료" in res["fallback"]

        # 10. .env 미유출, 프롬프트 내장 문서 중복 제외, .py 우선 수집 검증
        sys.path.insert(0, str(SCRIPT.parent))
        import peer_review

        diff_out = peer_review.collect_git_diff(git_repo)
        assert "alpha_change_sentinel" in diff_out
        assert "def hi(): return 1" in diff_out
        assert "do_not_leak" not in diff_out
        assert "content skipped" in diff_out
        assert "EMBEDDED_DOC_BODY" not in diff_out
        assert "already included in prompt" in diff_out
        assert "한글_경로_본문" in diff_out
        assert diff_out.index("+++ new file: new_helper.py +++") < diff_out.index("+++ new file: aaa_notes.md +++")
        # 이름만 전달된 파일은 리뷰받은 것으로 기록하지 않는다.
        unseen = set(peer_review._UNSEEN_RE.findall(diff_out))
        assert unseen and not unseen & set(record["files"])

        # --path로 나눠 리뷰하면 그 부분만 전달하고, 기록은 합쳐진다.
        part = peer_review.collect_git_diff(git_repo, paths=["app.py"])
        assert "alpha_change_sentinel" in part and "new_helper.py" not in part
        review_record = peer_review.review_record
        review_record.save(git_repo, review_record.changed_files(git_repo, ["app.py"]), "APPROVE")
        merged = json.loads((git_repo / ".git" / "peer_review_record.json").read_text(encoding="utf-8"))["files"]
        assert merged["app.py"][1] == "APPROVE" and "new_helper.py" in merged
        review_record.save(git_repo, review_record.changed_files(git_repo, ["new_helper.py"]), "REVISE")
        assert "app.py" not in review_record.check(git_repo)[0] and review_record.check(git_repo)[1] is True

        # agy가 뒷부분을 자를 만큼 큰 요청은 보내지 않고 멈춘다.
        big = tmp / "big.txt"
        big.write_text("가" * 70_000, encoding="utf-8")
        code, out, err = _run_cli(["--reviewer", "gemini", "--mode", "plan", "--context-file", str(big)], base_env)
        assert code == 1 and "--path" in json.loads(out)["error"], f"{out} {err}"

        # 다른 기준(--base-ref)의 리뷰는 기록하지 않고, 기록에 실패해도 받은 리뷰는 돌려준다.
        set_scenario("revise_diff_r1")
        diff_args = ["--reviewer", "claude", "--mode", "diff", "--round", "1", "--repo", str(git_repo)]
        code, out, err = _run_cli([*diff_args, "--base-ref", "HEAD"], claude_enabled_env)
        assert code == 0 and "review_recorded" not in json.loads(out), f"{out} {err}"
        record_path = git_repo / ".git" / "peer_review_record.json"
        record_path.unlink()
        record_path.mkdir()
        code, out, err = _run_cli(diff_args, claude_enabled_env)
        res = json.loads(out)
        assert code == 0 and res["review_recorded"] is False and res["review"]["blocking"], f"{out} {err}"
        record_path.rmdir()

        # 11. --set-claude-exhausted true/false 전환 및 --reviewer auto → 독립 세션 gemini-4-neon-high 고정 라우팅
        code, out, err = _run_cli(["--set-claude-exhausted", "true"], base_env)
        assert code == 0 and json.loads(out)["claude_quota_exhausted"] is True, f"{out} {err}"
        set_scenario("approve_plan_r1")
        code, out, err = _run_cli(
            ["--reviewer", "auto", "--mode", "plan", "--round", "1", "--context", "소진 고정 테스트"],
            base_env,
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["reviewer"] == "gemini" and res["model"] == "gemini-4-neon-high"
        assert res.get("routed_reason") == "claude_quota_exhausted_pinned_neon_high"

        # 12. --set-claude-exhausted false 복귀 → 기본 Claude 복귀 + Claude 실측 modelUsage 기록 확인
        code, out, err = _run_cli(["--set-claude-exhausted", "false"], base_env)
        assert code == 0 and json.loads(out)["claude_quota_exhausted"] is False
        set_scenario("revise_diff_r1")
        code, out, err = _run_cli(
            ["--reviewer", "auto", "--mode", "diff", "--round", "1", "--repo", str(git_repo)],
            base_env,
        )
        assert code == 0, f"{out} {err}"
        res = json.loads(out)
        assert res["reviewer"] == "claude" and res["usage"]["tokens_exact"] is True and res["usage"]["input_tokens"] == 100

        # 13. --reviewer auto 정상 모드에서 Claude 한도 오류(envelope_error) 시 1회 독립 세션 Neon High 자동 폴백
        set_scenario("approve_plan_r1")
        # fake_claude가 rate limit 오류를 내고 fake_agy가 approve_plan_r1을 반환하도록 별도 시나리오 파일 사용
        claude_err_file = tmp / "claude_err_scen.txt"
        claude_err_file.write_text("envelope_error", encoding="utf-8")
        claude_err_bin = _make_wrapper(tmp, "fake_claude_err", "--fake-claude", claude_err_file)
        code, out, err = _run_cli(
            ["--reviewer", "auto", "--mode", "plan", "--round", "1", "--context", "자동 폴백 테스트"],
            {**base_env, "CLAUDE_PATH": str(claude_err_bin)},
        )
        assert code == 0, f"expected 0, got {code}: {out} {err}"
        res = json.loads(out)
        assert res["reviewer"] == "gemini" and res["model"] == "gemini-4-neon-high"
        assert res.get("routed_reason") == "claude_quota_auto_fallback_neon_high"

        # 14. 토큰 원장(NBW_HOME/telemetry/token_ledger.jsonl)에 리뷰 사용량 누적 기록 검증
        ledger_file = tmp / "nbw_home" / "telemetry" / "token_ledger.jsonl"
        assert ledger_file.is_file()
        ledger_rows = [json.loads(ln) for ln in ledger_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(ledger_rows) >= 3 and any(r["category"] == "peer_review" and r["tokens_exact"] is True for r in ledger_rows)

    print("peer_review_test: 15항목 모두 통과")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--fake-agy":
        fake_agy()
    elif len(sys.argv) > 1 and sys.argv[1] == "--fake-claude":
        fake_claude()
    else:
        run_tests()
