"""Claude ↔ Gemini 상호 코드 리뷰(Peer Review) 공용 CLI 오케스트레이터.

/peer-review skill(SKILL.md)의 실행 코드입니다. Driver 에이전트가 독립 세션 Reviewer
(기본 Antigravity/Gemini ACP, 대체 Claude Code CLI)를 읽기 전용으로 호출해
설계(plan) 또는 구현(diff) 리뷰를 최대 2라운드까지 수행합니다.

주의: 이 스크립트는 src/naver_blog_writer/ 수정 중에도 독립 동작하도록
해당 패키지를 import하지 않습니다.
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
import time
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any, Literal

import review_record
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

REPO_ROOT = Path(__file__).resolve().parents[4]
REVIEWER_GUIDE = ".claude/skills/peer-review/reviewer_guide.md"
MAX_ROUNDS = 2
MAX_DIFF_CHARS = 180_000
MAX_UNTRACKED_TOTAL_CHARS = 100_000
MAX_RESPONSE_CHARS = 256_000
DEFAULT_TIMEOUT_S = 180
DEFAULT_AGY_MODEL = "gemini-4-neon-high"
# 2026-12-21 사용자 명시 요청: Claude 사용량 한계로 모든 리뷰를 독립 세션 gemini-4-neon-high로 고정합니다.
# 다시 Claude로 복귀하려면 사용자가 명시 요청할 때만 False로 되돌리거나 --set-claude-exhausted false를 씁니다.
PIN_GEMINI_REVIEWER = True
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
DEFAULT_CLAUDE_EFFORT = "medium"
_CLAUDE_EFFORTS = {"low", "medium", "high", "xhigh", "max"}
KST = timezone(timedelta(hours=9))
_QUOTA_ERR_RE = re.compile(r"rate\s*limit|quota|usage\s*limit|limit\s*exceeded|credit|overloaded|429", re.I)

_AGY_SETTINGS = {
    "toolPermission": "strict",
    "permissions": {
        "deny": [
            f"{tool}(*)"
            for tool in ("read_file", "write_file", "command", "unsandboxed", "read_url", "execute_url", "mcp")
        ]
    },
}

_SAFE_ENV_KEYS = {
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "TMP",
    "TEMP",
    "SYSTEMROOT",
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS",
}

_SKIP_UNTRACKED_NAMES = {".env", ".env.local", ".DS_Store"}
_SKIP_UNTRACKED_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".mp4", ".mov", ".pdf", ".zip", ".pyc", ".key", ".pem"}
# 상한에 걸려 잘린 흔적. 줄 맨 앞에서만 찾으므로 diff 안의 소스 코드와 헷갈리지 않는다.
_TRUNCATED_RE = re.compile(r"^(?:--- new file \(truncated by|\.\.\. \[(?:diff )?truncated)", re.M)
# agy는 약 191KB가 넘는 요청의 뒷부분을 오류 없이 잘라서 전달한다(2026-12-31 표식을 넣어 측정).
MAX_GEMINI_PROMPT_BYTES = 190_000
# 내용 대신 이름만 전달된 새 파일
_UNSEEN_RE = re.compile(r"^--- new (?:file \((?:content skipped|missing/unreadable path)\)|binary/unreadable file): (.+) ---$", re.M)
_PROMPT_EMBEDDED_DOCS = {REVIEWER_GUIDE, "CLAUDE.md"}

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
ItemText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class BlockingItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file: ShortText
    category: Literal["bug", "scope", "redundant", "rule_violation"]
    issue: ShortText
    suggestion: ShortText


class ReviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phase: Literal["plan", "diff"]
    round: Literal[1, 2]
    verdict: Literal["APPROVE", "REVISE"]
    summary: ShortText
    blocking: list[BlockingItem] = Field(default_factory=list, max_length=30)
    simplifications: list[ItemText] = Field(default_factory=list, max_length=30)
    nits: list[ItemText] = Field(default_factory=list, max_length=30)
    follow_up_needed: bool = False


def load_dotenv(path: Path) -> None:
    """레포 .env에서 아직 없는 환경 변수만 채웁니다. NBW_NO_DOTENV=1이면 읽지 않습니다."""
    if os.environ.get("NBW_NO_DOTENV") or not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if key:
            os.environ.setdefault(key, value)


def resolve_executable(env_var: str, default_name: str, homebrew_fallback: str) -> str:
    configured = os.environ.get(env_var, "").strip()
    candidates = [configured] if configured else [default_name, homebrew_fallback]
    for cand in candidates:
        found = shutil.which(cand)
        if found:
            return os.path.abspath(found)
        p = Path(cand).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return str(p.resolve())
    raise ValueError(f"{default_name} 실행 파일을 찾을 수 없습니다. {env_var}에 절대경로를 설정하세요.")


def safe_env(extra_keys: set[str] | None = None) -> dict[str, str]:
    allowed = _SAFE_ENV_KEYS | (extra_keys or set())
    return {k: v for k, v in os.environ.items() if k.upper() in allowed}


def _nbw_home() -> Path:
    return Path(os.environ.get("NBW_HOME", str(Path.home() / ".naver-blog-writer"))).expanduser().resolve()


def _mode_state_path() -> Path:
    return _nbw_home() / "peer_review_mode.json"


def _ledger_path() -> Path:
    return _nbw_home() / "telemetry" / "token_ledger.jsonl"


def load_reviewer_mode() -> dict[str, Any]:
    """리뷰어 모드 상태(독립 세션 Gemini 고정 여부 및 고정 모델)를 읽습니다.

    코드 기본값은 PIN_GEMINI_REVIEWER(현재 True = 독립 세션 gemini-4-neon-high)이며,
    환경변수 PEER_REVIEW_CLAUDE_QUOTA_EXHAUSTED가 명시되면 상태 파일보다 우선합니다.
    """
    state: dict[str, Any] = {
        "claude_quota_exhausted": PIN_GEMINI_REVIEWER,
        "fallback_model": DEFAULT_AGY_MODEL,
        "source": "default:pin_gemini" if PIN_GEMINI_REVIEWER else "default",
    }
    p = _mode_state_path()
    if p.is_file():
        try:
            saved = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                state["claude_quota_exhausted"] = bool(saved.get("claude_quota_exhausted", PIN_GEMINI_REVIEWER))
                fb = str(saved.get("fallback_model") or "").strip()
                if fb and re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", fb):
                    state["fallback_model"] = fb
                state["updated_at"] = saved.get("updated_at", "")
                state["source"] = str(p)
        except (OSError, json.JSONDecodeError):
            pass

    raw_env = os.environ.get("PEER_REVIEW_CLAUDE_QUOTA_EXHAUSTED")
    if raw_env is not None and raw_env.strip() != "":
        state["claude_quota_exhausted"] = raw_env.strip().lower() in {"1", "true", "yes", "y", "on"}
        state["source"] = "env:PEER_REVIEW_CLAUDE_QUOTA_EXHAUSTED"
    env_fb = os.environ.get("PEER_REVIEW_FALLBACK_AGY_MODEL", "").strip()
    if env_fb and re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", env_fb):
        state["fallback_model"] = env_fb
    return state


def save_reviewer_mode(*, claude_quota_exhausted: bool, fallback_model: str = DEFAULT_AGY_MODEL) -> dict[str, Any]:
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", fallback_model):
        raise ValueError(f"올바르지 않은 fallback_model 형식입니다: {fallback_model}")
    rec = {
        "claude_quota_exhausted": bool(claude_quota_exhausted),
        "fallback_model": fallback_model,
        "updated_at": datetime.now(KST).isoformat(timespec="seconds"),
    }
    write_atomic(_mode_state_path(), json.dumps(rec, ensure_ascii=False, indent=2) + "\n")
    return {**rec, "path": str(_mode_state_path())}


def _append_token_ledger(
    *,
    mode: str,
    round_num: int,
    reviewer: str,
    model: str,
    req_chars: int,
    resp_chars: int,
    usage: dict[str, Any],
    elapsed_ms: int,
    status: str,
    routed_reason: str = "",
) -> None:
    now = time.time()
    entry: dict[str, Any] = {
        "ts": round(now, 3),
        "iso": datetime.fromtimestamp(now, tz=KST).isoformat(timespec="seconds"),
        "category": "peer_review",
        "session_id": f"pr_{mode}_r{round_num}",
        "name": f"peer_review.{mode}.r{round_num}",
        "model": model,
        "req_chars": int(req_chars),
        "resp_chars": int(resp_chars),
        "image_count": 0,
        "image_est_tokens": 0,
        "input_tokens": int(usage.get("input_tokens") or 0),
        "output_tokens": int(usage.get("output_tokens") or 0),
        "cache_read_tokens": int(usage.get("cache_read_tokens") or 0),
        "cache_creation_tokens": int(usage.get("cache_creation_tokens") or 0),
        "cost_usd": round(float(usage.get("cost_usd") or 0.0), 6),
        "tokens_exact": bool(usage.get("tokens_exact")),
        "elapsed_ms": int(elapsed_ms),
        "meta": {"reviewer": reviewer, "status": status, **({"routed_reason": routed_reason} if routed_reason else {})},
    }
    target = _ledger_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except OSError:
        pass


def extract_json_object(response: str) -> object:
    """응답에서 JSON 객체 하나를 꺼냅니다. 앞뒤 설명과 ```json 울타리는 허용하고, 객체가 둘 이상이면 거부합니다."""
    text = response.strip()
    fence = re.search(r"```(?:json)?\s*\n(.*?)\n?```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    if start < 0:
        preview = re.sub(r"\s+", " ", text)[:180]
        raise ValueError(f"리뷰어 응답에 JSON 객체가 없습니다(앞부분: {preview or '빈 응답'}).")
    try:
        data, end = json.JSONDecoder().raw_decode(text, start)
    except json.JSONDecodeError as exc:
        raise ValueError(f"리뷰어 응답의 JSON이 깨졌습니다({exc.msg}, {exc.pos}번째 글자).") from None
    if "{" in text[end:]:
        raise ValueError("리뷰어 응답에 JSON 객체가 둘 이상 있습니다.")
    return data


def _run_git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=15,
    )
    return proc.stdout if proc.returncode == 0 else ""


def collect_git_diff(repo: Path, base_ref: str | None = None, paths: Sequence[str] = ()) -> str:
    """변경된 tracked diff와 신규 untracked 텍스트 파일 내용을 안전 상한 내에서 수집합니다."""
    only = ("--", *paths) if paths else ()
    status = _run_git(repo, "status", "--short", *only).strip()
    if base_ref:
        diff = _run_git(repo, "diff", "--no-color", base_ref, *only)
    else:
        has_head = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=repo,
            capture_output=True,
            check=False,
            timeout=15,
        ).returncode == 0
        diff = _run_git(repo, "diff", "--no-color", "HEAD", *only) if has_head else (
            _run_git(repo, "diff", "--no-color", "--cached", *only) + "\n" + _run_git(repo, "diff", "--no-color", *only)
        )

    raw_untracked = _run_git(repo, "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard", "-z", *only)
    untracked_names = [name for name in raw_untracked.split("\0") if name]
    # 코드(.py 등)가 문서(.md)보다 먼저 포함되도록 정렬해 상한 도달 시 코드가 잘리지 않게 합니다.
    untracked_names.sort(key=lambda rel: (0 if Path(rel).suffix.lower() == ".py" else 1, rel))
    untracked_blocks: list[str] = []
    used_chars = 0
    for rel in untracked_names:
        p = repo / rel
        if not p.is_file():
            untracked_blocks.append(f"--- new file (missing/unreadable path): {rel} ---")
            continue
        if rel in _PROMPT_EMBEDDED_DOCS:
            untracked_blocks.append(f"--- new file (already included in prompt): {rel} ---")
            continue
        if p.name in _SKIP_UNTRACKED_NAMES or p.name.startswith(".env.") or p.suffix.lower() in _SKIP_UNTRACKED_EXTS:
            untracked_blocks.append(f"--- new file (content skipped): {rel} ---")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            untracked_blocks.append(f"--- new binary/unreadable file: {rel} ---")
            continue
        remaining = MAX_UNTRACKED_TOTAL_CHARS - used_chars
        if remaining <= 0:
            untracked_blocks.append(f"--- new file (truncated by total limit): {rel} ---")
            continue
        if len(text) > remaining:
            text = text[:remaining] + "\n... [truncated]"
        used_chars += len(text)
        untracked_blocks.append(f"+++ new file: {rel} +++\n{text}")

    parts = [f"[git status --short]\n{status or '(clean)'}"]
    if diff.strip():
        parts.append(f"[git diff]\n{diff.strip()}")
    if untracked_blocks:
        parts.append("[untracked files]\n" + "\n\n".join(untracked_blocks))

    combined = "\n\n".join(parts)
    if len(combined) > MAX_DIFF_CHARS:
        combined = combined[:MAX_DIFF_CHARS] + f"\n\n... [diff truncated at {MAX_DIFF_CHARS} chars]"
    return combined


def _read_doc(repo: Path, filename: str, max_chars: int = 50_000) -> str:
    path = repo / filename
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    if len(text) > max_chars:
        return text[:max_chars] + "\n... [truncated]"
    return text


def build_prompt(
    *,
    repo: Path,
    mode: Literal["plan", "diff"],
    round_num: Literal[1, 2],
    request_text: str,
    context_text: str,
    diff_text: str,
    prev_review_text: str,
) -> str:
    guide = _read_doc(repo, REVIEWER_GUIDE, max_chars=20_000)
    claude_md = _read_doc(repo, "CLAUDE.md", max_chars=45_000)

    round_instruction = (
        "현재는 Round 1 리뷰입니다. 핵심 결함·범위 초과·불필요 로직·규칙 위반이 없으면 APPROVE로 즉시 종료하고, "
        "반드시 고쳐야 할 문제가 있을 때만 REVISE와 구체적 blocking 항목을 반환하세요."
        if round_num == 1
        else "현재는 최종 Round 2 리뷰입니다. 이전 Round 1 피드백이 제대로 반영되었는지 또는 Driver의 반론이 타당한지 "
        "판단하고 최종 판정(APPROVE 또는 REVISE)을 내리세요. 이 라운드에서 리뷰가 종료됩니다."
    )

    sections = [
        "당신은 20년차 시니어 소프트웨어 엔지니어로서 읽기 전용 코드 리뷰어(Reviewer) 역할을 수행합니다.",
        "도구를 호출하거나 파일을 수정하거나 명령을 실행하지 마세요. 오직 아래 제공된 텍스트만 검토해 JSON 객체 하나만 반환합니다.",
        f"[리뷰 단계] phase={mode}, round={round_num}/{MAX_ROUNDS}",
        round_instruction,
        "반드시 아래 JSON 스키마 하나만 반환하세요(코드 울타리 없이 순수 JSON 권장, 추가 객체 금지):\n"
        '{\n'
        f'  "phase": "{mode}",\n'
        f'  "round": {round_num},\n'
        '  "verdict": "APPROVE" 또는 "REVISE",\n'
        '  "summary": "전반적인 평가 1~2줄",\n'
        '  "blocking": [\n'
        '    {"file": "경로 및 함수/위치", "category": "bug|scope|redundant|rule_violation", "issue": "구체적 문제", "suggestion": "가장 단순하고 안전한 수정안"}\n'
        '  ],\n'
        '  "simplifications": ["제거·단순화할 불필요한 로직 제안"],\n'
        '  "nits": ["선택적 개선 사항"],\n'
        '  "follow_up_needed": true 또는 false\n'
        '}',
        "규칙:\n"
        "- blocking이 1건 이상이면 verdict는 반드시 REVISE여야 합니다. 사소한 취향 차이로 REVISE를 주지 마세요.\n"
        "- 억지로 1건 이상을 지적하지 마세요. 실제 문제가 없으면 blocking·simplifications·nits 모두 빈 배열([])로 반환하고 즉시 APPROVE하세요.\n"
        "- 반드시 이 프로젝트의 실제 환경(단일 사용자 macOS 로컬 stdio MCP · 현재 테스트 환경 · CLAUDE.md 규칙) 범위 안에서만 평가하고, "
        "가상의 대규모 서버 시나리오를 이유로 불필요한 방어 코드나 추상화를 요구하지 마세요.\n"
        "- Driver는 Reviewer의 피드백을 무조건 수용하지 않고 타당성을 독립 재검토해 필요한 수정만 반영하며, 불필요한 제안은 Round 2에 근거를 들어 거절할 수 있습니다.",
    ]
    if guide:
        sections.append(f"=== reviewer_guide.md ===\n{guide}")
    if claude_md:
        sections.append(f"=== CLAUDE.md ===\n{claude_md}")
    if request_text.strip():
        sections.append(f"=== 사용자 요청 요약 ===\n{request_text.strip()}")
    if prev_review_text.strip():
        sections.append(f"=== 이전 Round 1 리뷰 결과 ===\n{prev_review_text.strip()}")
    if context_text.strip():
        label = "설계안 / Driver 설명" if mode == "plan" else "Driver 설명 / 테스트 결과"
        sections.append(f"=== {label} ===\n{context_text.strip()}")
    if diff_text.strip():
        sections.append(f"=== 변경 내역 (git diff) ===\n{diff_text.strip()}")
    sections.append(
        "지금 즉시 위 스키마에 맞는 순수 JSON 객체 1개만 출력하세요(인사말·설명·도구 호출 금지, '{'로 시작해 '}'로 끝나야 합니다)."
    )
    return "\n\n".join(sections)


async def _acp_turn(proc: asyncio.subprocess.Process, cwd: str, model: str, prompt_text: str) -> str:
    assert proc.stdin and proc.stdout
    output: list[str] = []
    size = 0
    session_id: str | None = None

    async def send(obj: dict) -> None:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", **obj}, ensure_ascii=False).encode("utf-8") + b"\n")
        await proc.stdin.drain()

    async def rpc(seq: int, method: str, **params) -> dict:
        nonlocal size
        await send({"id": seq, "method": method, "params": params})
        while line := await proc.stdout.readline():
            msg = json.loads(line)
            if "method" in msg and "id" in msg:
                if msg["method"] == "session/request_permission":
                    await send({"id": msg["id"], "result": {"outcome": {"outcome": "cancelled"}}})
                else:
                    await send({"id": msg["id"], "error": {"code": -32601, "message": "Unsupported"}})
                raise ValueError("Gemini 리뷰어가 도구·권한 요청을 시도해 중단했습니다.")
            if msg.get("method") == "session/update" and msg["params"].get("sessionId") == session_id:
                update = msg["params"]["update"]
                kind = update.get("sessionUpdate")
                if kind in ("tool_call", "tool_call_update"):
                    raise ValueError("Gemini 리뷰어가 도구를 호출하려 해 중단했습니다.")
                if method == "session/prompt" and kind == "agent_message_chunk":
                    content = update["content"]
                    if content.get("type") != "text":
                        raise ValueError("Gemini 리뷰어가 텍스트 외 응답을 반환했습니다.")
                    size += len(content["text"])
                    if size > MAX_RESPONSE_CHARS:
                        raise ValueError("Gemini 리뷰 응답이 크기 한도를 넘었습니다.")
                    output.append(content["text"])
            if "method" not in msg and msg.get("id") == seq:
                if "error" in msg:
                    raise ValueError(f"Gemini ACP {method} 실패 (코드 {msg['error'].get('code')}). agy 로그인·모델·한도를 확인하세요.")
                return msg["result"]
        raise ValueError("Gemini 리뷰어가 완료 응답 전에 연결을 닫았습니다.")

    init = await rpc(1, "initialize", protocolVersion=1, clientCapabilities={})
    if init.get("protocolVersion") != 1:
        raise ValueError("설치한 agy가 ACP protocolVersion 1을 지원하지 않습니다.")
    session = await rpc(2, "session/new", cwd=cwd, mcpServers=[])
    session_id = session["sessionId"]
    available = {m["modelId"] for m in session.get("models", {}).get("availableModels", [])}
    if model not in available:
        raise ValueError(f"ACP 세션에서 지정 모델 {model}을 사용할 수 없습니다.")
    await rpc(3, "session/set_model", sessionId=session_id, modelId=model)
    result = await rpc(4, "session/prompt", sessionId=session_id, prompt=[{"type": "text", "text": prompt_text}])
    if result.get("stopReason") != "end_turn" or not output:
        raise ValueError("Gemini 리뷰가 완성되지 않았습니다(중단·출력 한도 또는 빈 응답).")
    return "".join(output).strip()


async def call_gemini(prompt_text: str, timeout_s: int, model_override: str | None = None) -> tuple[str, str, dict[str, Any]]:
    size = len(prompt_text.encode("utf-8"))
    if size > MAX_GEMINI_PROMPT_BYTES:
        raise ValueError(f"리뷰 요청이 {size:,}바이트로 한도({MAX_GEMINI_PROMPT_BYTES:,})를 넘어 보내지 않았습니다. --path <폴더나 파일>로 나눠 리뷰받으세요")
    exe = resolve_executable("AGY_PATH", "agy", "/opt/homebrew/bin/agy")
    model = (model_override or os.environ.get("AGY_MODEL", DEFAULT_AGY_MODEL)).strip() or DEFAULT_AGY_MODEL
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        raise ValueError(f"AGY_MODEL 형식이 올바르지 않습니다: {model}")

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
            env=safe_env(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=2**20,
        )
        try:
            text = await asyncio.wait_for(_acp_turn(proc, cwd, model, prompt_text), timeout=timeout_s)
            usage = {
                "input_tokens": int(math.ceil(len(prompt_text) / 2.2)),
                "output_tokens": int(math.ceil(len(text) / 2.2)),
                "cache_read_tokens": 0,
                "cache_creation_tokens": 0,
                "cost_usd": 0.0,
                "tokens_exact": False,
            }
            return model, text, usage
        finally:
            if proc.stdin:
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


async def call_claude(prompt_text: str, timeout_s: int) -> tuple[str, str, dict[str, Any]]:
    exe = resolve_executable("CLAUDE_PATH", "claude", "/opt/homebrew/bin/claude")
    model = os.environ.get("CLAUDE_MODEL", "").strip() or DEFAULT_CLAUDE_MODEL
    effort = os.environ.get("CLAUDE_EFFORT", "").strip().lower() or DEFAULT_CLAUDE_EFFORT
    if effort not in _CLAUDE_EFFORTS:
        raise ValueError(f"CLAUDE_EFFORT 형식이 올바르지 않습니다: {effort}")
    cmd = [
        exe,
        "-p",
        "--output-format",
        "json",
        "--safe-mode",
        "--tools",
        "",
        "--no-session-persistence",
        "--permission-prompts",
        "none",
    ]
    cmd.extend(["--model", model, "--effort", effort])

    env = safe_env({"ANTHROPIC_API_KEY", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"})
    with tempfile.TemporaryDirectory(prefix="nbw_review_") as cwd:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=cwd,
            env=env,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(prompt_text.encode("utf-8")), timeout=timeout_s)
        except asyncio.TimeoutError:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
            await proc.communicate()
            raise

    stdout = stdout_b.decode("utf-8", errors="replace").strip()
    stderr = stderr_b.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0:
        detail = stderr.splitlines()[0][:200] if stderr else f"exit code {proc.returncode}"
        raise ValueError(f"Claude CLI 실행 실패({detail}). claude 로그인 상태를 확인하세요.")
    if not stdout:
        raise ValueError("Claude CLI가 빈 응답을 반환했습니다.")

    used_model = model
    est_usage: dict[str, Any] = {
        "input_tokens": int(math.ceil(len(prompt_text) / 2.2)),
        "output_tokens": int(math.ceil(len(stdout) / 2.2)),
        "cache_read_tokens": 0,
        "cache_creation_tokens": 0,
        "cost_usd": 0.0,
        "tokens_exact": False,
    }
    try:
        envelope = json.loads(stdout)
    except json.JSONDecodeError:
        return used_model, stdout, est_usage

    if isinstance(envelope, dict) and ("result" in envelope or "is_error" in envelope):
        if envelope.get("is_error"):
            err_msg = str(envelope.get("result") or envelope.get("error") or "알 수 없는 오류")[:200]
            raise ValueError(f"Claude 리뷰 오류: {err_msg}")
        usage = dict(est_usage)
        mu = envelope.get("modelUsage")
        if isinstance(mu, dict) and mu:
            used_model = next(iter(mu))
            in_t = sum(int(v.get("inputTokens") or 0) for v in mu.values() if isinstance(v, dict))
            out_t = sum(int(v.get("outputTokens") or 0) for v in mu.values() if isinstance(v, dict))
            cr_t = sum(int(v.get("cacheReadInputTokens") or 0) for v in mu.values() if isinstance(v, dict))
            cc_t = sum(int(v.get("cacheCreationInputTokens") or 0) for v in mu.values() if isinstance(v, dict))
            cost = sum(float(v.get("costUSD") or 0.0) for v in mu.values() if isinstance(v, dict))
            if not cost and envelope.get("total_cost_usd"):
                cost = float(envelope["total_cost_usd"])
            if in_t or out_t or cr_t or cc_t:
                usage = {
                    "input_tokens": in_t,
                    "output_tokens": out_t,
                    "cache_read_tokens": cr_t,
                    "cache_creation_tokens": cc_t,
                    "cost_usd": round(cost, 6),
                    "tokens_exact": True,
                }
        inner = envelope.get("structured_output")
        if inner is not None:
            return used_model, json.dumps(inner, ensure_ascii=False), usage
        result_text = envelope.get("result")
        if not isinstance(result_text, str) or not result_text.strip():
            raise ValueError("Claude JSON 응답의 result 필드가 비어 있습니다.")
        return used_model, result_text, usage
    return used_model, stdout, est_usage


def validate_review(raw_text: str, mode: Literal["plan", "diff"], round_num: Literal[1, 2]) -> tuple[ReviewResult, str]:
    """리뷰어 JSON 응답을 검증하고 동적 종료 판단(next_action)을 계산합니다."""
    data = extract_json_object(raw_text)
    try:
        review = ReviewResult.model_validate(data)
    except ValidationError as exc:
        where = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in exc.errors()[:3])
        raise ValueError(f"리뷰 응답 형식이 스키마와 다릅니다({where}).") from None

    if review.phase != mode:
        raise ValueError(f"리뷰 응답의 phase({review.phase})가 요청({mode})과 다릅니다.")
    if review.round != round_num:
        raise ValueError(f"리뷰 응답의 round({review.round})가 요청({round_num})과 다릅니다.")

    # 안전 불변식: blocking 이슈가 있으면 APPROVE로 처리하지 않습니다.
    if review.blocking and review.verdict == "APPROVE":
        review = review.model_copy(update={"verdict": "REVISE", "follow_up_needed": round_num < MAX_ROUNDS})

    if review.verdict == "APPROVE" and not review.blocking:
        next_action = "done"
    elif round_num < MAX_ROUNDS:
        next_action = "round_2"
    else:
        next_action = "finalize_with_tradeoffs"
    return review, next_action


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _read_optional(text: str | None, file_path: str | None) -> str:
    if file_path == "-":
        return sys.stdin.read()
    if file_path:
        return Path(file_path).read_text(encoding="utf-8")
    return text or ""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Claude ↔ Gemini 상호 코드 리뷰 오케스트레이터")
    parser.add_argument(
        "--reviewer",
        choices=("auto", "gemini", "claude"),
        default="auto",
        help="호출할 리뷰어 에이전트 (auto: 코드 기본값 PIN_GEMINI_REVIEWER=True: 독립 세션 gemini-4-neon-high 고정)",
    )
    parser.add_argument("--mode", choices=("plan", "diff"), default=None, help="리뷰 단계 (plan: 설계, diff: 구현)")
    parser.add_argument("--round", dest="round_num", type=int, default=1, help="리뷰 라운드 (1 또는 2)")
    parser.add_argument("--request", help="원래 사용자 요청 요약 텍스트")
    parser.add_argument("--request-file", help="사용자 요청 파일 경로 ('-'는 stdin)")
    parser.add_argument("--context", help="설계안(plan) 또는 Driver 설명/테스트 결과(diff)")
    parser.add_argument("--context-file", help="컨텍스트 파일 경로 ('-'는 stdin)")
    parser.add_argument("--prev-review", help="Round 2에서 참고할 Round 1 리뷰 JSON 파일 경로")
    parser.add_argument("--base-ref", help="diff 모드 비교 기준 git ref (기본: HEAD)")
    parser.add_argument("--path", action="append", default=[], help="diff 모드에서 이 폴더나 파일만 리뷰(여러 번 지정 가능)")
    parser.add_argument("--no-auto-diff", action="store_true", help="diff 모드에서 자동 git diff 수집을 끔")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="대상 git 레포 경로")
    parser.add_argument("--timeout", type=int, default=None, help="리뷰어 응답 제한 시간(초)")
    parser.add_argument("--save", help="리뷰 결과 JSON을 원자적으로 저장할 파일 경로")
    parser.add_argument("--set-claude-exhausted", choices=("true", "false"), default=None, help="클로드 사용량 소진 모드 전환 (true=독립 세션 Neon High 고정, false=기본 Claude 복귀)")
    parser.add_argument("--show-mode", action="store_true", help="현재 리뷰어 모드 상태를 출력하고 종료")
    args = parser.parse_args(argv)
    if args.show_mode or args.set_claude_exhausted is not None:
        return args
    if not args.mode:
        parser.error("--mode는 plan 또는 diff로 지정해야 합니다.")
    if args.round_num not in (1, 2):
        parser.error(f"--round는 1 또는 2만 허용됩니다(최대 {MAX_ROUNDS}라운드): {args.round_num}")
    if args.request_file == "-" and args.context_file == "-":
        parser.error("--request-file과 --context-file에 동시에 '-' (stdin)을 지정할 수 없습니다.")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout은 1초 이상의 양수여야 합니다.")
    return args


def _resolve_timeout(cli_timeout: int | None) -> int:
    if cli_timeout is not None:
        return cli_timeout
    raw = os.environ.get("PEER_REVIEW_TIMEOUT_S", "").strip()
    if raw:
        try:
            val = int(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return DEFAULT_TIMEOUT_S


async def run_review(args: argparse.Namespace) -> tuple[int, dict]:
    load_dotenv(REPO_ROOT / ".env")
    if args.set_claude_exhausted is not None:
        saved = save_reviewer_mode(claude_quota_exhausted=(args.set_claude_exhausted == "true"))
        return 0, {"status": "ok", "action": "set_reviewer_mode", **saved}
    if args.show_mode:
        return 0, {"status": "ok", **load_reviewer_mode()}

    repo = Path(args.repo).resolve()
    timeout_s = _resolve_timeout(args.timeout)
    mode_cfg = load_reviewer_mode()

    request_text = _read_optional(args.request, args.request_file)
    context_text = _read_optional(args.context, args.context_file)
    prev_review_text = Path(args.prev_review).read_text(encoding="utf-8") if args.prev_review else ""
    auto_diff = args.mode == "diff" and not args.no_auto_diff
    # 리뷰 중에 바뀐 파일은 리뷰받지 않은 것으로 남도록 diff를 모으기 전에 지문을 구한다.
    # 커밋 전 hook은 HEAD 이후의 변경을 보므로 다른 기준(--base-ref)의 리뷰는 기록하지 않는다.
    reviewed_files = review_record.changed_files(repo, args.path) if auto_diff and not args.base_ref else {}
    diff_text = collect_git_diff(repo, args.base_ref, args.path) if auto_diff else ""
    for unseen in _UNSEEN_RE.findall(diff_text):
        reviewed_files.pop(unseen, None)

    if args.mode == "plan" and not context_text.strip():
        return 2, {"status": "failed", "error": "plan 모드에서는 --context 또는 --context-file로 설계안을 전달해야 합니다."}
    if args.mode == "diff" and not (diff_text.strip() or context_text.strip()):
        return 2, {"status": "failed", "error": "diff 모드에서 검토할 변경 내역이나 컨텍스트가 없습니다."}

    prompt_text = build_prompt(
        repo=repo,
        mode=args.mode,
        round_num=args.round_num,
        request_text=request_text,
        context_text=context_text,
        diff_text=diff_text,
        prev_review_text=prev_review_text,
    )

    effective_reviewer = args.reviewer
    routed_reason = ""
    fallback_model = mode_cfg["fallback_model"]
    if args.reviewer in ("auto", "claude") and mode_cfg["claude_quota_exhausted"]:
        effective_reviewer = "gemini"
        routed_reason = "claude_quota_exhausted_pinned_neon_high"
    elif args.reviewer == "auto":
        effective_reviewer = "claude"

    t0 = time.monotonic()
    used_model = fallback_model if effective_reviewer == "gemini" else (os.environ.get("CLAUDE_MODEL") or DEFAULT_CLAUDE_MODEL)
    raw = ""
    usage: dict[str, Any] = {
        "input_tokens": int(math.ceil(len(prompt_text) / 2.2)),
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_creation_tokens": 0,
        "cost_usd": 0.0,
        "tokens_exact": False,
    }
    try:
        if effective_reviewer == "gemini":
            model_ovr = fallback_model if routed_reason else None
            used_model, raw, usage = await call_gemini(prompt_text, timeout_s, model_override=model_ovr)
        else:
            try:
                used_model, raw, usage = await call_claude(prompt_text, timeout_s)
            except ValueError as exc:
                if args.reviewer == "auto" and _QUOTA_ERR_RE.search(str(exc)):
                    effective_reviewer = "gemini"
                    routed_reason = "claude_quota_auto_fallback_neon_high"
                    used_model = fallback_model
                    used_model, raw, usage = await call_gemini(prompt_text, timeout_s, model_override=fallback_model)
                else:
                    raise
        review, next_action = validate_review(raw, args.mode, args.round_num)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        _append_token_ledger(
            mode=args.mode,
            round_num=args.round_num,
            reviewer=effective_reviewer,
            model=used_model,
            req_chars=len(prompt_text),
            resp_chars=len(raw),
            usage=usage,
            elapsed_ms=elapsed_ms,
            status="ok",
            routed_reason=routed_reason,
        )
        payload: dict[str, Any] = {
            "status": "ok",
            "reviewer": effective_reviewer,
            "model": used_model,
            "mode": args.mode,
            "round": args.round_num,
            "next_action": next_action,
            "usage": usage,
            "review": review.model_dump(),
        }
        if routed_reason:
            payload["routed_reason"] = routed_reason
        if reviewed_files:
            # 리뷰어가 전부 보지 못했으면 기록하지 않는다. 커밋 전 hook이 사용자에게 묻게 된다.
            payload["review_recorded"] = not _TRUNCATED_RE.search(diff_text)
            if payload["review_recorded"]:
                try:
                    review_record.save(repo, reviewed_files, review.verdict)
                except OSError:   # 기록하지 못해도 받은 리뷰는 돌려준다
                    payload["review_recorded"] = False
        if args.save:
            write_atomic(Path(args.save), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        return 0, payload
    except asyncio.TimeoutError:
        reason = f"{effective_reviewer} 리뷰어 응답 시간 초과({timeout_s}초)."
    except ValueError as exc:
        reason = str(exc)
    except Exception as exc:
        reason = f"{effective_reviewer} 리뷰어 호출 중 예외 발생: {type(exc).__name__}: {exc}"

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    _append_token_ledger(
        mode=args.mode,
        round_num=args.round_num,
        reviewer=effective_reviewer,
        model=used_model,
        req_chars=len(prompt_text),
        resp_chars=len(raw),
        usage=usage,
        elapsed_ms=elapsed_ms,
        status="failed",
        routed_reason=routed_reason,
    )
    payload = {
        "status": "failed",
        "reviewer": effective_reviewer,
        "mode": args.mode,
        "round": args.round_num,
        "error": reason,
        "fallback": (
            f"상호 코드 리뷰 미완료 (사유: {reason}). 무한 재시도하지 않고 자체 체크리스트 점검 및 "
            "전체 테스트(ruff + 회귀 테스트)를 완료한 뒤 사용자 보고에 이 사유를 명시하세요."
        ),
    }
    if routed_reason:
        payload["routed_reason"] = routed_reason
    if args.save:
        write_atomic(Path(args.save), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return 1, payload


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    code, payload = asyncio.run(run_review(args))
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
