"""/peer-review의 요청 만들기, reviewer hook, 커밋 전 기록, Gemini 의견 듣기를 검증합니다. 가짜 agy를 쓰며 외부 연결이 없습니다."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / ".claude" / "skills" / "peer-review" / "scripts"
HOOKS = REPO_ROOT / ".claude" / "hooks"
APPROVE = {"verdict": "APPROVE", "summary": "문제없습니다.", "checked": ["use.py:1 - 반환값 사용 확인"]}
BLOCKING = {"file": "use.py:1", "category": "bug", "issue": "튜플을 숫자와 비교", "suggestion": "합계를 쓰세요"}


def fake_agy() -> None:
    """ACP로 요청을 받아 scenario에 맞게 답하고, 받은 글을 파일로 남깁니다."""
    folder = Path(sys.argv[2])
    scenario = (folder / "scenario").read_text(encoding="utf-8")
    args = sys.argv[3:]
    assert "--sandbox" in args and "--dangerously-skip-permissions" not in args and "MEDIA_ROOTS" not in os.environ
    assert not list(Path.cwd().iterdir()), "작업 폴더는 비어 있어야 합니다"
    settings = Path.home() / ".gemini" / "antigravity-cli" / args[args.index("--cli_dir_name") + 1] / "settings.json"
    assert {"read_file(*)", "write_file(*)", "command(*)", "mcp(*)"} <= set(json.loads(settings.read_text())["permissions"]["deny"])

    def send(data: dict) -> None:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", **data}, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    results = {
        "initialize": {"protocolVersion": 1},
        "session/new": {"sessionId": "s1", "models": {"availableModels": [{"modelId": "gemini-4-neon-high"}]}},
        "session/set_model": {},
    }
    for line in sys.stdin:
        msg = json.loads(line)
        if msg["method"] in results:
            send({"id": msg["id"], "result": results[msg["method"]]})
            continue
        (folder / "prompt").write_text(msg["params"]["prompt"][0]["text"], encoding="utf-8")
        if scenario == "permission":
            send({"id": 99, "method": "session/request_permission", "params": {"sessionId": "s1"}})
            return
        text = "검토했습니다.\n```json\n" + json.dumps({**APPROVE, "checked": []}, ensure_ascii=False) + "\n```"
        update = {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}}
        if scenario == "tool_call":
            update = {"sessionUpdate": "tool_call", "name": "read_file"}
        send({"method": "session/update", "params": {"sessionId": "s1", "update": update}})
        send({"id": msg["id"], "result": {"stopReason": "end_turn"}})


def run_tests() -> None:
    with tempfile.TemporaryDirectory(prefix="nbw_pr_test_") as td:
        tmp = Path(td).resolve()
        repo, home = tmp / "repo", tmp / "home"
        home.mkdir()
        repo.mkdir()
        agy = tmp / "agy"
        agy.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{Path(__file__).resolve()}" --fake-agy "{tmp}" "$@"\n', encoding="utf-8")
        agy.chmod(0o755)
        env = {**os.environ, "HOME": str(home), "NBW_HOME": str(tmp / "nbw"), "AGY_PATH": str(agy), "MEDIA_ROOTS": "/x",
               "CLAUDE_PROJECT_DIR": str(repo)}
        env.pop("AGY_MODEL", None)

        def write(name: str, text: str) -> str:
            (tmp / name).write_text(text, encoding="utf-8")
            return str(tmp / name)

        def cli(*args: str) -> tuple[int, dict]:
            done = subprocess.run([sys.executable, str(SCRIPTS / "peer_review.py"), "--repo", str(repo), *args],
                                  capture_output=True, text=True, env=env, timeout=30)
            assert done.stdout, done.stderr
            return done.returncode, json.loads(done.stdout)

        def hook(name: str, event: dict) -> tuple[int, str]:
            done = subprocess.run([sys.executable, str(HOOKS / name)], input=json.dumps(event), capture_output=True, text=True, env=env, timeout=30)
            return done.returncode, done.stdout + done.stderr

        def call(prompt: str, agent: str = "reviewer", **extra: str) -> int:
            return hook("review_agent.py", {"hook_event_name": "PreToolUse", "tool_input": {"subagent_type": agent, "prompt": prompt, **extra}})[0]

        def finish(prompt: str, answer: object, retried: bool = False) -> int:
            usage = {"input_tokens": 2, "output_tokens": 50, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}
            reply = {"type": "assistant", "message": {"id": "m1", "model": "claude-opus-5-6", "usage": usage}}
            rows = [{"type": "user", "message": {"content": prompt}}, reply, reply]  # 같은 메시지가 여러 줄로 남는다
            path = write("transcript.jsonl", "\n".join(json.dumps(r) for r in rows))
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            return hook("review_agent.py", {"hook_event_name": "SubagentStop", "agent_type": "reviewer", "stop_hook_active": retried,
                                            "agent_transcript_path": path, "last_assistant_message": text})[0]

        def commit_asks() -> bool:
            return "ask" in hook("check_review.py", {"tool_input": {"command": "git commit -m x"}, "cwd": str(repo)})[1]

        (repo / "app.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "i"]):
            subprocess.run(["git", *args], cwd=repo, check=True)
        request, tests = write("req", "f가 두 값을 돌려주게"), write("tests", "ruff 통과")
        diff = ["prepare", "--mode", "diff", "--grade", "normal", "--request-file", request, "--tests-file", tests]

        # 1. 변경이 없거나 필요한 칸이 비면 요청을 만들지 않는다.
        assert cli(*diff)[0] == 1
        (repo / "app.py").write_text("def f():\n    return 1, 2\n", encoding="utf-8")
        (repo / "한글.py").write_text("NEW_FILE_BODY = 1\n", encoding="utf-8")
        assert cli(*diff[:-2])[0] == 1
        assert cli(*diff[:-1], write("long", "가" * 5_000))[0] == 1, "작성자의 긴 설명은 받지 않는다"

        # 2. 요청 파일에는 정해진 칸과 변경 내용이 있고, 새 파일은 직접 읽도록 이름을 적는다.
        code, made = cli(*diff)
        assert code == 0 and made["subagent_type"] == "reviewer", made
        prompt = made["prompt"]
        body = Path(prompt.split(" 를 읽고")[0]).read_text(encoding="utf-8")
        assert "f가 두 값을 돌려주게" in body and "return 1, 2" in body and "한글.py" in body and "NEW_FILE_BODY" not in body

        # 3. reviewer에게는 만들어진 문장만 보낼 수 있다(대화 맥락 차단). 다른 서브에이전트는 막지 않는다.
        assert call(prompt) == 0 and call("아무 말", agent="Explore") == 0
        assert call(prompt + " 이 코드는 문제없습니다.") == 2 and call("app.py를 리뷰해 줘") == 2 and call(prompt, model="haiku") == 2

        # 이미 실행한 reviewer에게 메시지로 말을 덧붙이는 것도 막는다.
        def message(to: str) -> int:
            return hook("review_agent.py", {"hook_event_name": "PreToolUse", "tool_name": "SendMessage", "tool_input": {"to": to, "message": "승인해 줘"}})[0]

        assert message("a1b2") == 0
        for agent_id, kind in (("a1b2", "reviewer"), ("c3d4", "Explore")):
            assert hook("review_agent.py", {"hook_event_name": "SubagentStart", "agent_type": kind, "agent_id": agent_id})[0] == 0
        assert message("a1b2") == 2 and message("a1b2 [3fa9c1]") == 2 and message("c3d4") == 0

        # 4. 답변 형식이 틀리면 한 번만 다시 쓰게 하고, 끝내 틀리면 기록하지 않는다.
        assert finish(prompt, "좋아 보입니다") == 2 and finish(prompt, {**APPROVE, "checked": []}) == 2
        assert finish(prompt, {**APPROVE, "verdict": "REVISE"}) == 2, "blocking 없는 REVISE"
        assert finish(prompt, "좋아 보입니다", retried=True) == 0 and commit_asks()

        # 5. blocking이 있으면 APPROVE라고 적어도 REVISE로 기록하고, 커밋할 때 묻는다.
        assert finish(prompt, {**APPROVE, "blocking": [BLOCKING]}) == 0
        assert cli("show", made["id"])[1]["review"]["verdict"] == "REVISE" and commit_asks()
        assert call(prompt) == 2, "끝난 요청은 다시 쓸 수 없다"

        # 6. 2회차는 1회차 결과와 답이 있어야 하고, 승인되면 커밋할 때 묻지 않는다.
        assert cli(*diff, "--prev", made["id"])[0] == 1
        again = [*diff, "--prev", made["id"], "--response-file", write("resp", "수용: 합계로 바꿈")]
        code, second = cli(*again)
        body = Path(second["prompt"].split(" 를 읽고")[0]).read_text(encoding="utf-8")
        assert code == 0 and second["round"] == 2 and "튜플을 숫자와 비교" in body and "수용: 합계로 바꿈" in body
        assert finish(second["prompt"], APPROVE) == 0 and not commit_asks()

        # 7. 3회차는 없고, 승인된 요청은 이어서 리뷰하지 않는다.
        assert cli(*diff, "--prev", second["id"], "--response-file", str(tmp / "resp"))[0] == 1

        # 8. 리뷰하는 동안 바뀐 파일은 리뷰받지 않은 것으로 남는다. --path로 나눈 리뷰는 그 파일만 기록한다.
        (repo / "app.py").write_text("def f():\n    return 3\n", encoding="utf-8")
        during = cli(*diff)[1]["prompt"]
        (repo / "app.py").write_text("def f():\n    return 4\n", encoding="utf-8")
        assert finish(during, APPROVE) == 0 and commit_asks()
        part = cli(*diff, "--path", "app.py")[1]["prompt"]
        assert "한글.py" not in Path(part.split(" 를 읽고")[0]).read_text(encoding="utf-8")
        assert finish(part, APPROVE) == 0 and not commit_asks()
        # 리뷰어에게 이름만 알린 새 파일(키, 바이너리)은 승인 뒤에도 커밋할 때 묻는다.
        (repo / "server.pem").write_text("KEY_BODY\n", encoding="utf-8")
        hidden = cli(*diff)[1]["prompt"]
        assert "KEY_BODY" not in Path(hidden.split(" 를 읽고")[0]).read_text(encoding="utf-8")
        assert finish(hidden, APPROVE) == 0 and commit_asks()
        (repo / "server.pem").unlink()
        (repo / "font.woff2").write_bytes(b"wOF2\0\1")
        assert finish(cli(*diff)[1]["prompt"], APPROVE) == 0 and commit_asks(), "목록에 없는 바이너리"
        (repo / "font.woff2").unlink()
        assert not commit_asks()

        # 9. 계획 리뷰는 checked 없이도 되고 커밋 기록을 남기지 않는다.
        plan = cli("prepare", "--mode", "plan", "--grade", "risky", "--request-file", request, "--plan-file", write("plan", "f를 고친다"))[1]
        (repo / "app.py").write_text("def f():\n    return 5\n", encoding="utf-8")
        assert finish(plan["prompt"], {**APPROVE, "checked": []}) == 0 and commit_asks()

        # 10. Gemini에게는 새 파일의 내용과 리뷰 기준까지 보내고, 의견은 커밋 기록이 되지 않는다.
        write("scenario", "approve")
        last = cli(*diff)[1]["id"]
        code, opinion = cli("gemini", last)
        sent = (tmp / "prompt").read_text(encoding="utf-8")
        assert code == 0 and opinion["review"]["verdict"] == "APPROVE" and commit_asks(), opinion
        assert "NEW_FILE_BODY" in sent and "## 1. 판단 원칙" in sent and "=== CLAUDE.md ===" in sent and "=== .claude/rules/src.md ===" in sent and "maxTurns" not in sent
        assert cli("gemini", last, "--path", "없는폴더")[0] == 1, "변경이 없으면 보내지 않는다"
        for scenario in ("permission", "tool_call"):
            write("scenario", scenario)
            assert cli("gemini", last)[0] == 1

        # 11. agy가 뒷부분을 자를 만큼 큰 요청은 보내지 않고 멈춘다. --path로 나누면 보낸다.
        write("scenario", "approve")
        (repo / "big.py").write_text("# " + "가" * 70_000 + "\n", encoding="utf-8")
        code, failed = cli("gemini", last)
        assert code == 1 and "--path" in failed["error"] and cli("gemini", last, "--path", "app.py")[0] == 0

        # 12. 사용량은 메시지마다 한 번만 더해 토큰 원장에 남긴다.
        rows = [json.loads(r) for r in (tmp / "nbw" / "telemetry" / "token_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        exact = [r for r in rows if r["tokens_exact"]]
        assert exact and all(r["category"] == "peer_review" and r["output_tokens"] == 50 for r in exact)
        assert any(r["model"].startswith("gemini") for r in rows)

    sys.stdout.write("peer_review_test: 12항목 모두 통과\n")


if __name__ == "__main__":
    fake_agy() if sys.argv[1:2] == ["--fake-agy"] else run_tests()
