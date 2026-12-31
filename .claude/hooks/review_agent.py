"""reviewer 서브에이전트 앞뒤에서 동작하는 hook. 대화 맥락이 섞이는 것을 막고 리뷰 결과를 기록한다.

PreToolUse(Agent): peer_review.py prepare가 만든 문장만 reviewer에게 보낼 수 있다. 다른 서브에이전트는 보지 않는다.
SubagentStart(reviewer), PreToolUse(SendMessage): 실행한 reviewer의 번호를 적어 두고, 그 번호로 보내는 메시지를 막는다.
SubagentStop(reviewer): 답변 형식을 확인하고, prepare 때의 파일 지문과 판정을 커밋 전 hook이 읽을 기록으로 남긴다.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HOOK_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOOK_REPO / ".claude" / "skills" / "peer-review" / "scripts"))
import review_record  # noqa: E402

REVIEWER = "reviewer"


def _before(repo: Path, tool_input: dict) -> str:
    """막아야 하면 이유를, 아니면 빈 문자열을 돌려준다."""
    if tool_input.get("subagent_type") != REVIEWER:
        return ""
    prompt = str(tool_input.get("prompt") or "").strip()
    request = review_record.find_request(repo, prompt)
    if not request or prompt != request["prompt"]:
        return "reviewer에게는 peer_review.py prepare가 출력한 prompt만 그대로 보냅니다. 설명을 덧붙이면 개발 대화의 판단이 리뷰에 섞입니다."
    if request["review"]:
        return "이미 끝난 리뷰 요청입니다. prepare로 새 요청을 만드세요."
    changed = [key for key in ("model", "effort", "resume", "isolation", "name") if tool_input.get(key)]
    return f"reviewer 설정은 .claude/agents/reviewer.md를 따릅니다. 다음 값을 빼세요: {', '.join(changed)}" if changed else ""


def _read_transcript(path: str) -> tuple[str, str, dict[str, int]]:
    """서브에이전트 기록에서 (받은 요청, 모델, 토큰 사용량)을 읽는다."""
    prompt, model, by_message = "", "", {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        message = row.get("message") or {}
        if row.get("type") == "user" and not prompt:
            prompt = json.dumps(message.get("content"), ensure_ascii=False)
        elif row.get("type") == "assistant" and message.get("usage"):
            model = message.get("model") or model
            by_message[message.get("id")] = message["usage"]
    names = {
        "input_tokens": "input_tokens",
        "output_tokens": "output_tokens",
        "cache_read_tokens": "cache_read_input_tokens",
        "cache_creation_tokens": "cache_creation_input_tokens",
    }
    return prompt, model, {ours: sum(int(u.get(theirs) or 0) for u in by_message.values()) for ours, theirs in names.items()}


def _after(repo: Path, event: dict) -> str:
    """답변을 다시 써야 하면 이유를, 아니면 빈 문자열을 돌려준다."""
    prompt, model, usage = _read_transcript(event["agent_transcript_path"])
    request = review_record.find_request(repo, prompt)
    if not request or request["review"]:
        return ""
    text = str(event.get("last_assistant_message") or "")
    name = f"{request['mode']}.r{request['round']}"
    try:
        review = review_record.parse_review(text, need_checked=request["mode"] == "diff")
    except ValueError as exc:
        if not event.get("stop_hook_active"):
            return f"리뷰 답변 형식이 맞지 않습니다: {exc} 정해진 JSON 객체 하나만 다시 출력하세요."
        review_record.append_ledger(name, model, usage, exact=True, status="failed", resp_chars=len(text))
        return ""  # 두 번째도 틀리면 기록 없이 끝낸다. 커밋할 때 사용자에게 묻게 된다.
    review_record.save_request(repo, {**request, "review": review})
    if request["files"]:
        review_record.save(repo, request["files"], review["verdict"])
    review_record.append_ledger(name, model, usage, exact=True, status="ok", resp_chars=len(text))
    return ""


def main() -> int:
    try:
        event = json.load(sys.stdin)
        repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or HOOK_REPO).resolve()
        reason = ""
        if event.get("hook_event_name") == "SubagentStart":
            if event.get("agent_type") == REVIEWER:
                review_record.add_reviewer(repo, event["agent_id"])
        elif event.get("hook_event_name") == "SubagentStop":
            reason = _after(repo, event) if event.get("agent_type") == REVIEWER else ""
        elif event.get("tool_name") == "SendMessage":
            if review_record.is_reviewer(repo, str(event["tool_input"].get("to") or "")):
                reason = "reviewer에게는 메시지를 보낼 수 없습니다. 개발 대화의 판단이 리뷰에 섞입니다. 다시 리뷰하려면 peer_review.py prepare로 새 요청을 만드세요."
        else:
            reason = _before(repo, event.get("tool_input") or {})
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        sys.stderr.write(f"review_agent hook 오류: {type(exc).__name__}: {exc}\n")
        return 1  # 도구를 막지 않는 오류. 기록이 없으므로 커밋할 때 묻게 된다.
    if reason:
        sys.stderr.write(reason + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
