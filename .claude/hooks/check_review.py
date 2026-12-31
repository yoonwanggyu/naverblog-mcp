"""PreToolUse hook: 리뷰받지 않은 변경을 커밋하려 하면 사용자에게 진행할지 묻는다.

막지 않고 묻기만 한다(permissionDecision="ask"). 리뷰 기록이 있는지만 보고 리뷰의 품질은 보지 않는다.
작업 폴더의 모든 변경을 기준으로 한다. 사용자가 터미널에서 직접 하는 커밋과, 다른 폴더나 연결된 worktree에서 하는 커밋은 보지 못한다.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOOK_REPO = Path(__file__).resolve().parents[2]
# 명령 자리에 온 `git [옵션] commit`만 찾는다. echo "git commit"이나 git commit-tree는 제외한다.
_VALUE = r"""(?:"[^"]*"|'[^']*'|[^\s"'])+"""
COMMIT = re.compile(
    rf"(?:^|[;&|({{\n]|\b(?:then|do|else)\s)\s*(?:env\s+)?(?:\w+={_VALUE}\s+)*(?:[\w./-]*/)?git"
    rf"(?:\s+(?:-[cC]|--git-dir|--work-tree|--namespace)\s+{_VALUE}|\s+--?[\w-]+(?:={_VALUE})?)*"
    r"\s+commit(?![\w-])"
)
# 커밋하면서 작업 폴더의 변경을 모두 담는 명령(git add -A, git add ., commit -a). 이때는 스테이징 상태를 따로 보지 않는다.
STAGES = re.compile(r"\bgit\b[^;&|\n]*\sadd(?:\s+(?:-A|--all|-u|--update|\.))+\s*(?=$|[;&|\n])|\scommit\b[^;&|\n]*\s(?:--all\b|-[a-zA-Z]*a)")
MAX_NAMES = 5


def main() -> int:
    try:
        event = json.load(sys.stdin)
        command = str((event.get("tool_input") or {}).get("command") or "").replace("\\\n", " ")
    except (ValueError, AttributeError):
        return 0
    if not COMMIT.search(command):
        return 0

    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or HOOK_REPO).resolve()
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=event.get("cwd") or root, capture_output=True, text=True, timeout=10
    ).stdout.strip()
    if not top or Path(top).resolve() != root:
        return 0

    sys.path.insert(0, str(HOOK_REPO / ".claude" / "skills" / "peer-review" / "scripts"))
    from review_record import check, partly_staged

    unreviewed, revise = check(root)
    if unreviewed:
        names = ", ".join(unreviewed[:MAX_NAMES])
        more = f" 외 {len(unreviewed) - MAX_NAMES}개" if len(unreviewed) > MAX_NAMES else ""
        reason = f"코드 리뷰를 받지 않은 변경이 있습니다: {names}{more}."
    elif revise:
        reason = "마지막 코드 리뷰가 수정 요구(REVISE)로 끝났습니다."
    elif not STAGES.search(command) and (partial := partly_staged(root)):
        reason = f"커밋에 담길 내용이 리뷰받은 파일과 다릅니다(스테이징한 뒤 다시 고침): {', '.join(partial[:MAX_NAMES])}."
    else:
        return 0
    decision = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": f"{reason} 그대로 커밋할까요? "
        "리뷰하려면 거절하고 /peer-review diff를 요청하세요. 오타나 주석처럼 '가벼움' 등급이면 그대로 진행해도 됩니다.",
    }
    sys.stdout.write(json.dumps({"hookSpecificOutput": decision}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
