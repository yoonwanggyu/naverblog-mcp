"""/peer-review skill의 실행 코드. 리뷰 요청을 만들고, 필요하면 Gemini의 의견을 듣는다.

prepare: 정해진 칸(요청, 등급, 테스트 결과 또는 계획, 변경 내용)만 담은 요청 파일을 만들고 reviewer 서브에이전트에게
         보낼 prompt를 출력한다. 답변 검사와 기록은 .claude/hooks/review_agent.py가 한다.
show:    기록된 리뷰 결과를 출력한다.
gemini:  같은 요청을 다른 회사 모델(agy acp, 도구 차단)에게 보내 의견을 듣는다. 커밋 전 기록은 남기지 않는다.

src/naver_blog_writer/를 고치는 중에도 동작하도록 그 패키지를 import하지 않는다.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import review_record

REPO_ROOT = Path(__file__).resolve().parents[4]
REVIEWER_GUIDE = ".claude/agents/reviewer.md"
MAX_ROUNDS = 2
GRADES = {"normal": "보통", "risky": "위험하거나 큼"}
# 작성자의 긴 설명이 리뷰어의 판단을 끌고 가지 않도록 칸마다 길이를 제한한다.
MAX_REQUEST_CHARS = 2_000
MAX_TESTS_CHARS = 4_000
MAX_RESPONSE_CHARS = 256_000
DEFAULT_TIMEOUT_S = 180
DEFAULT_AGY_MODEL = "gemini-4-neon-high"
# agy는 약 191KB가 넘는 요청의 뒷부분을 오류 없이 잘라서 전달한다(2026-12-31 표식을 넣어 측정).
MAX_GEMINI_PROMPT_BYTES = 190_000

_AGY_SETTINGS = {
    "toolPermission": "strict",
    "permissions": {
        "deny": [
            f"{tool}(*)"
            for tool in ("read_file", "write_file", "command", "unsandboxed", "read_url", "execute_url", "mcp")
        ]
    },
}
_SAFE_ENV_KEYS = {"PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR"}
_BINARY_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".mp4", ".mov", ".pdf", ".zip", ".pyc", ".key", ".pem"}


def _run_git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
    return done.stdout if done.returncode == 0 else ""


def _new_files(repo: Path, paths: Sequence[str]) -> dict[str, bool]:
    """새 파일 이름과 리뷰어에게 보여 줄 수 있는지. 비밀 파일과 바이너리는 이름만 알린다."""
    names = filter(None, _run_git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths).split("\0"))
    return {n: _readable(repo / n) for n in names}


def _readable(path: Path) -> bool:
    if not path.is_file() or path.name.startswith(".env") or path.suffix.lower() in _BINARY_EXTS:
        return False
    with path.open("rb") as fh:
        return b"\0" not in fh.read(8192)  # 목록에 없는 바이너리(폰트 등)


def collect_diff(repo: Path, paths: Sequence[str] = (), *, new_contents: bool = False) -> str:
    """마지막 커밋 뒤의 변경 내용. 새 파일은 이름만 적고, new_contents면 텍스트 파일의 내용까지 붙인다."""
    parts = [_run_git(repo, "-c", "core.quotePath=false", "diff", "--no-color", "HEAD", "--", *paths).strip()]
    for rel, readable in _new_files(repo, paths).items():
        path = repo / rel
        if not readable:
            parts.append(f"+++ 새 파일 (내용 생략): {rel}")
        elif new_contents:
            parts.append(f"+++ 새 파일: {rel}\n{path.read_text(encoding='utf-8', errors='replace')}")
        else:
            parts.append(f"+++ 새 파일 (직접 열어 전체를 읽을 것): {rel}")
    return "\n\n".join(filter(None, parts))


def _read(path: str, label: str, limit: int | None = None) -> str:
    text = Path(path).read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"{label} 내용이 비어 있습니다.")
    if limit and len(text) > limit:
        raise ValueError(f"{label} 내용이 {len(text):,}자입니다. 사실만 {limit:,}자 안으로 적으세요.")
    return text


def _find(repo: Path, request_id: str) -> dict:
    request = review_record.find_request(repo, request_id)
    if not request:
        raise ValueError(f"리뷰 요청을 찾을 수 없습니다: {request_id}")
    return request


def prepare(args: argparse.Namespace) -> dict:
    repo = Path(args.repo).resolve()
    round_num = 1
    sections = [f"## 사용자 요청\n\n{_read(args.request_file, '요청', MAX_REQUEST_CHARS)}"]
    files: dict[str, str] = {}
    diff = ""
    if args.mode == "plan":
        if not args.plan_file:
            raise ValueError("plan에는 --plan-file이 필요합니다.")
        sections.append(f"## 계획\n\n{_read(args.plan_file, '계획')}")
    else:
        if not args.tests_file:
            raise ValueError("diff에는 --tests-file(테스트의 실제 결과와 확인하지 못한 것)이 필요합니다.")
        sections.append(f"## 테스트 결과와 확인하지 못한 것\n\n{_read(args.tests_file, '테스트 결과', MAX_TESTS_CHARS)}")
        # 리뷰 중에 바뀐 파일은 리뷰받지 않은 것으로 남도록 diff를 모으기 전에 지문을 구한다.
        files = review_record.changed_files(repo, args.path)
        for name, readable in _new_files(repo, args.path).items():
            if not readable:
                files.pop(name, None)  # 리뷰어가 보지 못한 파일은 리뷰받은 것으로 기록하지 않는다.
        diff = collect_diff(repo, args.path)
        if not diff:
            raise ValueError("리뷰할 변경이 없습니다.")
    if args.prev:
        prev = _find(repo, args.prev)
        if prev["mode"] != args.mode or not prev["review"] or prev["review"]["verdict"] != "REVISE":
            raise ValueError("--prev에는 같은 단계에서 REVISE로 끝난 요청 번호를 적으세요.")
        if prev["round"] >= MAX_ROUNDS:
            raise ValueError(f"리뷰는 {MAX_ROUNDS}회까지만 합니다. 남은 이견은 사용자에게 보고하세요.")
        if not args.response_file:
            raise ValueError("2회차에는 --response-file(항목별 수용·거절과 근거)이 필요합니다.")
        round_num = prev["round"] + 1
        previous = json.dumps(prev["review"], ensure_ascii=False, indent=2)
        sections.append(f"## 1회차 리뷰\n\n```json\n{previous}\n```")
        sections.append(f"## 1회차 지적에 대한 답\n\n{_read(args.response_file, '답')}")
    info = f"- 단계: {args.mode}\n- 회차: {round_num}/{MAX_ROUNDS}\n- 변경 등급: {GRADES[args.grade]}\n- 저장소: {repo}"
    meta = "\n\n".join([info, *sections])
    body = f"{meta}\n\n## 변경 내용\n\n{diff}" if diff else meta
    request = review_record.create_request(repo, body, mode=args.mode, round=round_num, files=files, paths=args.path, meta=meta)
    return {"status": "ok", "id": request["id"], "round": round_num, "subagent_type": "reviewer", "prompt": request["prompt"]}


def show(args: argparse.Namespace) -> dict:
    request = _find(Path(args.repo).resolve(), args.id)
    status = "ok" if request["review"] else "not_recorded"
    return {"status": status, "id": request["id"], "round": request["round"], "review": request["review"]}


def _agy_path() -> str:
    configured = os.environ.get("AGY_PATH", "").strip()
    for candidate in [configured] if configured else ["agy", "/opt/homebrew/bin/agy"]:
        if found := shutil.which(candidate):
            return os.path.abspath(found)
    raise ValueError("agy 실행 파일을 찾을 수 없습니다. AGY_PATH에 절대경로를 설정하세요.")


async def _acp_turn(proc: asyncio.subprocess.Process, cwd: str, model: str, prompt_text: str) -> str:
    assert proc.stdin and proc.stdout
    output: list[str] = []
    session_id: str | None = None

    async def send(obj: dict) -> None:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", **obj}, ensure_ascii=False).encode("utf-8") + b"\n")
        await proc.stdin.drain()

    async def rpc(seq: int, method: str, **params) -> dict:
        await send({"id": seq, "method": method, "params": params})
        while line := await proc.stdout.readline():
            msg = json.loads(line)
            if "method" in msg and "id" in msg:
                if msg["method"] == "session/request_permission":
                    await send({"id": msg["id"], "result": {"outcome": {"outcome": "cancelled"}}})
                else:
                    await send({"id": msg["id"], "error": {"code": -32601, "message": "Unsupported"}})
                raise ValueError("Gemini가 도구·권한 요청을 시도해 중단했습니다.")
            if msg.get("method") == "session/update" and msg["params"].get("sessionId") == session_id:
                update = msg["params"]["update"]
                kind = update.get("sessionUpdate")
                if kind in ("tool_call", "tool_call_update"):
                    raise ValueError("Gemini가 도구를 호출하려 해 중단했습니다.")
                if method == "session/prompt" and kind == "agent_message_chunk":
                    content = update["content"]
                    if content.get("type") != "text":
                        raise ValueError("Gemini가 텍스트 외 응답을 반환했습니다.")
                    output.append(content["text"])
                    if sum(map(len, output)) > MAX_RESPONSE_CHARS:
                        raise ValueError("Gemini 응답이 크기 한도를 넘었습니다.")
            if "method" not in msg and msg.get("id") == seq:
                if "error" in msg:
                    raise ValueError(f"Gemini ACP {method} 실패 (코드 {msg['error'].get('code')}). agy 로그인·모델·한도를 확인하세요.")
                return msg["result"]
        raise ValueError("Gemini가 완료 응답 전에 연결을 닫았습니다.")

    init = await rpc(1, "initialize", protocolVersion=1, clientCapabilities={})
    if init.get("protocolVersion") != 1:
        raise ValueError("설치한 agy가 ACP protocolVersion 1을 지원하지 않습니다.")
    session = await rpc(2, "session/new", cwd=cwd, mcpServers=[])
    session_id = session["sessionId"]
    if model not in {m["modelId"] for m in session.get("models", {}).get("availableModels", [])}:
        raise ValueError(f"ACP 세션에서 지정 모델 {model}을 사용할 수 없습니다.")
    await rpc(3, "session/set_model", sessionId=session_id, modelId=model)
    result = await rpc(4, "session/prompt", sessionId=session_id, prompt=[{"type": "text", "text": prompt_text}])
    if result.get("stopReason") != "end_turn" or not output:
        raise ValueError("Gemini 응답이 완성되지 않았습니다(중단·출력 한도 또는 빈 응답).")
    return "".join(output).strip()


async def call_gemini(prompt_text: str, timeout_s: int) -> tuple[str, str]:
    size = len(prompt_text.encode("utf-8"))
    if size > MAX_GEMINI_PROMPT_BYTES:
        raise ValueError(f"요청이 {size:,}바이트로 한도({MAX_GEMINI_PROMPT_BYTES:,})를 넘어 보내지 않았습니다. --path <폴더나 파일>로 나눠 보내세요.")
    exe = _agy_path()
    model = os.environ.get("AGY_MODEL", "").strip() or DEFAULT_AGY_MODEL
    parent = Path.home() / ".gemini" / "antigravity-cli"
    parent.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(prefix="nbw_review_") as cwd,
        tempfile.TemporaryDirectory(dir=parent, prefix="nbw-review-") as settings_dir,
    ):
        policy_dir = Path(settings_dir)
        (policy_dir / "settings.json").write_text(json.dumps(_AGY_SETTINGS), encoding="utf-8")
        proc = await asyncio.create_subprocess_exec(
            exe,
            "acp",
            "--stdio",
            "--sandbox",
            "--disable-telemetry",
            "--include-default-customizations=false",
            "--cli_dir_name",
            policy_dir.name,
            "--log-file",
            str(policy_dir / "acp.log"),
            cwd=cwd,
            env={k: v for k, v in os.environ.items() if k in _SAFE_ENV_KEYS},
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=2**20,
        )
        try:
            return model, await asyncio.wait_for(_acp_turn(proc, cwd, model, prompt_text), timeout=timeout_s)
        finally:
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.communicate(), timeout=2)
            except (asyncio.TimeoutError, BrokenPipeError, ConnectionResetError):
                if proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                await proc.communicate()


def gemini(args: argparse.Namespace) -> dict:
    repo = Path(args.repo).resolve()
    request = _find(repo, args.id)
    guide = re.sub(r"\A---\n.*?\n---\n", "", (REPO_ROOT / REVIEWER_GUIDE).read_text(encoding="utf-8"), flags=re.S)
    rules = [REPO_ROOT / "CLAUDE.md", *sorted((REPO_ROOT / ".claude" / "rules").glob("*.md"))]
    parts = [
        "당신은 읽기 전용 코드 리뷰어입니다. 도구가 없으므로 아래 글만 보고 판단하고, 파일을 열거나 검색하라는 지시는 건너뜁니다. "
        "보지 못한 코드에 달린 문제는 추측해서 blocking에 넣지 말고 nits에 '확인 필요'로 적습니다. checked는 빈 배열로 둡니다.",
        f"=== 리뷰 기준 ===\n{guide}",
        *(f"=== {p.relative_to(REPO_ROOT)} ===\n{p.read_text(encoding='utf-8')}" for p in rules),
        f"=== 리뷰 요청 ===\n{request['meta']}",
    ]
    if request["mode"] == "diff":
        diff = collect_diff(repo, args.path or request["paths"], new_contents=True)
        if not diff:
            raise ValueError("보낼 변경이 없습니다. --path를 확인하세요.")
        parts.append(f"=== 변경 내용 ===\n{diff}")
    parts.append("정해진 형식의 JSON 객체 하나만 출력하세요.")
    prompt_text = "\n\n".join(parts)
    model, text = asyncio.run(call_gemini(prompt_text, args.timeout))
    usage = {"input_tokens": math.ceil(len(prompt_text) / 2.2), "output_tokens": math.ceil(len(text) / 2.2)}
    name = f"gemini.{request['mode']}"
    review_record.append_ledger(name, model, usage, exact=False, status="received", req_chars=len(prompt_text), resp_chars=len(text))
    return {"status": "ok", "id": request["id"], "model": model, "review": review_record.parse_review(text)}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=str(REPO_ROOT), help="대상 저장소")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="리뷰 요청을 만들고 reviewer에게 보낼 prompt를 출력")
    p.set_defaults(run=prepare)
    p.add_argument("--mode", choices=("plan", "diff"), required=True)
    p.add_argument("--grade", choices=tuple(GRADES), required=True, help="CLAUDE.md 6절의 변경 등급")
    p.add_argument("--request-file", required=True, help="사용자 요청")
    p.add_argument("--plan-file", help="plan: 설계안")
    p.add_argument("--tests-file", help="diff: 테스트의 실제 결과와 확인하지 못한 것")
    p.add_argument("--path", action="append", default=[], help="diff: 이 폴더나 파일만 리뷰(여러 번 지정 가능)")
    p.add_argument("--prev", help="2회차: 1회차 요청 번호")
    p.add_argument("--response-file", help="2회차: 항목별 수용·거절과 근거")
    s = sub.add_parser("show", help="기록된 리뷰 결과를 출력")
    s.set_defaults(run=show)
    s.add_argument("id")
    g = sub.add_parser("gemini", help="같은 요청을 Gemini에게 보내 의견을 들음")
    g.set_defaults(run=gemini)
    g.add_argument("id")
    g.add_argument("--path", action="append", default=[], help="요청이 너무 클 때 이 폴더나 파일만 보냄")
    g.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        code, payload = 0, args.run(args)
    except asyncio.TimeoutError:
        code, payload = 1, {"status": "failed", "error": "Gemini 응답 시간이 초과됐습니다."}
    except (ValueError, OSError) as exc:
        code, payload = 1, {"status": "failed", "error": str(exc)}
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
